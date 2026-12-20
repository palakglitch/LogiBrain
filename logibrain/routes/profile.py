from flask import Blueprint, flash, g, redirect, render_template, request, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from db import get_db
from routes.auth import PHONE_RE, login_required, password_problem

bp = Blueprint("profile", __name__)


@bp.route("/profile")
@login_required
def index():
    db = get_db()
    uid = g.user["user_id"]
    stats = {
        "parcels": db.execute("SELECT COUNT(*) FROM parcels WHERE user_id = ?", (uid,)).fetchone()[0],
        "delivered": db.execute("SELECT COUNT(*) FROM parcels WHERE user_id = ? AND current_status = 'Delivered'", (uid,)).fetchone()[0],
        "addresses": db.execute("SELECT COUNT(*) FROM addresses WHERE user_id = ?", (uid,)).fetchone()[0],
    }
    return render_template("profile.html", stats=stats)


@bp.route("/profile/details", methods=["POST"])
@login_required
def update_details():
    name = " ".join(request.form.get("name", "").split())
    phone = request.form.get("phone", "").strip()
    if len(name) < 2:
        flash("Enter your full name.", "danger")
    elif not PHONE_RE.match(phone):
        flash("Phone number must be 10 digits.", "danger")
    else:
        db = get_db()
        db.execute("UPDATE users SET name = ?, phone = ? WHERE user_id = ?", (name, phone, g.user["user_id"]))
        db.commit()
        flash("Profile updated.", "success")
    return redirect(url_for("profile.index"))


@bp.route("/profile/password", methods=["POST"])
@login_required
def change_password():
    db = get_db()
    row = db.execute("SELECT password_hash FROM users WHERE user_id = ?", (g.user["user_id"],)).fetchone()
    current = request.form.get("current", "")
    new = request.form.get("new", "")
    confirm = request.form.get("confirm", "")
    if not check_password_hash(row["password_hash"], current):
        flash("Your current password is incorrect.", "danger")
    elif password_problem(new):
        flash(password_problem(new), "danger")
    elif new != confirm:
        flash("New passwords do not match.", "danger")
    else:
        db.execute("UPDATE users SET password_hash = ? WHERE user_id = ?",
                   (generate_password_hash(new), g.user["user_id"]))
        db.commit()
        flash("Password changed.", "success")
    return redirect(url_for("profile.index"))
