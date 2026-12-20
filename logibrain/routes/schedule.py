import zlib
from datetime import datetime, timedelta

from flask import (Blueprint, abort, flash, g, redirect, render_template,
                   request, url_for)

from db import get_db
from ml import predictor
from routes.auth import login_required

bp = Blueprint("schedule", __name__)

SLOTS = [("9 AM \u2013 12 PM", 9, 12), ("12 PM \u2013 3 PM", 12, 15), ("3 PM \u2013 6 PM", 15, 18)]
SCHEDULABLE = ("Order Confirmed", "Processing", "Shipped", "In Transit", "Delayed", "Delivery Attempted")
FINISHED = ("Delivered", "Cancelled", "Returned")
DAYS_AHEAD = 8

REASONS = {
    "passed": ("Passed", "This time has already passed."),
    "soon": ("Too soon", "Slots need at least 2 hours of notice."),
    "early": ("Before arrival", "The parcel is not expected to reach you by then."),
    "full": ("Fully booked", "Simulated: this slot is full."),
}


def get_parcel(tracking_id):
    parcel = get_db().execute("SELECT * FROM parcels WHERE tracking_id = ? AND user_id = ?",
                              (tracking_id, g.user["user_id"])).fetchone()
    if parcel is None:
        abort(404)
    return parcel


def _is_full(day, index):
    """Simulated courier availability: stable, so the same slot is always full or free."""
    return zlib.crc32(f"{day.isoformat()}-{index}".encode()) % 6 == 0


def earliest_arrival(parcel, pred, now):
    if pred.get("available"):
        return pred["eta_low_dt"], pred["eta_dt"]
    try:
        guess = datetime.strptime(parcel["estimated_delivery"][:10], "%Y-%m-%d").replace(hour=9)
    except (TypeError, ValueError):
        guess = now
    return guess, guess


def build_slots(now, low, mid):
    days, recommended = [], None
    for i in range(DAYS_AHEAD):
        day = (now + timedelta(days=i)).date()
        cells = []
        for idx, (label, start, end) in enumerate(SLOTS):
            s = datetime.combine(day, datetime.min.time()).replace(hour=start)
            e = s.replace(hour=end)
            if e <= now:
                key = "passed"
            elif s < now + timedelta(hours=2):
                key = "soon"
            elif e <= low:
                key = "early"
            elif _is_full(day, idx):
                key = "full"
            else:
                key = None
            cell = {"value": f"{day.isoformat()}|{idx}", "label": label, "recommended": False,
                    "reason": REASONS[key][0] if key else None,
                    "tooltip": REASONS[key][1] if key else "Available"}
            if key is None and recommended is None and e >= mid:
                recommended = cell
                cell["recommended"] = True
            cells.append(cell)
        title = "Today" if i == 0 else "Tomorrow" if i == 1 else day.strftime("%a, %d %b")
        days.append({"title": title, "cells": cells})
    if recommended is None:  # nothing after the expected arrival: suggest the first free slot
        for d in days:
            for c in d["cells"]:
                if c["reason"] is None:
                    c["recommended"] = True
                    return days
    return days


def notify(db, user_id, message):
    db.execute("INSERT INTO notifications (user_id, message, timestamp) VALUES (?, ?, ?)",
               (user_id, message, datetime.now().strftime("%Y-%m-%d %H:%M")))


@bp.route("/schedule")
@login_required
def index():
    rows = get_db().execute(
        """SELECT p.tracking_id, p.parcel_name, p.current_status, p.estimated_delivery,
                  s.preferred_date, s.preferred_time, s.schedule_status
           FROM parcels p LEFT JOIN delivery_schedules s ON s.tracking_id = p.tracking_id
           WHERE p.user_id = ? AND p.current_status NOT IN ('Delivered', 'Cancelled', 'Returned')
           ORDER BY p.estimated_delivery""", (g.user["user_id"],)).fetchall()
    return render_template("schedule_list.html", rows=rows, schedulable=SCHEDULABLE)


@bp.route("/schedule/<tracking_id>", methods=["GET", "POST"])
@login_required
def manage(tracking_id):
    db = get_db()
    uid = g.user["user_id"]
    parcel = get_parcel(tracking_id)
    history = db.execute("SELECT location, status, timestamp FROM tracking_history "
                         "WHERE tracking_id = ? ORDER BY timestamp", (tracking_id,)).fetchall()
    pred = predictor.predict_for_parcel(parcel, history)
    now = datetime.now()
    low, mid = earliest_arrival(parcel, pred, now)
    existing = db.execute("SELECT * FROM delivery_schedules WHERE tracking_id = ?", (tracking_id,)).fetchone()
    can_change = parcel["current_status"] in SCHEDULABLE
    addresses = db.execute("SELECT * FROM addresses WHERE user_id = ? ORDER BY address_id", (uid,)).fetchall()

    if request.method == "POST":
        if not can_change:
            flash("Slots can no longer be changed for this parcel.", "warning")
            return redirect(url_for("schedule.manage", tracking_id=tracking_id))
        days = build_slots(now, low, mid)
        chosen = request.form.get("slot", "")
        cell = next((c for d in days for c in d["cells"] if c["value"] == chosen and c["reason"] is None), None)
        address_text = None
        raw_address = request.form.get("address_id", "")
        if raw_address:
            match = next((a for a in addresses if str(a["address_id"]) == raw_address), None)
            if match is None:
                flash("Choose one of your saved addresses.", "danger")
                return redirect(url_for("schedule.manage", tracking_id=tracking_id))
            address_text = f"{match['address_type']}: {match['full_address']}"
        if cell is None:
            flash("That slot is not available. Pick another one.", "danger")
        else:
            date_part = chosen.split("|")[0]
            when = datetime.strptime(date_part, "%Y-%m-%d").strftime("%d %b %Y") + ", " + cell["label"]
            if existing:
                db.execute("""UPDATE delivery_schedules SET preferred_date = ?, preferred_time = ?,
                              schedule_status = 'Rescheduled', delivery_address = ? WHERE tracking_id = ?""",
                           (date_part, cell["label"], address_text, tracking_id))
                notify(db, uid, f"Delivery for {parcel['parcel_name']} rescheduled to {when}.")
                flash("Delivery slot changed.", "success")
            else:
                db.execute("""INSERT INTO delivery_schedules (tracking_id, preferred_date, preferred_time,
                              schedule_status, delivery_address) VALUES (?, ?, ?, 'Confirmed', ?)""",
                           (tracking_id, date_part, cell["label"], address_text))
                notify(db, uid, f"Delivery slot for {parcel['parcel_name']} set to {when}.")
                flash("Delivery slot saved.", "success")
            db.commit()
            return redirect(url_for("schedule.manage", tracking_id=tracking_id))
        existing = db.execute("SELECT * FROM delivery_schedules WHERE tracking_id = ?", (tracking_id,)).fetchone()

    days = build_slots(now, low, mid) if can_change else []
    selected = None
    if existing:
        selected = f"{existing['preferred_date']}|" + str(next((i for i, s in enumerate(SLOTS) if s[0] == existing['preferred_time']), -1))
    return render_template("schedule.html", p=parcel, pred=pred, days=days, existing=existing,
                           can_change=can_change, addresses=addresses, selected=selected)


@bp.route("/schedule/<tracking_id>/remove", methods=["POST"])
@login_required
def remove(tracking_id):
    parcel = get_parcel(tracking_id)
    db = get_db()
    if parcel["current_status"] not in SCHEDULABLE:
        flash("Slots can no longer be changed for this parcel.", "warning")
    elif db.execute("DELETE FROM delivery_schedules WHERE tracking_id = ?", (tracking_id,)).rowcount:
        notify(db, g.user["user_id"], f"Delivery slot for {parcel['parcel_name']} was removed.")
        db.commit()
        flash("Delivery slot removed.", "info")
    return redirect(url_for("schedule.manage", tracking_id=tracking_id))
