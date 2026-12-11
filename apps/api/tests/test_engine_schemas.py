"""Step outputs are validated against the contract schemas (E06-S04, ADR 0010)."""

from __future__ import annotations

import json
from importlib import resources

import pytest

from onebe_api.engine import SchemaRegistry, UnknownSchemaError

from .engine_support import CONTRACTS

PACKAGED = resources.files("onebe_api.engine") / "contract_schemas"


@pytest.mark.skipif(not (CONTRACTS / "schemas").is_dir(), reason="contracts/ not present")
def test_packaged_contract_schemas_match_contracts() -> None:
    """The API image carries a copy of contracts/schemas; it must never drift."""
    source = {path.name: path.read_bytes() for path in (CONTRACTS / "schemas").glob("*.json")}
    packaged = {
        entry.name: entry.read_bytes()
        for entry in PACKAGED.iterdir()
        if entry.name.endswith(".json")
    }
    assert packaged == source, (
        "Copy contracts/schemas/*.json to apps/api/src/onebe_api/engine/contract_schemas/"
    )


@pytest.mark.skipif(not (CONTRACTS / "examples").is_dir(), reason="contracts/ not present")
def test_contract_examples_validate_through_the_registry() -> None:
    registry = SchemaRegistry.with_contracts()
    assert "lesson.schema.json" in registry.ids()
    for path in sorted((CONTRACTS / "examples" / "valid").glob("*.json")):
        schema_id = path.name.split(".")[0] + ".schema.json"
        assert registry.errors(schema_id, json.loads(path.read_text())) == [], path.name
    invalid = sorted((CONTRACTS / "examples" / "invalid").glob("*.json"))
    assert invalid
    for path in invalid:
        schema_id = path.name.split(".")[0] + ".schema.json"
        assert registry.errors(schema_id, json.loads(path.read_text())), path.name


def test_errors_are_readable_and_bounded() -> None:
    registry = SchemaRegistry(
        {
            "thing.schema.json": {
                "type": "object",
                "properties": {f"f{n}": {"type": "integer"} for n in range(8)},
            }
        }
    )
    errors = registry.errors("thing.schema.json", {f"f{n}": "x" for n in range(8)})
    assert len(errors) == 6
    assert errors[0].startswith("f")
    assert errors[-1] == "… and 3 more"
    assert registry.errors("thing.schema.json", {"f1": 1}) == []
    assert registry.errors("thing.schema.json", []) == ["(root): [] is not of type 'object'"]


def test_registry_rejects_unknown_duplicate_and_invalid_schemas() -> None:
    registry = SchemaRegistry({"a.schema.json": {"type": "object"}})
    with pytest.raises(UnknownSchemaError):
        registry.errors("b.schema.json", {})
    with pytest.raises(ValueError, match="already registered"):
        registry.register("a.schema.json", {"type": "object"})
    with pytest.raises(Exception, match="is not valid"):
        registry.register("c.schema.json", {"type": 12})
