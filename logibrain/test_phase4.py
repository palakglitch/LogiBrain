import os, re, tempfile, subprocess, sys
os.environ["LOGIBRAIN_SECRET"] = "test"
subprocess.run([sys.executable, "ml/generate_data.py"], check=True, stdout=subprocess.DEVNULL)
subprocess.run([sys.executable, "ml/train_model.py"], check=True, stdout=subprocess.DEVNULL)

import config, sqlite3
db_path = os.path.join(tempfile.mkdtemp(), "t.db")

# an OLD database (before delivery_address existed) must be upgraded automatically
old = sqlite3.connect(db_path)
old.executescript("""CREATE TABLE delivery_schedules (schedule_id INTEGER PRIMARY KEY AUTOINCREMENT,
 tracking_id TEXT NOT NULL, preferred_date TEXT NOT NULL, preferred_time TEXT NOT NULL,
 schedule_status TEXT NOT NULL DEFAULT 'Requested');""")
old.commit(); old.close()

config.DATABASE = db_path
import app as appmod, seed_data
appmod.app.config["DATABASE"] = db_path
with appmod.app.app_context():
    appmod.db.init_db()
seed_data.app = appmod.app
seed_data.seed()

c = appmod.app.test_client()
tok = lambda p: re.search(r'name="_csrf" value="([^"]+)"', c.get(p).get_data(as_text=True)).group(1)
post = lambda path, page, **data: c.post(path, data={"_csrf": tok(page), **data}, follow_redirects=True)
c.post("/login", data={"_csrf": tok("/login"), "email": "demo@logibrain.test", "password": "Demo@1234"})

def ids(html): return [int(x) for x in re.findall(r'/addresses/(\d+)/edit', html)]

# ---------- addresses ----------
html = c.get("/addresses").get_data(as_text=True)
assert "College" in html and "Home" in html and len(ids(html)) == 2
assert b"at least 10 characters" in post("/addresses", "/addresses", address_type="Home", full_address="short").data
assert b"Choose Home" in post("/addresses", "/addresses", address_type="Hacker", full_address="12 Some Road, Gwalior, MP").data
r = post("/addresses", "/addresses", address_type="Office", full_address="  Tech Park,   Floor 3, Indore, MP 452001 ")
assert b"Address saved" in r.data and b"Tech Park, Floor 3, Indore" in r.data    # spaces tidied
new_id = max(ids(r.get_data(as_text=True)))
r = post(f"/addresses/{new_id}/edit", f"/addresses/{new_id}/edit", address_type="Home", full_address="Updated House 22, Bhopal, MP 462001")
assert b"Address updated" in r.data and b"Updated House 22" in r.data
r = post(f"/addresses/{new_id}/delete", "/addresses")
assert b"Address deleted" in r.data and new_id not in ids(r.get_data(as_text=True))

# ---------- scheduling ----------
page = c.get("/schedule/LB2026005").get_data(as_text=True)
assert "Recommended" in page and "Before arrival" in page or "Too soon" in page
def free_slots(html):
    tags = re.findall(r'<input class="slot-input"[^>]*>', html)
    return [re.search(r'value="([^"]+)"', t).group(1) for t in tags if " disabled" not in t]
slots = free_slots(page); assert len(slots) >= 3
college_id = ids(c.get("/addresses").get_data(as_text=True))[0]

r = post("/schedule/LB2026005", "/schedule/LB2026005", slot=slots[0], address_id=str(college_id))
assert b"Delivery slot saved" in r.data and b"Confirmed" in r.data and b"College:" in r.data
r = post("/schedule/LB2026005", "/schedule/LB2026005", slot=slots[1], address_id="")
assert b"Delivery slot changed" in r.data and b"Rescheduled" in r.data
r = post("/schedule/LB2026005", "/schedule/LB2026005", slot="2020-01-01|0")
assert b"not available" in r.data                                           # past slot refused
r = post("/schedule/LB2026005", "/schedule/LB2026005", slot=slots[0], address_id="99999")
assert b"saved addresses" in r.data                                         # foreign/unknown address refused

with appmod.app.app_context():
    d = appmod.db.get_db()
    assert d.execute("select count(*) from delivery_schedules where tracking_id='LB2026005'").fetchone()[0] == 1
    msgs = [r[0] for r in d.execute("select message from notifications")]
    assert any("rescheduled" in m for m in msgs) and any("set to" in m for m in msgs)

assert b"Delivery slot removed" in post("/schedule/LB2026005/remove", "/schedule/LB2026005").data
# seeded schedule appears on the list and parcel page
assert b"Confirmed" in c.get("/schedule").data and b"12 PM" in c.get("/parcel/LB2026001").data
# out for delivery + delivered parcels are locked
assert b"out for delivery" in c.get("/schedule/LB2026002").data
assert b"can no longer be changed" in post("/schedule/LB2026002", "/schedule/LB2026002", slot=slots[0]).data
assert b"nothing to schedule" in c.get("/schedule/LB2026003").data
assert c.get("/schedule/NOPE").status_code == 404

# ---------- another customer is isolated ----------
c.post("/logout", data={"_csrf": tok("/dashboard")})
c.post("/signup", data={"_csrf": tok("/signup"), "name": "Other One", "email": "o@x.com", "phone": "8888888888", "password": "Abcdefg1", "confirm": "Abcdefg1"})
assert c.get("/schedule/LB2026001").status_code == 404
assert c.post("/schedule/LB2026001", data={"_csrf": tok("/schedule"), "slot": slots[0]}).status_code == 404
assert c.get(f"/addresses/{college_id}/edit").status_code == 404
assert c.post(f"/addresses/{college_id}/delete", data={"_csrf": tok("/addresses")}).status_code == 404
assert b"No saved addresses yet" in c.get("/addresses").data
print("ALL PHASE 4 TESTS PASSED")
