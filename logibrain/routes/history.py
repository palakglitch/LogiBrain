from flask import Blueprint, g, render_template, request

from db import get_db
from routes.auth import login_required

bp = Blueprint("history", __name__)

FILTERS = {
    "all": ("All", "1 = 1"),
    "active": ("Active", "p.current_status NOT IN ('Delivered', 'Cancelled', 'Returned')"),
    "delivered": ("Delivered", "p.current_status = 'Delivered'"),
    "delayed": ("Delayed", "p.current_status = 'Delayed'"),
    "cancelled": ("Cancelled or returned", "p.current_status IN ('Cancelled', 'Returned')"),
}
SORTS = {
    "new": ("Newest first", "p.dispatch_date IS NULL, p.dispatch_date DESC, p.parcel_id DESC"),
    "old": ("Oldest first", "p.dispatch_date IS NULL, p.dispatch_date ASC, p.parcel_id ASC"),
    "eta": ("Expected date", "p.estimated_delivery ASC"),
}


@bp.route("/history")
@login_required
def index():
    db = get_db()
    uid = g.user["user_id"]
    chosen = request.args.get("filter", "all")
    chosen = chosen if chosen in FILTERS else "all"
    sort = request.args.get("sort", "new")
    sort = sort if sort in SORTS else "new"
    q = " ".join(request.args.get("q", "").split())[:40]

    where, params = ["p.user_id = ?", FILTERS[chosen][1]], [uid]
    if q:
        like = "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        cols = ("p.tracking_id", "p.parcel_name", "p.courier_name", "p.origin", "p.destination")
        where.append("(" + " OR ".join(f"{c} LIKE ? ESCAPE '\\'" for c in cols) + ")")
        params += [like] * len(cols)

    parcels = db.execute(
        f"""SELECT p.*, (SELECT MAX(timestamp) FROM tracking_history h
                          WHERE h.tracking_id = p.tracking_id AND h.status = 'Delivered') AS delivered_at
            FROM parcels p WHERE {' AND '.join(where)} ORDER BY {SORTS[sort][1]}""", params).fetchall()

    counts = {}
    for key, (_label, cond) in FILTERS.items():
        counts[key] = db.execute(f"SELECT COUNT(*) FROM parcels p WHERE p.user_id = ? AND {cond}",
                                 (uid,)).fetchone()[0]
    return render_template("history.html", parcels=parcels, filters=FILTERS, sorts=SORTS,
                           chosen=chosen, sort=sort, q=q, counts=counts)
