"""Trains a Random Forest to predict hours remaining until delivery.
Run from the project folder:  python ml/train_model.py"""
import json
import os
import sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import cross_val_score, train_test_split

from ml.features import FEATURES, FEATURE_LABELS, TARGET

DATA = os.path.join(HERE, "delivery_data.csv")
if not os.path.exists(DATA):
    sys.exit("delivery_data.csv not found. Run:  python ml/generate_data.py")

df = pd.read_csv(DATA)
X, y = df[FEATURES], df[TARGET]
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

model = RandomForestRegressor(n_estimators=150, min_samples_leaf=3, random_state=42, n_jobs=1)
model.fit(X_train, y_train)

pred = model.predict(X_test)
baseline = np.full(len(y_test), y_train.mean())          # "always guess the average"
cv = cross_val_score(RandomForestRegressor(n_estimators=60, min_samples_leaf=3, random_state=42, n_jobs=1),
                     X, y, cv=5, scoring="r2")

metrics = {
    "algorithm": "Random Forest Regression (scikit-learn)",
    "trained_on": datetime.now().strftime("%d %b %Y, %I:%M %p"),
    "rows_total": int(len(df)),
    "rows_train": int(len(X_train)),
    "rows_test": int(len(X_test)),
    "n_trees": 150,
    "mae_hours": round(float(mean_absolute_error(y_test, pred)), 2),
    "rmse_hours": round(float(np.sqrt(mean_squared_error(y_test, pred))), 2),
    "r2": round(float(r2_score(y_test, pred)), 3),
    "cv_r2_mean": round(float(cv.mean()), 3),
    "baseline_mae_hours": round(float(mean_absolute_error(y_test, baseline)), 2),
    "importances": {FEATURE_LABELS[f]: round(float(v), 4)
                    for f, v in sorted(zip(FEATURES, model.feature_importances_), key=lambda t: -t[1])},
}

joblib.dump(model, os.path.join(HERE, "model.joblib"), compress=3)
with open(os.path.join(HERE, "metrics.json"), "w") as f:
    json.dump(metrics, f, indent=2)

print("Model trained and saved.")
print(f"  Test MAE : {metrics['mae_hours']} hours  (guessing the average: {metrics['baseline_mae_hours']} hours)")
print(f"  Test R2  : {metrics['r2']}   (5-fold cross-validation: {metrics['cv_r2_mean']})")
