"""Saves provider results into the database."""
from datetime import datetime


def _now():
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def _notify(db, user_id, message):
    db.execute("INSERT INTO notifications (user_id, message, timestamp) VALUES (?, ?, ?)",
               (user_id, message, _now()))


def _store_events(db, tracking_id, events):
    db.execute("DELETE FROM tracking_history WHERE tracking_id = ?", (tracking_id,))
    for ev in events:
        db.execute("INSERT INTO tracking_history (tracking_id, location, status, timestamp, details) VALUES (?, ?, ?, ?, ?)",
                   (tracking_id, ev["location"], ev["status"], ev["timestamp"], ev["details"]))


def create_parcel(db, user_id, number, name, courier, destination, data):
    first = data["events"][0]["timestamp"][:10] if data["events"] else None
    db.execute(
        """INSERT INTO parcels (tracking_id, user_id, parcel_name, courier_name, origin, destination,
           current_status, dispatch_date, estimated_delivery, source, last_synced)
           VALUES (?, ?, ?, ?, 'Unknown', ?, ?, ?, ?, 'live', ?)""",
        (number, user_id, name, courier or data["courier"] or "Unknown", destination or "Unknown",
         data["status"], first, data["estimated_delivery"], _now()))
    _store_events(db, number, data["events"])
    _notify(db, user_id, f"Now tracking {name} ({number}). Current status: {data['status']}.")
    db.commit()


def refresh_parcel(db, parcel, data):
    """Update a live parcel. Returns True if its status changed."""
    first = data["events"][0]["timestamp"][:10] if data["events"] else None
    courier = parcel["courier_name"]
    if courier in (None, "", "Unknown") and data["courier"]:
        courier = data["courier"]
    db.execute("""UPDATE parcels SET current_status = ?, estimated_delivery = ?, dispatch_date = ?,
                  courier_name = ?, last_synced = ? WHERE tracking_id = ?""",
               (data["status"], data["estimated_delivery"] or parcel["estimated_delivery"],
                first or parcel["dispatch_date"], courier, _now(), parcel["tracking_id"]))
    _store_events(db, parcel["tracking_id"], data["events"])
    changed = data["status"] != parcel["current_status"]
    if changed:
        _notify(db, parcel["user_id"], f"{parcel['parcel_name']} is now {data['status']}.")
    db.commit()
    return changed
