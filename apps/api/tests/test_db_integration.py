"""PostgreSQL 16 migration and persistence integration tests (E03-S01 to E03-S05).

Run with `-m integration` when ONEBE_TEST_DATABASE_URL is configured (CI service container).
"""

from __future__ import annotations

import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect

from onebe_api.config import AuthMode, Environment, Settings
from onebe_api.db import downgrade_one, get_engine, upgrade_head
from onebe_api.main import create_app

from .conftest import sign_in

pytestmark = pytest.mark.integration

DATABASE_URL = os.environ.get("ONEBE_TEST_DATABASE_URL")
REQUIRED = os.environ.get("ONEBE_REQUIRE_INTEGRATION") == "1"

EXPECTED_TABLES = {
    "users",
    "sessions",
    "audit_logs",
    "courses",
    "course_versions",
    "lessons",
    "assessment_items",
    "runs",
    "run_steps",
    "export_jobs",
}


def _require_db_url() -> str:
    if not DATABASE_URL:
        if REQUIRED:
            pytest.fail("ONEBE_REQUIRE_INTEGRATION=1 but ONEBE_TEST_DATABASE_URL is not set")
        pytest.skip("ONEBE_TEST_DATABASE_URL not set")
    return DATABASE_URL


def test_alembic_upgrade_downgrade_upgrade_and_app_persistence() -> None:
    url = _require_db_url()
    get_engine.cache_clear()

    # Start clean, upgrade to head, confirm all 10 domain tables exist.
    downgrade_one(url, target="base")
    upgrade_head(url)
    engine = get_engine(url)
    tables_after_up = set(inspect(engine).get_table_names())
    assert EXPECTED_TABLES.issubset(tables_after_up)

    # Downgrade cleanly back to base and verify all 10 tables are dropped.
    downgrade_one(url, target="base")
    tables_after_down = set(inspect(engine).get_table_names())
    assert EXPECTED_TABLES.isdisjoint(tables_after_down)

    # Upgrade to head again and exercise real PostgreSQL auth, users, sessions, and audit logs.
    upgrade_head(url)
    settings = Settings(
        env=Environment.TEST,
        auth_mode=AuthMode.DEV,
        database_url=url,
        auto_migrate=False,
        _env_file=None,
    )
    with TestClient(create_app(settings)) as client:
        assert client.get("/ready").status_code == 200
        csrf = sign_in(client, "admin")
        created = client.post(
            "/api/v1/users",
            headers=csrf,
            json={
                "email": "pg-designer@gglife.in",
                "display_name": "PG Designer",
                "roles": ["designer"],
            },
        )
        assert created.status_code == 201
        user_id = created.json()["id"]

        updated = client.put(
            f"/api/v1/users/{user_id}",
            headers=csrf,
            json={"roles": ["designer", "reviewer"], "active": False},
        )
        assert updated.status_code == 200
        assert updated.json()["active"] is False

        logs = client.get("/api/v1/audit-logs", params={"limit": 10})
        assert logs.status_code == 200
        actions = {item["action"] for item in logs.json()["items"]}
        assert {"auth.sign_in", "user.invited", "user.updated"}.issubset(actions)
