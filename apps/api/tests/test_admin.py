"""Tests for Admin user allow-list and audit log endpoints (E03-S02, E03-S03)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from onebe_api.config import AuthMode, Environment, Settings
from onebe_api.main import create_app
from onebe_api.routes.auth import DEV_USERS
from onebe_api.security import Role

from .conftest import sign_in
from .test_contract import _validator


@pytest.mark.parametrize("role", ["designer", "reviewer", "viewer"])
def test_non_admin_cannot_access_admin_endpoints(client: TestClient, role: str) -> None:
    csrf = sign_in(client, role)
    assert client.get("/api/v1/users").status_code == 403
    assert (
        client.post(
            "/api/v1/users",
            headers=csrf,
            json={"email": "new@gglife.in", "display_name": "New", "roles": ["viewer"]},
        ).status_code
        == 403
    )
    assert (
        client.put(
            f"/api/v1/users/{DEV_USERS[Role.VIEWER].id}",
            headers=csrf,
            json={"active": False},
        ).status_code
        == 403
    )
    assert client.get("/api/v1/audit-logs").status_code == 403


def test_admin_user_lifecycle_matches_contract_and_revokes_sessions(client: TestClient) -> None:
    # Sign in as viewer in a second client to verify session revocation on deactivation.
    with TestClient(client.app) as viewer_client:
        sign_in(viewer_client, "viewer")
        assert viewer_client.get("/api/v1/auth/session").status_code == 200

        csrf = sign_in(client, "admin")

        # List seeded dev users and validate each against OpenAPI UserRecord.
        listed = client.get("/api/v1/users")
        assert listed.status_code == 200
        assert len(listed.json()) == 4
        for rec in listed.json():
            _validator("UserRecord").validate(rec)

        # Invite requires CSRF.
        no_csrf = client.post(
            "/api/v1/users",
            json={"email": "coach@gglife.in", "display_name": "Coach", "roles": ["designer"]},
        )
        assert no_csrf.status_code == 403

        # Invite a new user.
        created = client.post(
            "/api/v1/users",
            headers=csrf,
            json={
                "email": "Coach@GGLife.in",
                "display_name": "Coach Vikram",
                "roles": ["designer", "reviewer"],
            },
        )
        assert created.status_code == 201
        body = created.json()
        _validator("UserRecord").validate(body)
        assert body["email"] == "coach@gglife.in"
        assert body["google_bound"] is False
        assert body["active"] is True

        # Duplicate email returns 409 Conflict.
        dup = client.post(
            "/api/v1/users",
            headers=csrf,
            json={"email": "coach@gglife.in", "display_name": "Dup", "roles": ["viewer"]},
        )
        assert dup.status_code == 409
        _validator("Problem").validate(dup.json())

        # Invalid email / duplicate roles return 400.
        assert (
            client.post(
                "/api/v1/users",
                headers=csrf,
                json={"email": "not-an-email", "display_name": "Bad", "roles": ["viewer"]},
            ).status_code
            == 400
        )
        assert (
            client.post(
                "/api/v1/users",
                headers=csrf,
                json={
                    "email": "x@gglife.in",
                    "display_name": "DupRole",
                    "roles": ["viewer", "viewer"],
                },
            ).status_code
            == 400
        )

        # Update invited user's roles and display name.
        updated = client.put(
            f"/api/v1/users/{body['id']}",
            headers=csrf,
            json={"display_name": "Lead Coach Vikram", "roles": ["reviewer"]},
        )
        assert updated.status_code == 200
        _validator("UserRecord").validate(updated.json())
        assert updated.json()["display_name"] == "Lead Coach Vikram"
        assert updated.json()["roles"] == ["reviewer"]

        # Empty update returns 400; unknown user returns 404.
        assert client.put(f"/api/v1/users/{body['id']}", headers=csrf, json={}).status_code == 400
        assert (
            client.put(
                "/api/v1/users/usr_missing0001", headers=csrf, json={"active": False}
            ).status_code
            == 404
        )

        # Cannot deactivate the last active admin.
        lockout = client.put(
            f"/api/v1/users/{DEV_USERS[Role.ADMIN].id}",
            headers=csrf,
            json={"active": False},
        )
        assert lockout.status_code == 400

        # Deactivating the viewer immediately revokes their active session.
        deact = client.put(
            f"/api/v1/users/{DEV_USERS[Role.VIEWER].id}",
            headers=csrf,
            json={"active": False},
        )
        assert deact.status_code == 200
        assert deact.json()["active"] is False
        assert viewer_client.get("/api/v1/auth/session").status_code == 401


def test_audit_logs_pagination_and_action_filter(client: TestClient) -> None:
    csrf = sign_in(client, "admin")
    for idx in range(4):
        res = client.post(
            "/api/v1/users",
            headers=csrf,
            json={
                "email": f"u{idx}@gglife.in",
                "display_name": f"User {idx}",
                "roles": ["viewer"],
            },
        )
        assert res.status_code == 201

    page1 = client.get("/api/v1/audit-logs", params={"limit": 2, "action": "user.invited"})
    assert page1.status_code == 200
    body1 = page1.json()
    _validator("AuditLogPage").validate(body1)
    assert len(body1["items"]) == 2
    assert body1["next_cursor"] is not None

    page2 = client.get(
        "/api/v1/audit-logs",
        params={"limit": 2, "action": "user.invited", "cursor": body1["next_cursor"]},
    )
    assert page2.status_code == 200
    body2 = page2.json()
    _validator("AuditLogPage").validate(body2)
    assert len(body2["items"]) == 2
    assert body2["next_cursor"] is None

    seen_ids = [item["id"] for item in body1["items"] + body2["items"]]
    assert len(set(seen_ids)) == 4

    # Unknown cursor returns 400 rather than silently resetting to page 1.
    bad_cursor = client.get(
        "/api/v1/audit-logs", params={"cursor": "aud_01JF0000000000000000000099"}
    )
    assert bad_cursor.status_code == 400
    _validator("Problem").validate(bad_cursor.json())


def test_invite_enforces_allowed_email_domains() -> None:
    settings = Settings(
        env=Environment.TEST,
        auth_mode=AuthMode.DEV,
        allowed_email_domains="gglife.in",
        _env_file=None,
    )
    with TestClient(create_app(settings)) as client:
        csrf = sign_in(client, "admin")
        bad = client.post(
            "/api/v1/users",
            headers=csrf,
            json={"email": "outsider@gmail.com", "display_name": "Outsider", "roles": ["viewer"]},
        )
        assert bad.status_code == 400
        good = client.post(
            "/api/v1/users",
            headers=csrf,
            json={"email": "member@gglife.in", "display_name": "Member", "roles": ["viewer"]},
        )
        assert good.status_code == 201
