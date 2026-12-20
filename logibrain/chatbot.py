"""LOGIBRAIN assistant: a trained classifier decides WHAT the customer is asking,
then every answer is built from the customer's own database records.
It never invents tracking updates and never claims a courier connection."""
import re
from datetime import datetime

from flask import url_for

from ml import nlu, predictor

ID_RE = re.compile(r"\b[A-Za-z]{2}\d{6,10}\b")
FINISHED = ("Delivered", "Cancelled", "Returned")

STATUS_HELP = {
    "Order Confirmed": "The seller has accepted your order. It has not been handed to the courier yet.",
    "Processing": "The seller is packing your order and getting it ready for dispatch.",
    "Shipped": "The courier has picked up the parcel and it has left the seller.",
    "In Transit": "Your parcel is travelling between hubs or cities on its way to you.",
    "Out for Delivery": "The parcel is with the delivery person for your area and is due today. Keep your phone nearby.",
    "Delivered": "The courier marked the parcel as handed over. If you haven't received it, contact the seller or courier and quote the tracking ID.",
    "Available for Pickup": "The parcel has reached a pickup point or counter. Collect it with your ID and the tracking number.",
    "Delayed": "The parcel is taking longer than planned. Common causes are weather, traffic or busy hubs, but the tracking data doesn't always say which one applies.",
    "Delivery Attempted": "The delivery person tried to deliver but couldn't complete it, for example because nobody was available. Pick a new delivery slot so it can be tried again.",
}
# most specific names first so "delivery attempted" is not read as "delivered"
STATUS_KEYS = [("delivery attempted", "Delivery Attempted"), ("attempted", "Delivery Attempted"),
               ("available for pickup", "Available for Pickup"), ("out for delivery", "Out for Delivery"), ("order confirmed", "Order Confirmed"),
               ("in transit", "In Transit"), ("processing", "Processing"), ("shipped", "Shipped"),
               ("delayed", "Delayed"), ("delivered", "Delivered")]

WELCOME_CHIPS = ["Where is my parcel?", "When will my parcel arrive?", "Why is my parcel delayed?",
                 "How can I reschedule delivery?", "What does Out for Delivery mean?",
                 "How can I change my delivery address?"]


# ---------- small helpers ----------
def _date(value):
    try:
        return datetime.strptime(value[:10], "%Y-%m-%d").strftime("%d %b %Y")
    except (TypeError, ValueError):
        return "an unknown date"


def _dt(value):
    try:
        return datetime.strptime(value[:16], "%Y-%m-%d %H:%M").strftime("%d %b, %I:%M %p")
    except (TypeError, ValueError):
        return "an unknown time"


def _norm(word):
    return word[:-1] if len(word) > 4 and word.endswith("s") else word


def _history(db, tracking_id):
    return db.execute("SELECT location, status, timestamp FROM tracking_history "
                      "WHERE tracking_id = ? ORDER BY timestamp", (tracking_id,)).fetchall()


def _head(p):
    return f"{p['parcel_name']} ({p['tracking_id']})"


def _track_link(p):
    return {"label": "Open tracking timeline", "url": url_for("tracking.details", tracking_id=p["tracking_id"])}


def _named(parcels, text):
    words = {_norm(w) for w in re.findall(r"[a-z]+", text.lower())}
    return [p for p in parcels
            if any(_norm(w) in words for w in re.findall(r"[a-z]+", p["parcel_name"].lower()) if len(w) >= 4)]


def _status_in(text):
    low = text.lower()
    for key, status in STATUS_KEYS:
        if key in low:
            return status
    return None


# ---------- which parcel does the customer mean? ----------
def pick_parcel(db, uid, text, ctx, intent, ask=True):
    parcels = db.execute("SELECT * FROM parcels WHERE user_id = ? ORDER BY estimated_delivery", (uid,)).fetchall()
    by_id = {p["tracking_id"]: p for p in parcels}

    m = ID_RE.search(text)
    if m:
        tid = m.group(0).upper()
        if tid in by_id:
            ctx["tracking_id"] = tid
            return by_id[tid], None
        return None, {"text": f"I couldn't find a parcel with ID {tid} on your account. "
                              "Check the ID, or ask me to show your parcels."}

    named = _named(parcels, text)
    if len(named) == 1:
        ctx["tracking_id"] = named[0]["tracking_id"]
        return named[0], None
    if ctx.get("tracking_id") in by_id and len(named) == 0:
        return by_id[ctx["tracking_id"]], None

    pool = named or [p for p in parcels if p["current_status"] not in FINISHED]
    if len(pool) == 1:
        ctx["tracking_id"] = pool[0]["tracking_id"]
        return pool[0], None
    if not ask:
        return None, None
    if not parcels:
        return None, {"text": "You don't have any parcels on your account yet."}
    pool = pool or parcels
    ctx["pending"] = intent
    lines = "\n".join(f"{p['tracking_id']}: {p['parcel_name']} ({p['current_status']})" for p in pool[:8])
    return None, {"text": "Which parcel do you mean? Reply with its tracking ID or name.\n" + lines,
                  "chips": [p["tracking_id"] for p in pool[:6]]}


# ---------- answers ----------
def h_where(db, p):
    last = _history(db, p["tracking_id"])
    last = last[-1] if last else None
    if p["current_status"] == "Delivered":
        text = f"{_head(p)} was delivered" + (f" on {_dt(last['timestamp'])} at {last['location']}." if last else ".")
    elif p["current_status"] in ("Cancelled", "Returned"):
        text = f"{_head(p)} is {p['current_status'].lower()}. No further delivery is planned."
    else:
        text = f"{_head(p)} is {p['current_status']}."
        if last:
            text += f"\nLatest update: {last['location']}, {_dt(last['timestamp'])}."
        text += f"\nRoute: {p['origin']} to {p['destination']}."
    return {"text": text, "links": [_track_link(p)]}


def h_eta(db, p):
    status = p["current_status"]
    last = _history(db, p["tracking_id"])
    if status == "Delivered":
        return h_where(db, p)
    if status in ("Cancelled", "Returned"):
        return {"text": f"{_head(p)} is {status.lower()}, so there is no delivery to estimate."}
    pred = predictor.predict_for_parcel(p, last)
    courier = _date(p["estimated_delivery"])
    if pred["available"]:
        text = (f"{_head(p)}\nAI estimate: {pred['eta_text']}.\nLikely range: {pred['range_text']}. "
                f"Confidence: {pred['confidence']}.\nThe courier's own estimate is {courier}.\n"
                "The AI estimate comes from a demo model trained on sample data, not live courier data.")
    else:
        text = f"{_head(p)}\nThe courier's estimate is {courier}.\n{pred['reason']}"
    return {"text": text, "links": [_track_link(p)]}


def h_delay(db, p):
    status = p["current_status"]
    last = _history(db, p["tracking_id"])
    last = last[-1] if last else None
    if status == "Delayed":
        where = f" at {last['location']} ({_dt(last['timestamp'])})" if last else ""
        text = (f"{_head(p)} is marked Delayed{where}.\n"
                "The tracking data doesn't give a reason, and I can't see inside the courier's systems, "
                "so I can't tell you why. The expected date on the parcel page may change.")
    elif status in FINISHED:
        text = f"{_head(p)} is {status.lower()}, so it isn't delayed."
    else:
        text = f"{_head(p)} is not marked as delayed. It is {status}, and the courier expects it on {_date(p['estimated_delivery'])}."
        pred = predictor.predict_for_parcel(p, _history(db, p["tracking_id"]))
        if pred["available"] and pred.get("courier_date") and pred["eta_dt"].date() > pred["courier_date"]:
            text += "\nThe AI estimate is later than the courier's date, so it could arrive late."
    return {"text": text, "links": [_track_link(p)]}


def h_delivered(db, p, text):
    if p["current_status"] == "Delivered":
        out = h_where(db, p)
        if re.search(r"\b(not|didn't|did not|haven't|never)\b", text.lower()):
            out["text"] += "\nIf you haven't received it, contact the seller or courier and quote the tracking ID."
        return out
    return {"text": f"Not yet. {_head(p)} is {p['current_status']}, and the courier expects it on {_date(p['estimated_delivery'])}.",
            "links": [_track_link(p)]}


def h_slot(db, p):
    s = db.execute("SELECT * FROM delivery_schedules WHERE tracking_id = ?", (p["tracking_id"],)).fetchone()
    if s:
        text = (f"{_head(p)}: your slot is {_date(s['preferred_date'])}, {s['preferred_time']} ({s['schedule_status']}).\n"
                f"Address: {s['delivery_address'] or 'the address on the original order'}.")
    else:
        text = f"You haven't chosen a delivery slot for {_head(p)} yet."
    return {"text": text, "links": [{"label": "Manage delivery slot", "url": url_for("schedule.manage", tracking_id=p["tracking_id"])}]}


def h_reschedule(p):
    steps = ("To choose or change when a parcel arrives:\n1. Open Deliveries.\n2. Click Choose slot or Change slot on the parcel.\n"
             "3. Pick a free time. The recommended slot is the first free one after the expected arrival.\n4. Confirm.\n"
             "Slots can't be changed once a parcel is out for delivery. Availability here is simulated, because LOGIBRAIN isn't connected to a courier.")
    links = [{"label": "Open Deliveries", "url": url_for("schedule.index")}]
    if p is not None:
        if p["current_status"] == "Out for Delivery":
            steps = f"{_head(p)} is out for delivery, so its slot can't be changed now."
        elif p["current_status"] in FINISHED:
            steps = f"{_head(p)} is {p['current_status'].lower()}, so there is nothing to reschedule."
        else:
            links.insert(0, {"label": f"Change slot for {p['parcel_name']}", "url": url_for("schedule.manage", tracking_id=p["tracking_id"])})
    return {"text": steps, "links": links}


def h_address():
    return {"text": ("You can save Home, College and Office addresses on the Addresses page, then choose one when you pick a delivery slot.\n"
                     "I can't change the address on the original order. That has to be done with the seller or courier, and LOGIBRAIN isn't connected to a courier system."),
            "links": [{"label": "Open Addresses", "url": url_for("address.index")},
                      {"label": "Open Deliveries", "url": url_for("schedule.index")}]}


def h_status(db, p, text):
    status = _status_in(text)
    if status:
        return {"text": f"{status}: {STATUS_HELP[status]}"}
    if p is not None:
        s = p["current_status"]
        if s in STATUS_HELP:
            return {"text": f"{_head(p)} is {s}.\n{STATUS_HELP[s]}"}
    lines = "\n".join(f"{k}: {v}" for k, v in STATUS_HELP.items())
    return {"text": "Here is what each tracking status means:\n" + lines}


def h_parcels(db, uid):
    rows = db.execute("SELECT * FROM parcels WHERE user_id = ? ORDER BY estimated_delivery", (uid,)).fetchall()
    if not rows:
        return {"text": "You don't have any parcels on your account yet."}
    active = sum(r["current_status"] not in FINISHED for r in rows)
    delayed = sum(r["current_status"] == "Delayed" for r in rows)
    lines = "\n".join(f"{r['tracking_id']}: {r['parcel_name']} ({r['current_status']})" for r in rows[:10])
    return {"text": f"You have {len(rows)} parcels: {active} active, {delayed} delayed.\n{lines}",
            "links": [{"label": "Open delivery history", "url": url_for("history.index")}]}


def h_notifications(db, uid):
    unread = db.execute("SELECT message FROM notifications WHERE user_id = ? AND is_read = 0 "
                        "ORDER BY timestamp DESC LIMIT 3", (uid,)).fetchall()
    total = db.execute("SELECT COUNT(*) FROM notifications WHERE user_id = ? AND is_read = 0", (uid,)).fetchone()[0]
    text = "You have no unread notifications." if not total else \
        f"You have {total} unread notifications. Latest:\n" + "\n".join(f"- {r['message']}" for r in unread)
    return {"text": text, "links": [{"label": "Open notifications", "url": url_for("notifications.index")}]}


def h_how_predict():
    m = predictor.load_metrics()
    text = ("Delivery times come from a Random Forest regression model. It looks at the distance left, the delivery stage, hubs still to pass, "
            "traffic, weekends and whether the parcel is delayed, and it gives a most likely time plus a range.\n")
    if m:
        text += f"On held-out test data its average error is {m['mae_hours']} hours. "
    text += ("But the training data is synthetic, and traffic and courier history are fixed assumptions, "
             "so treat it as a demonstration, not a live courier forecast.")
    return {"text": text, "links": [{"label": "See model accuracy", "url": url_for("ai.model_info")}]}


def h_help():
    return {"text": ("I can help with your parcels. Ask me where a parcel is, when it will arrive, why it is delayed, "
                     "what a status means, how to choose or change a delivery slot, or how to manage addresses.\n"
                     "I only use the information on your LOGIBRAIN account, so I can't see anything inside a courier's systems."),
            "chips": WELCOME_CHIPS}


def h_unknown(out_of_scope=False):
    lead = "That's outside what I can help with." if out_of_scope else "I'm not sure I understood that."
    return {"text": lead + " I can answer questions about your parcels, delivery times, slots, addresses and statuses. Try one of these:",
            "chips": WELCOME_CHIPS}


# ---------- entry point ----------
NEEDS_PARCEL = {"where_parcel", "eta", "delay_reason", "delivered_check", "slot_info"}


def reply(db, user, message, ctx):
    text = " ".join((message or "").split())[:300]
    if not text:
        return {"text": "Type a question about your parcels, for example: Where is my parcel?", "chips": WELCOME_CHIPS}
    uid = user["user_id"]

    intent, confidence = nlu.classify(text)
    if confidence < nlu.MIN_CONFIDENCE:
        intent = "unknown"

    # the customer is answering "which parcel?": go back to their original question
    pending = ctx.pop("pending", None)
    if pending and len(text.split()) <= 5:
        parcels = db.execute("SELECT * FROM parcels WHERE user_id = ?", (uid,)).fetchall()
        if ID_RE.search(text) or _named(parcels, text):
            intent = pending

    if intent in NEEDS_PARCEL:
        parcel, ask = pick_parcel(db, uid, text, ctx, intent)
        if ask:
            return ask
        if intent == "where_parcel":
            return h_where(db, parcel)
        if intent == "eta":
            return h_eta(db, parcel)
        if intent == "delay_reason":
            return h_delay(db, parcel)
        if intent == "delivered_check":
            return h_delivered(db, parcel, text)
        return h_slot(db, parcel)
    if intent == "reschedule":
        parcel, _ = pick_parcel(db, uid, text, ctx, intent, ask=False)
        return h_reschedule(parcel)
    if intent == "change_address":
        return h_address()
    if intent == "status_meaning":
        parcel = None
        wants_all = re.search(r"\b(statuses|all)\b", text.lower())
        if not _status_in(text) and not wants_all:
            parcel, _ = pick_parcel(db, uid, text, ctx, intent, ask=False)
        return h_status(db, parcel, text)
    if intent == "my_parcels":
        return h_parcels(db, uid)
    if intent == "notifications_q":
        return h_notifications(db, uid)
    if intent == "how_predict":
        return h_how_predict()
    if intent == "help":
        return h_help()
    if intent == "greeting":
        return {"text": f"Hi {user['name'].split()[0]}! Ask me about any of your parcels.", "chips": WELCOME_CHIPS}
    if intent == "thanks":
        return {"text": "You're welcome! Ask me anything else about your parcels."}
    return h_unknown(out_of_scope=(intent == "out_of_scope"))
