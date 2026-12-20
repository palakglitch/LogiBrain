"""Live tracking through the 17TRACK Tracking API, version 2.4 (https://plus.17track.net/docs).
A number must be registered once; after that its stored status is read with gettrackinfo
(which does not start a new carrier fetch). Standard library only.

NOTE: written from 17TRACK's published v2.4 specification and tested with sample replies,
not against the live service. Run  python tools/try_tracking.py <number>  to check it."""
import json
import urllib.error
import urllib.request
from datetime import datetime

from providers import ProviderError

BASE = "https://api.17track.net/track/v2.4"

# overall status -> LOGIBRAIN status
STATUSES = {
    "NotFound": "Processing",
    "InfoReceived": "Order Confirmed",
    "InTransit": "In Transit",
    "Expired": "Delayed",
    "AvailableForPickup": "Available for Pickup",
    "OutForDelivery": "Out for Delivery",
    "DeliveryFailure": "Delivery Attempted",
    "Delivered": "Delivered",
    "Exception": "Delayed",
}
# single event stage -> LOGIBRAIN status
STAGES = {
    "InfoReceived": "Order Confirmed",
    "PickedUp": "Shipped",
    "Departure": "In Transit",
    "Arrival": "In Transit",
    "CustomsProcess": "In Transit",
    "AvailableForPickup": "Available for Pickup",
    "OutForDelivery": "Out for Delivery",
    "Undelivered": "Delivery Attempted",
    "Delivered": "Delivered",
    "Returning": "Delayed",
    "Returned": "Returned",
}


def _event_status(event):
    sub = event.get("sub_status") or ""
    if sub.startswith("DeliveryFailure"):
        return "Delivery Attempted"
    if sub == "Exception_Returned":
        return "Returned"
    if sub == "Exception_Cancel":
        return "Cancelled"
    if sub.startswith("Exception"):
        return "Delayed"
    return STAGES.get(event.get("stage"))


def _overall_status(latest):
    status, sub = latest.get("status"), latest.get("sub_status") or ""
    if status == "Exception":
        return {"Exception_Returned": "Returned", "Exception_Cancel": "Cancelled"}.get(sub, "Delayed")
    return STATUSES.get(status)


NO_INFO_YET = -18019909      # registered, but the first carrier fetch has not finished


def _no_info_yet(data):
    return any((item.get("error") or {}).get("code") == NO_INFO_YET for item in (data or {}).get("rejected") or [])


def _stamp(value):
    text = str(value or "")[:16].replace("T", " ")
    try:
        datetime.strptime(text, "%Y-%m-%d %H:%M")
        return text
    except ValueError:
        return None


def _location(event):
    loc = event.get("location")
    if loc:
        return str(loc).strip()
    addr = event.get("address") or {}
    parts = [addr.get(k) for k in ("city", "state", "country") if addr.get(k)]
    return ", ".join(parts) if parts else "Location not shared"


def parse(payload):
    """Turn a gettrackinfo reply into LOGIBRAIN's structure. Raises ProviderError if there is nothing."""
    payload = payload or {}
    if payload.get("code") not in (0, None):
        raise ProviderError(f"17TRACK returned an error (code {payload.get('code')}). Check your API key.")
    data = payload.get("data") or {}
    accepted = data.get("accepted") or []
    if not accepted:
        if _no_info_yet(data):                 # registered: updates will arrive in a few minutes
            return {"status": "Processing", "estimated_delivery": None, "courier": None, "events": []}
        rejected = data.get("rejected") or []
        message = ((rejected[0].get("error") or {}).get("message") if rejected else None) or "no tracking information"
        raise ProviderError(f"17TRACK could not track this number: {message}.")

    item = accepted[0]
    info = item.get("track_info") or {}
    events = []
    for provider in (info.get("tracking") or {}).get("providers") or []:
        for e in provider.get("events") or []:
            stamp = _stamp(e.get("time_iso") or e.get("time_utc"))
            if not stamp:
                continue
            events.append({"timestamp": stamp, "location": _location(e),
                           "status": _event_status(e), "details": (e.get("description") or "").strip()})
    events.sort(key=lambda ev: ev["timestamp"])
    previous = "In Transit"
    for ev in events:
        ev["status"] = ev["status"] or previous
        previous = ev["status"]

    status = _overall_status(info.get("latest_status") or {}) or (events[-1]["status"] if events else "Processing")

    eta_block = ((info.get("time_metrics") or {}).get("estimated_delivery_date") or {})
    eta = _stamp(eta_block.get("to") or eta_block.get("from"))

    courier = None
    providers_list = (info.get("tracking") or {}).get("providers") or []
    if providers_list:
        meta = providers_list[0].get("provider") or {}
        courier = meta.get("name") or meta.get("alias")
    return {"status": status, "estimated_delivery": eta[:10] if eta else None, "courier": courier,
            "events": events}


class Track17Provider:
    parse = staticmethod(parse)

    def __init__(self, api_key):
        self.api_key = api_key

    def _post(self, endpoint, number, carrier=None):
        item = {"number": number}
        if carrier:
            item["carrier"] = int(carrier)
        body = json.dumps([item]).encode("utf-8")
        req = urllib.request.Request(f"{BASE}/{endpoint}", data=body, method="POST",
                                     headers={"17token": self.api_key, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=45) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as err:
            if err.code in (401, 403):
                raise ProviderError("17TRACK rejected the API key. Check TRACK17_API_KEY.")
            if err.code == 429:
                raise ProviderError("17TRACK is limiting requests. Try again in a minute.")
            raise ProviderError(f"17TRACK returned an error ({err.code}).")
        except (urllib.error.URLError, TimeoutError, OSError) as err:
            raise ProviderError(f"Couldn't reach the tracking service ({err}). Check your internet connection.")
        except ValueError:
            raise ProviderError("The tracking service sent a reply that could not be read.")

    def request_raw(self, number, carrier=None):
        """Read the stored info. If the number is not registered yet, register it and read again."""
        reply = self._post("gettrackinfo", number)
        data = reply.get("data") or {}
        if not data.get("accepted") and not _no_info_yet(data):
            self._register(number, carrier)
            reply = self._post("gettrackinfo", number)
        return reply

    def _register(self, number, carrier):
        reply = self._post("register", number, carrier)
        if reply.get("code") not in (0, None):
            raise ProviderError(f"17TRACK returned an error (code {reply.get('code')}). Check your API key.")
        for item in (reply.get("data") or {}).get("rejected") or []:
            error = item.get("error") or {}
            message = str(error.get("message") or "unknown reason")
            if error.get("code") == -18019901 or "already" in message.lower():
                return                                   # registered earlier: fine
            hint = ""
            if error.get("code") == -18019903 or "carrier" in message.lower():
                hint = " Enter the courier's 17TRACK code in the Courier code box (see docs/REAL_TRACKING_SETUP.md)."
            raise ProviderError(f"17TRACK could not register this number: {message}{hint}")

    def fetch(self, number, carrier=None):
        return parse(self.request_raw(number, carrier))
