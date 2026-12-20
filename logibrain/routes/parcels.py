import re
from datetime import datetime

from flask import (Blueprint, abort, flash, g, redirect, render_template,
                   request, url_for)

import providers
from db import get_db
from providers import ProviderError, sync
from routes.auth import login_required

bp = Blueprint("parcels", __name__)

NUMBER_RE = re.compile(r"^[A-Z0-9-]{6,40}$")
MAX_LIVE_PARCELS = 5            # keeps a small free API quota from running out
REFRESH_COOLDOWN_SECONDS = 600


def clean(field, limit):
    return " ".join(request.form.get(field, "").split())[:limit]


def minutes_until_refresh(parcel):
    try:
        last = datetime.strptime(parcel["last_synced"], "%Y-%m-%d %H:%M")
    except (TypeError, ValueError):
        return 0
    wait = REFRESH_COOLDOWN_SECONDS - (datetime.now() - last).total_seconds()
    return max(0, int(wait // 60) + (1 if wait % 60 else 0)) if wait > 0 else 0


def live_parcel(tracking_id):
    parcel = get_db().execute("SELECT * FROM parcels WHERE tracking_id = ? AND user_id = ? AND source = 'live'",
                              (tracking_id, g.user["user_id"])).fetchone()
    if parcel is None:
        abort(404)
    return parcel


@bp.route("/parcels/add", methods=["GET", "POST"])
@login_required
def add():
    provider = providers.get_provider()
    form = {"number": request.args.get("number", "").strip().upper()[:40]}
    if request.method == "POST":
        number = request.form.get("tracking_number", "").strip().upper()
        name, courier, destination = clean("parcel_name", 60), clean("courier_name", 40), clean("destination", 60)
        code = clean("courier_code", 7)
        form = {"number": number, "name": name, "courier": courier, "destination": destination, "code": code}
        db = get_db()
        uid = g.user["user_id"]
        error = None
        if provider is None:
            error = "Live tracking isn't set up on this computer yet. See docs/REAL_TRACKING_SETUP.md."
        elif not NUMBER_RE.match(number):
            error = "Enter the tracking number exactly as the courier gave it (letters, numbers or dashes, 6 to 40 characters)."
        elif len(name) < 2:
            error = "Give the parcel a name, for example: Phone case."
        elif code and not re.match(r"^\d{1,7}$", code):
            error = "The courier code is a number, for example 100060. Leave it empty to let the service detect the courier."
        elif db.execute("SELECT 1 FROM parcels WHERE tracking_id = ?", (number,)).fetchone():
            error = "This tracking number is already registered."
        elif db.execute("SELECT COUNT(*) FROM parcels WHERE user_id = ? AND source = 'live'", (uid,)).fetchone()[0] >= MAX_LIVE_PARCELS:
            error = f"You can track up to {MAX_LIVE_PARCELS} live parcels. Stop tracking one first."
        else:
            try:
                data = provider.fetch(number, carrier=int(code) if code else None)
            except ProviderError as err:
                error = str(err)
            else:
                sync.create_parcel(db, uid, number, name, courier, destination, data)
                flash("Parcel added. Live tracking is on.", "success")
                return redirect(url_for("tracking.details", tracking_id=number))
        flash(error, "danger")
    return render_template("add_parcel.html", form=form, provider_ready=provider is not None,
                           max_live=MAX_LIVE_PARCELS)


@bp.route("/parcel/<tracking_id>/refresh", methods=["POST"])
@login_required
def refresh(tracking_id):
    parcel = live_parcel(tracking_id)
    wait = minutes_until_refresh(parcel)
    if wait:
        flash(f"Updated recently. Please wait about {wait} more minute(s) before refreshing again.", "info")
        return redirect(url_for("tracking.details", tracking_id=tracking_id))
    provider = providers.get_provider()
    if provider is None:
        flash("Live tracking isn't set up on this computer. See docs/REAL_TRACKING_SETUP.md.", "danger")
    else:
        try:
            data = provider.fetch(tracking_id)
        except ProviderError as err:
            flash(str(err), "danger")
        else:
            changed = sync.refresh_parcel(get_db(), parcel, data)
            flash("Status changed. See the new update below." if changed else "Checked. No change in status.",
                  "success" if changed else "info")
    return redirect(url_for("tracking.details", tracking_id=tracking_id))


@bp.route("/parcel/<tracking_id>/stop", methods=["POST"])
@login_required
def stop(tracking_id):
    live_parcel(tracking_id)
    db = get_db()
    db.execute("DELETE FROM parcels WHERE tracking_id = ?", (tracking_id,))   # history and slot cascade
    db.commit()
    flash("Stopped tracking and removed the parcel.", "info")
    return redirect(url_for("history.index"))
