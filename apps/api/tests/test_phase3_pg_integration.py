"""PostgreSQL 16 end-to-end integration tests for Phase 3 course generation & Procrastinate worker.

Run with `-m integration` when ONEBE_TEST_DATABASE_URL is configured (CI service container).
"""

from __future__ import annotations

import json
import os
from typing import Any

import pytest
from fastapi.testclient import TestClient

from onebe_api.config import AuthMode, Environment, Settings
from onebe_api.db import downgrade_one, get_engine, upgrade_head
from onebe_api.engine.config import EngineSettings
from onebe_api.main import create_app
from onebe_api.schemas import validate_document
from onebe_api.worker import run as worker_run

from .conftest import sign_in

pytestmark = pytest.mark.integration

DATABASE_URL = os.environ.get("ONEBE_TEST_DATABASE_URL")
REQUIRED = os.environ.get("ONEBE_REQUIRE_INTEGRATION") == "1"


def _require_db_url() -> str:
    if not DATABASE_URL:
        if REQUIRED:
            pytest.fail("ONEBE_REQUIRE_INTEGRATION=1 but ONEBE_TEST_DATABASE_URL is not set")
        pytest.skip("ONEBE_TEST_DATABASE_URL not set")
    return DATABASE_URL


def test_postgres_full_course_generation_via_procrastinate_worker() -> None:
    """Exercise real PostgreSQL 16 + ProcrastinateDispatcher + python worker --drain."""
    url = _require_db_url()
    get_engine.cache_clear()
    downgrade_one(url, target="base")
    upgrade_head(url)

    settings = Settings(
        env=Environment.TEST,
        auth_mode=AuthMode.DEV,
        database_url=url,
        auto_migrate=False,
        engine_inline_execution=False,
        _env_file=None,
    )
    app = create_app(settings)
    from onebe_api.routes.auth import DEV_USERS

    app.state.users.ensure_dev_users(DEV_USERS)

    worker_cfg = EngineSettings(
        worker_concurrency=2,
        backoff_base_seconds=0.05,
        backoff_max_seconds=0.1,
    )

    with TestClient(app) as client:
        headers = sign_in(client, "designer")
        schemas_dir = app.state.schemas_dir

        created = client.post(
            "/api/v1/courses",
            headers=headers,
            json={
                "game": "bgmi",
                "topic": "BGMI Final Circle Positioning",
                "target_audience": "Competitive squad IGLs",
                "skill_level": "intermediate",
                "region": "India",
                "language": "en",
                "learning_objectives": [
                    "Read shrinking zone shifts cleanly",
                    "Allocate throwables before final engagements",
                ],
            },
        )
        assert created.status_code == 201, created.text
        course_id = created.json()["id"]

        # 1. Start plan run (enqueues into Procrastinate on PostgreSQL)
        plan_run_res = client.post(
            f"/api/v1/courses/{course_id}/runs", headers=headers, json={"stage": "plan"}
        )
        assert plan_run_res.status_code == 202, plan_run_res.text
        plan_run_id = plan_run_res.json()["id"]

        assert (
            worker_run(
                drain=True,
                concurrency=2,
                settings=settings,
                engine_settings=worker_cfg,
            )
            == 0
        )

        plan_run = client.get(f"/api/v1/runs/{plan_run_id}").json()
        assert plan_run["status"] == "succeeded", plan_run

        plan_doc = client.get(f"/api/v1/courses/{course_id}/plan").json()
        validate_document("course-plan", plan_doc, schemas_dir=schemas_dir)

        # 2. Edit plan -> full run -> worker drain
        edited_plan: dict[str, Any] = {**plan_doc, "module_count": 2, "lessons_per_module": 1}
        put_res = client.put(f"/api/v1/courses/{course_id}/plan", headers=headers, json=edited_plan)
        assert put_res.status_code == 200, put_res.text

        full_run_res = client.post(
            f"/api/v1/courses/{course_id}/runs", headers=headers, json={"stage": "full"}
        )
        assert full_run_res.status_code == 202, full_run_res.text
        full_run_id = full_run_res.json()["id"]

        assert (
            worker_run(
                drain=True,
                concurrency=2,
                settings=settings,
                engine_settings=worker_cfg,
            )
            == 0
        )

        full_run = client.get(f"/api/v1/runs/{full_run_id}").json()
        assert full_run["status"] == "succeeded", full_run

        course_doc = client.get(f"/api/v1/courses/{course_id}").json()
        validate_document("course", course_doc, schemas_dir=schemas_dir)
        assert course_doc["status"] == "in_review"
        assert course_doc["game_patch_version"] == "4.7.0"
        assert len(course_doc["modules"]) == 2
        assert len(client.get(f"/api/v1/courses/{course_id}/assessment-items").json()) == 3
        validate_document(
            "qa-report",
            client.get(f"/api/v1/courses/{course_id}/qa-report").json(),
            schemas_dir=schemas_dir,
        )

        # 3. Phase 4 targeted lesson regeneration via Procrastinate worker:
        # untouched lesson and all assessments stay byte-identical.
        mod0_les_id = course_doc["modules"][0]["lessons"][0]["id"]
        mod1_les_id = course_doc["modules"][1]["lessons"][0]["id"]
        untouched_les_before = json.dumps(
            client.get(f"/api/v1/courses/{course_id}/lessons/{mod1_les_id}").json(),
            sort_keys=True,
            separators=(",", ":"),
        )
        items_before = {
            item["id"]: json.dumps(item, sort_keys=True, separators=(",", ":"))
            for item in client.get(f"/api/v1/courses/{course_id}/assessment-items").json()
        }

        regen_res = client.post(
            f"/api/v1/courses/{course_id}/regenerations",
            headers=headers,
            json={
                "target_kind": "lesson",
                "target_id": mod0_les_id,
                "instructions": "Emphasize smoke timing triggers on PG worker.",
            },
        )
        assert regen_res.status_code == 202, regen_res.text
        regen_id = regen_res.json()["id"]
        assert (
            worker_run(
                drain=True,
                concurrency=2,
                settings=settings,
                engine_settings=worker_cfg,
            )
            == 0
        )
        regen_run = client.get(f"/api/v1/runs/{regen_id}").json()
        assert regen_run["status"] == "succeeded", regen_run
        refined_les = client.get(f"/api/v1/courses/{course_id}/lessons/{mod0_les_id}").json()
        assert "smoke timing triggers" in refined_les["explanation"]
        assert (
            json.dumps(
                client.get(f"/api/v1/courses/{course_id}/lessons/{mod1_les_id}").json(),
                sort_keys=True,
                separators=(",", ":"),
            )
            == untouched_les_before
        )
        items_after = {
            item["id"]: json.dumps(item, sort_keys=True, separators=(",", ":"))
            for item in client.get(f"/api/v1/courses/{course_id}/assessment-items").json()
        }
        assert items_after == items_before
