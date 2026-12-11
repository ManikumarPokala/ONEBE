"""FakeModelClient behaviour and the ONEBE_MODEL_* settings."""

from __future__ import annotations

import json
import threading
from typing import Any

import httpx
import pytest
from pydantic import ValidationError

from onebe_api.config import AuthMode, Environment, ModelApiStyle, Settings
from onebe_api.llm import (
    FakeCall,
    FakeModelClient,
    ModelClient,
    ModelConfigurationError,
    ModelOutputInvalidError,
    ModelSchemaError,
    OpenAICompatibleClient,
)

QUIZ: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["question", "options", "answer_index"],
    "properties": {
        "question": {"type": "string", "minLength": 5},
        "options": {"type": "array", "minItems": 2, "items": {"type": "string"}},
        "answer_index": {"type": "integer", "minimum": 0},
    },
}
CANNED = {"question": "What is a crossfire?", "options": ["A", "B"], "answer_index": 1}


def ask(client: ModelClient, *, schema_name: str = "quiz_item", user: str = "One item") -> Any:
    return client.generate_json(
        system="You write quiz items.",
        user=user,
        schema=QUIZ,
        schema_name=schema_name,
        max_tokens=300,
        temperature=0.0,
    )


def test_fake_returns_canned_documents_and_records_calls() -> None:
    fake = FakeModelClient({"quiz_item": CANNED})
    assert isinstance(fake, ModelClient)
    first = ask(fake, user="first")
    first.document["question"] = "mutated by the caller"
    second = ask(fake, user="second")

    assert second.document == CANNED
    assert second.model_id == fake.model_id == "fake-model"
    assert second.raw_text.startswith('{"answer_index": 1')
    assert [c.user for c in fake.calls] == ["first", "second"]
    assert [c.index for c in fake.calls_for("quiz_item")] == [0, 1]
    assert fake.calls[0].schema == QUIZ
    assert fake.calls[0].max_tokens == 300


def test_fake_telemetry_is_deterministic() -> None:
    fake = FakeModelClient({"quiz_item": CANNED})
    one, two = ask(fake), ask(fake)
    assert one.telemetry == two.telemetry
    assert one.tokens_in == 6 + 2  # ceil(21 / 4) + ceil(8 / 4)
    assert one.tokens_out > 0
    assert one.wall_seconds == one.gpu_seconds == 0.0
    assert one.telemetry.as_step_telemetry()["api_style"] == "fake"


def test_fake_callbacks_see_the_call() -> None:
    def build(call: FakeCall) -> dict[str, Any]:
        return {
            "question": f"Item {call.index}: {call.user}",
            "options": ["x", "y"],
            "answer_index": call.index,
        }

    fake = FakeModelClient(default=build)
    assert ask(fake, user="smokes").document["question"] == "Item 0: smokes"
    assert ask(fake, user="flashes").document["answer_index"] == 1
    fake.respond("quiz_item", CANNED)
    assert ask(fake).document == CANNED


def test_fake_rejects_documents_that_break_the_schema() -> None:
    fake = FakeModelClient({"quiz_item": {"question": "Hi", "options": []}})
    with pytest.raises(ModelOutputInvalidError) as caught:
        ask(fake)
    errors = caught.value.failures[0].errors
    assert "$: 'answer_index' is a required property" in errors
    assert caught.value.telemetry is not None


def test_fake_without_a_response_is_a_configuration_error() -> None:
    with pytest.raises(ModelConfigurationError, match="no response for schema 'quiz_item'"):
        ask(FakeModelClient())


def test_fake_checks_schemas_like_the_real_client() -> None:
    with pytest.raises(ModelSchemaError):
        ask(FakeModelClient({"bad name": CANNED}), schema_name="bad name")


def test_fake_is_safe_across_threads() -> None:
    fake = FakeModelClient({"quiz_item": CANNED})
    threads = [threading.Thread(target=ask, args=(fake,)) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(c.index for c in fake.calls) == list(range(8))


def make(**values: Any) -> Settings:
    base: dict[str, Any] = {"env": Environment.TEST, "auth_mode": AuthMode.DEV}
    base.update(values)
    return Settings(_env_file=None, **base)


def test_model_settings_defaults_are_safe() -> None:
    settings = make()
    assert settings.model_api_style is ModelApiStyle.OPENAI
    assert settings.model_base_url is None
    assert settings.model_id is None
    assert settings.model_timeout_seconds == 180.0
    assert settings.model_schema_retries == 2
    assert settings.model_call_deadline_seconds == 600.0
    assert settings.model_count_gpu_seconds is None
    assert settings.model_gpu_seconds_counted is False
    assert settings.model_context_tokens is None


def test_model_settings_read_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ONEBE_MODEL_API_STYLE", "ollama")
    monkeypatch.setenv("ONEBE_MODEL_BASE_URL", "http://127.0.0.1:11434")
    monkeypatch.setenv("ONEBE_MODEL_ID", "qwen3:8b")
    monkeypatch.setenv("ONEBE_MODEL_TIMEOUT_SECONDS", "60")
    settings = make()
    assert settings.model_api_style is ModelApiStyle.OLLAMA
    assert settings.model_base_url == "http://127.0.0.1:11434"
    assert settings.model_id == "qwen3:8b"
    assert settings.model_timeout_seconds == 60.0


@pytest.mark.parametrize(
    "url",
    [
        "ftp://model.internal",
        "http://",
        "http://user:pass@model.internal",
        "http://model.internal?key=x",
        "http://model.internal#frag",
        "http://model.internal/v1",
        "http://model.internal/v1/",
        "http://model.internal/v1/chat/completions",
        "http://model.internal/chat/completions",
        "http://127.0.0.1:11434/api/chat",
        "http://127.0.0.1:11434/api/generate/",
        "http://model internal",
        "",
    ],
)
def test_model_base_url_must_be_a_plain_server_root(url: str) -> None:
    with pytest.raises(ValidationError, match="ONEBE_MODEL_BASE_URL"):
        make(model_base_url=url)


def test_model_base_url_accepts_roots_and_path_prefixes() -> None:
    assert make(model_base_url="http://127.0.0.1:11434").model_base_url
    assert make(model_base_url="https://llm.internal/prefix/").model_base_url
    assert make(model_base_url="https://llm.internal/api").model_base_url


def test_deployed_environments_need_https_and_no_fake() -> None:
    with pytest.raises(ValidationError, match="must use https"):
        Settings(_env_file=None, env=Environment.STAGING, model_base_url="http://vllm.internal")
    assert Settings(
        _env_file=None, env=Environment.PRODUCTION, model_base_url="https://vllm.run.app"
    ).model_base_url
    with pytest.raises(ValidationError, match="fake is not allowed"):
        Settings(_env_file=None, env=Environment.PRODUCTION, model_api_style="fake")


@pytest.mark.parametrize("env", [Environment.STAGING, Environment.PRODUCTION])
def test_deployed_environments_refuse_the_local_ollama_style(env: Environment) -> None:
    with pytest.raises(ValidationError, match="ONEBE_MODEL_API_STYLE=ollama is not allowed"):
        Settings(_env_file=None, env=env, model_api_style="ollama")


@pytest.mark.parametrize("env", [Environment.LOCAL, Environment.TEST])
def test_local_environments_allow_ollama_and_fake(env: Environment) -> None:
    assert make(env=env, model_api_style="ollama").model_api_style is ModelApiStyle.OLLAMA
    assert make(env=env, model_api_style="fake").model_api_style is ModelApiStyle.FAKE


@pytest.mark.parametrize("env", [Environment.STAGING, Environment.PRODUCTION])
def test_deployed_environments_count_gpu_seconds_by_default(env: Environment) -> None:
    assert Settings(_env_file=None, env=env).model_gpu_seconds_counted is True
    explicit = Settings(_env_file=None, env=env, model_count_gpu_seconds=True)
    assert explicit.model_gpu_seconds_counted is True
    with pytest.raises(ValidationError, match="ONEBE_MODEL_COUNT_GPU_SECONDS=false"):
        Settings(_env_file=None, env=env, model_count_gpu_seconds=False)


def test_local_environments_record_zero_gpu_seconds_unless_asked() -> None:
    assert make(env=Environment.LOCAL).model_gpu_seconds_counted is False
    assert make(model_count_gpu_seconds=True).model_gpu_seconds_counted is True


def test_deployed_settings_build_a_client_that_counts_gpu_seconds() -> None:
    configured = Settings(
        _env_file=None,
        env=Environment.PRODUCTION,
        model_base_url="https://vllm.run.app",
        model_id="google/gemma-4-12B-it-qat-w4a16-ct",
    )
    reply = {
        "choices": [{"message": {"content": json.dumps(CANNED)}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 10, "completion_tokens": 20},
    }
    transport = httpx.MockTransport(lambda _: httpx.Response(200, json=reply))
    with OpenAICompatibleClient.from_settings(configured, transport=transport) as client:
        telemetry = ask(client).telemetry
    assert telemetry.gpu_seconds_basis == "wall_clock"
    assert telemetry.gpu_seconds == telemetry.wall_seconds > 0


@pytest.mark.parametrize("model_id", ["", "  ", " qwen3:8b"])
def test_model_id_must_be_clean(model_id: str) -> None:
    with pytest.raises(ValidationError, match="ONEBE_MODEL_ID"):
        make(model_id=model_id)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("model_timeout_seconds", 0),
        ("model_schema_retries", -1),
        ("model_schema_retries", 11),
        ("model_context_tokens", 100),
        ("model_call_deadline_seconds", 0),
    ],
)
def test_model_limits_are_bounded(field: str, value: float) -> None:
    with pytest.raises(ValidationError):
        make(**{field: value})
