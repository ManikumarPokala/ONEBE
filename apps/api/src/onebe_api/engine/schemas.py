"""Named JSON Schemas that step outputs are validated against (ADR 0004, ADR 0010, E06-S04).

Schema ids are file names, as `contracts/` uses them in `$ref` (for example
`lesson.schema.json`). The contract schemas ship inside the package (`contract_schemas/`)
because the API image is built from `apps/api` alone; `tests/test_engine_schemas.py` fails if
that copy drifts from `contracts/schemas/`.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from importlib import resources
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker
from jsonschema.exceptions import best_match
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012

MAX_REPORTED_ERRORS = 5


class UnknownSchemaError(LookupError):
    pass


class SchemaRegistry:
    def __init__(self, schemas: Mapping[str, Mapping[str, Any]] | None = None) -> None:
        self._schemas: dict[str, dict[str, Any]] = {}
        self._validators: dict[str, Draft202012Validator] = {}
        for schema_id, schema in (schemas or {}).items():
            self.register(schema_id, schema)

    @classmethod
    def with_contracts(cls) -> SchemaRegistry:
        """A registry holding every schema in `contracts/schemas/` (packaged copy)."""
        registry = cls()
        package = resources.files("onebe_api.engine") / "contract_schemas"
        for entry in sorted(package.iterdir(), key=lambda item: item.name):
            if entry.name.endswith(".schema.json"):
                registry.register(entry.name, json.loads(entry.read_text(encoding="utf-8")))
        return registry

    def register(self, schema_id: str, schema: Mapping[str, Any]) -> None:
        if schema_id in self._schemas:
            msg = f"schema {schema_id!r} is already registered"
            raise ValueError(msg)
        Draft202012Validator.check_schema(schema)
        self._schemas[schema_id] = dict(schema)
        self._validators.clear()

    def __contains__(self, schema_id: object) -> bool:
        return schema_id in self._schemas

    def ids(self) -> list[str]:
        return sorted(self._schemas)

    def _validator(self, schema_id: str) -> Draft202012Validator:
        if schema_id not in self._schemas:
            msg = f"no JSON Schema registered as {schema_id!r}"
            raise UnknownSchemaError(msg)
        validator = self._validators.get(schema_id)
        if validator is None:
            registry: Registry[Any] = Registry().with_resources(
                (name, Resource.from_contents(doc, default_specification=DRAFT202012))
                for name, doc in self._schemas.items()
            )
            validator = Draft202012Validator(
                {"$ref": schema_id}, registry=registry, format_checker=FormatChecker()
            )
            self._validators[schema_id] = validator
        return validator

    def errors(self, schema_id: str, doc: Any) -> list[str]:
        """Readable validation errors, most relevant first; empty when `doc` is valid."""
        validator = self._validator(schema_id)
        found = list(validator.iter_errors(doc))
        if not found:
            return []
        first = best_match(found)
        ordered = [first, *(error for error in found if error is not first)]
        messages = []
        for error in ordered[:MAX_REPORTED_ERRORS]:
            location = "/".join(str(part) for part in error.absolute_path) or "(root)"
            messages.append(f"{location}: {error.message[:300]}")
        if len(found) > MAX_REPORTED_ERRORS:
            messages.append(f"… and {len(found) - MAX_REPORTED_ERRORS} more")
        return messages
