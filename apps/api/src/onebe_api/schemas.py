"""Runtime JSON Schema validator backed by contracts/schemas/ (ADR 0010, E04-S01, E06-S04)."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012


class ContractValidationError(ValueError):
    """Raised when a document fails validation against its ONEBE JSON Schema."""

    def __init__(self, schema_name: str, errors: list[str]) -> None:
        self.schema_name = schema_name
        self.errors = errors
        super().__init__(f"{schema_name} validation failed: {'; '.join(errors)}")


def resolve_schemas_dir(override: str | None = None) -> Path:
    """Locate contracts/schemas/ in checkout, explicit override, cwd, or container (/app)."""
    if override:
        path = Path(override).resolve()
        if not path.is_dir():
            msg = f"Contracts schemas directory not found: {path}"
            raise FileNotFoundError(msg)
        return path

    parents = Path(__file__).resolve().parents
    repo_root = parents[4] if len(parents) > 4 else parents[-1]
    for candidate in (
        repo_root / "contracts" / "schemas",
        Path.cwd() / "contracts" / "schemas",
        Path("/app/contracts/schemas"),
    ):
        if candidate.is_dir():
            return candidate
    msg = "Unable to locate contracts/schemas directory; set ONEBE_CONTRACTS_SCHEMAS_DIR"
    raise FileNotFoundError(msg)


@lru_cache
def _load_registry(schemas_dir: Path) -> Registry[Any]:
    resources: list[tuple[str, Resource[Any]]] = []
    for path in sorted(schemas_dir.glob("*.schema.json")):
        doc = json.loads(path.read_text(encoding="utf-8"))
        resource = Resource.from_contents(doc, default_specification=DRAFT202012)
        resources.extend(
            [
                (path.name, resource),
                (f"schemas/{path.name}", resource),
                (f"./schemas/{path.name}", resource),
            ]
        )
    return Registry().with_resources(resources)


@lru_cache
def get_validator(schema_name: str, schemas_dir: Path) -> Draft202012Validator:
    schema_path = schemas_dir / f"{schema_name}.schema.json"
    if not schema_path.is_file():
        msg = f"Schema not found: {schema_path}"
        raise FileNotFoundError(msg)
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    return Draft202012Validator(
        schema,
        registry=_load_registry(schemas_dir),
        format_checker=FormatChecker(),
    )


def validate_document(
    schema_name: str,
    document: dict[str, Any],
    *,
    schemas_dir: Path | None = None,
) -> None:
    """Validate `document` against `contracts/schemas/<schema_name>.schema.json`."""
    root = schemas_dir or resolve_schemas_dir()
    validator = get_validator(schema_name, root)
    errors = sorted(
        validator.iter_errors(document),
        key=lambda err: ([str(p) for p in err.path], err.message),
    )
    if errors:
        formatted = [
            f"{'.'.join(str(p) for p in err.path) or '$'}: {err.message}" for err in errors
        ]
        raise ContractValidationError(schema_name, formatted)
