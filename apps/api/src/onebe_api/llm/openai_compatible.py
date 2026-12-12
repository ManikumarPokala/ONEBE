"""HTTP model client for vLLM (production) and Ollama (local development).

ADR 0005: one client in the backend talks to the self-hosted model server. ADR 0015: the same
client talks to a local Ollama, so agents never know which server is behind it.

- `openai` style: POST {base}/v1/chat/completions with `response_format` json_schema, which
  vLLM enforces with structured outputs, and `chat_template_kwargs.enable_thinking=false`,
  which switches Qwen3's thinking off in vLLM and llama.cpp server.
- `ollama` style: POST {base}/api/chat with `format` set to the schema (Ollama's constrained
  output) and `think: false`. Ollama's own OpenAI-compatible endpoint ignores
  `chat_template_kwargs`, so it cannot use the `openai` style (ADR 0015).

Every reply is validated against the schema (jsonschema, draft 2020-12). Invalid output is sent
back with the validation errors, up to `max_schema_retries` more times (ADR 0004), and then
`ModelOutputInvalidError` is raised. One call, all attempts included, never runs past
`call_deadline_seconds`: each attempt's timeouts are cut to the time left.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from types import TracebackType
from typing import Any, Self
from urllib.parse import quote

import httpx

from onebe_api.config import ModelApiStyle, Settings
from onebe_api.llm.errors import (
    AttemptFailure,
    ModelConfigurationError,
    ModelConnectionError,
    ModelError,
    ModelOutputInvalidError,
    ModelResponseError,
    ModelTimeoutError,
)
from onebe_api.llm.types import ModelResult, ModelTelemetry
from onebe_api.llm.validation import compile_schema, feedback_message, parse_and_validate

log = logging.getLogger(__name__)

MAX_STORED_RAW_TEXT = 4000
MAX_ERROR_BODY = 500
TRUNCATED = (
    "The reply was cut off at the token limit. Reply with a shorter document that still "
    "satisfies the schema."
)


@dataclass(frozen=True, slots=True)
class _Reply:
    text: str
    tokens_in: int
    tokens_out: int
    usage_reported: bool
    finish_reason: str | None
    model: str | None


def _count(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None


_DEFAULT_METADATA_IDENTITY_URL = (
    "http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/identity"
)


class OpenAICompatibleClient:
    """The production `ModelClient`. Thread-safe; close it (or use `with`) when done."""

    def __init__(
        self,
        *,
        base_url: str,
        model_id: str,
        api_style: ModelApiStyle = ModelApiStyle.OPENAI,
        timeout_seconds: float = 180.0,
        connect_timeout_seconds: float = 10.0,
        call_deadline_seconds: float = 600.0,
        max_schema_retries: int = 2,
        count_gpu_seconds: bool = False,
        context_tokens: int | None = None,
        gcp_id_token_audience: str | None = None,
        metadata_url: str = _DEFAULT_METADATA_IDENTITY_URL,
        transport: httpx.BaseTransport | None = None,
        clock: Callable[[], float] = time.perf_counter,
    ) -> None:
        if api_style is ModelApiStyle.FAKE:
            msg = "OpenAICompatibleClient cannot use the fake style; use FakeModelClient"
            raise ModelConfigurationError(msg)
        if not model_id.strip():
            msg = "a model ID is required"
            raise ModelConfigurationError(msg)
        if timeout_seconds <= 0 or connect_timeout_seconds <= 0 or call_deadline_seconds <= 0:
            msg = "timeouts and the call deadline must be positive"
            raise ModelConfigurationError(msg)
        if max_schema_retries < 0:
            msg = "max_schema_retries must be 0 or more"
            raise ModelConfigurationError(msg)
        self._base_url = base_url.rstrip("/")
        self._model_id = model_id
        self._api_style = api_style
        self._timeout_seconds = timeout_seconds
        self._connect_timeout_seconds = connect_timeout_seconds
        self._call_deadline_seconds = call_deadline_seconds
        self._max_attempts = max_schema_retries + 1
        self._count_gpu_seconds = count_gpu_seconds
        self._context_tokens = context_tokens
        cleaned_audience = (
            gcp_id_token_audience.strip().rstrip("/") if gcp_id_token_audience else ""
        )
        self._gcp_id_token_audience: str | None = cleaned_audience or None
        self._metadata_url = metadata_url
        self._clock = clock
        self._token_lock = threading.Lock()
        self._cached_id_token: str | None = None
        self._id_token_expires_at: float = 0.0
        self._http = httpx.Client(
            base_url=self._base_url,
            timeout=httpx.Timeout(timeout_seconds, connect=connect_timeout_seconds),
            transport=transport,
            headers={"Accept": "application/json"},
            follow_redirects=False,
        )

    @classmethod
    def from_settings(
        cls, settings: Settings, *, transport: httpx.BaseTransport | None = None
    ) -> OpenAICompatibleClient:
        if settings.model_base_url is None or settings.model_id is None:
            msg = "ONEBE_MODEL_BASE_URL and ONEBE_MODEL_ID must both be set to use a model server"
            raise ModelConfigurationError(msg)
        audience: str | None = None
        if settings.is_deployed and settings.model_base_url.startswith("https://"):
            audience = settings.model_base_url.rstrip("/")
        return cls(
            base_url=settings.model_base_url,
            model_id=settings.model_id,
            api_style=settings.model_api_style,
            timeout_seconds=settings.model_timeout_seconds,
            connect_timeout_seconds=settings.model_connect_timeout_seconds,
            call_deadline_seconds=settings.model_call_deadline_seconds,
            max_schema_retries=settings.model_schema_retries,
            count_gpu_seconds=settings.model_gpu_seconds_counted,
            context_tokens=settings.model_context_tokens,
            gcp_id_token_audience=audience,
            transport=transport,
        )

    @property
    def model_id(self) -> str:
        return self._model_id

    @property
    def api_style(self) -> ModelApiStyle:
        return self._api_style

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.close()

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
        if max_tokens < 1:
            msg = "max_tokens must be at least 1"
            raise ModelConfigurationError(msg)
        messages: list[dict[str, str]] = [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ]
        failures: list[AttemptFailure] = []
        tokens_in = tokens_out = 0
        usage_reported = True
        served_model = self._model_id
        started = self._clock()

        def telemetry(attempts: int) -> ModelTelemetry:
            wall = max(self._clock() - started, 0.0)
            return ModelTelemetry(
                model_id=served_model,
                api_style=self._api_style.value,
                tokens_in=tokens_in,
                tokens_out=tokens_out,
                wall_seconds=wall,
                gpu_seconds=wall if self._count_gpu_seconds else 0.0,
                attempts=attempts,
                usage_reported=usage_reported,
                gpu_seconds_basis="wall_clock" if self._count_gpu_seconds else "none",
            )

        for attempt in range(1, self._max_attempts + 1):
            remaining = self._call_deadline_seconds - (self._clock() - started)
            if remaining <= 0:
                msg = (
                    f"model call {schema_name} passed its overall deadline of "
                    f"{self._call_deadline_seconds:g} s before attempt {attempt}"
                )
                raise ModelTimeoutError(msg, telemetry=telemetry(len(failures)))
            timeout = httpx.Timeout(
                min(self._timeout_seconds, remaining),
                connect=min(self._connect_timeout_seconds, remaining),
            )
            try:
                reply = self._chat(messages, schema, schema_name, max_tokens, temperature, timeout)
            except ModelError as exc:
                exc.telemetry = telemetry(attempt)
                raise
            tokens_in += reply.tokens_in
            tokens_out += reply.tokens_out
            usage_reported = usage_reported and reply.usage_reported
            served_model = reply.model or served_model
            document, errors = parse_and_validate(validator, reply.text)
            if not errors:
                result = ModelResult(
                    document=document,
                    raw_text=reply.text,
                    model_id=served_model,
                    telemetry=telemetry(attempt),
                )
                log.info(
                    "model call %s ok: model=%s attempts=%d tokens_in=%d tokens_out=%d "
                    "wall_seconds=%.2f",
                    schema_name,
                    served_model,
                    attempt,
                    result.tokens_in,
                    result.tokens_out,
                    result.wall_seconds,
                )
                return result
            if reply.finish_reason == "length":
                errors = [TRUNCATED, *errors]
            failures.append(
                AttemptFailure(
                    attempt=attempt,
                    errors=tuple(errors),
                    raw_text=reply.text[:MAX_STORED_RAW_TEXT],
                    finish_reason=reply.finish_reason,
                )
            )
            log.warning(
                "model call %s attempt %d/%d produced invalid output: %s",
                schema_name,
                attempt,
                self._max_attempts,
                "; ".join(errors[:3]),
            )
            messages = [
                *messages,
                {"role": "assistant", "content": reply.text},
                {"role": "user", "content": feedback_message(errors)},
            ]

        final = telemetry(len(failures))
        msg = (
            f"model output for {schema_name} was still invalid after {len(failures)} attempts: "
            f"{'; '.join(failures[-1].errors[:3])}"
        )
        raise ModelOutputInvalidError(
            msg, schema_name=schema_name, failures=tuple(failures), telemetry=final
        )

    # --- transport -------------------------------------------------------------------------

    def _chat(
        self,
        messages: list[dict[str, str]],
        schema: dict[str, Any],
        schema_name: str,
        max_tokens: int,
        temperature: float,
        timeout: httpx.Timeout,
    ) -> _Reply:
        if self._api_style is ModelApiStyle.OLLAMA:
            options: dict[str, Any] = {"temperature": temperature, "num_predict": max_tokens}
            if self._context_tokens is not None:
                options["num_ctx"] = self._context_tokens
            body = self._post(
                timeout,
                "/api/chat",
                {
                    "model": self._model_id,
                    "messages": messages,
                    "stream": False,
                    "format": schema,
                    "think": False,
                    "options": options,
                },
            )
            return self._parse_ollama(body)
        body = self._post(
            timeout,
            "/v1/chat/completions",
            {
                "model": self._model_id,
                "messages": messages,
                "stream": False,
                "max_tokens": max_tokens,
                "temperature": temperature,
                "response_format": {
                    "type": "json_schema",
                    "json_schema": {"name": schema_name, "schema": schema, "strict": True},
                },
                "chat_template_kwargs": {"enable_thinking": False},
            },
        )
        return self._parse_openai(body)

    def _auth_headers(self) -> dict[str, str]:
        if not self._gcp_id_token_audience:
            return {}
        with self._token_lock:
            now = self._clock()
            if self._cached_id_token and now < self._id_token_expires_at:
                return {"Authorization": f"Bearer {self._cached_id_token}"}
            encoded_aud = quote(self._gcp_id_token_audience, safe="")
            url = f"{self._metadata_url}?audience={encoded_aud}&format=full"
            response = self._http.get(
                url,
                headers={"Metadata-Flavor": "Google"},
                timeout=self._connect_timeout_seconds,
            )
            try:
                response.raise_for_status()
            except httpx.HTTPStatusError as exc:
                msg = f"GCE metadata identity endpoint returned HTTP {exc.response.status_code}"
                raise ModelConnectionError(msg) from exc
            token = response.text.strip()
            if not token:
                msg = "GCE metadata identity endpoint returned an empty token"
                raise ModelConnectionError(msg)
            self._cached_id_token = token
            # Cloud Run identity tokens have a 60-minute lifetime; refresh after 45 minutes.
            self._id_token_expires_at = self._clock() + 2700.0
            return {"Authorization": f"Bearer {token}"}

    def _post(self, timeout: httpx.Timeout, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        try:
            headers = self._auth_headers()
            response = self._http.post(path, json=payload, headers=headers, timeout=timeout)
        except httpx.TimeoutException as exc:
            msg = (
                f"model server at {self._base_url} did not answer within "
                f"{timeout.read or self._timeout_seconds:g} s ({type(exc).__name__})"
            )
            raise ModelTimeoutError(msg) from exc
        except httpx.RequestError as exc:
            # Transport failures, undecodable bodies, redirect loops: all typed and retryable.
            msg = (
                f"request to the model server at {self._base_url} failed "
                f"({type(exc).__name__}): {exc}"
            )
            raise ModelConnectionError(msg) from exc
        if response.status_code >= 400:
            detail = response.text[:MAX_ERROR_BODY]
            msg = f"model server returned HTTP {response.status_code} for {path}: {detail}"
            retryable = response.status_code == 429 or response.status_code >= 500
            raise ModelResponseError(msg, status_code=response.status_code, retryable=retryable)
        try:
            body = response.json()
        except ValueError as exc:
            msg = f"model server returned a body that is not JSON for {path}"
            raise ModelResponseError(msg, status_code=response.status_code) from exc
        if not isinstance(body, dict):
            msg = f"model server returned a JSON {type(body).__name__}, not an object, for {path}"
            raise ModelResponseError(msg, status_code=response.status_code)
        return body

    @staticmethod
    def _parse_openai(body: dict[str, Any]) -> _Reply:
        choices = body.get("choices")
        if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
            msg = "chat completion has no choices"
            raise ModelResponseError(msg)
        choice = choices[0]
        message = choice.get("message")
        if not isinstance(message, dict):
            msg = "chat completion choice has no message"
            raise ModelResponseError(msg)
        # Reasoning returned in a separate field (reasoning_content / reasoning) is ignored.
        content = message.get("content")
        raw_usage = body.get("usage")
        usage: dict[str, Any] = raw_usage if isinstance(raw_usage, dict) else {}
        tokens_in = _count(usage.get("prompt_tokens"))
        tokens_out = _count(usage.get("completion_tokens"))
        finish = choice.get("finish_reason")
        model = body.get("model")
        return _Reply(
            text=content if isinstance(content, str) else "",
            tokens_in=tokens_in or 0,
            tokens_out=tokens_out or 0,
            usage_reported=tokens_in is not None and tokens_out is not None,
            finish_reason=finish if isinstance(finish, str) else None,
            model=model if isinstance(model, str) and model.strip() else None,
        )

    @staticmethod
    def _parse_ollama(body: dict[str, Any]) -> _Reply:
        message = body.get("message")
        if not isinstance(message, dict):
            msg = "Ollama chat response has no message"
            raise ModelResponseError(msg)
        content = message.get("content")
        tokens_in = _count(body.get("prompt_eval_count"))
        tokens_out = _count(body.get("eval_count"))
        finish = body.get("done_reason")
        model = body.get("model")
        return _Reply(
            text=content if isinstance(content, str) else "",
            tokens_in=tokens_in or 0,
            tokens_out=tokens_out or 0,
            usage_reported=tokens_in is not None and tokens_out is not None,
            finish_reason=finish if isinstance(finish, str) else None,
            model=model if isinstance(model, str) and model.strip() else None,
        )
