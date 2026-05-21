from __future__ import annotations

import os
from pathlib import Path

import pytest

from garmin_workout_mcp.confirmation import ConfirmationStore
from garmin_workout_mcp.garmin_client import GarminConnectService
from garmin_workout_mcp.validation import validate_workout_draft


@pytest.mark.skipif(
    os.getenv("GARMIN_LIVE_TEST") != "1",
    reason="Set GARMIN_LIVE_TEST=1 to upload a live Garmin test workout.",
)
def test_live_upload_clearly_named_test_workout(tmp_path: Path) -> None:
    draft = {
        "name": "AI MCP TEST DO NOT USE",
        "sport": "running",
        "steps": [{"kind": "interval", "duration": "1min"}],
    }
    result = validate_workout_draft(
        draft,
        confirmation_store=ConfirmationStore(tmp_path / "confirmations"),
    )
    assert result["can_upload"] is True
    service = GarminConnectService()
    upload_result = service.upload_workout(result["garmin_payload"], "running")
    assert upload_result
