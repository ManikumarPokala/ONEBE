"""A deterministic in-process `ModelClient` for tests, CI and model-free local runs.

It never touches the network. Each schema name maps to a canned document or to a callback that
builds one from the call. Every document is validated against the call's schema exactly as the
real client does, and every call is recorded so tests can assert on prompts.
"""

from __future__ import annotations

import copy
import json
import math
import threading
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from onebe_api.llm.errors import AttemptFailure, ModelConfigurationError, ModelOutputInvalidError
from onebe_api.llm.types import ModelResult, ModelTelemetry
from onebe_api.llm.validation import compile_schema, parse_and_validate

FAKE_MODEL_ID = "fake-model"


@dataclass(frozen=True, slots=True)
class FakeCall:
    """One recorded `generate_json` call. `index` counts earlier calls with the same schema name."""

    system: str
    user: str
    schema: dict[str, Any]
    schema_name: str
    max_tokens: int
    temperature: float
    index: int


FakeResponder = Callable[[FakeCall], Any]


def _tokens(text: str) -> int:
    """A deterministic stand-in for a tokenizer: about four characters per token."""
    return math.ceil(len(text) / 4)


class FakeModelClient:
    """Returns canned or callback documents. Responses are values or `FakeCall -> document`."""

    def __init__(
        self,
        responses: Mapping[str, Any] | None = None,
        *,
        default: FakeResponder | None = None,
        model_id: str = FAKE_MODEL_ID,
    ) -> None:
        self._responses: dict[str, Any] = dict(responses or {})
        self._default = default
        self._model_id = model_id
        self._lock = threading.Lock()
        self.calls: list[FakeCall] = []

    @property
    def model_id(self) -> str:
        return self._model_id

    def respond(self, schema_name: str, response: Any) -> None:
        """Register (or replace) the document or callback for a schema name."""
        with self._lock:
            self._responses[schema_name] = response

    def calls_for(self, schema_name: str) -> list[FakeCall]:
        with self._lock:
            return [call for call in self.calls if call.schema_name == schema_name]

    def generate_json(
        self,
        *,
        system: str,
        user: str,
        schema: dict[str, Any],
        schema_name: str,
        max_tokens: int,
        temperature: float,
    ) -> ModelResult:
        validator = compile_schema(schema, schema_name)
        with self._lock:
            index = sum(1 for call in self.calls if call.schema_name == schema_name)
            call = FakeCall(
                system=system,
                user=user,
                schema=copy.deepcopy(schema),
                schema_name=schema_name,
                max_tokens=max_tokens,
                temperature=temperature,
                index=index,
            )
            self.calls.append(call)
            response = self._responses.get(schema_name, self._default)
        if response is None:
            msg = f"FakeModelClient has no response for schema {schema_name!r}"
            raise ModelConfigurationError(msg)
        document = response(call) if callable(response) else copy.deepcopy(response)
        raw_text = json.dumps(document, ensure_ascii=False, sort_keys=True)
        telemetry = ModelTelemetry(
            model_id=self._model_id,
            api_style="fake",
            tokens_in=_tokens(system) + _tokens(user),
            tokens_out=_tokens(raw_text),
            wall_seconds=0.0,
            gpu_seconds=0.0,
            attempts=1,
        )
        parsed, errors = parse_and_validate(validator, raw_text)
        if errors:
            failure = AttemptFailure(
                attempt=1, errors=tuple(errors), raw_text=raw_text, finish_reason="stop"
            )
            msg = f"fake output for {schema_name} is invalid: {'; '.join(errors[:3])}"
            raise ModelOutputInvalidError(
                msg, schema_name=schema_name, failures=(failure,), telemetry=telemetry
            )
        return ModelResult(
            document=parsed, raw_text=raw_text, model_id=self._model_id, telemetry=telemetry
        )
