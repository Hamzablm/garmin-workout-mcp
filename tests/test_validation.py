from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from garmin_workout_mcp.confirmation import ConfirmationError, ConfirmationStore
from garmin_workout_mcp.validation import make_unique_workout_name, validate_workout_draft


def _store(tmp_path: Path) -> ConfirmationStore:
    return ConfirmationStore(tmp_path / "confirmations")


def test_schema_validation_returns_needs_clarification(tmp_path: Path) -> None:
    result = validate_workout_draft(
        {"name": "No sport", "steps": [{"kind": "interval", "duration": "5min"}]},
        confirmation_store=_store(tmp_path),
    )

    assert result["status"] == "needs_clarification"
    assert result["can_upload"] is False
    assert "Which workout sport/category" in result["clarification_questions"][0]


def test_repeat_group_duration_counts_iterations(tmp_path: Path) -> None:
    result = validate_workout_draft(
        {
            "name": "Repeats",
            "sport": "running",
            "steps": [
                {
                    "kind": "repeat",
                    "repeat": 4,
                    "steps": [
                        {"kind": "interval", "duration": "2min"},
                        {"kind": "rest", "duration": "30s"},
                    ],
                }
            ],
        },
        confirmation_store=_store(tmp_path),
    )

    assert result["can_upload"] is True
    assert result["estimated_duration_seconds"] == 600
    repeat_payload = result["garmin_payload"]["workoutSegments"][0]["workoutSteps"][0]
    assert repeat_payload["numberOfIterations"] == 4


def test_effort_words_map_to_hr_zones_when_profile_zones_exist(tmp_path: Path) -> None:
    result = validate_workout_draft(
        {
            "name": "Easy Run",
            "sport": "running",
            "steps": [
                {
                    "kind": "warmup",
                    "duration": "20min",
                    "target": {"kind": "effort", "label": "easy"},
                }
            ],
        },
        profile_defaults={"hr_zones": [{"zone": 1}, {"zone": 2}]},
        confirmation_store=_store(tmp_path),
    )

    target = result["garmin_payload"]["workoutSegments"][0]["workoutSteps"][0]["targetType"]
    assert target["workoutTargetTypeKey"] == "heart.rate.zone"
    step = result["garmin_payload"]["workoutSegments"][0]["workoutSteps"][0]
    assert step["zoneNumber"] == 2
    assert "HR zone 2" in result["preview"]


def test_duplicate_workout_name_gets_ai_date_suffix(tmp_path: Path) -> None:
    result = validate_workout_draft(
        {
            "name": "Easy Run",
            "sport": "running",
            "steps": [{"kind": "interval", "duration": "20min"}],
        },
        existing_workout_names=["Easy Run"],
        confirmation_store=_store(tmp_path),
    )

    assert result["garmin_payload"]["workoutName"].startswith("Easy Run (AI ")
    assert "Existing Garmin workout name found" in " ".join(result["warnings"])


def test_make_unique_workout_name_adds_counter_for_same_day_collision() -> None:
    first = make_unique_workout_name("Test", {"Test"})
    second = make_unique_workout_name("Test", {"Test", first})

    assert first.startswith("Test (AI ")
    assert second.endswith("#2)")


def test_unknown_strength_exercise_blocks_upload_with_suggestions(tmp_path: Path) -> None:
    result = validate_workout_draft(
        {
            "name": "Unknown Lift",
            "sport": "strength",
            "steps": [{"kind": "exercise", "exercise_name": "dragon press", "reps": 8}],
        },
        confirmation_store=_store(tmp_path),
    )

    assert result["can_upload"] is False
    assert result["confirmation_id"] is None
    assert result["exercise_suggestions"][0]["exercise_name"] == "dragon press"


def test_confirmation_expires_after_ttl(tmp_path: Path) -> None:
    now = datetime(2026, 5, 14, 10, 0, tzinfo=UTC)
    store = ConfirmationStore(tmp_path / "confirmations", now=lambda: now)
    record = store.create(
        payload={"workoutName": "Test"},
        sport="running",
        preview="Test",
        warnings=[],
        upload_strategy="typed:running",
    )

    assert store.load(record.confirmation_id).payload["workoutName"] == "Test"
    store.now = lambda: now + timedelta(minutes=31)
    with pytest.raises(ConfirmationError, match="expired"):
        store.load(record.confirmation_id)
