"""
ML Forecast Service.

Loads your trained scikit-learn model (.pkl / .joblib) and uses it to
predict future wind speed and risk score from the cyclone's historical
track. If no model file is configured/found, falls back to a transparent,
clearly-labeled linear-trend estimate computed from the same historical
data - it never pretends a missing model produced a prediction.

============================================================================
HOW TO WIRE IN YOUR TRAINED MODEL
============================================================================
1. Drop your saved model file into:  app/ml/models/  (e.g. cyclone_forecast_model.joblib)
2. Set in backend/.env:
       ML_MODEL_PATH=app/ml/models/cyclone_forecast_model.joblib
3. Edit `build_feature_vector()` below so the columns/order EXACTLY match
   what you trained on. This is the ONLY function you should need to touch.
   Everything else (loading, prediction, fallback, API, frontend) already
   works once this function returns the right shape.
4. If your model needs a scaler/encoder too, save it alongside (e.g. with
   joblib.dump) and load it in `_load_model()` next to the model itself.
============================================================================
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Optional

import numpy as np

from app.core.config import Settings, get_settings
from app.core.logging import get_logger
from app.models.cyclone import NormalizedCyclone, TrackPoint

logger = get_logger(__name__)

try:
    import joblib
except ImportError:  # pragma: no cover
    joblib = None


@dataclass
class MLPrediction:
    predicted_wind_kph: Optional[float]
    predicted_risk_score: Optional[int]
    source: str  # "ml_model" | "trend_fallback" | "insufficient_data"
    model_name: Optional[str] = None


class MLForecastService:
    def __init__(self, settings: Settings | None = None):
        self._settings = settings or get_settings()
        self._model = None
        self._model_name: Optional[str] = None
        self._load_attempted = False

    @property
    def model_loaded(self) -> bool:
        self._ensure_loaded()
        return self._model is not None

    def _ensure_loaded(self) -> None:
        if self._load_attempted:
            return
        self._load_attempted = True

        path = self._settings.ML_MODEL_PATH
        if not path:
            logger.info("ML_MODEL_PATH not set - forecast will use trend fallback.")
            return
        if joblib is None:
            logger.warning("scikit-learn/joblib not installed - forecast will use trend fallback.")
            return
        if not os.path.exists(path):
            logger.warning("ML_MODEL_PATH set to '%s' but file not found - using trend fallback.", path)
            return

        try:
            self._model = joblib.load(path)
            self._model_name = os.path.basename(path)
            logger.info("Loaded ML forecast model from %s", path)
        except Exception as exc:  # noqa: BLE001 - loading a third-party model file
            logger.error("Failed to load ML model at %s: %s", path, exc)
            self._model = None

    # ------------------------------------------------------------------
    # EDIT THIS FUNCTION to match your training feature schema exactly.
    # ------------------------------------------------------------------
    def build_feature_vector(self, cyclone: NormalizedCyclone) -> Optional[np.ndarray]:
        """
        Build the feature row your model expects, from real track history
        only. Returns None if there isn't enough historical data to build
        a valid feature vector (never pads with invented numbers).

        Example scaffold (adjust to your actual training columns/order):
            [latest_wind_kph, wind_kph_3_steps_ago, wind_delta,
             latest_pressure_mb, lat, lng, movement_speed]
        """
        track = cyclone.track
        if len(track) < 2:
            return None

        latest = track[-1]
        prev = track[-2]

        if latest.wind_kph is None or prev.wind_kph is None:
            return None

        wind_delta = latest.wind_kph - prev.wind_kph
        pressure = latest.pressure_mb if latest.pressure_mb is not None else (cyclone.pressure.mb or 0.0)
        lat = cyclone.current_position.lat or 0.0
        lng = cyclone.current_position.lng or 0.0
        movement_speed = cyclone.movement.speed or 0.0

        # >>> Replace this array with your model's exact expected feature order <<<
        features = np.array(
            [[latest.wind_kph, prev.wind_kph, wind_delta, pressure, lat, lng, movement_speed]]
        )
        return features

    def predict(self, cyclone: NormalizedCyclone) -> MLPrediction:
        self._ensure_loaded()

        if self._model is None:
            return self._trend_fallback(cyclone)

        features = self.build_feature_vector(cyclone)
        if features is None:
            return MLPrediction(
                predicted_wind_kph=None,
                predicted_risk_score=None,
                source="insufficient_data",
                model_name=self._model_name,
            )

        try:
            prediction = self._model.predict(features)
            # Supports models that output either [wind_kph] or [wind_kph, risk_score]
            values = np.atleast_1d(prediction[0])
            predicted_wind = float(values[0])
            predicted_risk = int(round(float(values[1]))) if len(values) > 1 else None

            return MLPrediction(
                predicted_wind_kph=round(predicted_wind, 1),
                predicted_risk_score=predicted_risk,
                source="ml_model",
                model_name=self._model_name,
            )
        except Exception as exc:  # noqa: BLE001 - defend against any model-shape mismatch
            logger.error("ML model prediction failed, falling back to trend estimate: %s", exc)
            return self._trend_fallback(cyclone)

    def _trend_fallback(self, cyclone: NormalizedCyclone) -> MLPrediction:
        """Transparent linear-trend estimate from real historical wind speeds.
        Clearly labeled as 'trend_fallback' (not 'ml_model') so the frontend
        can show the user which one actually produced the number."""
        winds = [p.wind_kph for p in cyclone.track if p.wind_kph is not None]
        if len(winds) < 2:
            return MLPrediction(predicted_wind_kph=None, predicted_risk_score=None, source="insufficient_data")

        delta = winds[-1] - winds[-2]
        predicted_wind = max(0.0, winds[-1] + delta)
        return MLPrediction(
            predicted_wind_kph=round(predicted_wind, 1),
            predicted_risk_score=None,
            source="trend_fallback",
        )


_ml_service_singleton: Optional[MLForecastService] = None


def get_ml_forecast_service() -> MLForecastService:
    global _ml_service_singleton
    if _ml_service_singleton is None:
        _ml_service_singleton = MLForecastService()
    return _ml_service_singleton
