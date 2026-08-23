"""
EXAMPLE training script - shows the exact shape MLForecastService.predict()
expects your model to accept/return. This is a template, not your actual
training pipeline; swap in your real dataset (e.g. IBTrACS) and retrain.

Feature order (must match build_feature_vector() in forecast_service.py):
    [latest_wind_kph, prev_wind_kph, wind_delta, pressure_mb, lat, lng, movement_speed]

Target (what the model predicts) - a 2-column output:
    [future_wind_kph, future_risk_score]

If your model only predicts wind speed (1 column), that also works -
forecast_agent.py handles both shapes automatically.

Run:
    python -m app.ml.train_example
"""
from __future__ import annotations

import joblib
import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import train_test_split

# --- Replace this with your real historical dataset (e.g. loaded from IBTrACS) ---
# Columns: latest_wind_kph, prev_wind_kph, wind_delta, pressure_mb, lat, lng, movement_speed
rng = np.random.default_rng(42)
n = 500
latest_wind = rng.uniform(60, 250, n)
prev_wind = latest_wind - rng.uniform(-20, 20, n)
wind_delta = latest_wind - prev_wind
pressure = 1015 - (latest_wind * 0.6) + rng.normal(0, 5, n)
lat = rng.uniform(5, 25, n)
lng = rng.uniform(70, 95, n)
movement_speed = rng.uniform(5, 30, n)

X = np.column_stack([latest_wind, prev_wind, wind_delta, pressure, lat, lng, movement_speed])

# Synthetic targets for demo purposes only - replace with real future-observed values.
future_wind = latest_wind + wind_delta * 0.8 + rng.normal(0, 5, n)
future_risk_score = np.clip((future_wind / 250) * 100 + rng.normal(0, 5, n), 0, 100)
y = np.column_stack([future_wind, future_risk_score])
# -----------------------------------------------------------------------------------

X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

model = RandomForestRegressor(n_estimators=200, random_state=42)
model.fit(X_train, y_train)

score = model.score(X_test, y_test)
print(f"R^2 on held-out data: {score:.3f}")

out_path = "app/ml/models/cyclone_forecast_model.joblib"
joblib.dump(model, out_path)
print(f"Saved model to {out_path}")
print("Set ML_MODEL_PATH=app/ml/models/cyclone_forecast_model.joblib in backend/.env")
