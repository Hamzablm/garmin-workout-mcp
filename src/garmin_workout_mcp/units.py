from __future__ import annotations

from .schema import DistanceValue, DurationValue, WeightValue


class UnitError(ValueError):
    pass


def duration_to_seconds(duration: DurationValue) -> float:
    unit = duration.unit.strip().lower()
    if unit in {"s", "sec", "secs", "second", "seconds"}:
        return duration.value
    if unit in {"m", "min", "mins", "minute", "minutes"}:
        return duration.value * 60
    if unit in {"h", "hr", "hrs", "hour", "hours"}:
        return duration.value * 3600
    raise UnitError(f"Unsupported duration unit: {duration.unit}")


def distance_to_meters(distance: DistanceValue) -> float:
    unit = distance.unit.strip().lower()
    if unit in {"m", "meter", "meters", "metre", "metres"}:
        return distance.value
    if unit in {"km", "kilometer", "kilometers", "kilometre", "kilometres"}:
        return distance.value * 1000
    if unit in {"mi", "mile", "miles"}:
        return distance.value * 1609.344
    if unit in {"yd", "yard", "yards"}:
        return distance.value * 0.9144
    raise UnitError(f"Unsupported distance unit: {distance.unit}")


def weight_to_kg(weight: WeightValue) -> float:
    unit = weight.unit.strip().lower()
    if unit in {"kg", "kilogram", "kilograms"}:
        return weight.value
    if unit in {"lb", "lbs", "pound", "pounds"}:
        return weight.value * 0.45359237
    raise UnitError(f"Unsupported weight unit: {weight.unit}")


def seconds_label(seconds: float) -> str:
    rounded = int(round(seconds))
    hours, remainder = divmod(rounded, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


def meters_label(meters: float) -> str:
    if meters >= 1000 and meters % 1000 == 0:
        return f"{int(meters / 1000)} km"
    if meters >= 1000:
        return f"{meters / 1000:.2f} km"
    return f"{int(round(meters))} m"


def pace_min_per_km_to_mps(minutes_per_km: float) -> float:
    if minutes_per_km <= 0:
        raise UnitError("Pace must be greater than zero")
    return 1000 / (minutes_per_km * 60)


def pace_min_per_mile_to_mps(minutes_per_mile: float) -> float:
    if minutes_per_mile <= 0:
        raise UnitError("Pace must be greater than zero")
    return 1609.344 / (minutes_per_mile * 60)
