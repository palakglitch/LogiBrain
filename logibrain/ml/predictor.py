"""Turns a parcel + its tracking history into a delivery-time estimate."""
import json
import math
import os
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

from ml.features import FEATURES

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(HERE, "model.joblib")
METRICS_PATH = os.path.join(HERE, "metrics.json")

CITIES = {
    "Mumbai": (19.076, 72.877), "Delhi": (28.614, 77.209), "Pune": (18.520, 73.857),
    "Gwalior": (26.218, 78.182), "Bhopal": (23.259, 77.413), "Indore": (22.720, 75.858),
    "Agra": (27.177, 78.008), "Jaipur": (26.912, 75.787), "Nagpur": (21.146, 79.088),
    "Jhansi": (25.449, 78.569), "Lucknow": (26.847, 80.947), "Ahmedabad": (23.023, 72.572),
    "Hyderabad": (17.385, 78.487), "Bengaluru": (12.972, 77.595), "Chennai": (13.083, 80.271),
    "Kolkata": (22.573, 88.364), "Surat": (21.170, 72.831), "Kanpur": (26.449, 80.332),
}
STAGE_CODE = {"Shipped": 2, "In Transit": 3, "Out for Delivery": 4}
ASSUMED_TRAFFIC = 2          # no live traffic feed in the prototype
ASSUMED_PAST_DELAY = 3.0     # assumed average delay (hours) for the demo courier

_model = None


def model_ready():
    return os.path.exists(MODEL_PATH)


def load_metrics():
    if not os.path.exists(METRICS_PATH):
        return None
    with open(METRICS_PATH) as f:
        return json.load(f)


def _load_model():
    global _model
    if _model is None:
        import joblib
        _model = joblib.load(MODEL_PATH)
    return _model


def _city(text):
    text = (text or "").lower()
    for name in CITIES:
        if name.lower() in text:
            return name
    return None


def locate(text):
    """(city, lat, lng) for a place name such as 'Bhopal Hub', or None if unknown."""
    name = _city(text)
    return (name, *CITIES[name]) if name else None


def _road_km(a, b):
    """Straight-line distance between two cities, scaled by 1.25 to approximate roads."""
    (la1, lo1), (la2, lo2) = CITIES[a], CITIES[b]
    p1, p2 = math.radians(la1), math.radians(la2)
    h = (math.sin((p2 - p1) / 2) ** 2
         + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lo2 - lo1) / 2) ** 2)
    return 2 * 6371 * math.asin(math.sqrt(h)) * 1.25


def _in_delivery_hours(dt):
    """Couriers deliver between 9 AM and 9 PM."""
    dt = dt.replace(minute=0, second=0, microsecond=0) + timedelta(minutes=30 if dt.minute >= 30 else 0)
    if dt.hour < 9:
        return dt.replace(hour=9)
    if dt.hour >= 21:
        return (dt + timedelta(days=1)).replace(hour=9)
    return dt


def _fmt(dt):
    return dt.strftime("%d %b, %I:%M %p")


def predict_for_parcel(parcel, history, now=None):
    """history: tracking rows, oldest first. Returns a dict for the template."""
    now = now or datetime.now()
    status = parcel["current_status"]

    if status in ("Delivered", "Cancelled", "Returned"):
        return {"available": False, "reason": "No prediction needed. This parcel is " + status.lower() + "."}
    if status in ("Order Confirmed", "Processing"):
        return {"available": False, "reason": "Predictions start once the parcel has shipped."}
    if not model_ready():
        return {"available": False, "reason": "The model is not trained yet. Run: python ml/generate_data.py, then python ml/train_model.py"}

    # delivery stage: Delayed / Delivery Attempted keep the last normal stage
    if status in STAGE_CODE:
        stage = status
    elif status == "Delivery Attempted":
        stage = "Out for Delivery"
    else:
        seen = [h["status"] for h in history if h["status"] in STAGE_CODE]
        stage = seen[-1] if seen else "In Transit"
    delayed = int(status in ("Delayed", "Delivery Attempted"))

    last_loc = history[-1]["location"] if history else parcel["origin"]
    here = _city(last_loc) or _city(parcel["origin"])
    dest = _city(parcel["destination"])
    if not here or not dest:
        return {"available": False, "reason": "A location on this route is not in the prototype's city list."}

    distance = 8.0 if here == dest else _road_km(here, dest)
    hubs = 0 if stage == "Out for Delivery" else min(4, int(distance // 350))
    weekend = int(now.weekday() >= 5)

    row = {"distance_remaining_km": distance, "status_code": STAGE_CODE[stage],
           "hubs_remaining": hubs, "traffic_level": ASSUMED_TRAFFIC, "is_weekend": weekend,
           "is_delayed": delayed, "avg_past_delay_hours": ASSUMED_PAST_DELAY}
    X = pd.DataFrame([row])[FEATURES]

    model = _load_model()
    mid = float(model.predict(X)[0])
    trees = np.array([t.predict(X.to_numpy())[0] for t in model.estimators_])
    low, high = (float(v) for v in np.percentile(trees, [10, 90]))
    low, mid, high = max(1.0, min(low, mid)), max(1.0, mid), max(mid, high)

    eta, eta_low, eta_high = (_in_delivery_hours(now + timedelta(hours=h)) for h in (mid, low, high))
    spread = high - low
    confidence = "High" if spread <= 6 else "Medium" if spread <= 14 else "Low"

    courier = None
    try:
        courier = datetime.strptime(parcel["estimated_delivery"][:10], "%Y-%m-%d").date()
    except (TypeError, ValueError):
        pass

    return {
        "available": True,
        "eta_dt": eta, "eta_low_dt": eta_low,
        "eta_text": eta.strftime("%a, %d %b %Y") + ", about " + eta.strftime("%I:%M %p"),
        "range_text": _fmt(eta_low) + " to " + _fmt(eta_high),
        "hours": round(mid, 1),
        "confidence": confidence,
        "courier_date": courier,
        "matches_courier": courier == eta.date() if courier else None,
        "inputs": [
            ("Last known location", last_loc),
            ("Distance remaining", f"about {round(distance)} km by road (estimated)"),
            ("Delivery stage", stage),
            ("Hubs remaining", str(hubs)),
            ("Currently delayed", "Yes" if delayed else "No"),
            ("Weekend", "Yes" if weekend else "No"),
            ("Traffic", "Medium (assumed, no live traffic feed)"),
            ("Courier's past delays", f"{ASSUMED_PAST_DELAY} hours (assumed for the demo)"),
        ],
    }
