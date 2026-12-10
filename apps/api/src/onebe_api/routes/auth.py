"""Authentication endpoints. Phase 1: dev sign-in only (local/test). Google OIDC: Phase 3."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, ConfigDict

from onebe_api.config import AuthMode, Settings, get_settings
from onebe_api.csrf import CSRF_COOKIE, new_token, verify_csrf
from onebe_api.security import (
    ALL_ROLES,
    SESSION_COOKIE,
    Role,
    SessionStore,
    User,
    get_session_store,
    public_route,
    require_roles,
)

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])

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


@router.get("/session", response_model=UserOut)
def get_session(user: Annotated[User, Depends(require_roles(*ALL_ROLES))]) -> UserOut:
    return UserOut.of(user)


@router.post("/dev-login", response_model=UserOut, dependencies=[Depends(public_route)])
def dev_login(
    body: DevLoginIn,
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    store: Annotated[SessionStore, Depends(get_session_store)],
) -> UserOut:
    """Local and test only (ADR 0008). Settings already refuse dev mode elsewhere."""
    if settings.auth_mode is not AuthMode.DEV:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found")
    user = DEV_USERS[body.role]
    # Rotate at sign-in (ADR 0008): the session the browser held before stops working.
    previous = request.cookies.get(SESSION_COOKIE)
    if previous:
        store.delete(previous)
    session_id = store.create(user)
    secure = settings.secure_cookies
    response.set_cookie(
        SESSION_COOKIE, session_id, httponly=True, secure=secure, samesite="lax", path="/"
    )
    response.set_cookie(
        CSRF_COOKIE, new_token(), httponly=False, secure=secure, samesite="lax", path="/"
    )
    return UserOut.of(user)


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(verify_csrf)],
)
def logout(
    request: Request,
    response: Response,
    _: Annotated[User, Depends(require_roles(*ALL_ROLES))],
    store: Annotated[SessionStore, Depends(get_session_store)],
) -> None:
    session_id = request.cookies.get(SESSION_COOKIE)
    if session_id:
        store.delete(session_id)
    response.delete_cookie(SESSION_COOKIE, path="/")
    response.delete_cookie(CSRF_COOKIE, path="/")
