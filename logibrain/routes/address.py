from flask import (Blueprint, abort, flash, g, redirect, render_template,
                   request, url_for)

from db import get_db
from routes.auth import login_required

bp = Blueprint("address", __name__)

TYPES = ("Home", "College", "Office", "Other")
MAX_ADDRESSES = 10


def read_form():
    address_type = request.form.get("address_type", "").strip()
    text = " ".join(request.form.get("full_address", "").split())
    return address_type, text


def problem(address_type, text):
    if address_type not in TYPES:
        return "Choose Home, College, Office or Other."
    if len(text) < 10:
        return "Enter the full address (at least 10 characters)."
    if len(text) > 250:
        return "The address is too long (250 characters at most)."
    return None


def owned_address(address_id):
    row = get_db().execute("SELECT * FROM addresses WHERE address_id = ? AND user_id = ?",
                           (address_id, g.user["user_id"])).fetchone()
    if row is None:
        abort(404)
    return row


@bp.route("/addresses", methods=["GET", "POST"])
@login_required
def index():
    db = get_db()
    uid = g.user["user_id"]
    form = {}
    if request.method == "POST":
        address_type, text = read_form()
        form = {"address_type": address_type, "full_address": text}
        count = db.execute("SELECT COUNT(*) FROM addresses WHERE user_id = ?", (uid,)).fetchone()[0]
        error = problem(address_type, text)
        if not error and count >= MAX_ADDRESSES:
            error = f"You can save up to {MAX_ADDRESSES} addresses. Delete one first."
        if error:
            flash(error, "danger")
        else:
            db.execute("INSERT INTO addresses (user_id, address_type, full_address) VALUES (?, ?, ?)",
                       (uid, address_type, text))
            db.commit()
            flash("Address saved.", "success")
            return redirect(url_for("address.index"))
    addresses = db.execute("SELECT * FROM addresses WHERE user_id = ? ORDER BY address_id", (uid,)).fetchall()
    return render_template("addresses.html", addresses=addresses, types=TYPES, form=form)


@bp.route("/addresses/<int:address_id>/edit", methods=["GET", "POST"])
@login_required
def edit(address_id):
    address = owned_address(address_id)
    if request.method == "POST":
        address_type, text = read_form()
        error = problem(address_type, text)
        if error:
            flash(error, "danger")
        else:
            db = get_db()
            db.execute("UPDATE addresses SET address_type = ?, full_address = ? WHERE address_id = ?",
                       (address_type, text, address_id))
            db.commit()
            flash("Address updated.", "success")
            return redirect(url_for("address.index"))
    return render_template("address_edit.html", a=address, types=TYPES)


@bp.route("/addresses/<int:address_id>/delete", methods=["POST"])
@login_required
def delete(address_id):
    owned_address(address_id)
    db = get_db()
    db.execute("DELETE FROM addresses WHERE address_id = ?", (address_id,))
    db.commit()
    flash("Address deleted.", "info")
    return redirect(url_for("address.index"))
