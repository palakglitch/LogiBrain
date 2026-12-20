from flask import (Blueprint, abort, flash, g, redirect, render_template,
                   request, url_for)

from db import get_db
from routes.auth import login_required

bp = Blueprint("notifications", __name__)


@bp.route("/notifications")
@login_required
def index():
    only_unread = request.args.get("filter") == "unread"
    sql = "SELECT * FROM notifications WHERE user_id = ?"
    if only_unread:
        sql += " AND is_read = 0"
    sql += " ORDER BY timestamp DESC, notification_id DESC LIMIT 100"
    items = get_db().execute(sql, (g.user["user_id"],)).fetchall()
    return render_template("notifications.html", items=items, only_unread=only_unread)


@bp.route("/notifications/read-all", methods=["POST"])
@login_required
def read_all():
    db = get_db()
    db.execute("UPDATE notifications SET is_read = 1 WHERE user_id = ?", (g.user["user_id"],))
    db.commit()
    flash("All notifications marked as read.", "info")
    return redirect(url_for("notifications.index"))


@bp.route("/notifications/<int:notification_id>/read", methods=["POST"])
@login_required
def read_one(notification_id):
    db = get_db()
    changed = db.execute("UPDATE notifications SET is_read = 1 WHERE notification_id = ? AND user_id = ?",
                         (notification_id, g.user["user_id"])).rowcount
    if not changed:
        abort(404)
    db.commit()
    return redirect(url_for("notifications.index", filter=request.args.get("filter")))
