"""Tests for database-backed sessions and Google OIDC with PKCE & allow-list (E03-S01)."""

from __future__ import annotations

import json
import time
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from authlib.oauth2.rfc7636 import create_s256_code_challenge
from fastapi.testclient import TestClient
from joserfc import jwk, jwt
from pydantic import ValidationError
from sqlalchemy import select

from onebe_api.config import AuthMode, Environment, Settings
from onebe_api.db import build_engine, create_sqlite_schema, make_session_factory
from onebe_api.main import create_app
from onebe_api.models import SessionRow, UserRow
from onebe_api.oidc import (
    OIDC_STATE_COOKIE,
    GoogleOIDCClient,
    OIDCError,
    OIDCIdentity,
    OIDCState,
    new_oidc_state,
    sign_state_cookie,
    verify_id_token,
    verify_state_cookie,
)
from onebe_api.routes.auth import DEV_USERS
from onebe_api.security import DatabaseSessionStore, Role, User
from onebe_api.users import UserService


def _generate_rsa_jwk() -> tuple[Any, dict[str, Any]]:
    key = jwk.RSAKey.generate_key(2048, private=True)
    pub = key.as_dict(private=False)
    pub["kid"] = "test-kid-1"
    pub["use"] = "sig"
    pub["alg"] = "RS256"
    return key, {"keys": [pub]}


def _make_id_token(key: Any, claims: dict[str, Any]) -> str:
    return jwt.encode({"alg": "RS256", "kid": "test-kid-1"}, claims, key)


def _google_settings(**overrides: Any) -> Settings:
    params: dict[str, Any] = {
        "env": Environment.TEST,
        "auth_mode": AuthMode.GOOGLE,
        "session_secret": "test-session-secret-0123456789abcdef",
        "google_client_id": "test-client-id.apps.googleusercontent.com",
        "google_client_secret": "test-client-secret",
        "google_redirect_uri": "http://testserver/api/v1/auth/google/callback",
        "web_origin": "http://localhost:5173",
        "_env_file": None,
    }
    params.update(overrides)
    return Settings(**params)


class _StubOIDCClient:
    def __init__(self, identity: OIDCIdentity | None = None, *, fail: str | None = None) -> None:
        self.identity = identity
        self.fail = fail
        self.last_state: OIDCState | None = None
        self.last_code: str | None = None

    def build_authorization_url(self, oidc_state: OIDCState) -> str:
        self.last_state = oidc_state
        if self.fail:
            raise OIDCError(self.fail)
        return f"https://accounts.google.com/o/oauth2/v2/auth?state={oidc_state.state}"

    def exchange_code(self, *, code: str, oidc_state: OIDCState) -> OIDCIdentity:
        self.last_code = code
        self.last_state = oidc_state
        if self.fail:
            raise OIDCError(self.fail)
        assert self.identity is not None
        return self.identity


def test_database_session_store_hashes_tokens_and_enforces_expiry() -> None:
    engine = build_engine("sqlite+pysqlite:///:memory:")
    create_sqlite_schema(engine)
    factory = make_session_factory(engine)
    now = [datetime(2026, 12, 11, 12, 0, tzinfo=UTC)]

    with factory() as db:
        db.add(
            UserRow(
                id=DEV_USERS[Role.DESIGNER].id,
                email=DEV_USERS[Role.DESIGNER].email,
                google_sub=None,
                display_name="Dev Designer",
                roles=["designer"],
                active=True,
                created_at=now[0],
                updated_at=now[0],
            )
        )
        db.commit()

    store = DatabaseSessionStore(
        factory, idle_seconds=10, absolute_seconds=25, clock=lambda: now[0]
    )
    token = store.create(DEV_USERS[Role.DESIGNER])
    assert len(store) == 1

    # Raw cookie token must never be stored in plaintext in the database.
    with factory() as db:
        rows = list(db.scalars(select(SessionRow)).all())
        assert len(rows) == 1
        assert rows[0].token_hash != token
        assert len(rows[0].token_hash) == 64

    now[0] += timedelta(seconds=9)
    assert store.get(token) == DEV_USERS[Role.DESIGNER]

    # Active use keeps alive until absolute expiry.
    now[0] += timedelta(seconds=9)
    assert store.get(token) == DEV_USERS[Role.DESIGNER]
    now[0] += timedelta(seconds=9)  # 27 s > 25 s absolute
    assert store.get(token) is None
    assert len(store) == 0

    # Idle expiry
    token2 = store.create(DEV_USERS[Role.DESIGNER])
    now[0] += timedelta(seconds=11)
    assert store.get(token2) is None

    # Deactivated user invalidates existing session immediately on lookup.
    token3 = store.create(DEV_USERS[Role.DESIGNER])
    with factory() as db:
        user_row = db.get(UserRow, DEV_USERS[Role.DESIGNER].id)
        assert user_row is not None
        user_row.active = False
        db.commit()
    assert store.get(token3) is None


def test_database_session_store_revoke_user() -> None:
    engine = build_engine("sqlite+pysqlite:///:memory:")
    create_sqlite_schema(engine)
    factory = make_session_factory(engine)
    now = datetime(2026, 12, 11, 12, 0, tzinfo=UTC)
    with factory() as db:
        for role in (Role.DESIGNER, Role.ADMIN):
            u = DEV_USERS[role]
            db.add(
                UserRow(
                    id=u.id,
                    email=u.email,
                    google_sub=None,
                    display_name=u.display_name,
                    roles=[role.value],
                    active=True,
                    created_at=now,
                    updated_at=now,
                )
            )
        db.commit()

    store = DatabaseSessionStore(factory, idle_seconds=600, absolute_seconds=3600)
    t_designer = store.create(DEV_USERS[Role.DESIGNER])
    t_admin = store.create(DEV_USERS[Role.ADMIN])
    store.revoke_user(DEV_USERS[Role.DESIGNER].id)
    assert store.get(t_designer) is None
    assert store.get(t_admin) == DEV_USERS[Role.ADMIN]


def test_state_cookie_roundtrip_and_tampering() -> None:
    secret = "cookie-signing-secret"
    st = new_oidc_state()
    signed = sign_state_cookie(st, secret)
    assert verify_state_cookie(signed, secret) == st

    with pytest.raises(OIDCError, match="Malformed"):
        verify_state_cookie("no-dot", secret)
    with pytest.raises(OIDCError, match="signature"):
        verify_state_cookie(signed + "x", secret)
    with pytest.raises(OIDCError, match="signature"):
        verify_state_cookie(signed, "wrong-secret")
    with pytest.raises(OIDCError, match="expired"):
        verify_state_cookie(signed, secret, max_age=-1)


def test_verify_id_token_checks_signature_and_claims() -> None:
    key, jwks = _generate_rsa_jwk()
    now = int(time.time())
    base_claims: dict[str, Any] = {
        "iss": "https://accounts.google.com",
        "aud": "client-123",
        "exp": now + 300,
        "nonce": "nonce-abc",
        "sub": "google-sub-42",
        "email": "Coach@GGLife.in",
        "email_verified": True,
        "name": "Coach Ravi",
    }
    token = _make_id_token(key, base_claims)
    ident = verify_id_token(
        token, jwks=jwks, client_id="client-123", expected_nonce="nonce-abc", now=now
    )
    assert ident == OIDCIdentity(
        sub="google-sub-42", email="coach@gglife.in", email_verified=True, name="Coach Ravi"
    )

    # Bad issuer
    bad_iss = _make_id_token(key, {**base_claims, "iss": "https://evil.example"})
    with pytest.raises(OIDCError, match="issuer"):
        verify_id_token(
            bad_iss, jwks=jwks, client_id="client-123", expected_nonce="nonce-abc", now=now
        )

    # Bad audience
    bad_aud = _make_id_token(key, {**base_claims, "aud": "other-client"})
    with pytest.raises(OIDCError, match="audience"):
        verify_id_token(
            bad_aud, jwks=jwks, client_id="client-123", expected_nonce="nonce-abc", now=now
        )

    # Expired
    expired = _make_id_token(key, {**base_claims, "exp": now - 1})
    with pytest.raises(OIDCError, match="expired"):
        verify_id_token(
            expired, jwks=jwks, client_id="client-123", expected_nonce="nonce-abc", now=now
        )

    # Nonce mismatch
    bad_nonce = _make_id_token(key, {**base_claims, "nonce": "different"})
    with pytest.raises(OIDCError, match="nonce"):
        verify_id_token(
            bad_nonce, jwks=jwks, client_id="client-123", expected_nonce="nonce-abc", now=now
        )

    # Missing sub / email
    no_sub = _make_id_token(key, {k: v for k, v in base_claims.items() if k != "sub"})
    with pytest.raises(OIDCError, match="sub"):
        verify_id_token(
            no_sub, jwks=jwks, client_id="client-123", expected_nonce="nonce-abc", now=now
        )

    # Wrong signing key
    other_key, _ = _generate_rsa_jwk()
    wrong_sig = _make_id_token(other_key, base_claims)
    with pytest.raises(OIDCError, match="signature"):
        verify_id_token(
            wrong_sig, jwks=jwks, client_id="client-123", expected_nonce="nonce-abc", now=now
        )

    # Multi-audience requires matching azp (OIDC Core §3.1.3.7)
    multi_no_azp = _make_id_token(key, {**base_claims, "aud": ["other-client", "client-123"]})
    with pytest.raises(OIDCError, match="authorized party"):
        verify_id_token(
            multi_no_azp, jwks=jwks, client_id="client-123", expected_nonce="nonce-abc", now=now
        )
    multi_ok = _make_id_token(
        key, {**base_claims, "aud": ["other-client", "client-123"], "azp": "client-123"}
    )
    assert (
        verify_id_token(
            multi_ok, jwks=jwks, client_id="client-123", expected_nonce="nonce-abc", now=now
        ).sub
        == "google-sub-42"
    )

    # Future nbf and boolean exp are rejected
    future_nbf = _make_id_token(key, {**base_claims, "nbf": now + 600})
    with pytest.raises(OIDCError, match="not yet valid"):
        verify_id_token(
            future_nbf, jwks=jwks, client_id="client-123", expected_nonce="nonce-abc", now=now
        )
    bool_exp = _make_id_token(key, {**base_claims, "exp": True})
    with pytest.raises(OIDCError, match="expired"):
        verify_id_token(
            bool_exp, jwks=jwks, client_id="client-123", expected_nonce="nonce-abc", now=now
        )


def test_google_oidc_client_pkce_and_token_exchange() -> None:
    key, jwks = _generate_rsa_jwk()
    st = new_oidc_state()
    captured_form: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/.well-known/openid-configuration":
            return httpx.Response(
                200,
                json={
                    "authorization_endpoint": "https://accounts.google.com/o/oauth2/v2/auth",
                    "token_endpoint": "https://oauth2.googleapis.com/token",
                    "jwks_uri": "https://www.googleapis.com/oauth2/v3/certs",
                },
            )
        if request.url.path == "/token":
            parsed = parse_qs(request.content.decode("utf-8"))
            captured_form.update({k: v[0] for k, v in parsed.items()})
            token = _make_id_token(
                key,
                {
                    "iss": "https://accounts.google.com",
                    "aud": "cid-1",
                    "exp": int(time.time()) + 300,
                    "nonce": st.nonce,
                    "sub": "sub-999",
                    "email": "designer@gglife.in",
                    "email_verified": True,
                    "name": "Priya",
                },
            )
            return httpx.Response(200, json={"id_token": token, "access_token": "ignored"})
        if request.url.path == "/oauth2/v3/certs":
            return httpx.Response(
                200, content=json.dumps(jwks), headers={"content-type": "application/json"}
            )
        return httpx.Response(404)

    http = httpx.Client(transport=httpx.MockTransport(handler))
    client = GoogleOIDCClient(
        client_id="cid-1",
        client_secret="csec-1",
        redirect_uri="http://localhost:8000/api/v1/auth/google/callback",
        discovery_url="https://accounts.google.com/.well-known/openid-configuration",
        http_client=http,
    )
    url = client.build_authorization_url(st)
    qs = parse_qs(urlsplit(url).query)
    assert qs["code_challenge"] == [create_s256_code_challenge(st.code_verifier)]
    assert qs["code_challenge_method"] == ["S256"]
    assert qs["nonce"] == [st.nonce]
    assert qs["state"] == [st.state]

    identity = client.exchange_code(code="auth-code-1", oidc_state=st)
    assert identity.sub == "sub-999"
    assert identity.email == "designer@gglife.in"
    assert captured_form["code_verifier"] == st.code_verifier
    assert captured_form["code"] == "auth-code-1"


def test_google_endpoints_absent_in_dev_mode(client: TestClient) -> None:
    assert client.get("/api/v1/auth/google/start", follow_redirects=False).status_code == 404
    assert client.get("/api/v1/auth/google/callback", follow_redirects=False).status_code == 404


def test_google_start_503_when_unconfigured() -> None:
    settings = Settings(env=Environment.TEST, auth_mode=AuthMode.GOOGLE, _env_file=None)
    with TestClient(create_app(settings)) as client:
        resp = client.get("/api/v1/auth/google/start", follow_redirects=False)
        assert resp.status_code == 503


def test_google_oidc_full_allow_list_and_sub_binding_flow() -> None:
    settings = _google_settings()
    app = create_app(settings)
    users: UserService = app.state.users
    seeded = users.seed_admin(email="admin@gglife.in", display_name="GG Admin")

    stub = _StubOIDCClient(
        OIDCIdentity(
            sub="google-sub-admin-1",
            email="admin@gglife.in",
            email_verified=True,
            name="GG Admin",
        )
    )
    app.state.oidc_client = stub

    with TestClient(app) as client:
        start = client.get("/api/v1/auth/google/start", follow_redirects=False)
        assert start.status_code == 302
        assert "accounts.google.com" in start.headers["location"]
        assert OIDC_STATE_COOKIE in client.cookies
        assert stub.last_state is not None

        cb = client.get(
            "/api/v1/auth/google/callback",
            params={"code": "good-code", "state": stub.last_state.state},
            follow_redirects=False,
        )
        assert cb.status_code == 302
        assert cb.headers["location"] == "http://localhost:5173/"

        me = client.get("/api/v1/auth/session")
        assert me.status_code == 200
        assert me.json()["id"] == seeded.id
        assert me.json()["roles"] == ["admin"]

        # Verify google_sub was bound and subsequent sign-in survives an email rename.
        stub.identity = OIDCIdentity(
            sub="google-sub-admin-1",
            email="lead-admin@gglife.in",
            email_verified=True,
            name="GG Admin",
        )
        start2 = client.get("/api/v1/auth/google/start", follow_redirects=False)
        assert start2.status_code == 302
        assert stub.last_state is not None
        cb2 = client.get(
            "/api/v1/auth/google/callback",
            params={"code": "second-code", "state": stub.last_state.state},
            follow_redirects=False,
        )
        assert cb2.status_code == 302
        assert client.get("/api/v1/auth/session").json()["email"] == "lead-admin@gglife.in"

        # Audit log should record sign_in and email_changed.
        logs = client.get("/api/v1/audit-logs").json()["items"]
        actions = [entry["action"] for entry in logs]
        assert "auth.email_changed" in actions
        assert actions.count("auth.sign_in") == 2


def test_google_callback_refuses_unlisted_unverified_and_domain_mismatch() -> None:
    settings = _google_settings(allowed_email_domains="gglife.in")
    app = create_app(settings)
    users: UserService = app.state.users
    users.seed_admin(email="admin@gglife.in", display_name="Admin")

    stub = _StubOIDCClient()
    app.state.oidc_client = stub

    with TestClient(app) as client:
        for identity in (
            OIDCIdentity(sub="s1", email="stranger@gglife.in", email_verified=True, name="X"),
            OIDCIdentity(sub="s2", email="admin@gglife.in", email_verified=False, name="X"),
            OIDCIdentity(sub="s3", email="outsider@other.com", email_verified=True, name="X"),
        ):
            stub.identity = identity
            client.get("/api/v1/auth/google/start", follow_redirects=False)
            assert stub.last_state is not None
            resp = client.get(
                "/api/v1/auth/google/callback",
                params={"code": "c", "state": stub.last_state.state},
                follow_redirects=False,
            )
            assert resp.status_code == 302
            assert resp.headers["location"] == "http://localhost:5173/account-not-allowed"
            assert client.get("/api/v1/auth/session").status_code == 401

        # Unauthenticated OAuth error without valid state cookie must NOT write to audit_logs.
        client.cookies.clear()
        unauth_err = client.get(
            "/api/v1/auth/google/callback",
            params={"error": "x" * 500},
            follow_redirects=False,
        )
        assert unauth_err.status_code == 302
        assert unauth_err.headers["location"] == "http://localhost:5173/sign-in?error=oauth_denied"
        rows_before, _ = app.state.audit.list_entries(action="auth.sign_in_refused")
        assert all(r.details.get("reason") != "oauth_error" for r in rows_before)

        # Authenticated OAuth error with genuine state cookie IS audit-logged (and bounded).
        client.get("/api/v1/auth/google/start", follow_redirects=False)
        assert stub.last_state is not None
        err = client.get(
            "/api/v1/auth/google/callback",
            params={"error": "access_denied", "state": stub.last_state.state},
            follow_redirects=False,
        )
        assert err.status_code == 302
        assert err.headers["location"] == "http://localhost:5173/sign-in?error=oauth_denied"

        # Missing or mismatched state returns 400.
        assert client.get("/api/v1/auth/google/callback", follow_redirects=False).status_code == 400
        client.get("/api/v1/auth/google/start", follow_redirects=False)
        bad_state = client.get(
            "/api/v1/auth/google/callback",
            params={"code": "c", "state": "wrong-state"},
            follow_redirects=False,
        )
        assert bad_state.status_code == 400

    # All refusals were audit-logged.
    rows, _ = app.state.audit.list_entries(action="auth.sign_in_refused")
    reasons = {r.details.get("reason") for r in rows}
    assert reasons == {
        "not_allow_listed",
        "email_not_verified",
        "domain_not_allowed",
        "oauth_error",
    }


def test_google_refuses_inactive_user_and_sub_mismatch() -> None:
    settings = _google_settings()
    app = create_app(settings)
    users: UserService = app.state.users
    admin = users.seed_admin(email="admin@gglife.in", display_name="Admin")
    designer = users.invite_user(
        email="coach@gglife.in",
        display_name="Coach",
        roles=[Role.DESIGNER],
        actor=User(
            id=admin.id,
            email=admin.email,
            display_name=admin.display_name,
            roles=frozenset({Role.ADMIN}),
        ),
    )
    # First sign-in binds sub-1.
    bound = users.authenticate_google(
        OIDCIdentity(sub="sub-1", email="coach@gglife.in", email_verified=True, name="Coach")
    )
    assert bound is not None

    # A different Google sub claiming the same email is refused (sub_mismatch).
    assert (
        users.authenticate_google(
            OIDCIdentity(sub="sub-impostor", email="coach@gglife.in", email_verified=True, name="X")
        )
        is None
    )

    # Deactivating the user blocks sign-in by sub.
    users.update_user(
        user_id=designer.id,
        display_name=None,
        roles=None,
        active=False,
        actor=User(
            id=admin.id,
            email=admin.email,
            display_name=admin.display_name,
            roles=frozenset({Role.ADMIN}),
        ),
        sessions=app.state.sessions,
    )
    assert (
        users.authenticate_google(
            OIDCIdentity(sub="sub-1", email="coach@gglife.in", email_verified=True, name="Coach")
        )
        is None
    )


def test_session_secret_validation_and_deployed_requirement() -> None:
    # Empty or short explicit secret is rejected everywhere.
    for bad in ("", "too-short", " " * 40):
        with pytest.raises(ValidationError, match="ONEBE_SESSION_SECRET"):
            Settings(
                env=Environment.TEST, auth_mode=AuthMode.DEV, session_secret=bad, _env_file=None
            )

    # Deployed environment with Google OIDC configured requires an explicit secret.
    with pytest.raises(ValidationError, match="ONEBE_SESSION_SECRET"):
        Settings(
            env=Environment.PRODUCTION,
            auth_mode=AuthMode.GOOGLE,
            google_client_id="cid",
            google_client_secret="csec",
            google_redirect_uri="https://onebe.example/api/v1/auth/google/callback",
            _env_file=None,
        )

    # With an explicit 32+ char secret, deployed Google OIDC succeeds.
    ok = Settings(
        env=Environment.PRODUCTION,
        auth_mode=AuthMode.GOOGLE,
        google_client_id="cid",
        google_client_secret="csec",
        google_redirect_uri="https://onebe.example/api/v1/auth/google/callback",
        session_secret="a" * 32,
        _env_file=None,
    )
    assert ok.signing_secret == "a" * 32


def test_google_oidc_client_wraps_network_and_json_errors() -> None:
    def boom(_request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("upstream down")

    client = GoogleOIDCClient(
        client_id="cid",
        client_secret="csec",
        redirect_uri="http://localhost:8000/api/v1/auth/google/callback",
        discovery_url="https://accounts.google.com/.well-known/openid-configuration",
        http_client=httpx.Client(transport=httpx.MockTransport(boom)),
    )
    with pytest.raises(OIDCError, match="metadata request failed"):
        client.build_authorization_url(new_oidc_state())

    def bad_json(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="<html>not json</html>")

    client2 = GoogleOIDCClient(
        client_id="cid",
        client_secret="csec",
        redirect_uri="http://localhost:8000/api/v1/auth/google/callback",
        discovery_url="https://accounts.google.com/.well-known/openid-configuration",
        http_client=httpx.Client(transport=httpx.MockTransport(bad_json)),
    )
    with pytest.raises(OIDCError, match="not valid JSON"):
        client2.build_authorization_url(new_oidc_state())


def test_email_change_collision_writes_audit_log() -> None:
    settings = _google_settings()
    app = create_app(settings)
    users: UserService = app.state.users
    admin = users.seed_admin(email="admin@gglife.in", display_name="Admin")
    actor = User(
        id=admin.id,
        email=admin.email,
        display_name=admin.display_name,
        roles=frozenset({Role.ADMIN}),
    )
    users.invite_user(
        email="taken@gglife.in", display_name="Taken", roles=[Role.VIEWER], actor=actor
    )
    assert (
        users.authenticate_google(
            OIDCIdentity(
                sub="sub-admin", email="admin@gglife.in", email_verified=True, name="Admin"
            )
        )
        is not None
    )
    # Same sub tries to rename to another existing user's email -> skipped & audited.
    again = users.authenticate_google(
        OIDCIdentity(sub="sub-admin", email="taken@gglife.in", email_verified=True, name="Admin")
    )
    assert again is not None
    assert again.email == "admin@gglife.in"
    entries, _ = app.state.audit.list_entries(action="auth.email_change_skipped")
    assert len(entries) == 1
    assert entries[0].details["attempted_email"] == "taken@gglife.in"
