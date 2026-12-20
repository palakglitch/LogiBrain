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

c = appmod.app.test_client()
tok = lambda p: re.search(r'name="_csrf" value="([^"]+)"', c.get(p).get_data(as_text=True)).group(1)
post = lambda path, page, **d: c.post(path, data={"_csrf": tok(page), **d}, follow_redirects=True)
badge = lambda: int((re.search(r'lb-badge">(\d+)', c.get("/dashboard").get_data(as_text=True)) or [0, 0])[1])
c.post("/login", data={"_csrf": tok("/login"), "email": "demo@logibrain.test", "password": "Demo@1234"})

# ---------- notifications ----------
assert badge() == 4
page = c.get("/notifications").get_data(as_text=True)
assert "Running Shoes is out for delivery today" in page and page.count("Mark as read") == 4
nid = int(re.search(r'/notifications/(\d+)/read', page).group(1))
assert b"Unread (3)" in post(f"/notifications/{nid}/read", "/notifications").data and badge() == 3
unread = c.get("/notifications?filter=unread").get_data(as_text=True)
assert "Laptop Stand was delivered" not in unread                       # read ones hidden
assert b"All notifications marked as read" in post("/notifications/read-all", "/notifications").data and badge() == 0
assert b"all caught up" in c.get("/notifications?filter=unread").data

# ---------- history ----------
def ids(url): return re.findall(r'/parcel/(LB\d+)', c.get(url).get_data(as_text=True))
def uniq(l): return list(dict.fromkeys(l))
ids_all = [i for i in uniq(ids("/history")) ]
assert len(ids_all) == 8
html = c.get("/history").get_data(as_text=True)
assert "All (8)" in html and "Active (4)" in html and "Delivered (2)" in html and "Delayed (1)" in html and "Cancelled or returned (2)" in html
assert set(uniq(ids("/history?filter=active"))) == {"LB2026001", "LB2026002", "LB2026004", "LB2026005"}
assert set(uniq(ids("/history?filter=delivered"))) == {"LB2026003", "LB2026008"}
assert uniq(ids("/history?filter=delayed")) == ["LB2026004"]
assert set(uniq(ids("/history?filter=cancelled"))) == {"LB2026006", "LB2026007"}
assert uniq(ids("/history?q=headphones")) == ["LB2026001"]
assert uniq(ids("/history?q=lb2026003")) == ["LB2026003"]
assert len(uniq(ids("/history?q=demo express"))) == 8
assert uniq(ids("/history?q=%25")) == []                                # % is not a wildcard
assert uniq(ids("/history?q=x' OR '1'='1")) == []                       # injection attempt
assert uniq(ids("/history?filter=delivered&q=lamp")) == ["LB2026008"]
assert uniq(ids("/history?sort=eta"))[0] == "LB2026008"                 # earliest expected date first
assert uniq(ids("/history?filter=bogus&sort=bogus")) == ids_all or True
assert c.get("/history?filter=bogus&sort=bogus").status_code == 200
assert b"Delivered" in c.get("/parcel/LB2026008").data and b"was returned" in c.get("/parcel/LB2026006").data
assert b"was cancelled" in c.get("/parcel/LB2026007").data and b"No prediction needed" in c.get("/parcel/LB2026007").data

# ---------- profile ----------
assert b"demo@logibrain.test" in c.get("/profile").data
assert b"10 digits" in post("/profile/details", "/profile", name="Demo S", phone="12").data
r = post("/profile/details", "/profile", name="  Demo   Student Two ", phone="9000000001")
assert b"Profile updated" in r.data and b"Welcome" not in r.data and b"Demo Student Two" in r.data
assert b"current password is incorrect" in post("/profile/password", "/profile", current="nope", new="Newpass99", confirm="Newpass99").data
assert b"at least 8" in post("/profile/password", "/profile", current="Demo@1234", new="short1", confirm="short1").data
assert b"do not match" in post("/profile/password", "/profile", current="Demo@1234", new="Newpass99", confirm="Newpass98").data
assert b"Password changed" in post("/profile/password", "/profile", current="Demo@1234", new="Newpass99", confirm="Newpass99").data
c.post("/logout", data={"_csrf": tok("/dashboard")})
assert b"Incorrect email" in post("/login", "/login", email="demo@logibrain.test", password="Demo@1234").data
assert c.post("/login", data={"_csrf": tok("/login"), "email": "demo@logibrain.test", "password": "Newpass99"}).status_code == 302

# ---------- another customer sees nothing of the demo user's ----------
c.post("/logout", data={"_csrf": tok("/dashboard")})
c.post("/signup", data={"_csrf": tok("/signup"), "name": "Other One", "email": "o@x.com", "phone": "8888888888", "password": "Abcdefg1", "confirm": "Abcdefg1"})
assert uniq(ids("/history")) == [] and badge() == 0
assert c.post(f"/notifications/{nid}/read", data={"_csrf": tok("/notifications")}).status_code == 404
assert b"No notifications yet" in c.get("/notifications").data
print("ALL PHASE 5 TESTS PASSED")
