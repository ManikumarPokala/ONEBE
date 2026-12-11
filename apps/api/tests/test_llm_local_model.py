"""A real schema-constrained call to a local model server (ADR 0015).

Runs only when ONEBE_MODEL_BASE_URL (and ONEBE_MODEL_ID) point at a reachable server, for
example Ollama with qwen3:8b:

    ONEBE_MODEL_API_STYLE=ollama ONEBE_MODEL_BASE_URL=http://127.0.0.1:11434 \
    ONEBE_MODEL_ID=qwen3:8b uv run pytest -m local_model -s

Timings from this test are local measurements, not the ADR 0006 bake-off on an L4.
"""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest

from onebe_api.config import Environment, Settings
from onebe_api.llm import OpenAICompatibleClient

pytestmark = pytest.mark.local_model

QUIZ_ITEM: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["question", "options", "answer_index", "explanation"],
    "properties": {
        "question": {"type": "string", "minLength": 10, "maxLength": 300},
        "options": {
            "type": "array",
            "minItems": 4,
            "maxItems": 4,
            "items": {"type": "string", "minLength": 1, "maxLength": 120},
        },
        "answer_index": {"type": "integer", "minimum": 0, "maximum": 3},
        "explanation": {"type": "string", "minLength": 10, "maxLength": 500},
    },
}


@pytest.fixture(scope="module")
def local_settings() -> Settings:
    settings = Settings(env=Environment.TEST)
    if settings.model_base_url is None or settings.model_id is None:
        pytest.skip("ONEBE_MODEL_BASE_URL and ONEBE_MODEL_ID are not set")
    try:
        httpx.get(settings.model_base_url, timeout=2.0)
    except httpx.HTTPError as exc:
        pytest.skip(f"model server at {settings.model_base_url} is not reachable: {exc}")
    return settings


def test_local_model_returns_schema_valid_quiz_item(local_settings: Settings) -> None:
    with OpenAICompatibleClient.from_settings(local_settings) as client:
        result = client.generate_json(
            system=(
                "You write multiple-choice quiz items for esports coaching courses. "
                "Reply with one JSON object only."
            ),
            user=(
                "Write one quiz item that checks whether a learner understands why a team "
                "calls out enemy positions during a round. Four options, one correct."
            ),
            schema=QUIZ_ITEM,
            schema_name="quiz_item",
            max_tokens=400,
            temperature=0.2,
        )

    document = result.document
    assert set(document) == {"question", "options", "answer_index", "explanation"}
    assert len(document["options"]) == 4
    assert "<think>" not in result.raw_text
    assert result.tokens_in > 0
    assert result.tokens_out > 0
    assert result.wall_seconds > 0
    assert result.gpu_seconds == 0.0
    print("\nLOCAL MODEL EVIDENCE (local measurement, not the ADR 0006 bake-off)")
    print(json.dumps(result.telemetry.as_step_telemetry(), indent=2))
    print(json.dumps(document, indent=2, ensure_ascii=False))
