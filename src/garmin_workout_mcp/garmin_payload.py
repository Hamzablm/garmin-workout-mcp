from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from garminconnect.workout import (
    CyclingWorkout,
    FitnessEquipmentWorkout,
    HikingWorkout,
    MultiSportWorkout,
    RunningWorkout,
    SwimmingWorkout,
    WalkingWorkout,
    WorkoutSegment,
)

from .exercise_aliases import match_exercise
from .schema import (
    RepeatGroupDraft,
    SimpleStepDraft,
    SportCategory,
    StepDraft,
    TargetDraft,
    TargetKind,
    WorkoutDraft,
    WorkoutSegmentDraft,
)
from .units import (
    UnitError,
    distance_to_meters,
    duration_to_seconds,
    meters_label,
    pace_min_per_km_to_mps,
    pace_min_per_mile_to_mps,
    seconds_label,
    weight_to_kg,
)


READABLE_SPORTS = {
    SportCategory.RUNNING: "running",
    SportCategory.CYCLING: "cycling",
    SportCategory.SWIMMING: "swimming",
    SportCategory.WALKING: "walking",
    SportCategory.HIKING: "hiking",
    SportCategory.STRENGTH: "strength",
    SportCategory.HIIT: "HIIT",
    SportCategory.CARDIO: "cardio",
    SportCategory.YOGA: "yoga",
    SportCategory.PILATES: "pilates",
    SportCategory.MULTISPORT: "multisport",
    SportCategory.FITNESS_EQUIPMENT: "fitness equipment",
}


TYPED_WORKOUTS = {
    SportCategory.RUNNING: RunningWorkout,
    SportCategory.CYCLING: CyclingWorkout,
    SportCategory.SWIMMING: SwimmingWorkout,
    SportCategory.WALKING: WalkingWorkout,
    SportCategory.HIKING: HikingWorkout,
    SportCategory.MULTISPORT: MultiSportWorkout,
    SportCategory.FITNESS_EQUIPMENT: FitnessEquipmentWorkout,
}


RAW_SPORT_TYPES: dict[SportCategory, dict[str, Any]] = {
    SportCategory.STRENGTH: {
        "sportTypeId": 5,
        "sportTypeKey": "strength_training",
        "displayOrder": 5,
    },
    SportCategory.HIIT: {"sportTypeId": 13, "sportTypeKey": "hiit", "displayOrder": 13},
    SportCategory.CARDIO: {
        "sportTypeId": 6,
        "sportTypeKey": "cardio_training",
        "displayOrder": 6,
    },
    SportCategory.YOGA: {"sportTypeId": 14, "sportTypeKey": "yoga", "displayOrder": 14},
    SportCategory.PILATES: {
        "sportTypeId": 15,
        "sportTypeKey": "pilates",
        "displayOrder": 15,
    },
}


STEP_TYPES: dict[str, dict[str, Any]] = {
    "warmup": {"stepTypeId": 1, "stepTypeKey": "warmup", "displayOrder": 1},
    "cooldown": {"stepTypeId": 2, "stepTypeKey": "cooldown", "displayOrder": 2},
    "interval": {"stepTypeId": 3, "stepTypeKey": "interval", "displayOrder": 3},
    "exercise": {"stepTypeId": 3, "stepTypeKey": "interval", "displayOrder": 3},
    "drill": {"stepTypeId": 3, "stepTypeKey": "interval", "displayOrder": 3},
    "open": {"stepTypeId": 3, "stepTypeKey": "interval", "displayOrder": 3},
    "recovery": {"stepTypeId": 4, "stepTypeKey": "recovery", "displayOrder": 4},
    "rest": {"stepTypeId": 5, "stepTypeKey": "rest", "displayOrder": 5},
}


CONDITION_TYPES: dict[str, dict[str, Any]] = {
    "distance": {
        "conditionTypeId": 3,
        "conditionTypeKey": "distance",
        "displayOrder": 3,
        "displayable": True,
    },
    "time": {
        "conditionTypeId": 2,
        "conditionTypeKey": "time",
        "displayOrder": 2,
        "displayable": True,
    },
    "fixed_rest": {
        "conditionTypeId": 8,
        "conditionTypeKey": "fixed.rest",
        "displayOrder": 8,
        "displayable": True,
    },
    "iterations": {
        "conditionTypeId": 7,
        "conditionTypeKey": "iterations",
        "displayOrder": 7,
        "displayable": False,
    },
    "reps": {
        "conditionTypeId": 10,
        "conditionTypeKey": "reps",
        "displayOrder": 10,
        "displayable": True,
    },
}


METER_UNIT = {"unitId": 1, "unitKey": "meter", "factor": 100.0}


TARGET_TYPES: dict[str, dict[str, Any]] = {
    "no_target": {
        "workoutTargetTypeId": 1,
        "workoutTargetTypeKey": "no.target",
        "displayOrder": 1,
    },
    "power": {
        "workoutTargetTypeId": 2,
        "workoutTargetTypeKey": "power.zone",
        "displayOrder": 2,
    },
    "cadence": {
        "workoutTargetTypeId": 3,
        "workoutTargetTypeKey": "cadence",
        "displayOrder": 3,
    },
    "heart_rate": {
        "workoutTargetTypeId": 4,
        "workoutTargetTypeKey": "heart.rate.zone",
        "displayOrder": 4,
    },
    "speed": {
        "workoutTargetTypeId": 5,
        "workoutTargetTypeKey": "speed.zone",
        "displayOrder": 5,
    },
    "pace": {
        "workoutTargetTypeId": 6,
        "workoutTargetTypeKey": "pace.zone",
        "displayOrder": 6,
    },
    "open": {
        "workoutTargetTypeId": 6,
        "workoutTargetTypeKey": "open",
        "displayOrder": 6,
    },
}


EFFORT_TO_ZONE = {
    "recovery": 1,
    "easy": 2,
    "steady": 2,
    "endurance": 2,
    "tempo": 3,
    "sweet spot": 3,
    "threshold": 4,
    "hard": 4,
    "vo2": 5,
    "vo2max": 5,
    "sprint": 5,
}


@dataclass
class ExerciseSuggestion:
    step_label: str
    exercise_name: str
    suggestions: list[str]


@dataclass
class BuildResult:
    payload: dict[str, Any]
    preview: str
    warnings: list[str]
    can_upload: bool
    estimated_duration_seconds: int
    upload_strategy: str
    exercise_suggestions: list[ExerciseSuggestion] = field(default_factory=list)


@dataclass
class _BuildContext:
    warnings: list[str] = field(default_factory=list)
    exercise_suggestions: list[ExerciseSuggestion] = field(default_factory=list)
    can_upload: bool = True
    order: int = 1
    total_seconds: float = 0
    hr_zones_available: bool = False
    pool_length_m: float | None = None
    pace_unit: str = "min_per_km"

    def next_order(self) -> int:
        value = self.order
        self.order += 1
        return value


def build_garmin_payload(
    draft: WorkoutDraft,
    profile_defaults: dict[str, Any] | None = None,
) -> BuildResult:
    if draft.sport is None:
        raise ValueError("Workout sport is required")
    if not draft.name:
        raise ValueError("Workout name is required")

    ctx = _BuildContext(
        hr_zones_available=bool((profile_defaults or {}).get("hr_zones")),
        pace_unit=draft.pace_unit,
    )
    if draft.pool_length:
        ctx.pool_length_m = distance_to_meters(draft.pool_length)

    segments = _segments_for_draft(draft)
    workout_segments = []
    preview_lines = [f"{draft.name} ({READABLE_SPORTS[draft.sport]})"]
    for index, segment in enumerate(segments, start=1):
        segment_sport = segment.sport or draft.sport
        if draft.sport == SportCategory.MULTISPORT and segment.sport is None:
            ctx.can_upload = False
            ctx.warnings.append("Multisport segments must each specify a sport.")
        sport_type = _sport_type_for(segment_sport)
        step_payloads, step_preview = _build_steps(segment.steps, segment_sport, ctx, level=0)
        workout_segments.append(
            WorkoutSegment(
                segmentOrder=index,
                sportType=sport_type,
                workoutSteps=step_payloads,
            ).model_dump(exclude_none=True, mode="json")
        )
        if segment.label:
            preview_lines.append(f"{index}. {segment.label} ({READABLE_SPORTS[segment_sport]})")
        elif len(segments) > 1:
            preview_lines.append(f"{index}. {READABLE_SPORTS[segment_sport]}")
        preview_lines.extend(step_preview)

    estimated_duration = max(1, int(round(ctx.total_seconds)))
    payload = _workout_payload(draft, workout_segments, estimated_duration, ctx)
    return BuildResult(
        payload=payload,
        preview="\n".join(preview_lines),
        warnings=ctx.warnings,
        can_upload=ctx.can_upload,
        estimated_duration_seconds=estimated_duration,
        upload_strategy=_upload_strategy(draft.sport),
        exercise_suggestions=ctx.exercise_suggestions,
    )


def _segments_for_draft(draft: WorkoutDraft) -> list[WorkoutSegmentDraft]:
    if draft.segments:
        return draft.segments
    return [WorkoutSegmentDraft(sport=draft.sport, steps=draft.steps)]


def _workout_payload(
    draft: WorkoutDraft,
    workout_segments: list[dict[str, Any]],
    estimated_duration: int,
    ctx: _BuildContext,
) -> dict[str, Any]:
    sport_type = _sport_type_for(draft.sport)
    workout_cls = TYPED_WORKOUTS.get(draft.sport)
    if workout_cls is not None:
        workout = workout_cls(
            workoutName=draft.name,
            estimatedDurationInSecs=estimated_duration,
            workoutSegments=workout_segments,
            description=draft.description,
        )
        payload = workout.to_dict()
        _apply_swim_pool_metadata(draft, ctx, payload)
        return payload

    payload = {
        "workoutName": draft.name,
        "sportType": sport_type,
        "estimatedDurationInSecs": estimated_duration,
        "workoutSegments": workout_segments,
        "author": {},
    }
    if draft.description:
        payload["description"] = draft.description
    _apply_swim_pool_metadata(draft, ctx, payload)
    return payload


def _apply_swim_pool_metadata(
    draft: WorkoutDraft,
    ctx: _BuildContext,
    payload: dict[str, Any],
) -> None:
    if draft.sport != SportCategory.SWIMMING or ctx.pool_length_m is None:
        return

    payload["poolLength"] = ctx.pool_length_m
    payload["poolLengthUnit"] = METER_UNIT


def _upload_strategy(sport: SportCategory) -> str:
    if sport in {
        SportCategory.RUNNING,
        SportCategory.CYCLING,
        SportCategory.SWIMMING,
        SportCategory.WALKING,
        SportCategory.HIKING,
    }:
        return f"typed:{sport.value}"
    if sport in TYPED_WORKOUTS:
        return "typed-payload:raw-upload"
    return "raw"


def _sport_type_for(sport: SportCategory | None) -> dict[str, Any]:
    if sport is None:
        raise ValueError("Sport is required")
    if sport in RAW_SPORT_TYPES:
        return RAW_SPORT_TYPES[sport].copy()
    cls = TYPED_WORKOUTS.get(sport)
    if cls is None:
        raise ValueError(f"Unsupported sport: {sport}")
    return cls.model_fields["sportType"].default_factory().copy()


def _build_steps(
    steps: list[StepDraft],
    sport: SportCategory,
    ctx: _BuildContext,
    level: int,
) -> tuple[list[dict[str, Any]], list[str]]:
    payloads = []
    preview = []
    for step in steps:
        if isinstance(step, RepeatGroupDraft):
            order = ctx.next_order()
            before_seconds = ctx.total_seconds
            child_payloads, child_preview = _build_steps(step.steps, sport, ctx, level + 1)
            child_seconds = ctx.total_seconds - before_seconds
            ctx.total_seconds += child_seconds * (step.repeat - 1)
            payload = {
                "type": "RepeatGroupDTO",
                "stepOrder": order,
                "stepType": {
                    "stepTypeId": 6,
                    "stepTypeKey": "repeat",
                    "displayOrder": 6,
                },
                "numberOfIterations": step.repeat,
                "workoutSteps": child_payloads,
                "endCondition": CONDITION_TYPES["iterations"],
                "endConditionValue": float(step.repeat),
                "smartRepeat": False,
            }
            payloads.append(payload)
            indent = "  " * level
            label = f"{indent}- Repeat {step.repeat}x"
            if step.label:
                label += f" ({step.label})"
            preview.append(label)
            preview.extend(child_preview)
            continue

        payload, line = _build_simple_step(step, sport, ctx, level)
        payloads.append(payload)
        preview.append(line)
    return payloads, preview


def _build_simple_step(
    step: SimpleStepDraft,
    sport: SportCategory,
    ctx: _BuildContext,
    level: int,
) -> tuple[dict[str, Any], str]:
    order = ctx.next_order()
    end_condition, end_value, duration_seconds, metric_label = _end_condition(step, sport, ctx)
    target_payload, target_label = _target(step.target, ctx)
    payload: dict[str, Any] = {
        "type": "ExecutableStepDTO",
        "stepOrder": order,
        "stepType": STEP_TYPES[step.kind],
        "endCondition": end_condition,
        "endConditionValue": end_value,
        "targetType": target_payload,
    }
    if sport == SportCategory.SWIMMING and end_condition["conditionTypeKey"] == "distance":
        payload["preferredEndConditionUnit"] = METER_UNIT
    if duration_seconds:
        ctx.total_seconds += duration_seconds
    if step.notes:
        payload["description"] = step.notes
    _promote_target_values(payload)

    exercise_label = _apply_exercise(step, sport, payload, ctx)
    weight_label = _apply_weight(step, payload, ctx)
    line_parts = [step.label or _default_step_label(step)]
    if metric_label:
        line_parts.append(metric_label)
    if target_label:
        line_parts.append(target_label)
    if exercise_label:
        line_parts.append(exercise_label)
    if weight_label:
        line_parts.append(weight_label)
    indent = "  " * level
    return payload, f"{indent}- {' | '.join(line_parts)}"


def _end_condition(
    step: SimpleStepDraft,
    sport: SportCategory,
    ctx: _BuildContext,
) -> tuple[dict[str, Any], float, float | None, str]:
    if step.reps is not None:
        return CONDITION_TYPES["reps"], float(step.reps), None, f"{step.reps} reps"
    if step.laps is not None:
        pool_length = ctx.pool_length_m
        if pool_length is None:
            pool_length = 25
            ctx.pool_length_m = pool_length
            ctx.warnings.append(
                "Pool length was missing for lap-based swim steps; defaulted to 25 m."
            )
        meters = step.laps * pool_length
        seconds = duration_to_seconds(step.duration) if step.duration else None
        return _distance_condition(sport), meters, seconds, f"{step.laps} laps ({meters_label(meters)})"
    if step.distance is not None:
        meters = distance_to_meters(step.distance)
        seconds = duration_to_seconds(step.duration) if step.duration else None
        return _distance_condition(sport), meters, seconds, meters_label(meters)
    if step.duration is not None:
        seconds = duration_to_seconds(step.duration)
        if sport == SportCategory.SWIMMING and step.kind == "rest":
            return CONDITION_TYPES["fixed_rest"], seconds, seconds, seconds_label(seconds)
        return CONDITION_TYPES["time"], seconds, seconds, seconds_label(seconds)

    ctx.can_upload = False
    descriptor = step.label or step.exercise_name or step.kind
    ctx.warnings.append(
        f"Step '{descriptor}' is missing duration, distance, laps, or reps."
    )
    fallback_seconds = 1.0 if sport in {SportCategory.YOGA, SportCategory.PILATES} else 0.0
    return CONDITION_TYPES["time"], max(fallback_seconds, 1.0), fallback_seconds, "missing duration"


def _distance_condition(sport: SportCategory) -> dict[str, Any]:
    return CONDITION_TYPES["distance"]


def _target(
    target: TargetDraft | None,
    ctx: _BuildContext,
) -> tuple[dict[str, Any], str | None]:
    if target is None or target.kind == TargetKind.NO_TARGET:
        return TARGET_TYPES["no_target"], None
    if target.kind == TargetKind.OPEN:
        return TARGET_TYPES["open"], "open target"
    if target.kind == TargetKind.EFFORT:
        effort = (target.label or "").strip().lower()
        zone = EFFORT_TO_ZONE.get(effort)
        if zone and ctx.hr_zones_available:
            return _hr_zone_target(zone), f"{effort} (HR zone {zone})"
        if zone:
            ctx.warnings.append(
                f"Effort '{effort}' maps to HR zone {zone}, but profile HR zones are unavailable."
            )
            return TARGET_TYPES["no_target"], f"{effort} effort"
        ctx.warnings.append(f"Unknown effort label '{target.label}'.")
        return TARGET_TYPES["no_target"], target.label
    if target.kind == TargetKind.HEART_RATE_ZONE:
        if not target.zone:
            ctx.can_upload = False
            ctx.warnings.append("Heart-rate zone target is missing zone number.")
            return TARGET_TYPES["no_target"], "missing HR zone"
        return _hr_zone_target(target.zone), f"HR zone {target.zone}"
    if target.kind == TargetKind.HEART_RATE_BPM:
        payload = TARGET_TYPES["heart_rate"].copy()
        _copy_range(target, payload)
        return payload, _range_label("HR", target, "bpm")
    if target.kind == TargetKind.PACE:
        payload = TARGET_TYPES["pace"].copy()
        _pace_to_speed_range(target, payload, ctx.pace_unit)
        return payload, _range_label("pace", target, target.unit or ctx.pace_unit)
    if target.kind == TargetKind.SPEED:
        payload = TARGET_TYPES["speed"].copy()
        _copy_range(target, payload)
        return payload, _range_label("speed", target, target.unit or "")
    if target.kind == TargetKind.POWER:
        payload = TARGET_TYPES["power"].copy()
        _copy_range(target, payload)
        return payload, _range_label("power", target, target.unit or "W")
    if target.kind == TargetKind.CADENCE:
        payload = TARGET_TYPES["cadence"].copy()
        _copy_range(target, payload)
        return payload, _range_label("cadence", target, target.unit or "rpm")
    return TARGET_TYPES["no_target"], None


def _hr_zone_target(zone: int) -> dict[str, Any]:
    payload = TARGET_TYPES["heart_rate"].copy()
    payload["zoneNumber"] = zone
    return payload


def _copy_range(target: TargetDraft, payload: dict[str, Any]) -> None:
    if target.value is not None:
        payload["targetValueOne"] = target.value
    if target.min_value is not None:
        payload["targetValueOne"] = target.min_value
    if target.max_value is not None:
        payload["targetValueTwo"] = target.max_value
    if target.unit:
        payload["targetUnit"] = target.unit


def _pace_to_speed_range(target: TargetDraft, payload: dict[str, Any], default_unit: str) -> None:
    unit = (target.unit or default_unit).strip().lower()
    convert = pace_min_per_km_to_mps if unit == "min_per_km" else pace_min_per_mile_to_mps
    if target.value is not None:
        value = convert(target.value)
        payload["targetValueOne"] = value
        payload["targetValueTwo"] = value
    if target.min_value is not None:
        payload["targetValueOne"] = convert(target.min_value)
    if target.max_value is not None:
        payload["targetValueTwo"] = convert(target.max_value)
    payload["targetUnit"] = "mps"


def _range_label(label: str, target: TargetDraft, unit: str) -> str:
    if target.value is not None:
        return f"{label} {target.value:g} {unit}".strip()
    if target.min_value is not None and target.max_value is not None:
        return f"{label} {target.min_value:g}-{target.max_value:g} {unit}".strip()
    if target.min_value is not None:
        return f"{label} >= {target.min_value:g} {unit}".strip()
    if target.max_value is not None:
        return f"{label} <= {target.max_value:g} {unit}".strip()
    return label


def _promote_target_values(payload: dict[str, Any]) -> None:
    target = payload.get("targetType")
    if not isinstance(target, dict):
        return
    for key in ("targetValueOne", "targetValueTwo", "targetUnit", "zoneNumber"):
        value = target.pop(key, None)
        if value is not None:
            payload[key] = value


def _apply_exercise(
    step: SimpleStepDraft,
    sport: SportCategory,
    payload: dict[str, Any],
    ctx: _BuildContext,
) -> str | None:
    if not step.exercise_name:
        return None
    if sport not in {SportCategory.STRENGTH, SportCategory.HIIT, SportCategory.CARDIO}:
        payload["description"] = _append_description(
            payload.get("description"), f"Exercise: {step.exercise_name}"
        )
        return step.exercise_name

    match = match_exercise(step.exercise_name)
    if match.matched:
        payload["exerciseName"] = match.garmin_name
        return match.garmin_name

    ctx.can_upload = False
    ctx.exercise_suggestions.append(
        ExerciseSuggestion(
            step_label=step.label or step.exercise_name,
            exercise_name=step.exercise_name,
            suggestions=match.suggestions,
        )
    )
    ctx.warnings.append(
        f"Unknown exercise '{step.exercise_name}'. Choose a suggested Garmin exercise before upload."
    )
    return f"unknown exercise: {step.exercise_name}"


def _apply_weight(
    step: SimpleStepDraft,
    payload: dict[str, Any],
    ctx: _BuildContext,
) -> str | None:
    if step.weight is None:
        return None
    try:
        kg = weight_to_kg(step.weight)
    except UnitError as exc:
        ctx.can_upload = False
        ctx.warnings.append(str(exc))
        return None
    payload["weightValue"] = round(kg, 3)
    payload["weightUnit"] = "kg"
    return f"{kg:g} kg"


def _append_description(existing: str | None, extra: str) -> str:
    if existing:
        return f"{existing}; {extra}"
    return extra


def _default_step_label(step: SimpleStepDraft) -> str:
    if step.exercise_name:
        return step.exercise_name
    return step.kind.replace("_", " ").title()
