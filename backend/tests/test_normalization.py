from app.services.cyclone_service import normalize_cyclone
from tests.conftest import SAMPLE_AMBEE_RESPONSE


def test_normalize_cyclone_maps_known_fields():
    normalized = normalize_cyclone(SAMPLE_AMBEE_RESPONSE, query_lat=15.5, query_lng=82.3)

    assert normalized.id == "tc-001"
    assert normalized.name == "Cyclone Test"
    assert normalized.category == "3"
    assert normalized.current_position.lat == 15.5
    assert normalized.current_position.lng == 82.3
    assert normalized.wind.kph == 185
    assert normalized.wind.kts == 100
    assert normalized.pressure.mb == 950
    assert normalized.movement.direction == "NW"
    assert len(normalized.track) == 2
    assert len(normalized.forecast) == 1
    assert normalized.error_cone["type"] == "Polygon"
    assert normalized.raw == SAMPLE_AMBEE_RESPONSE


def test_normalize_cyclone_missing_fields_are_null_not_fabricated():
    raw = {"data": [{"eventType": "TC"}]}
    normalized = normalize_cyclone(raw, query_lat=1.0, query_lng=2.0)

    assert normalized.name is None
    assert normalized.wind.kph is None
    assert normalized.pressure.mb is None
    assert normalized.track == []
    assert normalized.forecast == []
    assert normalized.error_cone is None
