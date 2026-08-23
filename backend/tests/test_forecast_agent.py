import pytest

from app.agents.forecast_agent import run_forecast_agent
from app.agents.risk_agent import compute_deterministic_risk
from app.core.config import Settings
from app.ml.forecast_service import MLForecastService, MLPrediction
from app.services.cyclone_service import normalize_cyclone
from app.services.llm_service import LLMService
from tests.conftest import SAMPLE_AMBEE_RESPONSE


class _StubMLService(MLForecastService):
    """Stub that pretends a trained model IS loaded, without needing a real file."""

    def __init__(self, prediction: MLPrediction):
        self._prediction = prediction

    @property
    def model_loaded(self) -> bool:
        return self._prediction.source == "ml_model"

    def predict(self, cyclone):
        return self._prediction


@pytest.mark.asyncio
async def test_forecast_uses_real_model_when_loaded():
    settings = Settings(AMBEE_API_KEY="test-key", LLM_API_KEY="")
    cyclone = normalize_cyclone(SAMPLE_AMBEE_RESPONSE, 15.5, 82.3)
    risk = compute_deterministic_risk(cyclone, 15.5, 82.3)

    stub_ml = _StubMLService(
        MLPrediction(predicted_wind_kph=210.0, predicted_risk_score=88, source="ml_model", model_name="cyclone_forecast_model.joblib")
    )

    forecast = await run_forecast_agent(cyclone, risk, LLMService(settings=settings), ml_service=stub_ml, settings=settings)

    assert forecast.source == "ml_model"
    assert forecast.predicted_wind_kph == 210.0
    assert forecast.predicted_risk_level == "EXTREME"
    assert forecast.model_name == "cyclone_forecast_model.joblib"
    assert any(t.is_prediction for t in forecast.trend)


@pytest.mark.asyncio
async def test_forecast_falls_back_to_trend_without_model():
    settings = Settings(AMBEE_API_KEY="test-key", LLM_API_KEY="")
    cyclone = normalize_cyclone(SAMPLE_AMBEE_RESPONSE, 15.5, 82.3)
    risk = compute_deterministic_risk(cyclone, 15.5, 82.3)

    stub_ml = _StubMLService(MLPrediction(predicted_wind_kph=190.0, predicted_risk_score=None, source="trend_fallback"))

    forecast = await run_forecast_agent(cyclone, risk, LLMService(settings=settings), ml_service=stub_ml, settings=settings)

    assert forecast.source == "trend_fallback"
    assert forecast.model_loaded is False
    assert "linear trend estimate" in forecast.disclaimer


@pytest.mark.asyncio
async def test_forecast_insufficient_data():
    settings = Settings(AMBEE_API_KEY="test-key", LLM_API_KEY="")
    raw = {"data": [{"eventType": "TC", "track": []}]}
    cyclone = normalize_cyclone(raw, 0.0, 0.0)
    risk = compute_deterministic_risk(cyclone, 0.0, 0.0)

    forecast = await run_forecast_agent(cyclone, risk, LLMService(settings=settings), settings=settings)

    assert forecast.source == "insufficient_data"
    assert forecast.trend == []
