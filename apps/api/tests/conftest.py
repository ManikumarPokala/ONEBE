from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from onebe_api.config import AuthMode, Environment, Settings
from onebe_api.main import create_app


@pytest.fixture
def settings() -> Settings:
    return Settings(env=Environment.TEST, auth_mode=AuthMode.DEV, database_url=None, _env_file=None)


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(settings)) as test_client:
        yield test_client


def sign_in(client: TestClient, role: str = "designer") -> dict[str, str]:
    """Dev sign-in; returns the CSRF header for unsafe requests."""
    response = client.post("/api/v1/auth/dev-login", json={"role": role})
    assert response.status_code == 200, response.text
    return {"X-CSRF-Token": client.cookies["onebe_csrf"]}
