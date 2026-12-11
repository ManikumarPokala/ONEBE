"""The shared model client used by every runtime agent (ADR 0004, ADR 0005, ADR 0015).

Agents depend on the `ModelClient` protocol only. `build_model_client(settings)` returns the
HTTP client for vLLM or Ollama, or the deterministic fake, from the ONEBE_MODEL_* settings.
"""

from __future__ import annotations

from onebe_api.config import ModelApiStyle, Settings
from onebe_api.llm.errors import (
    AttemptFailure,
    ModelConfigurationError,
    ModelConnectionError,
    ModelError,
    ModelOutputInvalidError,
    ModelResponseError,
    ModelSchemaError,
    ModelTimeoutError,
    ModelUnavailableError,
)
from onebe_api.llm.fake import FakeCall, FakeModelClient, FakeResponder
from onebe_api.llm.openai_compatible import OpenAICompatibleClient
from onebe_api.llm.types import ModelClient, ModelResult, ModelTelemetry


def build_model_client(settings: Settings) -> ModelClient:
    """The one model client for this process, from settings (one shared endpoint, E06-S03)."""
    if settings.model_api_style is ModelApiStyle.FAKE:
        return FakeModelClient()
    return OpenAICompatibleClient.from_settings(settings)


__all__ = [
    "AttemptFailure",
    "FakeCall",
    "FakeModelClient",
    "FakeResponder",
    "ModelClient",
    "ModelConfigurationError",
    "ModelConnectionError",
    "ModelError",
    "ModelOutputInvalidError",
    "ModelResponseError",
    "ModelResult",
    "ModelSchemaError",
    "ModelTelemetry",
    "ModelTimeoutError",
    "ModelUnavailableError",
    "OpenAICompatibleClient",
    "build_model_client",
]
