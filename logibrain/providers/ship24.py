"""Live tracking through the Ship24 Tracking API (https://docs.ship24.com).
Uses only Python's standard library, so there is nothing extra to install.

NOTE: written from Ship24's published API description and tested against sample replies,
not against the live service. Run  python tools/try_tracking.py <number>  to check it."""
import json
import urllib.error
import urllib.request

from providers import ProviderError

URL = "https://api.ship24.com/public/v1/trackers/track"

MILESTONES = {
    "pending": "Processing",
    "info_received": "Order Confirmed",
    "in_transit": "In Transit",
    "out_for_delivery": "Out for Delivery",
    "failed_attempt": "Delivery Attempted",
    "available_for_pickup": "Available for Pickup",
    "delivered": "Delivered",
    "exception": "Delayed",
}


def _stamp(value):
    """'2026-12-18T10:30:00Z' -> '2026-12-18 10:30' (or None if unreadable)."""
    text = str(value or "")[:16].replace("T", " ")
    try:
        from datetime import datetime
        datetime.strptime(text, "%Y-%m-%d %H:%M")
        return text
    except ValueError:
        return None


def _courier_name(code):
    return code.replace("-", " ").replace("_", " ").title() if isinstance(code, str) and code else None


def parse(payload):
    """Turn Ship24's reply into LOGIBRAIN's structure. Raises ProviderError if there is nothing."""
    trackings = ((payload or {}).get("data") or {}).get("trackings") or []
    if not trackings:
        raise ProviderError("The tracking service could not find this tracking number.")
    item = trackings[0]
    shipment = item.get("shipment") or {}

    events = []
    for e in item.get("events") or []:
        stamp = _stamp(e.get("occurrenceDatetime"))
        if not stamp:
            continue
        events.append({
            "timestamp": stamp,
            "location": (e.get("location") or "").strip() or "Location not shared",
            "status": MILESTONES.get(e.get("statusMilestone")),
            "details": (e.get("status") or "").strip(),
            "courier": e.get("courierCode"),
        })
    events.sort(key=lambda ev: ev["timestamp"])
    previous = "In Transit"
    for ev in events:                      # events with no milestone keep the previous status
        ev["status"] = ev["status"] or previous
        previous = ev["status"]

    status = MILESTONES.get(shipment.get("statusMilestone")) or (events[-1]["status"] if events else "Processing")
    eta = _stamp((shipment.get("delivery") or {}).get("estimatedDeliveryDate"))
    courier_code = next((ev["courier"] for ev in reversed(events) if ev["courier"]), None)
    return {
        "status": status,
        "estimated_delivery": eta[:10] if eta else None,
        "courier": _courier_name(courier_code),
        "events": [{k: ev[k] for k in ("timestamp", "location", "status", "details")} for ev in events],
    }


class Ship24Provider:
    parse = staticmethod(parse)

    def __init__(self, api_key):
        self.api_key = api_key

    def request_raw(self, number, carrier=None):
        body = json.dumps({"trackingNumber": number}).encode("utf-8")
        req = urllib.request.Request(URL, data=body, method="POST", headers={
            "Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=45) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as err:
            if err.code in (401, 403):
                raise ProviderError("The tracking service rejected the API key. Check SHIP24_API_KEY.")
            if err.code == 429:
                raise ProviderError("The tracking service is limiting requests (the free plan has small limits). Try again later.")
            raise ProviderError(f"The tracking service returned an error ({err.code}).")
        except (urllib.error.URLError, TimeoutError, OSError) as err:
            raise ProviderError(f"Couldn't reach the tracking service ({err}). Check your internet connection.")
        except ValueError:
            raise ProviderError("The tracking service sent a reply that could not be read.")

    def fetch(self, number, carrier=None):          # Ship24 detects the courier itself
        return parse(self.request_raw(number))
