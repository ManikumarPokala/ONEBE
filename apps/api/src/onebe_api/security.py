"""Sessions (in-memory and database-backed), current user and role guards (ADR 0008)."""

from __future__ import annotations

import hashlib
import secrets
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import Annotated, Protocol

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, sessionmaker

from onebe_api.models import SessionRow, UserRow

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


class SessionBackend(Protocol):
    def create(self, user: User) -> str: ...
    def get(self, session_id: str) -> User | None: ...
    def delete(self, session_id: str) -> None: ...
    def revoke_user(self, user_id: str) -> None: ...
    def __len__(self) -> int: ...


@dataclass
class _Session:
    user: User
    created: float
    last_seen: float


class SessionStore:
    """In-memory server-side sessions keyed by an opaque random id. Thread-safe."""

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

    def revoke_user(self, user_id: str) -> None:
        with self._lock:
            for key in [k for k, s in self._sessions.items() if s.user.id == user_id]:
                del self._sessions[key]


def _hash_token(session_id: str) -> str:
    return hashlib.sha256(session_id.encode("utf-8")).hexdigest()


def _as_utc(value: datetime) -> datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


class DatabaseSessionStore:
    """Database-backed server-side sessions (ADR 0008).

    Only the SHA-256 hash of the opaque cookie token is stored in the `sessions` table, so a
    read-only database disclosure cannot forge active cookies. Each lookup also checks that the
    backing user is still active and returns their current roles.
    """

    def __init__(
        self,
        session_factory: sessionmaker[Session],
        idle_seconds: int,
        absolute_seconds: int,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._factory = session_factory
        self._idle = timedelta(seconds=idle_seconds)
        self._absolute = timedelta(seconds=absolute_seconds)
        self._clock = clock or (lambda: datetime.now(UTC))

    def create(self, user: User) -> str:
        token = secrets.token_urlsafe(32)
        now = self._clock()
        idle_cutoff = now - self._idle
        with self._factory() as db:
            db.execute(
                delete(SessionRow).where(
                    (SessionRow.expires_at < now) | (SessionRow.last_seen_at < idle_cutoff)
                )
            )
            db.add(
                SessionRow(
                    token_hash=_hash_token(token),
                    user_id=user.id,
                    created_at=now,
                    last_seen_at=now,
                    expires_at=now + self._absolute,
                )
            )
            db.commit()
        return token

    def get(self, session_id: str) -> User | None:
        token_hash = _hash_token(session_id)
        now = self._clock()
        with self._factory() as db:
            row = db.get(SessionRow, token_hash)
            if row is None:
                return None
            if _as_utc(row.expires_at) < now or now - _as_utc(row.last_seen_at) > self._idle:
                db.delete(row)
                db.commit()
                return None
            user_row = db.get(UserRow, row.user_id)
            if user_row is None or not user_row.active:
                db.delete(row)
                db.commit()
                return None
            row.last_seen_at = now
            db.commit()
            return User(
                id=user_row.id,
                email=user_row.email,
                display_name=user_row.display_name,
                roles=frozenset(Role(r) for r in user_row.roles),
            )

    def delete(self, session_id: str) -> None:
        token_hash = _hash_token(session_id)
        with self._factory() as db:
            db.execute(delete(SessionRow).where(SessionRow.token_hash == token_hash))
            db.commit()

    def revoke_user(self, user_id: str) -> None:
        with self._factory() as db:
            db.execute(delete(SessionRow).where(SessionRow.user_id == user_id))
            db.commit()

    def __len__(self) -> int:
        with self._factory() as db:
            count = db.scalar(select(func.count()).select_from(SessionRow))
            return int(count or 0)


def get_session_store(request: Request) -> SessionBackend:
    store: SessionBackend = request.app.state.sessions
    return store


def current_user(
    request: Request, store: Annotated[SessionBackend, Depends(get_session_store)]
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
