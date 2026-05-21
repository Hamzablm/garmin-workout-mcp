from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP

from garmin_workout_mcp.confirmation import ConfirmationError, ConfirmationStore
from garmin_workout_mcp.garmin_client import (
    GarminAuthRequired,
    GarminConnectService,
    GarminOperationError,
    auth_required_response,
)
from garmin_workout_mcp.schema import WorkoutDraft
from garmin_workout_mcp.validation import validate_workout_draft as validate_draft


mcp = FastMCP(
    name="Garmin Workout Planner",
    instructions=(
        "Validate, preview, and upload Garmin Connect workouts over local stdio only. "
        "Never call upload_validated_workout unless the user explicitly confirmed the write."
    ),
)


@mcp.tool()
def get_profile_defaults() -> dict[str, Any]:
    """Read metric defaults, devices, and HR zones from Garmin Connect."""
    service = GarminConnectService()
    try:
        return service.get_profile_defaults()
    except GarminAuthRequired as exc:
        return auth_required_response(str(exc))
    except GarminOperationError as exc:
        return {"status": "error", "message": str(exc)}


@mcp.tool()
def validate_workout_draft(workout_draft: WorkoutDraft) -> dict[str, Any]:
    """Validate a structured WorkoutDraft and return a preview plus confirmation_id."""
    service = GarminConnectService()
    profile_defaults = None
    existing_names: list[str] = []
    warnings: list[str] = []

    if service.has_tokens():
        try:
            profile_defaults = service.get_profile_defaults()
            existing_names = [
                item.get("workoutName") or item.get("workoutNameI18n") or item.get("name")
                for item in service.list_workouts(start=0, limit=100)
                if isinstance(item, dict)
            ]
            existing_names = [name for name in existing_names if name]
        except GarminAuthRequired:
            warnings.append(
                "Garmin tokens are expired; duplicate-name checks and HR-zone effort mapping were skipped."
            )
        except GarminOperationError as exc:
            warnings.append(f"Garmin read skipped during validation: {exc}")
    else:
        warnings.append(
            "Garmin profile not loaded; effort words will only be previewed until tokens are available."
        )

    result = validate_draft(
        workout_draft,
        profile_defaults=profile_defaults,
        existing_workout_names=existing_names,
        confirmation_store=ConfirmationStore(),
    )
    if warnings:
        result["warnings"] = warnings + list(result.get("warnings", []))
    return result


@mcp.tool()
def upload_validated_workout(
    confirmation_id: str,
    confirmed: bool = False,
) -> dict[str, Any]:
    """Upload a previously validated draft after explicit user confirmation."""
    if not confirmed:
        return {
            "status": "confirmation_required",
            "uploaded": False,
            "message": (
                "Set confirmed=true only after the user explicitly confirms uploading "
                "this workout to Garmin Connect."
            ),
        }

    store = ConfirmationStore()
    try:
        record = store.load(confirmation_id)
    except ConfirmationError as exc:
        return {"status": "invalid_confirmation", "uploaded": False, "message": str(exc)}

    service = GarminConnectService()
    try:
        result = service.upload_workout(record.payload, record.sport)
    except GarminAuthRequired as exc:
        return auth_required_response(str(exc)) | {"uploaded": False}
    except GarminOperationError as exc:
        return {"status": "error", "uploaded": False, "message": str(exc)}

    store.delete(confirmation_id)
    return {
        "status": "uploaded",
        "uploaded": True,
        "workout_name": record.payload.get("workoutName"),
        "garmin_result": result,
        "note": (
            "Workout was created in Garmin Connect. v1 does not auto-schedule it; "
            "the watch should receive it on the next Garmin Connect sync."
        ),
    }


@mcp.tool()
def list_workouts(start: int = 0, limit: int = 25) -> dict[str, Any]:
    """List existing Garmin Connect workouts without modifying anything."""
    limit = min(max(limit, 1), 100)
    start = max(start, 0)
    service = GarminConnectService()
    try:
        workouts = service.list_workouts(start=start, limit=limit)
        return {"status": "ok", "start": start, "limit": limit, "workouts": workouts}
    except GarminAuthRequired as exc:
        return auth_required_response(str(exc))
    except GarminOperationError as exc:
        return {"status": "error", "message": str(exc)}


@mcp.prompt()
def workout_from_image() -> str:
    """Instructions for extracting a workout image into WorkoutDraft JSON."""
    return """
Extract the workout image into a single WorkoutDraft JSON object for validate_workout_draft.

Required critical fields:
- name: short Garmin workout name from the image, or ask if it is absent.
- sport: one of running, cycling, swimming, walking, hiking, strength, hiit, cardio, yoga, pilates, multisport, fitness_equipment.
- steps or segments: ordered workout structure. Do not invent missing critical work/rest structure.

Defaults and normalization:
- Use metric units, pace as min_per_km, weight as kg.
- Durations may be objects like {"value": 5, "unit": "min"}.
- Distances may be objects like {"value": 400, "unit": "m"} or {"value": 5, "unit": "km"}.
- For swim laps, set "laps" on the step and "pool_length" if visible. If pool length is not visible, leave it absent; validation defaults to 25 m and warns.
- Use target {"kind": "effort", "label": "easy|tempo|threshold|recovery"} for effort words.
- Use target {"kind": "pace", "min_value": 4.5, "max_value": 5.0, "unit": "min_per_km"} for pace ranges.
- Use target {"kind": "power", "min_value": 250, "max_value": 300, "unit": "W"} for cycling power.

Step examples:
{"kind": "warmup", "duration": {"value": 10, "unit": "min"}, "target": {"kind": "effort", "label": "easy"}}
{"kind": "interval", "distance": {"value": 400, "unit": "m"}, "target": {"kind": "pace", "value": 4.0, "unit": "min_per_km"}}
{"kind": "rest", "duration": {"value": 90, "unit": "s"}}
{"kind": "exercise", "exercise_name": "push up", "reps": 15}
{"kind": "repeat", "repeat": 6, "steps": [{"kind": "interval", "duration": {"value": 1, "unit": "min"}}, {"kind": "rest", "duration": {"value": 1, "unit": "min"}}]}

Return needs_clarification instead of guessing when:
- sport/category is unclear,
- step order or repeat count is unclear,
- a step lacks duration, distance, laps, or reps,
- target ranges are unreadable and central to the workout.
""".strip()


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
