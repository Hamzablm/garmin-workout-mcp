from __future__ import annotations

import re
from dataclasses import dataclass

from rapidfuzz import fuzz, process


@dataclass(frozen=True)
class ExerciseMatch:
    original: str
    garmin_name: str | None
    confidence: float
    suggestions: list[str]

    @property
    def matched(self) -> bool:
        return self.garmin_name is not None


# Garmin exercise identifiers are uppercase snake case in the community payloads.
EXERCISE_ALIASES: dict[str, str] = {
    "air squat": "BODY_WEIGHT_SQUAT",
    "bodyweight squat": "BODY_WEIGHT_SQUAT",
    "squat": "BODY_WEIGHT_SQUAT",
    "back squat": "BARBELL_BACK_SQUAT",
    "front squat": "BARBELL_FRONT_SQUAT",
    "goblet squat": "GOBLET_SQUAT",
    "deadlift": "BARBELL_DEADLIFT",
    "romanian deadlift": "BARBELL_STRAIGHT_LEG_DEADLIFT",
    "rdl": "BARBELL_STRAIGHT_LEG_DEADLIFT",
    "bench press": "BARBELL_BENCH_PRESS",
    "barbell bench press": "BARBELL_BENCH_PRESS",
    "push up": "PUSH_UP",
    "push-up": "PUSH_UP",
    "pushup": "PUSH_UP",
    "pull up": "PULL_UP",
    "pull-up": "PULL_UP",
    "pullup": "PULL_UP",
    "chin up": "CHIN_UP",
    "lunge": "BODY_WEIGHT_LUNGE",
    "walking lunge": "WALKING_LUNGE",
    "burpee": "BURPEE",
    "mountain climber": "MOUNTAIN_CLIMBER",
    "jumping jack": "JUMPING_JACK",
    "sit up": "SIT_UP",
    "sit-up": "SIT_UP",
    "crunch": "CRUNCH",
    "plank": "PLANK",
    "side plank": "SIDE_PLANK",
    "kettlebell swing": "KETTLEBELL_SWING",
    "kb swing": "KETTLEBELL_SWING",
    "box jump": "BOX_JUMP",
    "wall ball": "WALL_BALL",
    "thruster": "BARBELL_THRUSTER",
    "clean": "BARBELL_CLEAN",
    "power clean": "BARBELL_POWER_CLEAN",
    "snatch": "BARBELL_SNATCH",
    "shoulder press": "BARBELL_SHOULDER_PRESS",
    "overhead press": "BARBELL_SHOULDER_PRESS",
    "row": "BENT_OVER_ROW",
    "bent over row": "BENT_OVER_ROW",
    "dumbbell row": "DUMBBELL_ROW",
    "bicep curl": "BICEPS_CURL",
    "tricep extension": "TRICEPS_EXTENSION",
}


def _normalize_name(name: str) -> str:
    value = re.sub(r"[_\-]+", " ", name.strip().lower())
    value = re.sub(r"\s+", " ", value)
    return value


def match_exercise(name: str, threshold: float = 87.0) -> ExerciseMatch:
    normalized = _normalize_name(name)
    if not normalized:
        return ExerciseMatch(name, None, 0, [])
    if normalized in EXERCISE_ALIASES:
        return ExerciseMatch(name, EXERCISE_ALIASES[normalized], 100, [])

    choices = list(EXERCISE_ALIASES)
    results = process.extract(normalized, choices, scorer=fuzz.WRatio, limit=3)
    suggestions = [choice for choice, _score, _idx in results]
    best = results[0] if results else None
    if best and best[1] >= threshold:
        return ExerciseMatch(name, EXERCISE_ALIASES[best[0]], float(best[1]), suggestions)
    return ExerciseMatch(name, None, float(best[1]) if best else 0, suggestions)
