"""Readiness against a real PostgreSQL (CI service container). Run with `-m integration`."""

from __future__ import annotations

import os

import pytest
from fastapi.testclient import TestClient

from onebe_api.config import AuthMode, Environment, Settings
from onebe_api.main import create_app

pytestmark = pytest.mark.integration

DATABASE_URL = os.environ.get("ONEBE_TEST_DATABASE_URL")
# CI sets ONEBE_REQUIRE_INTEGRATION=1 so a dropped database variable fails instead of skipping.
REQUIRED = os.environ.get("ONEBE_REQUIRE_INTEGRATION") == "1"


def test_ready_with_database() -> None:
    if not DATABASE_URL:
        if REQUIRED:
            pytest.fail("ONEBE_REQUIRE_INTEGRATION=1 but ONEBE_TEST_DATABASE_URL is not set")
        pytest.skip("ONEBE_TEST_DATABASE_URL not set")
    settings = Settings(
        env=Environment.TEST, auth_mode=AuthMode.DEV, database_url=DATABASE_URL, _env_file=None
    )
    with TestClient(create_app(settings)) as client:
        assert client.get("/ready").status_code == 200


def test_ready_reports_unreachable_database() -> None:
    settings = Settings(
        env=Environment.TEST,
        auth_mode=AuthMode.DEV,
        database_url="postgresql+psycopg://nobody:nothing@127.0.0.1:1/none?connect_timeout=1",
        _env_file=None,
    )
    with TestClient(create_app(settings)) as client:
        response = client.get("/ready")
        assert response.status_code == 503
        assert response.json()["title"] == "Service Unavailable"
