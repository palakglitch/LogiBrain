import os, re, tempfile
os.environ["LOGIBRAIN_SECRET"] = "test"
import config
config.DATABASE = os.path.join(tempfile.mkdtemp(), "t.db")
import app as appmod, seed_data
appmod.app.config["DATABASE"] = config.DATABASE
with appmod.app.app_context():
    appmod.db.init_db()
seed_data.app = appmod.app
seed_data.seed()

c = appmod.app.test_client()
tok = lambda p: re.search(r'name="_csrf" value="([^"]+)"', c.get(p).get_data(as_text=True)).group(1)

assert c.get("/track").status_code == 302 and c.get("/parcel/LB2026001").status_code == 302
c.post("/login", data={"_csrf": tok("/login"), "email": "demo@logibrain.test", "password": "Demo@1234"})

r = c.post("/track", data={"_csrf": tok("/track"), "tracking_id": " lb2026001 "})
assert r.status_code == 302 and r.headers["Location"].endswith("/parcel/LB2026001")
assert b"valid tracking ID" in c.post("/track", data={"_csrf": tok("/track"), "tracking_id": "!!"}).data
assert b"No parcel with this tracking ID" in c.post("/track", data={"_csrf": tok("/track"), "tracking_id": "ZZ99999"}).data

def stages(tid):
    html = c.get(f"/parcel/{tid}").get_data(as_text=True)
    return html, re.findall(r'<li class="(done|current|upcoming)">', html)

html, s = stages("LB2026001"); assert s == ["done","done","done","current","upcoming","upcoming"], s
assert "Bhopal Hub" in html
html, s = stages("LB2026003"); assert s == ["done"]*6, s
html, s = stages("LB2026004"); assert "This parcel is delayed at Jaipur Hub" in html and s[3] == "current", s
assert c.get("/parcel/NOPE123").status_code == 404

# another customer must not see the demo user's parcel
c.post("/logout", data={"_csrf": tok("/dashboard")})
c.post("/signup", data={"_csrf": tok("/signup"), "name": "Other One", "email": "o@x.com", "phone": "8888888888", "password": "Abcdefg1", "confirm": "Abcdefg1"})
assert c.get("/parcel/LB2026001").status_code == 404
assert b"No parcel with this tracking ID" in c.post("/track", data={"_csrf": tok("/track"), "tracking_id": "LB2026001"}).data
print("ALL PHASE 2 TESTS PASSED")
