"""Turning model text into a schema-valid document, or into errors the model can act on."""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from typing import Any

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError

from onebe_api.llm.errors import ModelSchemaError

# OpenAI-compatible servers accept json_schema names of letters, digits, "_" and "-".
SCHEMA_NAME = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
MAX_REPORTED_ERRORS = 20
MAX_ERROR_LENGTH = 300

_ANSWER_STARTS = ("{", "[", "```")
_FENCED = re.compile(r"^```[A-Za-z]*\s*\n?(.*?)\n?```$", re.DOTALL)


def _refs(node: Any) -> Iterator[str]:
    if isinstance(node, dict):
        for key, value in node.items():
            if key in {"$ref", "$dynamicRef"} and isinstance(value, str):
                yield value
            else:
                yield from _refs(value)
    elif isinstance(node, list):
        for item in node:
            yield from _refs(item)


def compile_schema(schema: dict[str, Any], schema_name: str) -> Draft202012Validator:
    """Check the caller's schema once per call. Raises ModelSchemaError when it is unusable.

    The schema goes to the model server as well as to the validator, so it must be
    self-contained: servers cannot resolve references to other files.
    """
    if not SCHEMA_NAME.fullmatch(schema_name):
        msg = f"schema_name {schema_name!r} must be 1-64 letters, digits, '_' or '-'"
        raise ModelSchemaError(msg)
    if not isinstance(schema, dict):
        msg = f"schema for {schema_name} must be a JSON object"
        raise ModelSchemaError(msg)
    external = sorted({ref for ref in _refs(schema) if not ref.startswith("#")})
    if external:
        msg = f"schema for {schema_name} must be self-contained; external refs: {external}"
        raise ModelSchemaError(msg)
    try:
        Draft202012Validator.check_schema(schema)
    except SchemaError as exc:
        msg = f"schema for {schema_name} is not a valid 2020-12 JSON Schema: {exc.message}"
        raise ModelSchemaError(msg) from exc
    return Draft202012Validator(schema)


def strip_reasoning(text: str) -> str:
    """Remove leading thinking blocks and a Markdown code fence, leaving the answer text.

    Qwen3's thinking is switched off in the request (ADR 0015), but a server that ignores the
    switch still returns `<think>...</think>` before the answer. Only reasoning *before* the
    answer is removed, so a JSON string that happens to contain these tags is left intact.
    - Leading `<think>...</think>` blocks are dropped. An unterminated leading block (cut off at
      the token limit) means there is no answer at all.
    - Reasoning that ends in `</think>` without an opening tag (the opening tag was part of the
      prompt template) is dropped when the reply does not already start with the answer.
    """
    cleaned = text.strip()
    while cleaned[:7].lower() == "<think>":
        end = cleaned.lower().find("</think>")
        if end == -1:
            return ""
        cleaned = cleaned[end + len("</think>") :].strip()
    if not cleaned.startswith(_ANSWER_STARTS):
        end = cleaned.lower().find("</think>")
        if end != -1:
            cleaned = cleaned[end + len("</think>") :].strip()
    fenced = _FENCED.match(cleaned)
    return fenced.group(1).strip() if fenced else cleaned


def _reject_constant(name: str) -> Any:
    msg = f"{name} is not valid JSON"
    raise ValueError(msg)


def _shorten(message: str) -> str:
    return message if len(message) <= MAX_ERROR_LENGTH else message[: MAX_ERROR_LENGTH - 1] + "…"


def parse_and_validate(validator: Draft202012Validator, text: str) -> tuple[Any, list[str]]:
    """Return (document, []) when valid, otherwise (None, errors written for the model)."""
    answer = strip_reasoning(text)
    if not answer:
        return None, ["The reply contained no JSON document."]
    try:
        document = json.loads(answer, parse_constant=_reject_constant)
    except json.JSONDecodeError as exc:
        return None, [
            f"The reply is not valid JSON: {exc.msg} at line {exc.lineno} column {exc.colno}."
        ]
    except ValueError as exc:
        return None, [f"The reply is not valid JSON: {exc}."]
    found = sorted(validator.iter_errors(document), key=lambda e: list(map(str, e.absolute_path)))
    if not found:
        return document, []
    errors = [
        _shorten(f"{error.json_path}: {error.message}") for error in found[:MAX_REPORTED_ERRORS]
    ]
    if len(found) > MAX_REPORTED_ERRORS:
        errors.append(f"... and {len(found) - MAX_REPORTED_ERRORS} more errors.")
    return None, errors


def feedback_message(errors: list[str]) -> str:
    """The follow-up user turn that asks the model to correct its previous reply."""
    listed = "\n".join(f"- {error}" for error in errors)
    return (
        "Your previous reply did not match the required JSON Schema:\n"
        f"{listed}\n"
        "Reply again with only one JSON document that satisfies the schema. "
        "No explanations, no Markdown."
    )
