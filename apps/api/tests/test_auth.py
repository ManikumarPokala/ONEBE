from __future__ import annotations

import os

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from onebe_api.config import AuthMode, Environment, Settings
from onebe_api.main import create_app
from onebe_api.routes.auth import DEV_USERS
from onebe_api.security import Role, SessionStore, User

from .conftest import sign_in


def test_session_requires_sign_in(client: TestClient) -> None:
    response = client.get("/api/v1/auth/session")
    assert response.status_code == 401
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.json()["status"] == 401


def test_dev_sign_in_session_and_logout(client: TestClient) -> None:
    csrf = sign_in(client, "reviewer")
    cookie = client.cookies.jar
    session_cookie = next(c for c in cookie if c.name == "onebe_session")
    assert session_cookie.has_nonstandard_attr("HttpOnly")

    me = client.get("/api/v1/auth/session")
    assert me.status_code == 200
    assert me.json()["roles"] == ["reviewer"]

    assert client.post("/api/v1/auth/logout", headers=csrf).status_code == 204
    assert client.get("/api/v1/auth/session").status_code == 401


def test_logout_requires_csrf_token(client: TestClient) -> None:
    sign_in(client)
    response = client.post("/api/v1/auth/logout")
    assert response.status_code == 403
    assert client.get("/api/v1/auth/session").status_code == 200


def test_logout_rejects_wrong_csrf_token(client: TestClient) -> None:
    sign_in(client)
    response = client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": "forged"})
    assert response.status_code == 403


def test_dev_login_rejects_unknown_role(client: TestClient) -> None:
    response = client.post("/api/v1/auth/dev-login", json={"role": "superuser"})
    assert response.status_code == 400
    assert response.json()["errors"]


def test_dev_login_is_absent_in_google_mode() -> None:
    settings = Settings(env=Environment.TEST, auth_mode=AuthMode.GOOGLE, _env_file=None)
    with TestClient(create_app(settings)) as client:
        assert client.post("/api/v1/auth/dev-login", json={}).status_code == 404


@pytest.mark.parametrize("env", [Environment.STAGING, Environment.PRODUCTION])
def test_dev_auth_refused_outside_local_and_test(env: Environment) -> None:
    with pytest.raises(ValueError, match="not allowed"):
        Settings(env=env, auth_mode=AuthMode.DEV, _env_file=None)


def test_cookies_are_secure_outside_local_and_test() -> None:
    staging = Settings(env=Environment.STAGING, auth_mode=AuthMode.GOOGLE, _env_file=None)
    assert staging.secure_cookies
    local = Settings(env=Environment.LOCAL, _env_file=None)
    assert not local.secure_cookies


def test_sessions_expire_when_idle(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = [1000.0]
    monkeypatch.setattr("onebe_api.security.time.monotonic", lambda: clock[0])
    store = SessionStore(idle_seconds=10, absolute_seconds=100)
    user = User(
        id="usr_01JF0000000000000000000001", email="a@b.c", display_name="A", roles=frozenset()
    )
    sid = store.create(user)
    clock[0] += 9
    assert store.get(sid) == user
    clock[0] += 11
    assert store.get(sid) is None


def test_sessions_expire_at_absolute_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = [1000.0]
    monkeypatch.setattr("onebe_api.security.time.monotonic", lambda: clock[0])
    store = SessionStore(idle_seconds=10, absolute_seconds=25)
    user = User(
        id="usr_01JF0000000000000000000001", email="a@b.c", display_name="A", roles=frozenset()
    )
    sid = store.create(user)
    for _ in range(2):  # active use keeps it alive: 9 s, 18 s
        clock[0] += 9
        assert store.get(sid) == user
    clock[0] += 9  # 27 s since creation > 25 s absolute limit, though only 9 s idle
    assert store.get(sid) is None


def test_unconfigured_process_is_production_without_dev_sign_in(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Review finding: an image started without ONEBE_* variables must not offer dev sign-in."""
    for name in list(os.environ):
        if name.startswith("ONEBE_"):
            monkeypatch.delenv(name)
    settings = Settings(_env_file=None)
    assert settings.env is Environment.PRODUCTION
    assert settings.auth_mode is AuthMode.GOOGLE
    assert settings.secure_cookies
    with TestClient(create_app(settings)) as client:
        assert client.post("/api/v1/auth/dev-login", json={"role": "admin"}).status_code == 404
        assert client.get("/docs").status_code == 404
        assert client.get("/openapi.json").status_code == 404


def test_signing_in_again_revokes_the_previous_session(client: TestClient) -> None:
    sign_in(client, "designer")
    old = client.cookies["onebe_session"]
    sign_in(client, "admin")
    assert client.cookies["onebe_session"] != old
    current = client.cookies["onebe_session"]
    client.cookies.clear()
    client.cookies.set("onebe_session", old)
    assert client.get("/api/v1/auth/session").status_code == 401
    client.cookies.clear()
    client.cookies.set("onebe_session", current)
    assert client.get("/api/v1/auth/session").json()["roles"] == ["admin"]


def test_non_ascii_csrf_header_is_refused_not_a_server_error(client: TestClient) -> None:
    sign_in(client)
    response = client.post("/api/v1/auth/logout", headers={b"X-CSRF-Token": "t\u00e9st".encode()})
    assert response.status_code == 403


@pytest.mark.parametrize(
    "origin",
    [
        "*",
        "https://a.example,https://b.example",
        "null",
        "http://localhost:5173 ",
        "https://a.example/path",
        "ftp://a.example",
        "https://*.example",
        "https://user@a.example",
    ],
)
def test_web_origin_must_be_a_single_origin(origin: str) -> None:
    with pytest.raises(ValidationError):
        Settings(env=Environment.TEST, auth_mode=AuthMode.DEV, web_origin=origin, _env_file=None)


def test_expired_sessions_are_swept(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = [0.0]
    monkeypatch.setattr("onebe_api.security.time.monotonic", lambda: clock[0])
    store = SessionStore(idle_seconds=10, absolute_seconds=100)
    user = DEV_USERS[Role.VIEWER]
    store.create(user)
    store.create(user)
    clock[0] = 11
    store.create(user)
    assert len(store) == 1
