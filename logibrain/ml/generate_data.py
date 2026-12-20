"""Creates SYNTHETIC delivery data for the academic prototype.
Run from the project folder:  python ml/generate_data.py"""
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "delivery_data.csv")

rng = np.random.default_rng(42)   # fixed seed: same data every run
N = 4000

status = rng.choice([2, 3, 4], size=N, p=[0.25, 0.50, 0.25])
distance = np.where(status == 2, rng.uniform(300, 1800, N),
           np.where(status == 3, rng.uniform(10, 1500, N), rng.uniform(2, 40, N)))
hubs = np.where(status == 4, 0,
                np.minimum(4, (distance // 350).astype(int) + (rng.random(N) < 0.25)))
traffic = rng.choice([1, 2, 3], size=N, p=[0.30, 0.45, 0.25])
weekend = (rng.random(N) < 2 / 7).astype(int)
delayed = (rng.random(N) < 0.15).astype(int)
avg_delay = rng.uniform(0, 8, N).round(1)
speed = rng.uniform(40, 55, N)           # km/h effective road speed

base = (distance / speed
        + hubs * 3.0                      # sorting time at each hub
        + 3.0                             # last-mile handling
        + np.where(status == 2, 2.0, 0.0) # still at origin
        + 1.2 * traffic
        + 4.0 * weekend
        + delayed * (5.0 + rng.uniform(0, 6, N))
        + 0.5 * avg_delay)
hours = np.maximum(1.0, base + rng.normal(0, 0.05 * base + 0.8)).round(2)

df = pd.DataFrame({
    "distance_remaining_km": distance.round(1),
    "status_code": status,
    "hubs_remaining": hubs,
    "traffic_level": traffic,
    "is_weekend": weekend,
    "is_delayed": delayed,
    "avg_past_delay_hours": avg_delay,
    "hours_remaining": hours,
})
df.to_csv(OUT, index=False)
print(f"Created {len(df)} synthetic deliveries -> {OUT}")
