from __future__ import annotations

import json
from pathlib import Path

import pytest

from garmin_workout_mcp.confirmation import ConfirmationStore
from garmin_workout_mcp.validation import validate_workout_draft


FIXTURE_DIR = Path(__file__).parent / "fixtures"


@pytest.mark.parametrize(
    ("fixture_name", "expected_sport", "can_upload"),
    [
        ("run_intervals.json", "running", True),
        ("bike_power_intervals.json", "cycling", True),
        ("swim_sets.json", "swimming", True),
        ("strength_circuit.json", "strength_training", True),
        ("hiit_emom.json", "hiit", True),
        ("yoga_timed_flow.json", "yoga", True),
        ("pilates_timed_flow.json", "pilates", True),
        ("malformed_ambiguous.json", None, False),
    ],
)
def test_image_derived_golden_fixtures(
    tmp_path: Path,
    fixture_name: str,
    expected_sport: str | None,
    can_upload: bool,
) -> None:
    draft = json.loads((FIXTURE_DIR / fixture_name).read_text(encoding="utf-8"))
    result = validate_workout_draft(
        draft,
        profile_defaults={"hr_zones": [{"zone": 1}, {"zone": 2}, {"zone": 3}]},
        confirmation_store=ConfirmationStore(tmp_path / fixture_name),
    )

    assert result["can_upload"] is can_upload
    if can_upload:
        assert result["confirmation_id"]
        assert result["garmin_payload"]["sportType"]["sportTypeKey"] == expected_sport
        assert result["preview"]
    else:
        assert result["confirmation_id"] is None
        assert result["status"] == "needs_clarification"


def test_swim_laps_default_to_25m_pool(tmp_path: Path) -> None:
    draft = json.loads((FIXTURE_DIR / "swim_sets.json").read_text(encoding="utf-8"))
    result = validate_workout_draft(
        draft,
        confirmation_store=ConfirmationStore(tmp_path / "swim"),
    )

    assert any("defaulted to 25 m" in warning for warning in result["warnings"])
    warmup = result["garmin_payload"]["workoutSegments"][0]["workoutSteps"][0]
    assert warmup["endConditionValue"] == 200


def test_swim_distances_use_garmin_swim_distance_condition(tmp_path: Path) -> None:
    draft = json.loads((FIXTURE_DIR / "swim_sets.json").read_text(encoding="utf-8"))
    draft["pool_length"] = {"value": 25, "unit": "m"}
    result = validate_workout_draft(
        draft,
        confirmation_store=ConfirmationStore(tmp_path / "swim-distance-condition"),
    )

    payload = result["garmin_payload"]
    warmup = payload["workoutSegments"][0]["workoutSteps"][0]
    repeat = payload["workoutSegments"][0]["workoutSteps"][1]
    rest = repeat["workoutSteps"][1]

    assert payload["poolLength"] == 25
    assert payload["poolLengthUnit"]["unitKey"] == "meter"
    assert warmup["endCondition"] == {
        "conditionTypeId": 3,
        "conditionTypeKey": "distance",
        "displayOrder": 3,
        "displayable": True,
    }
    assert warmup["preferredEndConditionUnit"]["unitKey"] == "meter"
    assert rest["endCondition"]["conditionTypeKey"] == "fixed.rest"


def test_running_distances_use_garmin_distance_condition(tmp_path: Path) -> None:
    draft = json.loads((FIXTURE_DIR / "run_intervals.json").read_text(encoding="utf-8"))
    result = validate_workout_draft(
        draft,
        confirmation_store=ConfirmationStore(tmp_path / "run-distance-condition"),
    )

    repeat = result["garmin_payload"]["workoutSegments"][0]["workoutSteps"][1]
    interval = repeat["workoutSteps"][0]

    assert interval["endCondition"] == {
        "conditionTypeId": 3,
        "conditionTypeKey": "distance",
        "displayOrder": 3,
        "displayable": True,
    }
    assert interval["endConditionValue"] == 400
    assert interval["targetType"]["workoutTargetTypeKey"] == "pace.zone"
    assert interval["targetValueOne"] == pytest.approx(4.1667, rel=0.001)


def test_bike_power_fixture_sets_power_target(tmp_path: Path) -> None:
    draft = json.loads((FIXTURE_DIR / "bike_power_intervals.json").read_text(encoding="utf-8"))
    result = validate_workout_draft(
        draft,
        confirmation_store=ConfirmationStore(tmp_path / "bike"),
    )

    repeat = result["garmin_payload"]["workoutSegments"][0]["workoutSteps"][1]
    interval = repeat["workoutSteps"][0]
    assert interval["targetType"]["workoutTargetTypeKey"] == "power.zone"
    assert interval["targetValueOne"] == 280
    assert interval["targetValueTwo"] == 320
