from __future__ import annotations

from datetime import date
from typing import Any

from pydantic import ValidationError

from .confirmation import ConfirmationStore
from .garmin_payload import BuildResult, build_garmin_payload
from .schema import RepeatGroupDraft, SimpleStepDraft, WorkoutDraft


def validate_workout_draft(
    draft_input: WorkoutDraft | dict[str, Any],
    *,
    profile_defaults: dict[str, Any] | None = None,
    existing_workout_names: list[str] | None = None,
    confirmation_store: ConfirmationStore | None = None,
) -> dict[str, Any]:
    try:
        draft = (
            draft_input
            if isinstance(draft_input, WorkoutDraft)
            else WorkoutDraft.model_validate(draft_input)
        )
    except ValidationError as exc:
        return {
            "status": "needs_clarification",
            "can_upload": False,
            "needs_clarification": True,
            "clarification_questions": [
                "The workout draft does not match the supported WorkoutDraft schema."
            ],
            "schema_errors": exc.errors(),
            "preview": "",
            "warnings": [],
            "confirmation_id": None,
        }

    clarification_questions = _critical_questions(draft)
    if clarification_questions:
        return {
            "status": "needs_clarification",
            "can_upload": False,
            "needs_clarification": True,
            "clarification_questions": clarification_questions,
            "preview": _minimal_preview(draft),
            "warnings": [],
            "confirmation_id": None,
        }

    try:
        build = build_garmin_payload(draft, profile_defaults=profile_defaults)
    except (ValueError, TypeError) as exc:
        return {
            "status": "needs_clarification",
            "can_upload": False,
            "needs_clarification": True,
            "clarification_questions": [str(exc)],
            "preview": _minimal_preview(draft),
            "warnings": [],
            "confirmation_id": None,
        }

    existing_names = set(existing_workout_names or [])
    final_name = make_unique_workout_name(build.payload["workoutName"], existing_names)
    warnings = list(build.warnings)
    if final_name != build.payload["workoutName"]:
        build.payload["workoutName"] = final_name
        warnings.append(
            f"Existing Garmin workout name found; upload will use '{final_name}'."
        )

    confirmation_id = None
    expires_at = None
    if build.can_upload:
        store = confirmation_store or ConfirmationStore()
        record = store.create(
            payload=build.payload,
            sport=draft.sport.value if draft.sport else "",
            preview=build.preview,
            warnings=warnings,
            upload_strategy=build.upload_strategy,
        )
        confirmation_id = record.confirmation_id
        expires_at = record.expires_at.isoformat()

    return _result_dict(build, warnings, confirmation_id, expires_at)


def make_unique_workout_name(name: str, existing_names: set[str]) -> str:
    if name not in existing_names:
        return name
    suffix = f"AI {date.today().isoformat()}"
    candidate = f"{name} ({suffix})"
    counter = 2
    while candidate in existing_names:
        candidate = f"{name} ({suffix} #{counter})"
        counter += 1
    return candidate


def _critical_questions(draft: WorkoutDraft) -> list[str]:
    questions = []
    if not draft.name:
        questions.append("What should the Garmin workout be named?")
    if draft.sport is None:
        questions.append("Which workout sport/category should be used?")
    if not draft.steps and not draft.segments:
        questions.append("What are the workout steps, in order?")

    segments: list[Any] = list(draft.segments or [])
    if draft.steps:
        segments.append(type("Segment", (), {"steps": draft.steps})())
    for path, step in _walk_steps(segments):
        if isinstance(step, RepeatGroupDraft) and not step.steps:
            questions.append(f"{path} is a repeat group without child steps.")
        if isinstance(step, SimpleStepDraft) and not any(
            [step.duration, step.distance, step.laps, step.reps]
        ):
            label = step.label or step.exercise_name or step.kind
            questions.append(
                f"Step '{label}' needs a duration, distance, lap count, or rep count."
            )
    return questions


def _walk_steps(segments: list[Any]) -> list[tuple[str, SimpleStepDraft | RepeatGroupDraft]]:
    walked: list[tuple[str, SimpleStepDraft | RepeatGroupDraft]] = []

    def walk(items: list[Any], prefix: str) -> None:
        for index, item in enumerate(items, start=1):
            path = f"{prefix}.{index}"
            walked.append((path, item))
            if isinstance(item, RepeatGroupDraft):
                walk(item.steps, path)

    for segment_index, segment in enumerate(segments, start=1):
        walk(segment.steps, f"segment {segment_index}")
    return walked


def _minimal_preview(draft: WorkoutDraft) -> str:
    name = draft.name or "Unnamed workout"
    sport = draft.sport.value if draft.sport else "unknown sport"
    return f"{name} ({sport})"


def _result_dict(
    build: BuildResult,
    warnings: list[str],
    confirmation_id: str | None,
    expires_at: str | None,
) -> dict[str, Any]:
    return {
        "status": "validated" if build.can_upload else "needs_clarification",
        "can_upload": build.can_upload,
        "needs_clarification": not build.can_upload,
        "preview": build.preview,
        "warnings": warnings,
        "confirmation_id": confirmation_id,
        "confirmation_expires_at": expires_at,
        "estimated_duration_seconds": build.estimated_duration_seconds,
        "upload_strategy": build.upload_strategy,
        "garmin_payload": build.payload,
        "exercise_suggestions": [
            {
                "step_label": suggestion.step_label,
                "exercise_name": suggestion.exercise_name,
                "suggestions": suggestion.suggestions,
            }
            for suggestion in build.exercise_suggestions
        ],
    }
