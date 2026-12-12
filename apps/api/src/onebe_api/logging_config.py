"""Structured logging configuration for local and Cloud Run environments."""

from __future__ import annotations

import json
import logging
import sys
from datetime import UTC, datetime
from typing import Any

_RESERVED_RECORD_KEYS = frozenset(logging.makeLogRecord({}).__dict__.keys()) | {
    "message",
    "asctime",
}
_SENSITIVE_FRAGMENTS = (
    "secret",
    "token",
    "password",
    "authorization",
    "cookie",
    "api_key",
    "private_key",
    "access_key",
)


def _safe_extra_fields(record: logging.LogRecord) -> dict[str, Any]:
    extras: dict[str, Any] = {}
    for key, value in record.__dict__.items():
        if key in _RESERVED_RECORD_KEYS or key.startswith("_"):
            continue
        lower = key.lower()
        if any(frag in lower for frag in _SENSITIVE_FRAGMENTS):
            continue
        if isinstance(value, (str, int, float, bool)) or value is None:
            extras[key] = value
        else:
            extras[key] = str(value)
    return extras


class CloudJsonFormatter(logging.Formatter):
    """Emit single-line JSON log entries compatible with Google Cloud Logging."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=UTC)
            .isoformat()
            .replace("+00:00", "Z"),
            "severity": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        payload.update(_safe_extra_fields(record))
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, separators=(",", ":"), default=str)


class _ManagedStreamHandler(logging.StreamHandler):  # type: ignore[type-arg]
    """Stream handler owned by configure_logging so repeated setup stays idempotent."""


def configure_logging(level: str, *, json_format: bool) -> None:
    """Configure root stdout logging without removing external capture handlers (e.g. pytest)."""
    root = logging.getLogger()
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    root.setLevel(numeric_level)

    for handler in list(root.handlers):
        if isinstance(handler, _ManagedStreamHandler):
            root.removeHandler(handler)

    handler = _ManagedStreamHandler(sys.stdout)
    handler.setLevel(numeric_level)
    if json_format:
        handler.setFormatter(CloudJsonFormatter())
    else:
        handler.setFormatter(logging.Formatter("%(levelname)s:%(name)s:%(message)s"))
    root.addHandler(handler)
