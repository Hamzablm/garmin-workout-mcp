from __future__ import annotations

import re
from enum import StrEnum
from typing import Any, Literal, Union

from pydantic import BaseModel, ConfigDict, Field, PositiveInt, model_validator


class SportCategory(StrEnum):
    RUNNING = "running"
    CYCLING = "cycling"
    SWIMMING = "swimming"
    WALKING = "walking"
    HIKING = "hiking"
    STRENGTH = "strength"
    HIIT = "hiit"
    CARDIO = "cardio"
    YOGA = "yoga"
    PILATES = "pilates"
    MULTISPORT = "multisport"
    FITNESS_EQUIPMENT = "fitness_equipment"


SimpleStepKind = Literal[
    "warmup",
    "interval",
    "recovery",
    "cooldown",
    "rest",
    "exercise",
    "drill",
    "open",
]


class TargetKind(StrEnum):
    NO_TARGET = "no_target"
    OPEN = "open"
    EFFORT = "effort"
    HEART_RATE_ZONE = "heart_rate_zone"
    HEART_RATE_BPM = "heart_rate_bpm"
    PACE = "pace"
    SPEED = "speed"
    POWER = "power"
    CADENCE = "cadence"


class DurationValue(BaseModel):
    """Duration value. Defaults to minutes when only a number is supplied."""

    value: float = Field(gt=0)
    unit: str = "min"

    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="before")
    @classmethod
    def parse_literal(cls, value: Any) -> Any:
        if isinstance(value, int | float):
            return {"value": value, "unit": "min"}
        if isinstance(value, str):
            text = value.strip().lower()
            clock_match = re.fullmatch(r"(?:(\d+):)?(\d{1,2}):(\d{2})", text)
            if clock_match:
                hours = int(clock_match.group(1) or 0)
                minutes = int(clock_match.group(2))
                seconds = int(clock_match.group(3))
                return {"value": hours * 3600 + minutes * 60 + seconds, "unit": "s"}
            match = re.fullmatch(r"(\d+(?:\.\d+)?)\s*([a-z]+)", text)
            if match:
                return {"value": float(match.group(1)), "unit": match.group(2)}
        return value


class DistanceValue(BaseModel):
    """Distance value. Defaults to meters when only a number is supplied."""

    value: float = Field(gt=0)
    unit: str = "m"

    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="before")
    @classmethod
    def parse_literal(cls, value: Any) -> Any:
        if isinstance(value, int | float):
            return {"value": value, "unit": "m"}
        if isinstance(value, str):
            text = value.strip().lower()
            match = re.fullmatch(r"(\d+(?:\.\d+)?)\s*([a-z]+)", text)
            if match:
                return {"value": float(match.group(1)), "unit": match.group(2)}
        return value


class WeightValue(BaseModel):
    value: float = Field(gt=0)
    unit: str = "kg"

    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="before")
    @classmethod
    def parse_literal(cls, value: Any) -> Any:
        if isinstance(value, int | float):
            return {"value": value, "unit": "kg"}
        if isinstance(value, str):
            text = value.strip().lower()
            match = re.fullmatch(r"(\d+(?:\.\d+)?)\s*([a-z]+)", text)
            if match:
                return {"value": float(match.group(1)), "unit": match.group(2)}
        return value


class TargetDraft(BaseModel):
    kind: TargetKind = TargetKind.NO_TARGET
    label: str | None = None
    zone: int | None = Field(default=None, ge=1, le=7)
    value: float | None = None
    min_value: float | None = None
    max_value: float | None = None
    unit: str | None = None

    model_config = ConfigDict(extra="allow")


class SimpleStepDraft(BaseModel):
    kind: SimpleStepKind = "interval"
    label: str | None = None
    duration: DurationValue | None = None
    distance: DistanceValue | None = None
    laps: PositiveInt | None = None
    reps: PositiveInt | None = None
    weight: WeightValue | None = None
    target: TargetDraft | None = None
    exercise_name: str | None = None
    notes: str | None = None

    model_config = ConfigDict(extra="allow")


class RepeatGroupDraft(BaseModel):
    kind: Literal["repeat"] = "repeat"
    repeat: PositiveInt
    steps: list[Union[SimpleStepDraft, "RepeatGroupDraft"]] = Field(default_factory=list)
    label: str | None = None

    model_config = ConfigDict(extra="allow")


StepDraft = SimpleStepDraft | RepeatGroupDraft


class WorkoutSegmentDraft(BaseModel):
    sport: SportCategory | None = None
    label: str | None = None
    steps: list[StepDraft] = Field(default_factory=list)

    model_config = ConfigDict(extra="allow")


class WorkoutDraft(BaseModel):
    """Schema supplied by the AI client after reading a workout image."""

    name: str | None = None
    sport: SportCategory | None = None
    description: str | None = None
    unit_system: Literal["metric", "imperial"] = "metric"
    pace_unit: Literal["min_per_km", "min_per_mile"] = "min_per_km"
    pool_length: DistanceValue | None = None
    steps: list[StepDraft] = Field(default_factory=list)
    segments: list[WorkoutSegmentDraft] = Field(default_factory=list)
    source_notes: str | None = None

    model_config = ConfigDict(extra="allow")


RepeatGroupDraft.model_rebuild()
