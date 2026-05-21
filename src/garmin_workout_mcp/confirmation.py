from __future__ import annotations

import hashlib
import json
import os
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Callable


CONFIRMATION_TTL = timedelta(minutes=30)


@dataclass(frozen=True)
class ConfirmationRecord:
    confirmation_id: str
    created_at: datetime
    expires_at: datetime
    payload_hash: str
    payload: dict[str, Any]
    sport: str
    preview: str
    warnings: list[str]
    upload_strategy: str


class ConfirmationError(ValueError):
    pass


class ConfirmationStore:
    def __init__(
        self,
        root: Path | None = None,
        *,
        now: Callable[[], datetime] | None = None,
    ) -> None:
        self.root = root or default_cache_dir() / "confirmations"
        self.now = now or (lambda: datetime.now(UTC))

    def create(
        self,
        *,
        payload: dict[str, Any],
        sport: str,
        preview: str,
        warnings: list[str],
        upload_strategy: str,
    ) -> ConfirmationRecord:
        self.root.mkdir(parents=True, exist_ok=True)
        confirmation_id = secrets.token_urlsafe(9)
        created_at = self.now()
        expires_at = created_at + CONFIRMATION_TTL
        record = ConfirmationRecord(
            confirmation_id=confirmation_id,
            created_at=created_at,
            expires_at=expires_at,
            payload_hash=_payload_hash(payload),
            payload=payload,
            sport=sport,
            preview=preview,
            warnings=warnings,
            upload_strategy=upload_strategy,
        )
        self._path(confirmation_id).write_text(
            json.dumps(_record_to_json(record), indent=2, sort_keys=True),
            encoding="utf-8",
        )
        return record

    def load(self, confirmation_id: str) -> ConfirmationRecord:
        if not confirmation_id or "/" in confirmation_id or "\\" in confirmation_id:
            raise ConfirmationError("Invalid confirmation_id.")
        path = self._path(confirmation_id)
        if not path.exists():
            raise ConfirmationError("Unknown confirmation_id. Validate the workout again.")
        data = json.loads(path.read_text(encoding="utf-8"))
        record = _record_from_json(data)
        if record.expires_at <= self.now():
            path.unlink(missing_ok=True)
            raise ConfirmationError("confirmation_id expired. Validate the workout again.")
        if _payload_hash(record.payload) != record.payload_hash:
            raise ConfirmationError("Stored confirmation payload hash does not match.")
        return record

    def delete(self, confirmation_id: str) -> None:
        self._path(confirmation_id).unlink(missing_ok=True)

    def _path(self, confirmation_id: str) -> Path:
        return self.root / f"{confirmation_id}.json"


def default_cache_dir() -> Path:
    override = os.getenv("GARMIN_WORKOUT_MCP_CACHE_DIR")
    if override:
        return Path(override).expanduser()
    return Path.home() / ".cache" / "garmin-workout-mcp"


def _payload_hash(payload: dict[str, Any]) -> str:
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _record_to_json(record: ConfirmationRecord) -> dict[str, Any]:
    return {
        "confirmation_id": record.confirmation_id,
        "created_at": record.created_at.isoformat(),
        "expires_at": record.expires_at.isoformat(),
        "payload_hash": record.payload_hash,
        "payload": record.payload,
        "sport": record.sport,
        "preview": record.preview,
        "warnings": record.warnings,
        "upload_strategy": record.upload_strategy,
    }


def _record_from_json(data: dict[str, Any]) -> ConfirmationRecord:
    return ConfirmationRecord(
        confirmation_id=data["confirmation_id"],
        created_at=datetime.fromisoformat(data["created_at"]),
        expires_at=datetime.fromisoformat(data["expires_at"]),
        payload_hash=data["payload_hash"],
        payload=data["payload"],
        sport=data["sport"],
        preview=data["preview"],
        warnings=list(data["warnings"]),
        upload_strategy=data["upload_strategy"],
    )
