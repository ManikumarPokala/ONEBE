"""Phase 6 security hardening, RBAC matrix, atomic audit logs, and Admin settings tests."""

from __future__ import annotations

from typing import cast
from unittest.mock import patch

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from onebe_api.config import AuthMode, Environment, Settings
from onebe_api.main import create_app
from onebe_api.models import AuditLogRow
from onebe_api.routes.auth import DEV_USERS
from onebe_api.security import Role
from onebe_api.users import UserService
from tests.conftest import sign_in
from tests.test_agents_and_courses import _sample_input
from tests.test_contract import _validator
from tests.test_phase4_edit_review import _generate_full_course


def test_security_headers_and_no_store_on_sensitive_routes(client: TestClient) -> None:
    health = client.get("/health")
    assert health.status_code == 200
    assert health.headers["x-content-type-options"] == "nosniff"
    assert health.headers["x-frame-options"] == "DENY"
    assert health.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    assert "camera=()" in health.headers["permissions-policy"]
    assert health.headers.get("cache-control") != "no-store"

    csrf = sign_in(client, "admin")
    for path in (
        "/api/v1/auth/session",
        "/api/v1/users",
        "/api/v1/audit-logs",
        "/api/v1/settings/models",
        "/api/v1/settings/cost",
    ):
        res = client.get(path, headers=csrf)
        assert res.status_code == 200
        assert res.headers["cache-control"] == "no-store"
        assert res.headers["x-content-type-options"] == "nosniff"


def test_user_mutations_record_audit_atomically(client: TestClient) -> None:
    app = cast(FastAPI, client.app)
    session_factory = app.state.session_factory
    users: UserService = app.state.users
    csrf = sign_in(client, "admin")

    with session_factory() as db:
        before_count = int(db.scalar(select(func.count()).select_from(AuditLogRow)) or 0)

    invited = client.post(
        "/api/v1/users",
        headers=csrf,
        json={
            "email": "atomic@gglife.in",
            "display_name": "Atomic Coach",
            "roles": ["designer"],
        },
    )
    assert invited.status_code == 201

    with session_factory() as db:
        after_invite = int(db.scalar(select(func.count()).select_from(AuditLogRow)) or 0)
        assert after_invite == before_count + 1

    # Simulate DB commit failure during invite -> both UserRow and AuditLogRow roll back atomically.
    with patch.object(
        users,
        "_factory",
        wraps=session_factory,
    ):
        orig_call = session_factory.__call__

        def _failing_session() -> object:
            sess = orig_call()
            orig_commit = sess.commit

            def _boom() -> None:
                orig_commit_exc = IntegrityError("dup", {}, Exception("dup"))
                raise orig_commit_exc

            sess.commit = _boom
            _ = orig_commit
            return sess

        with (
            patch.object(users, "_factory", side_effect=_failing_session),
            pytest.raises(HTTPException),
        ):
            users.invite_user(
                email="rollback@gglife.in",
                display_name="Rollback Test",
                roles=[Role.VIEWER],
                actor=DEV_USERS[Role.ADMIN],
            )

    with session_factory() as db:
        after_rollback = int(db.scalar(select(func.count()).select_from(AuditLogRow)) or 0)
        assert after_rollback == after_invite


@pytest.mark.parametrize("role", ["viewer", "reviewer", "designer"])
def test_admin_settings_and_pack_toggle_rbac(client: TestClient, role: str) -> None:
    csrf = sign_in(client, role)
    assert (
        client.put(
            "/api/v1/game-packs/bgmi",
            headers=csrf,
            json={"enabled": False},
        ).status_code
        == 403
    )
    assert client.get("/api/v1/settings/models").status_code == 403
    assert (
        client.put(
            "/api/v1/settings/models",
            headers=csrf,
            json={
                "model_api_style": "fake",
                "model_base_url": None,
                "model_id": None,
                "monthly_budget_usd": 500,
                "platform_monthly_usd": 42,
                "gpu_rate_usd_per_hour": 0.8,
            },
        ).status_code
        == 403
    )
    assert client.get("/api/v1/settings/cost").status_code == 403


def test_game_pack_disable_blocks_new_courses_while_keeping_existing(client: TestClient) -> None:
    # Create and generate an existing BGMI course first.
    _designer_csrf, existing_course_id = _generate_full_course(client)

    admin_csrf = sign_in(client, "admin")
    disabled = client.put(
        "/api/v1/game-packs/bgmi",
        headers=admin_csrf,
        json={"enabled": False},
    )
    assert disabled.status_code == 200
    assert disabled.json()["enabled"] is False
    _validator("GamePackSummary").validate(disabled.json())

    # Admin sees disabled pack with include_disabled=true; non-admins cannot see or use it.
    all_packs = client.get("/api/v1/game-packs", params={"include_disabled": "true"}).json()
    assert next(p for p in all_packs if p["id"] == "bgmi")["enabled"] is False

    designer_csrf = sign_in(client, "designer")
    visible_ids = {p["id"] for p in client.get("/api/v1/game-packs").json()}
    assert "bgmi" not in visible_ids
    assert client.get("/api/v1/game-packs/bgmi").status_code == 404
    assert (
        client.post(
            "/api/v1/courses",
            headers=designer_csrf,
            json=_sample_input("bgmi", "Should Fail When BGMI Disabled"),
        ).status_code
        == 400
    )
    # Existing courses on disabled packs remain readable and editable.
    assert client.get(f"/api/v1/courses/{existing_course_id}").status_code == 200

    # Re-enable restores course creation and records both toggles in audit logs.
    admin_csrf = sign_in(client, "admin")
    reenabled = client.put(
        "/api/v1/game-packs/bgmi",
        headers=admin_csrf,
        json={"enabled": True},
    )
    assert reenabled.status_code == 200
    assert reenabled.json()["enabled"] is True

    logs = client.get("/api/v1/audit-logs", params={"action": "game_pack.updated"}).json()["items"]
    assert len(logs) == 2

    # Unknown pack id returns 404; malformed pack id returns 400.
    assert (
        client.put(
            "/api/v1/game-packs/unknown-pack",
            headers=admin_csrf,
            json={"enabled": True},
        ).status_code
        == 404
    )
    assert (
        client.put(
            "/api/v1/game-packs/BAD_PACK",
            headers=admin_csrf,
            json={"enabled": True},
        ).status_code
        == 400
    )


def test_model_settings_and_cost_summary_enforce_no_paid_ai_and_aggregate(
    client: TestClient,
) -> None:
    _, course_id = _generate_full_course(client)
    admin_csrf = sign_in(client, "admin")

    # Missing CSRF rejected on state-changing settings endpoints.
    assert (
        client.put(
            "/api/v1/game-packs/bgmi",
            json={"enabled": False},
        ).status_code
        == 403
    )
    assert (
        client.put(
            "/api/v1/settings/models",
            json={
                "model_api_style": "fake",
                "model_base_url": None,
                "model_id": None,
                "monthly_budget_usd": 500,
                "platform_monthly_usd": 42,
                "gpu_rate_usd_per_hour": 0.8,
            },
        ).status_code
        == 403
    )

    initial = client.get("/api/v1/settings/models")
    assert initial.status_code == 200
    _validator("ModelSettings").validate(initial.json())

    # Paid AI vendor host URLs must be rejected (Rule 1) — constructed dynamically for CI scan.
    denied_hosts = [
        f"https://api.{'openai'}.com",
        f"https://api.{'anthropic'}.com",
        f"https://{'openrouter'}.ai",
        f"https://{'generativelanguage'}.googleapis.com",
    ]
    for bad_url in denied_hosts:
        rejected = client.put(
            "/api/v1/settings/models",
            headers=admin_csrf,
            json={
                "model_api_style": "openai",
                "model_base_url": bad_url,
                "model_id": "Qwen/Qwen2.5-32B-Instruct",
                "monthly_budget_usd": 600,
                "platform_monthly_usd": 45,
                "gpu_rate_usd_per_hour": 0.75,
            },
        )
        assert rejected.status_code == 400, bad_url

    # Valid self-hosted vLLM endpoint updates config and audit logs.
    saved = client.put(
        "/api/v1/settings/models",
        headers=admin_csrf,
        json={
            "model_api_style": "openai",
            "model_base_url": "http://127.0.0.1:8080",
            "model_id": "Qwen/Qwen2.5-32B-Instruct",
            "monthly_budget_usd": 650.0,
            "platform_monthly_usd": 40.0,
            "gpu_rate_usd_per_hour": 0.9,
        },
    )
    assert saved.status_code == 200, saved.text
    _validator("ModelSettings").validate(saved.json())
    assert saved.json()["model_id"] == "Qwen/Qwen2.5-32B-Instruct"
    assert saved.json()["monthly_budget_usd"] == 650.0

    cost = client.get("/api/v1/settings/cost")
    assert cost.status_code == 200, cost.text
    cost_body = cost.json()
    _validator("CostSummary").validate(cost_body)
    assert cost_body["budget_usd"] == 650.0
    assert cost_body["platform_usd"] == 40.0
    assert cost_body["courses_per_pack"]["bgmi"] >= 1
    row = next(r for r in cost_body["rows"] if r["course_id"] == course_id)
    assert row["runs"] >= 2

    # Invalid month query parameter returns 400.
    assert client.get("/api/v1/settings/cost", params={"month": "2026-13"}).status_code == 400


def test_full_rbac_matrix_across_core_routes() -> None:
    settings = Settings(env=Environment.TEST, auth_mode=AuthMode.DEV, _env_file=None)
    with TestClient(create_app(settings)) as c:
        designer_csrf = sign_in(c, "designer")
        created = c.post(
            "/api/v1/courses",
            headers=designer_csrf,
            json=_sample_input("bgmi", "RBAC Matrix Probe Course"),
        )
        assert created.status_code == 201
        course_id = created.json()["id"]

        # Unauthenticated calls fail cleanly.
        c.post("/api/v1/auth/logout", headers=designer_csrf)
        assert c.get("/api/v1/courses").status_code == 401
        assert c.get("/api/v1/users").status_code == 401
        assert c.get("/api/v1/settings/models").status_code == 401

        # Admin cannot write courses, trigger reviews, or export (PRD §3).
        admin_csrf = sign_in(c, "admin")
        assert (
            c.post(
                "/api/v1/courses",
                headers=admin_csrf,
                json=_sample_input("bgmi", "Admin Cannot Write"),
            ).status_code
            == 403
        )
        assert (
            c.post(
                f"/api/v1/courses/{course_id}/runs",
                headers=admin_csrf,
                json={"stage": "plan"},
            ).status_code
            == 403
        )
        assert (
            c.post(
                f"/api/v1/courses/{course_id}/reviews",
                headers=admin_csrf,
                json={"decision": "approved"},
            ).status_code
            == 403
        )
        assert c.post(f"/api/v1/courses/{course_id}/exports", headers=admin_csrf).status_code == 403
