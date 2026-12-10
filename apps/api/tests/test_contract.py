"""Responses match contracts/openapi.yaml (the source of truth, ADR 0010)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012

from .conftest import sign_in

CONTRACTS = Path(__file__).resolve().parents[3] / "contracts"


def _validator(component: str) -> Draft202012Validator:
    spec = yaml.safe_load((CONTRACTS / "openapi.yaml").read_text(encoding="utf-8"))
    resources = []
    for path in (CONTRACTS / "schemas").glob("*.schema.json"):
        resource = Resource.from_contents(
            yaml.safe_load(path.read_text()), default_specification=DRAFT202012
        )
        resources += [
            (n, resource) for n in (path.name, f"schemas/{path.name}", f"./schemas/{path.name}")
        ]
    resources.append(("openapi", Resource.from_contents(spec, default_specification=DRAFT202012)))
    schema: dict[str, Any] = {"$ref": f"openapi#/components/schemas/{component}"}
    return Draft202012Validator(
        schema, registry=Registry().with_resources(resources), format_checker=FormatChecker()
    )


pytestmark = pytest.mark.skipif(
    not (CONTRACTS / "openapi.yaml").exists(), reason="contracts/ not present"
)


def test_health_matches_contract(client: TestClient) -> None:
    _validator("Health").validate(client.get("/health").json())


@pytest.mark.parametrize("role", ["admin", "designer", "reviewer", "viewer"])
def test_session_matches_contract(client: TestClient, role: str) -> None:
    sign_in(client, role)
    _validator("User").validate(client.get("/api/v1/auth/session").json())


def test_errors_are_problem_details(client: TestClient) -> None:
    _validator("Problem").validate(client.get("/api/v1/auth/session").json())
    _validator("Problem").validate(client.post("/api/v1/auth/dev-login", json={"role": "x"}).json())
