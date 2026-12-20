"""Creates a demo user and sample parcels. Dates are relative to today,
so the demo always looks current. Safe to run repeatedly."""
from datetime import datetime, timedelta

from werkzeug.security import generate_password_hash

from app import app
from db import get_db

DEMO_EMAIL = "demo@logibrain.test"
DEMO_PASSWORD = "Demo@1234"

NOW = datetime.now().replace(second=0, microsecond=0)


def ts(days_ago=0, hour=9):
    return (NOW - timedelta(days=days_ago)).replace(hour=hour, minute=0).strftime("%Y-%m-%d %H:%M")


def day(offset):
    return (NOW + timedelta(days=offset)).strftime("%Y-%m-%d")


# tracking_id, name, courier, origin, destination, status, dispatch offset, ETA offset, history
PARCELS = [
    ("LB2026001", "Wireless Headphones", "Demo Express", "Mumbai", "Gwalior", "In Transit", -3, 1, [
        (4, 10, "Mumbai", "Order Confirmed"), (3, 9, "Mumbai Warehouse", "Shipped"),
        (2, 14, "Indore Hub", "In Transit"), (1, 8, "Bhopal Hub", "In Transit")]),
    ("LB2026002", "Running Shoes", "Demo Express", "Delhi", "Gwalior", "Out for Delivery", -2, 0, [
        (3, 11, "Delhi", "Order Confirmed"), (2, 9, "Delhi Warehouse", "Shipped"),
        (1, 15, "Agra Hub", "In Transit"), (0, 7, "Gwalior Local Hub", "Out for Delivery")]),
    ("LB2026003", "Laptop Stand", "Demo Express", "Pune", "Gwalior", "Delivered", -7, -3, [
        (8, 10, "Pune", "Order Confirmed"), (7, 9, "Pune Warehouse", "Shipped"),
        (5, 13, "Nagpur Hub", "In Transit"), (3, 8, "Gwalior Local Hub", "Out for Delivery"),
        (3, 16, "Gwalior", "Delivered")]),
    ("LB2026004", "Engineering Textbooks", "Demo Express", "Delhi", "Gwalior", "Delayed", -5, 2, [
        (6, 10, "Delhi", "Order Confirmed"), (5, 9, "Delhi Warehouse", "Shipped"),
        (3, 12, "Jaipur Hub", "In Transit"), (1, 10, "Jaipur Hub", "Delayed")]),
    ("LB2026005", "Phone Case", "Demo Express", "Pune", "Gwalior", "Shipped", -1, 4, [
        (2, 10, "Pune", "Order Confirmed"), (1, 9, "Pune Warehouse", "Shipped")]),
    ("LB2026006", "Bluetooth Speaker", "Demo Express", "Mumbai", "Gwalior", "Returned", -13, -6, [
        (14, 10, "Mumbai", "Order Confirmed"), (13, 9, "Mumbai Warehouse", "Shipped"),
        (9, 14, "Bhopal Hub", "In Transit"), (7, 11, "Gwalior", "Delivery Attempted"),
        (6, 10, "Gwalior Local Hub", "Returned")]),
    ("LB2026007", "Cotton Backpack", "Demo Express", "Pune", "Gwalior", "Cancelled", None, -8, [
        (10, 10, "Pune", "Order Confirmed"), (10, 15, "Pune", "Cancelled")]),
    ("LB2026008", "Study Lamp", "Demo Express", "Delhi", "Gwalior", "Delivered", -22, -17, [
        (23, 10, "Delhi", "Order Confirmed"), (22, 9, "Delhi Warehouse", "Shipped"),
        (20, 13, "Agra Hub", "In Transit"), (18, 8, "Gwalior Local Hub", "Out for Delivery"),
        (18, 15, "Gwalior", "Delivered")]),
]

NOTIFICATIONS = [   # days ago, hour, message, already read?
    (0, 7, "Running Shoes is out for delivery today.", 0),
    (1, 15, "Running Shoes reached Agra Hub.", 0),
    (1, 10, "Engineering Textbooks is delayed at Jaipur Hub.", 0),
    (1, 9, "Phone Case has shipped from Pune Warehouse.", 0),
    (1, 8, "Wireless Headphones reached Bhopal Hub.", 1),
    (3, 16, "Laptop Stand was delivered.", 1),
]


def seed():
    with app.app_context():
        db = get_db()
        db.execute("DELETE FROM users WHERE email = ?", (DEMO_EMAIL,))  # cascades to demo data
        cur = db.execute(
            "INSERT INTO users (name, email, password_hash, phone) VALUES (?, ?, ?, ?)",
            ("Demo Student", DEMO_EMAIL, generate_password_hash(DEMO_PASSWORD), "9876543210"))
        uid = cur.lastrowid

        for tid, name, courier, origin, dest, status, disp, eta, history in PARCELS:
            db.execute("DELETE FROM parcels WHERE tracking_id = ?", (tid,))
            db.execute(
                """INSERT INTO parcels (tracking_id, user_id, parcel_name, courier_name, origin,
                   destination, current_status, dispatch_date, estimated_delivery)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (tid, uid, name, courier, origin, dest, status, (day(disp) if disp is not None else None), day(eta)))
            for days_ago, hour, loc, st in history:
                db.execute("INSERT INTO tracking_history (tracking_id, location, status, timestamp) VALUES (?, ?, ?, ?)",
                           (tid, loc, st, ts(days_ago, hour)))

        for days_ago, hour, msg, was_read in NOTIFICATIONS:
            db.execute("INSERT INTO notifications (user_id, message, timestamp, is_read) VALUES (?, ?, ?, ?)",
                       (uid, msg, ts(days_ago, hour), was_read))
        for a_type, a_text in (("College", "ITM Hostel, Opp. Sithouli Railway Station, Gwalior, MP 475001"),
                               ("Home", "14 Lashkar Road, Near City Centre, Gwalior, MP 474009")):
            db.execute("INSERT INTO addresses (user_id, address_type, full_address) VALUES (?, ?, ?)",
                       (uid, a_type, a_text))
        db.execute("""INSERT INTO delivery_schedules (tracking_id, preferred_date, preferred_time,
                      schedule_status, delivery_address) VALUES (?, ?, ?, 'Confirmed', ?)""",
                   ("LB2026001", day(1), "12 PM \u2013 3 PM",
                    "College: ITM Hostel, Opp. Sithouli Railway Station, Gwalior, MP 475001"))
        db.commit()
    print(f"Seeded. Log in with {DEMO_EMAIL} / {DEMO_PASSWORD}")


if __name__ == "__main__":
    seed()
