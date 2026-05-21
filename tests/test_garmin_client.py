from __future__ import annotations

from pathlib import Path
from typing import Any

from garmin_workout_mcp.garmin_client import GarminConnectService


class FakeGarmin:
    instances: list["FakeGarmin"] = []

    def __init__(self) -> None:
        self.uploaded: dict[str, Any] | None = None
        FakeGarmin.instances.append(self)

    def login(self, token_dir: str) -> None:
        assert token_dir

    def get_workouts(self, start: int = 0, limit: int = 100) -> list[dict[str, Any]]:
        return [{"workoutName": "Easy Run"}]

    def upload_running_workout(self, workout: Any) -> dict[str, Any]:
        self.uploaded = workout.to_dict()
        return {"workoutId": 123, "workoutName": self.uploaded["workoutName"]}


def test_upload_uses_typed_running_model_and_renames_duplicate(tmp_path: Path) -> None:
    FakeGarmin.instances = []
    token_dir = tmp_path / "tokens"
    token_dir.mkdir()
    (token_dir / "garmin_tokens.json").write_text("{}", encoding="utf-8")

    service = GarminConnectService(token_dir=token_dir, client_factory=FakeGarmin)  # type: ignore[arg-type]
    result = service.upload_workout(
        {
            "workoutName": "Easy Run",
            "sportType": {"sportTypeId": 1, "sportTypeKey": "running", "displayOrder": 1},
            "estimatedDurationInSecs": 1200,
            "workoutSegments": [
                {
                    "segmentOrder": 1,
                    "sportType": {"sportTypeId": 1, "sportTypeKey": "running"},
                    "workoutSteps": [],
                }
            ],
        },
        "running",
    )

    assert result["workoutId"] == 123
    assert result["workoutName"].startswith("Easy Run (AI ")
    assert FakeGarmin.instances[0].uploaded["workoutName"] == result["workoutName"]
