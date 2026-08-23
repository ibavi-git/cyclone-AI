# backend/app/agents/ml_risk_agent.py
#
# Matches the model you already trained: joblib.load() gives
# {'model', 'imputer', 'features', 'classes'} - no LabelEncoder involved.
#
# You do NOT need to retrain - this just loads backend/ml/risk_model.joblib
# correctly. Path bug from before is fixed: it now points at
# <backend>/ml/risk_model.joblib instead of <backend>/app/ml/risk_model.joblib.
#
# Also: this does NOT import from app.agents.risk_agent, since that module
# doesn't exist in your tree yet (that's the ModuleNotFoundError you hit -
# it's unrelated to this file, orchestrator.py expects a risk_agent.py that
# was never created). This file has its own tiny fallback so it runs on its
# own; wire it into orchestrator.py by changing that one import line
# (see bottom of this file).

import os
import joblib
import pandas as pd
from functools import lru_cache

# backend/app/agents/ml_risk_agent.py -> backend/ml/risk_model.joblib
MODEL_PATH = os.path.join(
    os.path.dirname(__file__), "..", "..", "ml", "risk_model.joblib"
)


@lru_cache(maxsize=1)
def _load_model():
    path = os.path.abspath(MODEL_PATH)
    if not os.path.exists(path):
        print(f"[ml_risk_agent] model not found at {path} - using fallback scoring")
        return None
    return joblib.load(path)


def _fallback_risk(wind_kmh: float, pressure_mb: float) -> dict:
    """Tiny placeholder used only if risk_model.joblib is missing.
    Replace with a call into your real deterministic scorer once
    you know where that logic actually lives in your tree."""
    if wind_kmh >= 210:
        category = "EXTREME"
    elif wind_kmh >= 150:
        category = "HIGH"
    elif wind_kmh >= 90:
        category = "MODERATE"
    else:
        category = "LOW"
    return {"category": category, "confidence": None, "source": "fallback"}


def predict_risk(
    wind_kt: float,
    pressure_mb: float,
    lat: float,
    lon: float,
    dist2land_km: float,
    storm_speed_kt: float,
    storm_dir_deg: float,
) -> dict:
    """
    All args should be in IBTrACS' native units (wind/speed in knots,
    pressure in mb) since that's what the model was trained on.

    Returns: { "category": "LOW"|"MODERATE"|"HIGH"|"EXTREME",
               "confidence": 0-1, "source": "ml"|"fallback" }
    """
    bundle = _load_model()
    if bundle is None:
        return _fallback_risk(wind_kt * 1.852, pressure_mb)

    model, imputer, features = bundle["model"], bundle["imputer"], bundle["features"]

    raw = {
        "USA_WIND": wind_kt,
        "USA_PRES": pressure_mb,
        "LAT": lat,
        "LON": lon,
        "DIST2LAND": dist2land_km,
        "STORM_SPEED": storm_speed_kt,
        "STORM_DIR": storm_dir_deg,
    }
    # Build as a DataFrame with the exact training column order/names -
    # avoids the "X does not have valid feature names" warning you saw.
    row_df = pd.DataFrame([[raw[f] for f in features]], columns=features)
    row_imputed = imputer.transform(row_df)

    proba = model.predict_proba(row_imputed)[0]
    classes = model.classes_
    best_idx = proba.argmax()

    return {
        "category": classes[best_idx],
        "confidence": float(proba[best_idx]),
        "source": "ml",
    }


# --- Wiring into orchestrator.py ---
# orchestrator.py currently has:
#     from app.agents.risk_agent import run_risk_agent
# which fails because that file doesn't exist. Either:
#   (a) create app/agents/risk_agent.py with a run_risk_agent() function, or
#   (b) point orchestrator.py at this file instead, e.g.:
#     from app.agents.ml_risk_agent import predict_risk
#     result = predict_risk(
#         wind_kt=cyclone.wind_kt, pressure_mb=cyclone.pressure_mb,
#         lat=cyclone.lat, lon=cyclone.lon, dist2land_km=cyclone.dist2land,
#         storm_speed_kt=cyclone.storm_speed, storm_dir_deg=cyclone.storm_dir,
#     )