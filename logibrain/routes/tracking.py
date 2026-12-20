import re

from flask import (Blueprint, abort, flash, g, redirect, render_template,
                   request, url_for)

from db import get_db
from ml import predictor
from routes.parcels import minutes_until_refresh
from routes.schedule import SCHEDULABLE
from routes.auth import login_required

bp = Blueprint("tracking", __name__)

TID_RE = re.compile(r"^[A-Z0-9-]{4,20}$")

# The main journey shown on the timeline, in order.
STAGES = ["Order Confirmed", "Processing", "Shipped", "In Transit",
          "Out for Delivery", "Delivered"]


def build_timeline(status, history):
    """history is oldest-first. Returns (stage list, index of current stage)."""
    if status in STAGES:
        current = STAGES.index(status)
    elif status in ("Delivery Attempted", "Available for Pickup"):
        current = STAGES.index("Out for Delivery")
    else:  # Delayed (or unknown): stay on the last normal stage reached
        reached = [STAGES.index(h["status"]) for h in history if h["status"] in STAGES]
        current = max(reached) if reached else 0

    reached_at = {}
    for h in history:
        reached_at.setdefault(h["status"], h["timestamp"])

    stages = []
    for i, name in enumerate(STAGES):
        if i < current or (i == current and status == "Delivered"):
            state = "done"
        elif i == current:
            state = "current"
        else:
            state = "upcoming"
        stages.append({"name": name, "state": state, "time": reached_at.get(name)})
    return stages, current


def route_points(parcel, history):
    """Cities the parcel has passed (solid line) and the rest of the way (dashed).
    Returns None when the origin or destination is not in the prototype's city list."""
    def point(text):
        found = predictor.locate(text)
        return {"name": found[0], "lat": found[1], "lng": found[2]} if found else None

    origin, dest = point(parcel["origin"]), point(parcel["destination"])
    if not origin or not dest:
        return None
    done = [origin]
    for h in history:
        p = point(h["location"])
        if p and p["name"] != done[-1]["name"]:
            done.append(p)
    status = parcel["current_status"]
    remaining = []
    if status == "Delivered":
        if done[-1]["name"] != dest["name"]:
            done.append(dest)
    elif status not in ("Cancelled", "Returned") and done[-1]["name"] != dest["name"]:
        remaining = [done[-1], dest]
    return {"done": done, "remaining": remaining, "current": done[-1], "dest": dest}


@bp.route("/track", methods=["GET", "POST"])
@login_required
def track():
    db = get_db()
    uid = g.user["user_id"]
    missing = None
    if request.method == "POST":
        tid = request.form.get("tracking_id", "").strip().upper()
        if not TID_RE.match(tid):
            flash("Enter a valid tracking ID, for example LB2026001.", "danger")
        elif db.execute("SELECT 1 FROM parcels WHERE tracking_id = ? AND user_id = ?",
                        (tid, uid)).fetchone():
            return redirect(url_for("tracking.details", tracking_id=tid))
        else:
            flash("No parcel with this tracking ID was found on your account.", "warning")
            missing = tid
    recent = db.execute(
        "SELECT tracking_id, parcel_name, current_status FROM parcels "
        "WHERE user_id = ? ORDER BY estimated_delivery DESC", (uid,)).fetchall()
    return render_template("track.html", recent=recent, missing=missing)


@bp.route("/parcel/<tracking_id>")
@login_required
def details(tracking_id):
    db = get_db()
    parcel = db.execute("SELECT * FROM parcels WHERE tracking_id = ? AND user_id = ?",
                        (tracking_id, g.user["user_id"])).fetchone()
    if parcel is None:
        abort(404)  # same answer whether the ID is missing or belongs to someone else
    history = db.execute("SELECT location, status, timestamp, details FROM tracking_history "
                         "WHERE tracking_id = ? ORDER BY timestamp", (tracking_id,)).fetchall()
    stages, _ = build_timeline(parcel["current_status"], history)
    history_oldest = list(history)
    latest = history[-1] if history else None
    prediction = predictor.predict_for_parcel(parcel, history)
    schedule = db.execute("SELECT * FROM delivery_schedules WHERE tracking_id = ?", (tracking_id,)).fetchone()
    return render_template("parcel_details.html", p=parcel, stages=stages,
                           history=list(reversed(history)), latest=latest, pred=prediction,
                           route=route_points(parcel, history_oldest), refresh_wait=minutes_until_refresh(parcel), schedule=schedule, can_schedule=parcel["current_status"] in SCHEDULABLE)
