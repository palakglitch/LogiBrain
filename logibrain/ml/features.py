"""Single source of truth for the model's input columns."""
FEATURES = [
    "distance_remaining_km",
    "status_code",            # 2 = Shipped, 3 = In Transit, 4 = Out for Delivery
    "hubs_remaining",
    "traffic_level",          # 1 = low, 2 = medium, 3 = high
    "is_weekend",
    "is_delayed",
    "avg_past_delay_hours",   # courier's historical average delay
]

FEATURE_LABELS = {
    "distance_remaining_km": "Distance remaining",
    "status_code": "Delivery stage",
    "hubs_remaining": "Hubs remaining",
    "traffic_level": "Traffic level",
    "is_weekend": "Weekend",
    "is_delayed": "Currently delayed",
    "avg_past_delay_hours": "Courier's past delays",
}
TARGET = "hours_remaining"
