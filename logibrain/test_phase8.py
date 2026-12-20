import os, re, tempfile, subprocess, sys, urllib.error
os.environ["LOGIBRAIN_SECRET"] = "test"
os.environ.pop("SHIP24_API_KEY", None)
subprocess.run([sys.executable, "ml/generate_data.py"], check=True, stdout=subprocess.DEVNULL)
subprocess.run([sys.executable, "ml/train_model.py"], check=True, stdout=subprocess.DEVNULL)
import config, sqlite3
db_path = os.path.join(tempfile.mkdtemp(), "t.db")

# a Phase 7 database (no source / details columns) must upgrade by itself
old = sqlite3.connect(db_path)
old.executescript("""CREATE TABLE parcels (parcel_id INTEGER PRIMARY KEY AUTOINCREMENT, tracking_id TEXT NOT NULL UNIQUE,
 user_id INTEGER NOT NULL, parcel_name TEXT NOT NULL, courier_name TEXT NOT NULL, origin TEXT NOT NULL,
 destination TEXT NOT NULL, current_status TEXT NOT NULL, dispatch_date TEXT, estimated_delivery TEXT);
 CREATE TABLE tracking_history (history_id INTEGER PRIMARY KEY AUTOINCREMENT, tracking_id TEXT NOT NULL,
 location TEXT NOT NULL, status TEXT NOT NULL, timestamp TEXT NOT NULL);""")
old.commit(); old.close()
config.DATABASE = db_path
import app as appmod, seed_data, providers
from providers import ProviderError, ship24, sync
appmod.app.config["DATABASE"] = db_path
with appmod.app.app_context():
    appmod.db.init_db()
seed_data.app = appmod.app
seed_data.seed()

# ---------- parsing a Ship24-style reply (sample shaped from Ship24's docs, not captured live) ----------
SAMPLE = {"data": {"trackings": [{"shipment": {"statusMilestone": "out_for_delivery",
    "delivery": {"estimatedDeliveryDate": "2026-12-21T12:00:00.000Z"}},
  "events": [
    {"occurrenceDatetime": "2026-12-20T08:15:00.000Z", "status": "Out for delivery", "location": "Gwalior, MP", "statusMilestone": "out_for_delivery", "courierCode": "india-post"},
    {"occurrenceDatetime": "2026-12-18T10:00:00Z", "status": "Dispatched from hub", "location": "Delhi", "statusMilestone": "in_transit", "courierCode": "india-post"},
    {"occurrenceDatetime": "2026-12-17T09:00:00Z", "status": "Shipment information received", "location": None, "statusMilestone": "info_received"},
    {"occurrenceDatetime": "not a date", "status": "junk"}]}]}}
d = ship24.parse(SAMPLE)
assert d["status"] == "Out for Delivery" and d["estimated_delivery"] == "2026-12-21" and d["courier"] == "India Post"
assert [e["timestamp"] for e in d["events"]] == ["2026-12-17 09:00", "2026-12-18 10:00", "2026-12-20 08:15"]   # sorted, junk dropped
assert d["events"][0]["location"] == "Location not shared" and d["events"][1]["details"] == "Dispatched from hub"
assert ship24.parse({"data": {"trackings": [{"shipment": {}, "events": []}]}})["status"] == "Processing"
assert ship24.parse({"data": {"trackings": [{"shipment": {"statusMilestone": "exception"}, "events": []}]}})["status"] == "Delayed"
assert ship24.parse({"data": {"trackings": [{"shipment": {"statusMilestone": "failed_attempt"}}]}})["status"] == "Delivery Attempted"
for bad in ({}, {"data": {"trackings": []}}, None):
    try: ship24.parse(bad); raise SystemExit("should fail")
    except ProviderError: pass

# ---------- network failures become friendly messages ----------
import urllib.request
real = urllib.request.urlopen
def boom(exc):
    def f(*a, **k): raise exc
    return f
for exc, text in [(urllib.error.HTTPError("u", 401, "x", {}, None), "rejected the API key"),
                  (urllib.error.HTTPError("u", 429, "x", {}, None), "limiting requests"),
                  (urllib.error.HTTPError("u", 500, "x", {}, None), "error (500)"),
                  (urllib.error.URLError("offline"), "Couldn't reach")]:
    urllib.request.urlopen = boom(exc)
    try: ship24.Ship24Provider("k").fetch("ABC123456"); raise SystemExit("should fail")
    except ProviderError as e: assert text in str(e), (text, str(e))
urllib.request.urlopen = real
assert providers.get_provider() is None
os.environ["SHIP24_API_KEY"] = "abc"; assert providers.get_provider().api_key == "abc"; del os.environ["SHIP24_API_KEY"]

# ---------- adding, refreshing and stopping a live parcel ----------
class Fake:
    def __init__(self):
        self.data = ship24.parse({"data": {"trackings": [{"shipment": {"statusMilestone": "in_transit", "delivery": {"estimatedDeliveryDate": "2026-12-24T00:00:00Z"}},
        "events": [{"occurrenceDatetime": "2026-12-19T10:00:00Z", "status": "Departed facility", "location": "Mumbai", "statusMilestone": "in_transit", "courierCode": "delhivery"}]}]}})
        self.error = None; self.calls = 0
    def fetch(self, number, carrier=None):
        self.calls += 1
        self.last_carrier = carrier
        if self.error: raise self.error
        return self.data
fake = Fake()
providers.get_provider = lambda: fake

c = appmod.app.test_client()
tok = lambda p: re.search(r'name="_csrf" value="([^"]+)"', c.get(p).get_data(as_text=True)).group(1)
post = lambda path, page, **d: c.post(path, data={"_csrf": tok(page), **d}, follow_redirects=True)
c.post("/login", data={"_csrf": tok("/login"), "email": "demo@logibrain.test", "password": "Demo@1234"})

assert b"Add a real parcel" in c.get("/dashboard").data and c.get("/parcels/add?number=ab123456").status_code == 200
assert b"AB123456" in c.get("/parcels/add?number=ab123456").data                 # prefilled from the track page
r = post("/track", "/track", tracking_id="ZZ99999"); assert b"Track this number" in r.data

add = lambda **kw: post("/parcels/add", "/parcels/add", **kw)
assert b"exactly as the courier gave it" in add(tracking_number="12", parcel_name="Phone case").data
assert b"Give the parcel a name" in add(tracking_number="LIVE000001", parcel_name="x").data
assert b"already registered" in add(tracking_number="LB2026001", parcel_name="Dup").data
fake.error = ProviderError("Couldn't reach the tracking service. Check your internet connection.")
r = add(tracking_number="LIVE000001", parcel_name="Phone case"); assert b"Couldn&#39;t reach" in r.data or b"Couldn't reach" in r.data
with appmod.app.app_context():
    assert appmod.db.get_db().execute("select count(*) from parcels where tracking_id='LIVE000001'").fetchone()[0] == 0   # nothing saved on failure
fake.error = None

r = add(tracking_number=" live000001 ", parcel_name="  Phone   case ", destination="Gwalior")
html = r.get_data(as_text=True)
assert "Parcel added" in html and "Live tracking" in html and "Phone case" in html and "Delhivery" in html
assert "Departed facility" in html and "24 Dec 2026" in html and "Refresh in" in html          # details, courier ETA, cooldown
assert "Live data from a third-party" in html
with appmod.app.app_context():
    d = appmod.db.get_db()
    assert d.execute("select source, current_status, destination from parcels where tracking_id='LIVE000001'").fetchone()[:] == ("live", "In Transit", "Gwalior")
    assert any("Now tracking Phone case" in r[0] for r in d.execute("select message from notifications"))
assert b"Live" in c.get("/history").data and b"Live" in c.get("/dashboard").data
assert b"not sent to the courier" in c.get("/schedule/LIVE000001").data                    # honest about slots
assert b"Most likely arrival" in c.get("/parcel/LIVE000001").data                           # real last location + delivery city: AI estimate works

# refresh: blocked by the cooldown, then works after it, status change creates a notification
calls = fake.calls
assert b"Updated recently" in post("/parcel/LIVE000001/refresh", "/dashboard").data and fake.calls == calls
with appmod.app.app_context():
    d = appmod.db.get_db(); d.execute("update parcels set last_synced='2026-01-01 00:00' where tracking_id='LIVE000001'"); d.commit()
fake.data = ship24.parse({"data": {"trackings": [{"shipment": {"statusMilestone": "delivered"}, "events": [
    {"occurrenceDatetime": "2026-12-20T15:00:00Z", "status": "Delivered to recipient", "location": "Gwalior", "statusMilestone": "delivered", "courierCode": "delhivery"}]}]}})
r = post("/parcel/LIVE000001/refresh", "/dashboard"); assert b"Status changed" in r.data and b"Delivered to recipient" in r.data
with appmod.app.app_context():
    assert any("Phone case is now Delivered" in r[0] for r in appmod.db.get_db().execute("select message from notifications"))
    d = appmod.db.get_db(); d.execute("update parcels set last_synced='2026-01-01 00:00' where tracking_id='LIVE000001'"); d.commit()
assert b"No change in status" in post("/parcel/LIVE000001/refresh", "/dashboard").data

# optional courier code is validated and passed to the provider
assert b"is a number" in add(tracking_number="LIVE00000A", parcel_name="Code test", courier_code="abc").data
assert b"Parcel added" in add(tracking_number="LIVE00000B", parcel_name="Code ok", courier_code="100060").data and fake.last_carrier == 100060
with appmod.app.app_context():
    d = appmod.db.get_db(); d.execute("delete from parcels where tracking_id='LIVE00000B'"); d.commit()

# limits and permissions
fake.data = Fake().data          # back to an in-transit parcel
for i in range(2, 6): assert b"Parcel added" in add(tracking_number=f"LIVE00000{i}", parcel_name=f"P{i}").data
assert b"not in the prototype" in c.get("/parcel/LIVE000003").data                          # no delivery city given: says so, no guessing
assert b"up to 5 live parcels" in add(tracking_number="LIVE000009", parcel_name="Too many").data
assert c.post("/parcel/LB2026001/refresh", data={"_csrf": tok("/dashboard")}).status_code == 404   # demo parcels have no live feed
assert c.post("/parcel/LB2026001/stop", data={"_csrf": tok("/dashboard")}).status_code == 404
assert b"Stopped tracking" in post("/parcel/LIVE000002/stop", "/dashboard").data
assert c.get("/parcel/LIVE000002").status_code == 404

c.post("/logout", data={"_csrf": tok("/dashboard")})
c.post("/signup", data={"_csrf": tok("/signup"), "name": "Other One", "email": "o@x.com", "phone": "8888888888", "password": "Abcdefg1", "confirm": "Abcdefg1"})
assert c.get("/parcel/LIVE000001").status_code == 404
assert c.post("/parcel/LIVE000001/refresh", data={"_csrf": tok("/dashboard")}).status_code == 404
assert c.post("/parcel/LIVE000001/stop", data={"_csrf": tok("/dashboard")}).status_code == 404

# no key configured: the page explains instead of crashing
providers.get_provider = lambda: None
assert b"isn&#39;t set up" in post("/parcels/add", "/parcels/add", tracking_number="LIVE111111", parcel_name="X").data or b"isn't set up" in c.get("/parcels/add").data
print("ALL PHASE 8 TESTS PASSED")
