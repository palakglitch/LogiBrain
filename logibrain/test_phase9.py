import io, json, os, sys, urllib.error, urllib.request
os.environ.pop("SHIP24_API_KEY", None); os.environ.pop("TRACK17_API_KEY", None); os.environ.pop("TRACKING_PROVIDER", None)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import providers
from providers import ProviderError, track17

# sample shaped like the example in 17TRACK's v2.4 documentation (not captured live)
SAMPLE = {"code": 0, "data": {"accepted": [{"number": "RR123456789CN", "carrier": 3011, "track_info": {
    "latest_status": {"status": "OutForDelivery", "sub_status": "OutForDelivery_Other"},
    "time_metrics": {"estimated_delivery_date": {"from": "2026-12-21T00:00:00Z", "to": "2026-12-22T00:00:00Z"}},
    "tracking": {"providers": [{"provider": {"key": 3011, "name": "India Post"}, "events": [
        {"time_iso": "2026-12-20T08:15:00+05:30", "description": "Out for delivery", "location": "Gwalior", "stage": "OutForDelivery"},
        {"time_iso": "2026-12-18T10:00:00+05:30", "description": "Left hub", "address": {"city": "Delhi", "country": "IN"}, "stage": "Departure", "sub_status": "InTransit_Departure"},
        {"time_iso": "2026-12-17T09:00:00+05:30", "description": "Picked up", "location": "", "stage": "PickedUp"},
        {"time_iso": "bad", "description": "junk"}]}]}}}], "rejected": []}}
d = track17.parse(SAMPLE)
assert d["status"] == "Out for Delivery" and d["courier"] == "India Post" and d["estimated_delivery"] == "2026-12-22"
assert [e["timestamp"] for e in d["events"]] == ["2026-12-17 09:00", "2026-12-18 10:00", "2026-12-20 08:15"]
assert [e["location"] for e in d["events"]] == ["Location not shared", "Delhi, IN", "Gwalior"]
assert [e["status"] for e in d["events"]] == ["Shipped", "In Transit", "Out for Delivery"]
for name, want in {"Delivered": "Delivered", "NotFound": "Processing", "DeliveryFailure": "Delivery Attempted", "Exception": "Delayed", "AvailableForPickup": "Available for Pickup"}.items():
    assert track17.parse({"code": 0, "data": {"accepted": [{"track_info": {"latest_status": {"status": name}}}]}})["status"] == want
for bad, text in [({"code": 0, "data": {"accepted": [], "rejected": [{"number": "X", "error": {"code": 1, "message": "Invalid number"}}]}}, "Invalid number"),
                  ({"code": -18010002, "data": {}}, "Check your API key"), ({}, "no tracking information")]:
    try: track17.parse(bad); raise SystemExit("should fail")
    except ProviderError as e: assert text in str(e), str(e)

# sub-status decides returned / cancelled / failed delivery
def one(status, sub): return track17.parse({"code": 0, "data": {"accepted": [{"track_info": {"latest_status": {"status": status, "sub_status": sub}}}]}})["status"]
assert one("Exception", "Exception_Returned") == "Returned" and one("Exception", "Exception_Cancel") == "Cancelled"
assert one("Exception", "Exception_Delayed") == "Delayed" and one("DeliveryFailure", "DeliveryFailure_NoBody") == "Delivery Attempted"
ev = track17.parse({"code": 0, "data": {"accepted": [{"track_info": {"tracking": {"providers": [{"provider": {"name": "X"}, "events": [
    {"time_iso": "2026-12-01T10:00:00Z", "stage": "Delivered", "sub_status": "DeliveryFailure_NoBody", "location": "A"},
    {"time_iso": "2026-12-02T10:00:00Z", "stage": "Returned", "sub_status": "Exception_Returned", "location": "B"}]}]}}}]}})
assert [e["status"] for e in ev["events"]] == ["Delivery Attempted", "Returned"] and ev["status"] == "Returned"

# a registered number needs ONE call; an unregistered one is registered, then read again
calls = []
class Resp(io.BytesIO):
    def __enter__(self): return self
    def __exit__(self, *a): return False
registered = {"yes": False}
EMPTY = {"code": 0, "data": {"accepted": [], "rejected": [{"number": "RR123456789CN", "error": {"code": -18019902, "message": "not registered"}}]}}
def fake_urlopen(req, timeout=0):
    calls.append((req.full_url, req.headers.get("17token"), json.loads(req.data)))
    if req.full_url.endswith("register"):
        registered["yes"] = True
        return Resp(json.dumps({"code": 0, "data": {"accepted": [{"number": "RR123456789CN"}], "rejected": []}}).encode())
    return Resp(json.dumps(SAMPLE if registered["yes"] else EMPTY).encode())
real = urllib.request.urlopen; urllib.request.urlopen = fake_urlopen
out = track17.Track17Provider("secret").fetch("RR123456789CN")
assert [c[0].rsplit("/", 1)[1] for c in calls] == ["gettrackinfo", "register", "gettrackinfo"]
assert all("/track/v2.4/" in c[0] and c[1] == "secret" and c[2] == [{"number": "RR123456789CN"}] for c in calls) and out["status"] == "Out for Delivery"
# registered but no carrier data yet (-18019909): not an error, and no second registration
PENDING = {"code": 0, "data": {"accepted": [], "rejected": [{"number": "X", "error": {"code": -18019909, "message": "No tracking information at this time."}}]}}
assert track17.parse(PENDING) == {"status": "Processing", "estimated_delivery": None, "courier": None, "events": []}
sent_log = []
def pending_urlopen(req, timeout=0):
    sent_log.append(req.full_url.rsplit("/", 1)[1]); return Resp(json.dumps(PENDING).encode())
urllib.request.urlopen = pending_urlopen
assert track17.Track17Provider("k").fetch("ABC123456")["status"] == "Processing" and sent_log == ["gettrackinfo"]
urllib.request.urlopen = fake_urlopen

# registration problems are shown to the customer, with a hint when the courier cannot be detected
def scripted(register_reply, after_register):
    sent = []
    def f(req, timeout=0):
        sent.append((req.full_url.rsplit("/", 1)[1], json.loads(req.data)))
        if req.full_url.endswith("register"):
            return Resp(json.dumps(register_reply).encode())
        registered_already = any(s[0] == "register" for s in sent)
        return Resp(json.dumps(after_register if registered_already else EMPTY).encode())
    return f, sent
rej = {"code": 0, "data": {"accepted": [], "rejected": [{"number": "X", "error": {"code": -18019903, "message": "Carrier cannot be detected."}}]}}
f, sent = scripted(rej, EMPTY); urllib.request.urlopen = f
try: track17.Track17Provider("k").fetch("ABC123456"); raise SystemExit("should fail")
except ProviderError as e: assert "Carrier cannot be detected" in str(e) and "Courier code" in str(e), str(e)
f, sent = scripted(rej, EMPTY); urllib.request.urlopen = f
try: track17.Track17Provider("k").fetch("ABC123456", 100060)
except ProviderError: pass
assert sent[1] == ("register", [{"number": "ABC123456", "carrier": 100060}])          # courier code is sent when given
already = {"code": 0, "data": {"accepted": [], "rejected": [{"number": "X", "error": {"code": -18019901, "message": "already registered"}}]}}
f, sent = scripted(already, SAMPLE); urllib.request.urlopen = f
assert track17.Track17Provider("k").fetch("ABC123456")["status"] == "Out for Delivery"   # "already registered" is not an error
urllib.request.urlopen = fake_urlopen
calls.clear(); track17.Track17Provider("secret").fetch("RR123456789CN")
assert [c[0].rsplit("/", 1)[1] for c in calls] == ["gettrackinfo"]            # already registered: no second registration

# network problems become friendly messages
for exc, text in [(urllib.error.HTTPError("u", 401, "x", {}, None), "rejected the API key"), (urllib.error.HTTPError("u", 429, "x", {}, None), "limiting requests"),
                  (urllib.error.HTTPError("u", 500, "x", {}, None), "error (500)"), (urllib.error.URLError("offline"), "Couldn't reach")]:
    def boom(*a, **k): raise exc
    urllib.request.urlopen = boom
    try: track17.Track17Provider("k").fetch("ABC123456"); raise SystemExit("should fail")
    except ProviderError as e: assert text in str(e), (text, str(e))
urllib.request.urlopen = real

# which provider is chosen
assert providers.get_provider() is None
os.environ["SHIP24_API_KEY"] = "s"; assert type(providers.get_provider()).__name__ == "Ship24Provider"
os.environ["TRACK17_API_KEY"] = "t"; assert type(providers.get_provider()).__name__ == "Track17Provider"
os.environ["TRACKING_PROVIDER"] = "ship24"; assert type(providers.get_provider()).__name__ == "Ship24Provider"
print("ALL PHASE 9 TESTS PASSED")
