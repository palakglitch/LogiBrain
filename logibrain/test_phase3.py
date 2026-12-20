import os, re, tempfile, subprocess, sys
os.environ["LOGIBRAIN_SECRET"] = "test"
subprocess.run([sys.executable, "ml/generate_data.py"], check=True)
subprocess.run([sys.executable, "ml/train_model.py"], check=True)

import config
config.DATABASE = os.path.join(tempfile.mkdtemp(), "t.db")
import app as appmod, seed_data
appmod.app.config["DATABASE"] = config.DATABASE
with appmod.app.app_context():
    appmod.db.init_db()
seed_data.app = appmod.app
seed_data.seed()

from ml import predictor
m = predictor.load_metrics()
assert m["r2"] > 0.85 and m["mae_hours"] < m["baseline_mae_hours"], m

c = appmod.app.test_client()
tok = lambda p: re.search(r'name="_csrf" value="([^"]+)"', c.get(p).get_data(as_text=True)).group(1)
c.post("/login", data={"_csrf": tok("/login"), "email": "demo@logibrain.test", "password": "Demo@1234"})

for tid in ("LB2026001", "LB2026002", "LB2026004", "LB2026005"):
    h = c.get(f"/parcel/{tid}").get_data(as_text=True)
    assert "Most likely arrival" in h and "Confidence:" in h, tid
    print(tid, re.search(r'fs-4 fw-bold">([^<]+)', h).group(1))
assert b"No prediction needed" in c.get("/parcel/LB2026003").data
page = c.get("/model")
assert page.status_code == 200 and b"Average error" in page.data

from datetime import datetime
with appmod.app.app_context():
    db = appmod.db.get_db()
    rows = lambda t: db.execute("select * from tracking_history where tracking_id=? order by timestamp", (t,)).fetchall()
    p = lambda t: db.execute("select * from parcels where tracking_id=?", (t,)).fetchone()
    ofd = predictor.predict_for_parcel(p("LB2026002"), rows("LB2026002"))
    assert ofd["hours"] < 12, ofd["hours"]                       # out for delivery = same day
    far = predictor.predict_for_parcel(p("LB2026005"), rows("LB2026005"))
    assert far["hours"] > ofd["hours"]
    d = dict(p("LB2026001")); d["current_status"] = "Delayed"
    delayed = predictor.predict_for_parcel(d, rows("LB2026001"))
    normal = predictor.predict_for_parcel(p("LB2026001"), rows("LB2026001"))
    assert delayed["hours"] > normal["hours"]                    # delay raises the estimate
print("ALL PHASE 3 TESTS PASSED", {k: m[k] for k in ("mae_hours", "r2", "cv_r2_mean", "baseline_mae_hours")})
