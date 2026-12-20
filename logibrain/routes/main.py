from flask import Blueprint, g, render_template

from db import get_db
from routes.auth import login_required

bp = Blueprint("main", __name__)

FINISHED = ("Delivered", "Cancelled", "Returned")


@bp.route("/")
def landing():
    return render_template("landing.html")


@bp.route("/dashboard")
@login_required
def dashboard():
    db = get_db()
    uid = g.user["user_id"]
    parcels = db.execute(
        "SELECT * FROM parcels WHERE user_id = ? ORDER BY estimated_delivery", (uid,)
    ).fetchall()

    active = [p for p in parcels if p["current_status"] not in FINISHED]
    stats = {
        "active": len(active),
        "in_transit": sum(p["current_status"] in ("In Transit", "Out for Delivery") for p in parcels),
        "delivered": sum(p["current_status"] == "Delivered" for p in parcels),
        "delayed": sum(p["current_status"] == "Delayed" for p in parcels),
    }
    upcoming = active[0] if active else None
    activity = db.execute(
        """SELECT h.location, h.status, h.timestamp, p.parcel_name, p.tracking_id
           FROM tracking_history h JOIN parcels p ON p.tracking_id = h.tracking_id
           WHERE p.user_id = ? ORDER BY h.timestamp DESC LIMIT 6""", (uid,)
    ).fetchall()
    return render_template("dashboard.html", parcels=parcels, stats=stats,
                           upcoming=upcoming, activity=activity)
