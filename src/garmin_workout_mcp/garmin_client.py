from __future__ import annotations

import os
from copy import deepcopy
from pathlib import Path
from typing import Any

from garminconnect import Garmin, GarminConnectAuthenticationError, GarminConnectConnectionError
from garminconnect.workout import (
    CyclingWorkout,
    HikingWorkout,
    RunningWorkout,
    SwimmingWorkout,
    WalkingWorkout,
)

from .schema import SportCategory
from .validation import make_unique_workout_name


AUTH_COMMAND = "uv run garmin-workout-auth"


class GarminAuthRequired(RuntimeError):
    pass


class GarminOperationError(RuntimeError):
    pass


class GarminConnectService:
    def __init__(
        self,
        token_dir: Path | None = None,
        *,
        client_factory: type[Garmin] = Garmin,
    ) -> None:
        self.token_dir = token_dir or default_token_dir()
        self.client_factory = client_factory

    def has_tokens(self) -> bool:
        return self.token_dir.exists() and any(self.token_dir.iterdir())

    def get_profile_defaults(self) -> dict[str, Any]:
        client = self._client()
        settings = _guard(lambda: client.get_userprofile_settings())
        profile = _guard(lambda: client.get_user_profile())
        devices = _guard(lambda: client.get_devices())
        primary_device = _guard(lambda: client.get_primary_training_device())
        return {
            "status": "ok",
            "metric_defaults": _extract_metric_defaults(settings, profile),
            "devices": _simplify_devices(devices),
            "primary_training_device": _simplify_primary_device(primary_device),
            "hr_zones": _extract_hr_zones(settings, profile),
        }

    def list_workouts(self, start: int = 0, limit: int = 100) -> list[dict[str, Any]]:
        client = self._client()
        return _guard(lambda: client.get_workouts(start=start, limit=limit))

    def upload_workout(self, payload: dict[str, Any], sport: str) -> dict[str, Any]:
        client = self._client()
        upload_payload = deepcopy(payload)
        try:
            existing = self.list_workouts(start=0, limit=100)
        except GarminAuthRequired:
            raise
        except GarminOperationError:
            existing = []
        existing_names = {
            item.get("workoutName") or item.get("workoutNameI18n") or item.get("name")
            for item in existing
        }
        existing_names.discard(None)
        upload_payload["workoutName"] = make_unique_workout_name(
            upload_payload["workoutName"],
            set(existing_names),
        )

        sport_category = SportCategory(sport)
        if sport_category == SportCategory.RUNNING:
            return _guard(
                lambda: client.upload_running_workout(
                    RunningWorkout.model_validate(upload_payload)
                )
            )
        if sport_category == SportCategory.CYCLING:
            return _guard(
                lambda: client.upload_cycling_workout(
                    CyclingWorkout.model_validate(upload_payload)
                )
            )
        if sport_category == SportCategory.SWIMMING:
            return _guard(
                lambda: client.upload_swimming_workout(
                    SwimmingWorkout.model_validate(upload_payload)
                )
            )
        if sport_category == SportCategory.WALKING:
            return _guard(
                lambda: client.upload_walking_workout(
                    WalkingWorkout.model_validate(upload_payload)
                )
            )
        if sport_category == SportCategory.HIKING:
            return _guard(
                lambda: client.upload_hiking_workout(
                    HikingWorkout.model_validate(upload_payload)
                )
            )
        return _guard(lambda: client.upload_workout(upload_payload))

    def _client(self) -> Garmin:
        if not self.has_tokens():
            raise GarminAuthRequired(
                f"Garmin tokens not found in {self.token_dir}. Run: {AUTH_COMMAND}"
            )
        try:
            client = self.client_factory()
            client.login(str(self.token_dir))
            return client
        except GarminConnectAuthenticationError as exc:
            raise GarminAuthRequired(
                f"Garmin session is expired or invalid. Run: {AUTH_COMMAND}"
            ) from exc
        except Exception as exc:
            raise GarminOperationError(f"Failed to create Garmin client: {exc}") from exc


def default_token_dir() -> Path:
    override = os.getenv("GARMIN_WORKOUT_MCP_TOKEN_DIR") or os.getenv("GARMINTOKENS")
    if override:
        return Path(override).expanduser()
    return Path.home() / ".garmin-workout-mcp" / "tokens"


def auth_required_response(message: str | None = None) -> dict[str, Any]:
    return {
        "status": "auth_required",
        "auth_required": True,
        "message": message or "Garmin authentication is required.",
        "auth_command": AUTH_COMMAND,
    }


def _guard(call: Any) -> Any:
    try:
        return call()
    except GarminConnectAuthenticationError as exc:
        raise GarminAuthRequired(
            f"Garmin session is expired or invalid. Run: {AUTH_COMMAND}"
        ) from exc
    except GarminConnectConnectionError as exc:
        raise GarminOperationError(f"Garmin connection failed: {exc}") from exc
    except Exception as exc:
        raise GarminOperationError(f"Garmin operation failed: {exc}") from exc


def _extract_metric_defaults(
    settings: dict[str, Any],
    profile: dict[str, Any],
) -> dict[str, Any]:
    merged = {**(profile or {}), **(settings or {})}
    return {
        "unit_system": _pick(merged, ["unitSystem", "measurementSystem", "displayUnit"]) or "metric",
        "distance_unit": _pick(merged, ["distanceUnit", "displayDistanceUnit"]) or "km",
        "pace_unit": "min_per_km",
        "weight_unit": _pick(merged, ["weightUnit", "displayWeightUnit"]) or "kg",
        "pool_length_m": 25,
    }


def _extract_hr_zones(
    settings: dict[str, Any],
    profile: dict[str, Any],
) -> list[dict[str, Any]]:
    candidates = [
        settings.get("heartRateZones") if isinstance(settings, dict) else None,
        settings.get("hrZones") if isinstance(settings, dict) else None,
        profile.get("heartRateZones") if isinstance(profile, dict) else None,
        profile.get("hrZones") if isinstance(profile, dict) else None,
        profile.get("heartRateZone") if isinstance(profile, dict) else None,
    ]
    for candidate in candidates:
        zones = _normalize_zone_collection(candidate)
        if zones:
            return zones
    return []


def _normalize_zone_collection(candidate: Any) -> list[dict[str, Any]]:
    if isinstance(candidate, dict):
        values = candidate.get("zones") or candidate.get("heartRateZones")
    else:
        values = candidate
    if not isinstance(values, list):
        return []
    zones = []
    for index, zone in enumerate(values, start=1):
        if not isinstance(zone, dict):
            continue
        zones.append(
            {
                "zone": zone.get("zoneNumber") or zone.get("zone") or index,
                "name": zone.get("name") or zone.get("zoneName") or f"Zone {index}",
                "min_bpm": zone.get("minHeartRate") or zone.get("min") or zone.get("from"),
                "max_bpm": zone.get("maxHeartRate") or zone.get("max") or zone.get("to"),
            }
        )
    return zones


def _simplify_devices(devices: Any) -> list[dict[str, Any]]:
    if not isinstance(devices, list):
        return []
    simplified = []
    for device in devices:
        if not isinstance(device, dict):
            continue
        simplified.append(
            {
                "display_name": _pick(device, ["displayName", "deviceName", "productDisplayName"]),
                "device_id": _pick(device, ["deviceId", "unitId"]),
                "model": _pick(device, ["productName", "productDisplayName", "model"]),
                "software_version": _pick(device, ["softwareVersion", "firmwareVersion"]),
            }
        )
    return simplified


def _simplify_primary_device(device: Any) -> dict[str, Any] | None:
    if not isinstance(device, dict):
        return None
    return {
        "display_name": _pick(device, ["displayName", "deviceName", "productDisplayName"]),
        "device_id": _pick(device, ["deviceId", "unitId"]),
        "model": _pick(device, ["productName", "productDisplayName", "model"]),
    }


def _pick(data: dict[str, Any], keys: list[str]) -> Any:
    for key in keys:
        if key in data and data[key] is not None:
            return data[key]
    return None
