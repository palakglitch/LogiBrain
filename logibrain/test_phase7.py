import os, re, tempfile, subprocess, sys
os.environ["LOGIBRAIN_SECRET"] = "test"
subprocess.run([sys.executable, "ml/generate_data.py"], check=True, stdout=subprocess.DEVNULL)
subprocess.run([sys.executable, "ml/train_model.py"], check=True, stdout=subprocess.DEVNULL)
import config
config.DATABASE = os.path.join(tempfile.mkdtemp(), "t.db")
import app as appmod, seed_data
appmod.app.config["DATABASE"] = config.DATABASE
with appmod.app.app_context():
    appmod.db.init_db()
seed_data.app = appmod.app
seed_data.seed()
from routes.tracking import route_points

# ---------- route map data ----------
def parcel(**kw): return {"origin": "Mumbai", "destination": "Gwalior", "current_status": "In Transit", **kw}
hist = lambda *locs: [{"location": l} for l in locs]
r = route_points(parcel(), hist("Mumbai", "Mumbai Warehouse", "Indore Hub", "Bhopal Hub"))
assert [p["name"] for p in r["done"]] == ["Mumbai", "Indore", "Bhopal"]
assert [p["name"] for p in r["remaining"]] == ["Bhopal", "Gwalior"] and r["current"]["name"] == "Bhopal"
r = route_points(parcel(current_status="Delivered"), hist("Mumbai", "Bhopal Hub", "Gwalior"))
assert r["remaining"] == [] and r["current"]["name"] == "Gwalior"
r = route_points(parcel(current_status="Cancelled"), hist("Mumbai"))
assert r["remaining"] == []
assert route_points(parcel(destination="Atlantis"), []) is None        # unknown place: no map, no guessing

c = appmod.app.test_client()
tok = lambda p: re.search(r'name="_csrf" value="([^"]+)"', c.get(p).get_data(as_text=True)).group(1)
c.post("/login", data={"_csrf": tok("/login"), "email": "demo@logibrain.test", "password": "Demo@1234"})
page = c.get("/parcel/LB2026001").get_data(as_text=True)
assert "leaflet@1.9.4" in page and 'id="map"' in page and "Bhopal" in page and "do not follow real roads" in page

# ---------- every page loads ----------
for url in ["/", "/dashboard", "/track", "/parcel/LB2026001", "/parcel/LB2026003", "/parcel/LB2026006", "/parcel/LB2026007",
            "/schedule", "/schedule/LB2026001", "/history", "/addresses", "/notifications", "/profile", "/assistant", "/model"]:
    r = c.get(url); html = r.get_data(as_text=True)
    assert r.status_code == 200, (url, r.status_code)
    assert "Traceback" not in html and "{{" not in html and "{%" not in html, url
h = c.get("/dashboard").headers
assert h["X-Content-Type-Options"] == "nosniff" and h["X-Frame-Options"] == "DENY"

# ---------- friendly errors ----------
r = c.post("/addresses", data={"address_type": "Home", "full_address": "12 Some Road Gwalior"})   # no CSRF token
assert r.status_code == 400 and b"Form expired" in r.data and b"Traceback" not in r.data
assert c.get("/nothing-here").status_code == 404

# ---------- login limiter ----------
c.post("/logout", data={"_csrf": tok("/dashboard")})
for _ in range(5):
    assert b"Incorrect email or password" in c.post("/login", data={"_csrf": tok("/login"), "email": "demo@logibrain.test", "password": "bad"}).data
r = c.post("/login", data={"_csrf": tok("/login"), "email": "demo@logibrain.test", "password": "Demo@1234"})
assert r.status_code == 429 and b"Too many failed attempts" in r.data    # even the right password is refused for now
r = c.post("/login", data={"_csrf": tok("/login"), "email": "other@x.com", "password": "bad"})
assert r.status_code == 200                                              # other accounts are unaffected
print("ALL PHASE 7 TESTS PASSED")
