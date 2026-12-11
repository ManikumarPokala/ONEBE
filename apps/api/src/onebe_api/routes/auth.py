"""Authentication endpoints: dev sign-in (local/test) and Google OIDC with PKCE (ADR 0008)."""

from __future__ import annotations

import hmac
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, ConfigDict

from onebe_api.audit import AuditService, get_audit_service
from onebe_api.config import AuthMode, Settings, get_settings
from onebe_api.csrf import CSRF_COOKIE, new_token, verify_csrf
from onebe_api.oidc import (
    OIDC_STATE_COOKIE,
    OIDC_STATE_TTL_SECONDS,
    OIDCClientProtocol,
    OIDCError,
    new_oidc_state,
    sign_state_cookie,
    verify_state_cookie,
)
from onebe_api.security import (
    ALL_ROLES,
    SESSION_COOKIE,
    Role,
    SessionBackend,
    User,
    get_session_store,
    public_route,
    require_roles,
)
from onebe_api.users import UserService, get_user_service

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])

OIDC_COOKIE_PATH = "/api/v1/auth/google"

# Seeded local users, one per role, so every journey can be exercised without Google.
DEV_USERS: dict[Role, User] = {
    role: User(
        id=f"usr_01JF00000000000000000000{index:02d}",
        email=f"dev-{role.value}@onebe.local",
        display_name=f"Dev {role.value.title()}",
        roles=frozenset({role}),
    )
    for index, role in enumerate(Role, start=1)
}


class UserOut(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    email: str
    display_name: str
    roles: list[Role]

    @classmethod
    def of(cls, user: User) -> UserOut:
        return cls(
            id=user.id,
            email=user.email,
            display_name=user.display_name,
            roles=sorted(user.roles, key=list(Role).index),
        )


class DevLoginIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Role = Role.DESIGNER


def _set_session_cookies(response: Response, *, session_id: str, settings: Settings) -> None:
    secure = settings.secure_cookies
    response.set_cookie(
        SESSION_COOKIE, session_id, httponly=True, secure=secure, samesite="lax", path="/"
    )
    response.set_cookie(
        CSRF_COOKIE, new_token(), httponly=False, secure=secure, samesite="lax", path="/"
    )


def _clear_oidc_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        OIDC_STATE_COOKIE,
        path=OIDC_COOKIE_PATH,
        httponly=True,
        secure=settings.secure_cookies,
        samesite="lax",
    )


def _clear_session_cookies(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        SESSION_COOKIE,
        path="/",
        httponly=True,
        secure=settings.secure_cookies,
        samesite="lax",
    )
    response.delete_cookie(
        CSRF_COOKIE,
        path="/",
        httponly=False,
        secure=settings.secure_cookies,
        samesite="lax",
    )


def _get_oidc_client(request: Request) -> OIDCClientProtocol:
    client: OIDCClientProtocol | None = getattr(request.app.state, "oidc_client", None)
    if client is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Google sign-in is not configured")
    return client


@router.get("/session", response_model=UserOut)
def get_session(user: Annotated[User, Depends(require_roles(*ALL_ROLES))]) -> UserOut:
    return UserOut.of(user)


@router.post("/dev-login", response_model=UserOut, dependencies=[Depends(public_route)])
def dev_login(
    body: DevLoginIn,
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    store: Annotated[SessionBackend, Depends(get_session_store)],
    users: Annotated[UserService, Depends(get_user_service)],
) -> UserOut:
    """Local and test only (ADR 0008). Settings already refuse dev mode elsewhere."""
    if settings.auth_mode is not AuthMode.DEV:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found")
    user = DEV_USERS[body.role]
    # Rotate at sign-in (ADR 0008): the session the browser held before stops working.
    previous = request.cookies.get(SESSION_COOKIE)
    if previous:
        store.delete(previous)
    users.record_dev_login(user)
    session_id = store.create(user)
    _set_session_cookies(response, session_id=session_id, settings=settings)
    return UserOut.of(user)


@router.get("/google/start", dependencies=[Depends(public_route)])
def google_start(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
) -> RedirectResponse:
    """Start Google OIDC sign-in with PKCE and an HMAC-signed HttpOnly state cookie."""
    if settings.auth_mode is not AuthMode.GOOGLE:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found")
    oidc_client = _get_oidc_client(request)
    oidc_state = new_oidc_state()
    try:
        auth_url = oidc_client.build_authorization_url(oidc_state)
    except OIDCError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc)) from exc
    redirect = RedirectResponse(url=auth_url, status_code=status.HTTP_302_FOUND)
    redirect.set_cookie(
        OIDC_STATE_COOKIE,
        sign_state_cookie(oidc_state, settings.signing_secret),
        httponly=True,
        secure=settings.secure_cookies,
        samesite="lax",
        max_age=OIDC_STATE_TTL_SECONDS,
        path=OIDC_COOKIE_PATH,
    )
    return redirect


@router.get("/google/callback", dependencies=[Depends(public_route)])
def google_callback(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
    store: Annotated[SessionBackend, Depends(get_session_store)],
    users: Annotated[UserService, Depends(get_user_service)],
    audit: Annotated[AuditService, Depends(get_audit_service)],
    code: Annotated[str | None, Query()] = None,
    state: Annotated[str | None, Query()] = None,
    error: Annotated[str | None, Query()] = None,
) -> RedirectResponse:
    """Complete Google OIDC sign-in, verify id_token, enforce allow-list and bind sub."""
    if settings.auth_mode is not AuthMode.GOOGLE:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found")

    if error:
        # Only audit-log provider errors tied to a genuine signed OIDC state cookie so
        # unauthenticated requests cannot flood audit_logs with arbitrary payloads.
        raw_cookie = request.cookies.get(OIDC_STATE_COOKIE)
        if raw_cookie:
            try:
                verified = verify_state_cookie(raw_cookie, settings.signing_secret)
            except OIDCError:
                verified = None
            if verified is not None and (
                state is None or hmac.compare_digest(verified.state, state)
            ):
                audit.record(
                    action="auth.sign_in_refused",
                    target_kind="user",
                    details={"reason": "oauth_error", "error": error.strip()[:100]},
                )
        denied = RedirectResponse(
            url=f"{settings.web_origin}/sign-in?error=oauth_denied",
            status_code=status.HTTP_302_FOUND,
        )
        _clear_oidc_cookie(denied, settings)
        return denied

    if not code or not code.strip() or not state or not state.strip():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Missing authorization code or state")

    raw_cookie = request.cookies.get(OIDC_STATE_COOKIE)
    if not raw_cookie:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Missing OIDC state cookie")

    try:
        oidc_state = verify_state_cookie(raw_cookie, settings.signing_secret)
    except OIDCError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc

    if not hmac.compare_digest(oidc_state.state, state):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "OIDC state mismatch")

    oidc_client = _get_oidc_client(request)
    try:
        identity = oidc_client.exchange_code(code=code, oidc_state=oidc_state)
    except OIDCError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc

    user = users.authenticate_google(identity)
    if user is None:
        refused = RedirectResponse(
            url=f"{settings.web_origin}/account-not-allowed",
            status_code=status.HTTP_302_FOUND,
        )
        _clear_oidc_cookie(refused, settings)
        return refused

    previous = request.cookies.get(SESSION_COOKIE)
    if previous:
        store.delete(previous)
    session_id = store.create(user)
    redirect = RedirectResponse(
        url=f"{settings.web_origin}/",
        status_code=status.HTTP_302_FOUND,
    )
    _clear_oidc_cookie(redirect, settings)
    _set_session_cookies(redirect, session_id=session_id, settings=settings)
    return redirect


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(verify_csrf)],
)
def logout(
    request: Request,
    response: Response,
    user: Annotated[User, Depends(require_roles(*ALL_ROLES))],
    settings: Annotated[Settings, Depends(get_settings)],
    store: Annotated[SessionBackend, Depends(get_session_store)],
    audit: Annotated[AuditService, Depends(get_audit_service)],
) -> None:
    session_id = request.cookies.get(SESSION_COOKIE)
    if session_id:
        store.delete(session_id)
    audit.record(
        action="auth.sign_out",
        target_kind="user",
        target_id=user.id,
        actor_id=user.id,
        actor_email=user.email,
    )
    _clear_session_cookies(response, settings)
