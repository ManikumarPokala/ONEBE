"""Typed errors raised by the model clients.

`retryable` tells the workflow engine whether a later attempt of the same step may succeed
(ADR 0004 retries steps with backoff). Output that stayed invalid after the client's own
feedback retries is not retryable: the step fails visibly.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from onebe_api.llm.types import ModelTelemetry


class ModelError(Exception):
    """Base class. `telemetry` holds what the call consumed before it failed, when known."""

    retryable: bool = False

    def __init__(self, message: str, *, telemetry: ModelTelemetry | None = None) -> None:
        super().__init__(message)
        self.telemetry = telemetry


class ModelConfigurationError(ModelError):
    """The client is not configured (missing URL or model ID, or an unusable style)."""


class ModelSchemaError(ModelError):
    """The caller's JSON Schema or schema name cannot be used. A programming error."""


class ModelUnavailableError(ModelError):
    """The model server could not be reached or did not answer in time."""

    retryable = True


class ModelConnectionError(ModelUnavailableError):
    """Connecting to, or talking to, the model server failed at the transport level."""


class ModelTimeoutError(ModelUnavailableError):
    """The model server did not answer within the configured timeout."""


class ModelResponseError(ModelError):
    """The server answered with an HTTP error or a body that is not a chat completion."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        retryable: bool = False,
        telemetry: ModelTelemetry | None = None,
    ) -> None:
        super().__init__(message, telemetry=telemetry)
        self.status_code = status_code
        self.retryable = retryable


@dataclass(frozen=True, slots=True)
class AttemptFailure:
    """One attempt whose output was not a schema-valid document."""

    attempt: int
    errors: tuple[str, ...]
    raw_text: str
    finish_reason: str | None


class ModelOutputInvalidError(ModelError):
    """The model's output stayed invalid after every allowed attempt."""

    def __init__(
        self,
        message: str,
        *,
        schema_name: str,
        failures: tuple[AttemptFailure, ...],
        telemetry: ModelTelemetry | None = None,
    ) -> None:
        super().__init__(message, telemetry=telemetry)
        self.schema_name = schema_name
        self.failures = failures

    @property
    def attempts(self) -> int:
        return len(self.failures)
