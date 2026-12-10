"""Sessions, current user and role guards (ADR 0008).

The Phase 1 skeleton keeps sessions in process memory and offers only the dev sign-in.
Phase 3 (E03-S01, E03-S05) moves users and sessions to PostgreSQL and adds Google OIDC.
"""

from __future__ import annotations

import secrets
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status

SESSION_COOKIE = "onebe_session"


class Role(StrEnum):
    ADMIN = "admin"
    DESIGNER = "designer"
    REVIEWER = "reviewer"
    VIEWER = "viewer"


ALL_ROLES: frozenset[Role] = frozenset(Role)


@dataclass(frozen=True)
class User:
    id: str
    email: str
    display_name: str
    roles: frozenset[Role]


@dataclass
class _Session:
    user: User
    created: float
    last_seen: float


class SessionStore:
    """Server-side sessions keyed by an opaque random id. Thread-safe."""

    def __init__(self, idle_seconds: int, absolute_seconds: int) -> None:
        self._idle = idle_seconds
        self._absolute = absolute_seconds
        self._sessions: dict[str, _Session] = {}
        self._lock = threading.Lock()

    def _expired(self, session: _Session, now: float) -> bool:
        return now - session.last_seen > self._idle or now - session.created > self._absolute

    def create(self, user: User) -> str:
        session_id = secrets.token_urlsafe(32)
        now = time.monotonic()
        with self._lock:
            # Sweep abandoned sessions so memory stays bounded between restarts.
            for stale in [k for k, s in self._sessions.items() if self._expired(s, now)]:
                del self._sessions[stale]
            self._sessions[session_id] = _Session(user=user, created=now, last_seen=now)
        return session_id

    def __len__(self) -> int:
        with self._lock:
            return len(self._sessions)

    def get(self, session_id: str) -> User | None:
        now = time.monotonic()
        with self._lock:
            session = self._sessions.get(session_id)
            if session is None:
                return None
            if self._expired(session, now):
                del self._sessions[session_id]
                return None
            session.last_seen = now
            return session.user

    def delete(self, session_id: str) -> None:
        with self._lock:
            self._sessions.pop(session_id, None)


def get_session_store(request: Request) -> SessionStore:
    store: SessionStore = request.app.state.sessions
    return store


def current_user(
    request: Request, store: Annotated[SessionStore, Depends(get_session_store)]
) -> User:
    session_id = request.cookies.get(SESSION_COOKIE)
    user = store.get(session_id) if session_id else None
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not signed in")
    return user


def require_roles(*allowed: Role) -> Callable[..., User]:
    """Dependency factory. Every /api route must use it (enforced by tests/test_route_guards.py)."""
    allowed_set = frozenset(allowed)

    def guard(user: Annotated[User, Depends(current_user)]) -> User:
        if not user.roles & allowed_set:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Your role does not allow this action")
        return user

    guard.onebe_allowed_roles = allowed_set  # type: ignore[attr-defined]
    return guard


def public_route() -> None:
    """Marks a route as deliberately public (sign-in). Recognised by the route guard test."""


public_route.onebe_public = True  # type: ignore[attr-defined]
