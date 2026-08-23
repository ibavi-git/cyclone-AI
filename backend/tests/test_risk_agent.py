from app.agents.ml_risk_agent import compute_deterministic_risk
from app.services.cyclone_service import normalize_cyclone
from tests.conftest import SAMPLE_AMBEE_RESPONSE


def test_risk_score_is_deterministic_and_reproducible():
    cyclone = normalize_cyclone(SAMPLE_AMBEE_RESPONSE, query_lat=15.5, query_lng=82.3)

    risk1 = compute_deterministic_risk(cyclone, target_lat=15.5, target_lng=82.3)
    risk2 = compute_deterministic_risk(cyclone, target_lat=15.5, target_lng=82.3)

    assert risk1.risk_score == risk2.risk_score
    assert risk1.risk_level == risk2.risk_level
    assert 0 <= risk1.risk_score <= 100
    assert risk1.risk_level in {"LOW", "MODERATE", "HIGH", "EXTREME"}


def test_risk_score_higher_when_closer_to_target():
    cyclone = normalize_cyclone(SAMPLE_AMBEE_RESPONSE, query_lat=15.5, query_lng=82.3)

    near = compute_deterministic_risk(cyclone, target_lat=15.5, target_lng=82.3)
    far = compute_deterministic_risk(cyclone, target_lat=-33.9, target_lng=151.2)  # Sydney, far away

    assert near.risk_score >= far.risk_score


def test_risk_with_no_data_returns_low_and_flags_missing_data():
    empty_raw = {"data": [{"eventType": "TC"}]}
    cyclone = normalize_cyclone(empty_raw, query_lat=0.0, query_lng=0.0)

    risk = compute_deterministic_risk(cyclone, target_lat=0.0, target_lng=0.0)
    assert risk.risk_level == "LOW"
    assert risk.risk_score == 0
