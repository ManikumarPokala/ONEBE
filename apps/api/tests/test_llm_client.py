"""OpenAICompatibleClient against httpx.MockTransport: vLLM (openai style) and Ollama styles."""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator
from typing import Any

import httpx
import pytest

from onebe_api.config import AuthMode, Environment, ModelApiStyle, Settings
from onebe_api.llm import (
    FakeModelClient,
    ModelClient,
    ModelConfigurationError,
    ModelConnectionError,
    ModelOutputInvalidError,
    ModelResponseError,
    ModelSchemaError,
    ModelTimeoutError,
    OpenAICompatibleClient,
    build_model_client,
)
from onebe_api.llm.validation import strip_reasoning

SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["title", "minutes"],
    "properties": {
        "title": {"type": "string", "minLength": 3},
        "minutes": {"type": "integer", "minimum": 1, "maximum": 60},
    },
}
VALID = {"title": "Crossfire basics", "minutes": 12}

Handler = Callable[[httpx.Request], httpx.Response]


def openai_reply(
    content: str | None,
    *,
    prompt_tokens: int | None = 40,
    completion_tokens: int | None = 12,
    finish_reason: str = "stop",
    model: str = "served-model",
) -> httpx.Response:
    body: dict[str, Any] = {
        "id": "chatcmpl-1",
        "object": "chat.completion",
        "model": model,
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": content},
                "finish_reason": finish_reason,
            }
        ],
    }
    if prompt_tokens is not None and completion_tokens is not None:
        body["usage"] = {
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": prompt_tokens + completion_tokens,
        }
    return httpx.Response(200, json=body)


def ollama_reply(content: str, *, done_reason: str = "stop") -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "model": "qwen3:8b",
            "message": {"role": "assistant", "content": content},
            "done": True,
            "done_reason": done_reason,
            "prompt_eval_count": 30,
            "eval_count": 9,
        },
    )


class Recorder:
    """A MockTransport handler that replays scripted responses and keeps the request bodies."""

    def __init__(self, *responses: httpx.Response | Exception) -> None:
        self._responses: Iterator[httpx.Response | Exception] = iter(responses)
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        nxt = next(self._responses)
        if isinstance(nxt, Exception):
            raise nxt
        return nxt

    def body(self, index: int) -> dict[str, Any]:
        parsed: dict[str, Any] = json.loads(self.requests[index].content)
        return parsed


class Ticker:
    """A fake clock that advances 1.5 s each time it is read.

    The client reads it once at the start, once before each attempt (deadline check) and once
    for the telemetry, so one attempt measures 3.0 s and two attempts 4.5 s.
    """

    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        self.now += 1.5
        return self.now


def make_client(
    handler: Handler,
    *,
    style: ModelApiStyle = ModelApiStyle.OPENAI,
    retries: int = 2,
    count_gpu_seconds: bool = False,
    deadline: float = 600.0,
) -> OpenAICompatibleClient:
    return OpenAICompatibleClient(
        base_url="http://model.test/",
        model_id="qwen3:8b",
        api_style=style,
        max_schema_retries=retries,
        count_gpu_seconds=count_gpu_seconds,
        call_deadline_seconds=deadline,
        transport=httpx.MockTransport(handler),
        clock=Ticker(),
    )


def generate(client: ModelClient, **overrides: Any) -> Any:
    kwargs: dict[str, Any] = {
        "system": "You write lesson metadata.",
        "user": "Title and length for a lesson on crossfires.",
        "schema": SCHEMA,
        "schema_name": "lesson_meta",
        "max_tokens": 256,
        "temperature": 0.2,
    }
    kwargs.update(overrides)
    return client.generate_json(**kwargs)


def test_openai_style_success_sends_structured_output_request() -> None:
    recorder = Recorder(openai_reply(json.dumps(VALID)))
    with make_client(recorder) as client:
        assert isinstance(client, ModelClient)
        result = generate(client)

    assert result.document == VALID
    assert result.raw_text == json.dumps(VALID)
    assert result.model_id == "served-model"
    assert (result.tokens_in, result.tokens_out, result.attempts) == (40, 12, 1)
    assert result.wall_seconds == pytest.approx(3.0)
    assert result.gpu_seconds == 0.0

    request = recorder.requests[0]
    assert request.method == "POST"
    assert str(request.url) == "http://model.test/v1/chat/completions"
    body = recorder.body(0)
    assert body["model"] == "qwen3:8b"
    assert body["stream"] is False
    assert body["max_tokens"] == 256
    assert body["temperature"] == 0.2
    assert body["response_format"] == {
        "type": "json_schema",
        "json_schema": {"name": "lesson_meta", "schema": SCHEMA, "strict": True},
    }
    assert body["chat_template_kwargs"] == {"enable_thinking": False}
    assert [m["role"] for m in body["messages"]] == ["system", "user"]


def test_ollama_style_uses_native_chat_with_format_and_thinking_off() -> None:
    recorder = Recorder(ollama_reply(json.dumps(VALID)))
    client = make_client(recorder, style=ModelApiStyle.OLLAMA)
    result = generate(client)
    client.close()

    assert result.document == VALID
    assert (result.tokens_in, result.tokens_out) == (30, 9)
    assert result.model_id == "qwen3:8b"
    assert str(recorder.requests[0].url) == "http://model.test/api/chat"
    body = recorder.body(0)
    assert body["format"] == SCHEMA
    assert body["think"] is False
    assert body["stream"] is False
    assert body["options"] == {"temperature": 0.2, "num_predict": 256}
    assert client.api_style is ModelApiStyle.OLLAMA


def test_invalid_then_valid_retries_with_validation_feedback() -> None:
    invalid = json.dumps({"title": "ok", "minutes": 120})
    recorder = Recorder(
        openai_reply(invalid, prompt_tokens=40, completion_tokens=10),
        openai_reply(json.dumps(VALID), prompt_tokens=90, completion_tokens=12),
    )
    result = generate(make_client(recorder))

    assert result.document == VALID
    assert result.attempts == 2
    assert (result.tokens_in, result.tokens_out) == (130, 22)
    assert result.wall_seconds == pytest.approx(4.5)

    retry = recorder.body(1)["messages"]
    assert [m["role"] for m in retry] == ["system", "user", "assistant", "user"]
    assert retry[2]["content"] == invalid
    feedback = retry[3]["content"]
    assert "$.minutes: 120 is greater than the maximum of 60" in feedback
    assert "$.title: 'ok' is too short" in feedback


def test_retry_exhaustion_raises_typed_error_with_every_attempt() -> None:
    recorder = Recorder(
        openai_reply("not json at all"),
        openai_reply(json.dumps({"title": "Crossfire"})),
        openai_reply('{"title": "Crossfire", "minutes": 5', finish_reason="length"),
    )
    with pytest.raises(ModelOutputInvalidError) as caught:
        generate(make_client(recorder, retries=2))

    error = caught.value
    assert error.schema_name == "lesson_meta"
    assert error.attempts == 3
    assert error.retryable is False
    assert "not valid JSON" in error.failures[0].errors[0]
    assert error.failures[1].errors == ("$: 'minutes' is a required property",)
    assert error.failures[2].finish_reason == "length"
    assert "cut off at the token limit" in error.failures[2].errors[0]
    assert error.telemetry is not None
    assert error.telemetry.attempts == 3
    assert error.telemetry.tokens_in == 120
    assert len(recorder.requests) == 3


def test_zero_retries_means_a_single_attempt() -> None:
    recorder = Recorder(openai_reply("[]"))
    with pytest.raises(ModelOutputInvalidError) as caught:
        generate(make_client(recorder, retries=0))
    assert caught.value.attempts == 1
    assert "$: [] is not of type 'object'" in caught.value.failures[0].errors[0]


def test_timeout_raises_typed_retryable_error() -> None:
    recorder = Recorder(httpx.ReadTimeout("timed out"))
    with pytest.raises(ModelTimeoutError) as caught:
        generate(make_client(recorder))
    assert caught.value.retryable is True
    assert "did not answer within 180 s" in str(caught.value)
    assert caught.value.telemetry is not None
    assert caught.value.telemetry.attempts == 1


def test_timeout_on_a_retry_keeps_the_tokens_already_spent() -> None:
    recorder = Recorder(openai_reply("{}"), httpx.ConnectTimeout("slow"))
    with pytest.raises(ModelTimeoutError) as caught:
        generate(make_client(recorder))
    assert caught.value.telemetry is not None
    assert caught.value.telemetry.attempts == 2
    assert caught.value.telemetry.tokens_in == 40


def test_connection_failure_raises_typed_retryable_error() -> None:
    recorder = Recorder(httpx.ConnectError("connection refused"))
    with pytest.raises(ModelConnectionError) as caught:
        generate(make_client(recorder))
    assert caught.value.retryable is True
    assert "request to the model server at http://model.test failed (ConnectError)" in str(
        caught.value
    )


@pytest.mark.parametrize(
    "error",
    [
        httpx.DecodingError("bad gzip body"),
        httpx.TooManyRedirects("redirect loop"),
        httpx.RemoteProtocolError("server disconnected"),
    ],
)
def test_other_request_errors_are_typed_with_telemetry(error: httpx.RequestError) -> None:
    with pytest.raises(ModelConnectionError) as caught:
        generate(make_client(Recorder(error)))
    assert caught.value.retryable is True
    assert type(error).__name__ in str(caught.value)
    assert caught.value.telemetry is not None
    assert caught.value.telemetry.attempts == 1


def test_overall_deadline_caps_attempt_timeouts_and_stops_retries() -> None:
    recorder = Recorder(openai_reply("{}"), openai_reply(json.dumps(VALID)))
    with pytest.raises(ModelTimeoutError, match="overall deadline of 2 s before attempt 2") as c:
        generate(make_client(recorder, deadline=2.0))
    # Attempt 1 started 1.5 s in, so its timeouts were cut to the 0.5 s left.
    timeouts = recorder.requests[0].extensions["timeout"]
    assert timeouts["read"] == timeouts["connect"] == pytest.approx(0.5)
    assert len(recorder.requests) == 1
    assert c.value.retryable is True
    assert c.value.telemetry is not None
    assert c.value.telemetry.attempts == 1
    assert c.value.telemetry.tokens_in == 40


def test_attempt_timeout_is_the_configured_one_when_the_deadline_is_far() -> None:
    recorder = Recorder(openai_reply(json.dumps(VALID)))
    generate(make_client(recorder))
    timeouts = recorder.requests[0].extensions["timeout"]
    assert (timeouts["read"], timeouts["connect"]) == (180.0, 10.0)


@pytest.mark.parametrize(
    ("status", "retryable"), [(400, False), (404, False), (429, True), (500, True), (503, True)]
)
def test_http_errors_raise_response_error(status: int, retryable: bool) -> None:
    recorder = Recorder(httpx.Response(status, json={"error": "model 'x' not found"}))
    with pytest.raises(ModelResponseError) as caught:
        generate(make_client(recorder))
    assert caught.value.status_code == status
    assert caught.value.retryable is retryable
    assert "not found" in str(caught.value)


@pytest.mark.parametrize(
    ("response", "message"),
    [
        (httpx.Response(200, text="<html>proxy</html>"), "not JSON"),
        (httpx.Response(200, json=[1, 2]), "not an object"),
        (httpx.Response(200, json={"choices": []}), "no choices"),
        (httpx.Response(200, json={"choices": [{"finish_reason": "stop"}]}), "no message"),
    ],
)
def test_malformed_openai_envelopes_raise_response_error(
    response: httpx.Response, message: str
) -> None:
    with pytest.raises(ModelResponseError, match=message):
        generate(make_client(Recorder(response)))


def test_malformed_ollama_envelope_raises_response_error() -> None:
    recorder = Recorder(httpx.Response(200, json={"done": True}))
    with pytest.raises(ModelResponseError, match="no message"):
        generate(make_client(recorder, style=ModelApiStyle.OLLAMA))


def test_thinking_block_in_content_is_stripped() -> None:
    content = "<think>\nThe user wants a title. Maybe {draft}.\n</think>\n\n" + json.dumps(VALID)
    result = generate(make_client(Recorder(openai_reply(content))))
    assert result.document == VALID
    assert result.raw_text == content


def test_reasoning_field_is_ignored_and_empty_content_is_invalid() -> None:
    thinking_only = httpx.Response(
        200,
        json={
            "choices": [
                {
                    "message": {"role": "assistant", "content": "", "reasoning": "Okay, ..."},
                    "finish_reason": "length",
                }
            ],
            "usage": {"prompt_tokens": 20, "completion_tokens": 256},
        },
    )
    with pytest.raises(ModelOutputInvalidError) as caught:
        generate(make_client(Recorder(thinking_only), retries=0))
    errors = caught.value.failures[0].errors
    assert "cut off at the token limit" in errors[0]
    assert errors[1] == "The reply contained no JSON document."


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ('<think>plan</think>{"a": 1}', '{"a": 1}'),
        ('<THINK>plan</THINK>\n{"a": 1}', '{"a": 1}'),
        ('stray reasoning</think>{"a": 1}', '{"a": 1}'),
        ('<think>never closed {"a": 1}', ""),
        ('```json\n{"a": 1}\n```', '{"a": 1}'),
        ('<think></think>\n```\n{"a": 1}\n```', '{"a": 1}'),
        ('  {"a": 1}  ', '{"a": 1}'),
        ('<think>a</think><think>b</think>{"a": 1}', '{"a": 1}'),
        ('{"note": "use <think> tags"}', '{"note": "use <think> tags"}'),
        ('{"note": "a</think>b"}', '{"note": "a</think>b"}'),
        ('[{"t": "<think>x</think>"}]', '[{"t": "<think>x</think>"}]'),
    ],
)
def test_strip_reasoning(text: str, expected: str) -> None:
    assert strip_reasoning(text) == expected


def test_usage_missing_is_reported_as_zero_and_flagged() -> None:
    reply = openai_reply(json.dumps(VALID), prompt_tokens=None, completion_tokens=None)
    result = generate(make_client(Recorder(reply)))
    assert (result.tokens_in, result.tokens_out) == (0, 0)
    assert result.telemetry.usage_reported is False


def test_usage_with_bad_values_is_not_trusted() -> None:
    reply = httpx.Response(
        200,
        json={
            "choices": [{"message": {"content": json.dumps(VALID)}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": -3, "completion_tokens": True},
        },
    )
    result = generate(make_client(Recorder(reply)))
    assert (result.tokens_in, result.tokens_out) == (0, 0)
    assert result.telemetry.usage_reported is False
    assert result.model_id == "qwen3:8b"  # no model in the reply: the configured one


def test_telemetry_shapes_for_run_steps() -> None:
    result = generate(
        make_client(Recorder(openai_reply(json.dumps(VALID))), count_gpu_seconds=True)
    )
    telemetry = result.telemetry
    assert telemetry.gpu_seconds == telemetry.wall_seconds == pytest.approx(3.0)
    assert telemetry.as_run_telemetry() == {
        "tokens_in": 40,
        "tokens_out": 12,
        "gpu_seconds": 3.0,
        "wall_seconds": 3.0,
    }
    assert telemetry.as_step_telemetry() == {
        "tokens_in": 40,
        "tokens_out": 12,
        "gpu_seconds": 3.0,
        "wall_seconds": 3.0,
        "model_id": "served-model",
        "api_style": "openai",
        "attempts": 1,
        "usage_reported": True,
        "gpu_seconds_basis": "wall_clock",
    }
    local = generate(make_client(Recorder(openai_reply(json.dumps(VALID))))).telemetry
    assert local.gpu_seconds == 0.0
    assert local.gpu_seconds_basis == "none"


def test_nan_is_rejected_as_invalid_json() -> None:
    reply = openai_reply('{"title": "Crossfire", "minutes": NaN}')
    with pytest.raises(ModelOutputInvalidError) as caught:
        generate(make_client(Recorder(reply), retries=0))
    assert "NaN is not valid JSON" in caught.value.failures[0].errors[0]


def test_many_errors_are_capped_in_feedback() -> None:
    schema = {
        "type": "object",
        "properties": {f"k{i}": {"type": "integer"} for i in range(30)},
        "required": [f"k{i}" for i in range(30)],
    }
    with pytest.raises(ModelOutputInvalidError) as caught:
        generate(make_client(Recorder(openai_reply("{}")), retries=0), schema=schema)
    errors = caught.value.failures[0].errors
    assert len(errors) == 21
    assert errors[-1] == "... and 10 more errors."


@pytest.mark.parametrize(
    ("schema", "name", "message"),
    [
        (SCHEMA, "has space", "schema_name"),
        ({"$ref": "common.schema.json#/$defs/id"}, "x", "self-contained"),
        ({"type": "nonsense"}, "x", "not a valid 2020-12 JSON Schema"),
    ],
)
def test_unusable_schemas_are_rejected_before_any_request(
    schema: dict[str, Any], name: str, message: str
) -> None:
    recorder = Recorder()
    with pytest.raises(ModelSchemaError, match=message):
        generate(make_client(recorder), schema=schema, schema_name=name)
    assert recorder.requests == []


def test_local_refs_are_allowed() -> None:
    schema = {
        "$defs": {"mins": {"type": "integer", "minimum": 1}},
        "type": "object",
        "properties": {"minutes": {"$ref": "#/$defs/mins"}},
        "required": ["minutes"],
    }
    result = generate(make_client(Recorder(openai_reply('{"minutes": 3}'))), schema=schema)
    assert result.document == {"minutes": 3}


def test_constructor_and_call_guards() -> None:
    transport = httpx.MockTransport(Recorder())
    with pytest.raises(ModelConfigurationError, match="fake style"):
        OpenAICompatibleClient(base_url="http://x", model_id="m", api_style=ModelApiStyle.FAKE)
    with pytest.raises(ModelConfigurationError, match="model ID"):
        OpenAICompatibleClient(base_url="http://x", model_id=" ", transport=transport)
    with pytest.raises(ModelConfigurationError, match="deadline must be positive"):
        OpenAICompatibleClient(
            base_url="http://x", model_id="m", call_deadline_seconds=0, transport=transport
        )
    with pytest.raises(ModelConfigurationError, match="max_schema_retries"):
        OpenAICompatibleClient(
            base_url="http://x", model_id="m", max_schema_retries=-1, transport=transport
        )
    client = OpenAICompatibleClient(base_url="http://x", model_id="m", transport=transport)
    with pytest.raises(ModelConfigurationError, match="max_tokens"):
        generate(client, max_tokens=0)


def settings(**overrides: Any) -> Settings:
    values: dict[str, Any] = {"env": Environment.TEST, "auth_mode": AuthMode.DEV}
    values.update(overrides)
    return Settings(_env_file=None, **values)


def test_from_settings_applies_every_model_setting() -> None:
    recorder = Recorder(httpx.ReadTimeout("slow"))
    configured = settings(
        model_base_url="http://127.0.0.1:11434",
        model_id="qwen3:8b",
        model_api_style="ollama",
        model_timeout_seconds=7.5,
        model_schema_retries=0,
        model_count_gpu_seconds=True,
        model_context_tokens=8192,
        model_call_deadline_seconds=20,
    )
    client = OpenAICompatibleClient.from_settings(
        configured, transport=httpx.MockTransport(recorder)
    )
    assert client.model_id == "qwen3:8b"
    assert client.api_style is ModelApiStyle.OLLAMA
    with pytest.raises(ModelTimeoutError, match=r"within 7\.5 s"):
        generate(client)
    assert str(recorder.requests[0].url) == "http://127.0.0.1:11434/api/chat"
    assert recorder.body(0)["options"]["num_ctx"] == 8192


def test_build_model_client_requires_explicit_endpoint_and_model() -> None:
    with pytest.raises(ModelConfigurationError, match="ONEBE_MODEL_BASE_URL and ONEBE_MODEL_ID"):
        build_model_client(settings())
    with pytest.raises(ModelConfigurationError):
        build_model_client(settings(model_base_url="http://127.0.0.1:8001"))
    built = build_model_client(settings(model_base_url="http://127.0.0.1:8001", model_id="m"))
    assert isinstance(built, OpenAICompatibleClient)
    built.close()
    assert isinstance(build_model_client(settings(model_api_style="fake")), FakeModelClient)
