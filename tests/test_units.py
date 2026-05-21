from garmin_workout_mcp.schema import DistanceValue, DurationValue, WeightValue
from garmin_workout_mcp.units import (
    distance_to_meters,
    duration_to_seconds,
    pace_min_per_km_to_mps,
    weight_to_kg,
)


def test_duration_and_distance_literals_normalize_to_metric() -> None:
    assert duration_to_seconds(DurationValue.model_validate("1:30")) == 90
    assert duration_to_seconds(DurationValue.model_validate("5min")) == 300
    assert distance_to_meters(DistanceValue.model_validate("1.5km")) == 1500
    assert round(distance_to_meters(DistanceValue.model_validate("1mi")), 3) == 1609.344
    assert round(weight_to_kg(WeightValue.model_validate("10lb")), 3) == 4.536


def test_pace_min_per_km_converts_to_speed_mps() -> None:
    assert round(pace_min_per_km_to_mps(4.0), 3) == 4.167
