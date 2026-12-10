"""Contract tests: every schema is valid JSON Schema 2020-12, every valid example
passes, every invalid example fails, and the OpenAPI draft is a valid 3.1 document.

Example files are named `<schema-name>.<case>.json` and validate against
`schemas/<schema-name>.schema.json`.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator, FormatChecker
from openapi_spec_validator import validate
from openapi_spec_validator.readers import read_from_filename
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012

ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = ROOT / "schemas"
EXAMPLES = ROOT / "examples"
REQUIRED_SCHEMAS = {
    "common",
    "course-input",
    "course-plan",
    "course",
    "lesson",
    "assessment-item",
    "storyboard-scene",
    "qa-report",
}


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _registry() -> Registry:
    resources = [
        (p.name, Resource.from_contents(_load(p), default_specification=DRAFT202012))
        for p in SCHEMAS.glob("*.schema.json")
    ]
    return Registry().with_resources(resources)


REGISTRY = _registry()


def _validator(schema_name: str) -> Draft202012Validator:
    schema = _load(SCHEMAS / f"{schema_name}.schema.json")
    return Draft202012Validator(schema, registry=REGISTRY, format_checker=FormatChecker())


def _examples(kind: str) -> list[Path]:
    return sorted((EXAMPLES / kind).glob("*.json"))


def _schema_name(example: Path) -> str:
    return example.name.split(".", 1)[0]


def test_required_schemas_exist() -> None:
    present = {p.name.removesuffix(".schema.json") for p in SCHEMAS.glob("*.schema.json")}
    assert REQUIRED_SCHEMAS <= present, f"missing: {REQUIRED_SCHEMAS - present}"


@pytest.mark.parametrize("path", sorted(SCHEMAS.glob("*.schema.json")), ids=lambda p: p.name)
def test_schema_is_valid_2020_12(path: Path) -> None:
    schema = _load(path)
    assert schema.get("$schema") == "https://json-schema.org/draft/2020-12/schema"
    Draft202012Validator.check_schema(schema)


@pytest.mark.parametrize("name", sorted(REQUIRED_SCHEMAS - {"common"}))
def test_every_schema_has_a_valid_example(name: str) -> None:
    assert any(_schema_name(p) == name for p in _examples("valid")), f"no valid example for {name}"


@pytest.mark.parametrize("path", _examples("valid"), ids=lambda p: p.name)
def test_valid_examples_pass(path: Path) -> None:
    errors = sorted(_validator(_schema_name(path)).iter_errors(_load(path)), key=str)
    assert not errors, "\n".join(f"{list(e.absolute_path)}: {e.message}" for e in errors)


@pytest.mark.parametrize("path", _examples("invalid"), ids=lambda p: p.name)
def test_invalid_examples_fail(path: Path) -> None:
    assert not _validator(_schema_name(path)).is_valid(_load(path)), f"{path.name} unexpectedly valid"


def test_openapi_document_is_valid() -> None:
    spec, base_uri = read_from_filename(str(ROOT / "openapi.yaml"))
    validate(spec, base_uri=base_uri)


def test_every_api_operation_declares_roles() -> None:
    """PRD §12: role checks on every API call. Every /api operation lists its roles."""
    spec = yaml.safe_load((ROOT / "openapi.yaml").read_text(encoding="utf-8"))
    allowed = {"admin", "designer", "reviewer", "viewer"}
    for path, item in spec["paths"].items():
        for method, op in item.items():
            if method not in {"get", "post", "put", "patch", "delete"}:
                continue
            if not path.startswith("/api/"):
                continue
            roles = op.get("x-onebe-roles")
            assert roles, f"{method.upper()} {path} has no x-onebe-roles"
            assert set(roles) <= allowed, f"{method.upper()} {path} has unknown roles {roles}"
