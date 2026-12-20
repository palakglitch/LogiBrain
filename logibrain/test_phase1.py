import os, re, tempfile
os.environ["LOGIBRAIN_SECRET"] = "test"
import config
tmp = tempfile.mkdtemp()
config.DATABASE = os.path.join(tmp, "t.db")

import app as appmod
import seed_data
seed_data.app = appmod.app
appmod.app.config["DATABASE"] = config.DATABASE
with appmod.app.app_context():
    appmod.db.init_db()
seed_data.seed()

c = appmod.app.test_client()
def token(path):
    html = c.get(path).get_data(as_text=True)
    return re.search(r'name="_csrf" value="([^"]+)"', html).group(1)

assert c.get("/").status_code == 200
assert c.get("/dashboard").status_code == 302                      # protected
assert c.post("/login", data={"email": "x"}).status_code == 400    # CSRF enforced
r = c.post("/login", data={"_csrf": token("/login"), "email": "demo@logibrain.test", "password": "wrong"})
assert b"Incorrect email or password" in r.data
r = c.post("/login", data={"_csrf": token("/login"), "email": "demo@logibrain.test", "password": "Demo@1234"}, follow_redirects=True)
html = r.get_data(as_text=True)
assert "Welcome, Demo" in html and "LB2026001" in html and "Out for Delivery" in html
print("dashboard stats:", re.findall(r'class="num">(\d+)<', html))
c.post("/logout", data={"_csrf": token("/dashboard")})
assert c.get("/dashboard").status_code == 302

# signup + validation + duplicate + reset
bad = c.post("/signup", data={"_csrf": token("/signup"), "name": "A B", "email": "a@b.co", "phone": "123", "password": "Abcdefg1", "confirm": "Abcdefg1"})
assert b"10 digits" in bad.data
ok = c.post("/signup", data={"_csrf": token("/signup"), "name": "Asha Rao", "email": "asha@x.com", "phone": "9999999999", "password": "Abcdefg1", "confirm": "Abcdefg1"}, follow_redirects=True)
assert b"Welcome, Asha" in ok.data and b"No parcels yet" in ok.data     # sees only her own data
c.post("/logout", data={"_csrf": token("/dashboard")})
dup = c.post("/signup", data={"_csrf": token("/signup"), "name": "Asha Rao", "email": "asha@x.com", "phone": "9999999999", "password": "Abcdefg1", "confirm": "Abcdefg1"})
assert b"already exists" in dup.data
rs = c.post("/forgot-password", data={"_csrf": token("/forgot-password"), "email": "asha@x.com", "phone": "9999999999", "password": "NewPass99"}, follow_redirects=True)
assert b"Password updated" in rs.data
r = c.post("/login?next=//evil.com", data={"_csrf": token("/login"), "email": "asha@x.com", "password": "NewPass99"})
assert r.headers["Location"].endswith("/dashboard")                      # open-redirect blocked
print("ALL PHASE 1 TESTS PASSED")
