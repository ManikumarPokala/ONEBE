"""Allow-listed user repository and Google subject binding (ADR 0008, E03-S01)."""

from __future__ import annotations

import re
from collections.abc import Sequence

from fastapi import HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from onebe_api.audit import AuditService, build_entry
from onebe_api.models import UserRow, new_id, utcnow
from onebe_api.oidc import OIDCIdentity
from onebe_api.security import Role, SessionBackend, User

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def normalize_email(email: str) -> str:
    return email.strip().lower()


def validate_email_address(email: str) -> str:
    cleaned = normalize_email(email)
    if len(cleaned) > 320 or not _EMAIL_RE.match(cleaned):
        msg = "Must be a valid email address"
        raise ValueError(msg)
    return cleaned


def _email_domain(email: str) -> str:
    _, _, domain = normalize_email(email).partition("@")
    return domain


def row_to_user(row: UserRow) -> User:
    return User(
        id=row.id,
        email=row.email,
        display_name=row.display_name,
        roles=frozenset(Role(r) for r in row.roles),
    )


class UserService:
    """Manages allow-listed users, roles, Google `sub` binding and sign-in checks."""

    def __init__(
        self,
        session_factory: sessionmaker[Session],
        audit: AuditService,
        allowed_domains: frozenset[str] = frozenset(),
    ) -> None:
        self._factory = session_factory
        self._audit = audit
        self._allowed_domains = allowed_domains

    def _check_domain(self, email: str) -> bool:
        if not self._allowed_domains:
            return True
        return _email_domain(email) in self._allowed_domains

    def ensure_dev_users(self, dev_users: dict[Role, User]) -> None:
        """Seed deterministic dev users into the database when running in dev auth mode."""
        now = utcnow()
        with self._factory() as db:
            for user in dev_users.values():
                existing = db.get(UserRow, user.id)
                if existing is None:
                    db.add(
                        UserRow(
                            id=user.id,
                            email=normalize_email(user.email),
                            google_sub=None,
                            display_name=user.display_name,
                            roles=[r.value for r in sorted(user.roles, key=list(Role).index)],
                            active=True,
                            created_at=now,
                            updated_at=now,
                            last_login_at=None,
                        )
                    )
            db.commit()

    def seed_admin(self, *, email: str, display_name: str) -> UserRow:
        """Idempotently seed or promote the first Admin account (ADR 0008 CLI)."""
        norm = validate_email_address(email)
        clean_name = display_name.strip()
        if not clean_name or len(clean_name) > 120:
            raise ValueError("display_name must be 1 to 120 non-whitespace characters")
        if not self._check_domain(norm):
            raise ValueError(f"Email domain for {norm} is not in ONEBE_ALLOWED_EMAIL_DOMAINS")
        now = utcnow()
        with self._factory() as db:
            row = db.scalar(select(UserRow).where(UserRow.email == norm))
            if row is None:
                row = UserRow(
                    id=new_id("usr"),
                    email=norm,
                    google_sub=None,
                    display_name=clean_name,
                    roles=[Role.ADMIN.value],
                    active=True,
                    created_at=now,
                    updated_at=now,
                    last_login_at=None,
                )
                db.add(row)
                action = "user.admin_seeded"
            else:
                roles = set(row.roles)
                roles.add(Role.ADMIN.value)
                row.roles = [r.value for r in Role if r.value in roles]
                row.display_name = clean_name
                row.active = True
                row.updated_at = now
                action = "user.admin_updated"
            db.flush()
            db.add(
                build_entry(
                    action=action,
                    target_kind="user",
                    target_id=row.id,
                    actor_email=norm,
                    details={"email": norm, "roles": list(row.roles)},
                )
            )
            db.commit()
            db.refresh(row)
        return row

    def list_users(self) -> list[UserRow]:
        with self._factory() as db:
            return list(db.scalars(select(UserRow).order_by(UserRow.created_at, UserRow.id)).all())

    def invite_user(
        self,
        *,
        email: str,
        display_name: str,
        roles: Sequence[Role],
        actor: User,
    ) -> UserRow:
        norm = normalize_email(email)
        if not self._check_domain(norm):
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                "Email domain is not allowed by ONEBE_ALLOWED_EMAIL_DOMAINS",
            )
        ordered_roles = [r.value for r in Role if r in set(roles)]
        now = utcnow()
        with self._factory() as db:
            existing = db.scalar(select(UserRow).where(UserRow.email == norm))
            if existing is not None:
                raise HTTPException(
                    status.HTTP_409_CONFLICT, "A user with this email is already listed"
                )
            row = UserRow(
                id=new_id("usr"),
                email=norm,
                google_sub=None,
                display_name=display_name.strip(),
                roles=ordered_roles,
                active=True,
                created_at=now,
                updated_at=now,
                last_login_at=None,
            )
            db.add(row)
            try:
                db.flush()
                db.add(
                    build_entry(
                        action="user.invited",
                        target_kind="user",
                        target_id=row.id,
                        actor_id=actor.id,
                        actor_email=actor.email,
                        details={"email": row.email, "roles": ordered_roles},
                    )
                )
                db.commit()
            except IntegrityError as exc:
                db.rollback()
                raise HTTPException(
                    status.HTTP_409_CONFLICT, "A user with this email is already listed"
                ) from exc
            db.refresh(row)
        return row

    def update_user(
        self,
        *,
        user_id: str,
        display_name: str | None,
        roles: Sequence[Role] | None,
        active: bool | None,
        actor: User,
        sessions: SessionBackend,
    ) -> UserRow:
        with self._factory() as db:
            row = db.get(UserRow, user_id)
            if row is None:
                raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
            new_roles = (
                [r.value for r in Role if r in set(roles)] if roles is not None else list(row.roles)
            )
            new_active = active if active is not None else row.active
            losing_admin = (
                row.active
                and Role.ADMIN.value in row.roles
                and (not new_active or Role.ADMIN.value not in new_roles)
            )
            if losing_admin:
                other_admins = [
                    u
                    for u in db.scalars(select(UserRow).where(UserRow.active.is_(True))).all()
                    if u.id != row.id and Role.ADMIN.value in u.roles
                ]
                if not other_admins:
                    raise HTTPException(
                        status.HTTP_400_BAD_REQUEST,
                        "At least one active admin must remain",
                    )
            changes: dict[str, object] = {}
            if display_name is not None:
                row.display_name = display_name.strip()
                changes["display_name"] = row.display_name
            if roles is not None:
                changes["old_roles"] = list(row.roles)
                changes["roles"] = new_roles
                row.roles = new_roles
            deactivated = False
            if active is not None and active != row.active:
                row.active = active
                changes["active"] = active
                deactivated = not active
            row.updated_at = utcnow()
            db.add(
                build_entry(
                    action="user.updated",
                    target_kind="user",
                    target_id=row.id,
                    actor_id=actor.id,
                    actor_email=actor.email,
                    details=changes,
                )
            )
            db.commit()
            db.refresh(row)
        if deactivated:
            sessions.revoke_user(user_id)
        return row

    def record_dev_login(self, user: User) -> None:
        now = utcnow()
        with self._factory() as db:
            row = db.get(UserRow, user.id)
            if row is None:
                db.add(
                    UserRow(
                        id=user.id,
                        email=normalize_email(user.email),
                        google_sub=None,
                        display_name=user.display_name,
                        roles=[r.value for r in sorted(user.roles, key=list(Role).index)],
                        active=True,
                        created_at=now,
                        updated_at=now,
                        last_login_at=now,
                    )
                )
            else:
                row.last_login_at = now
                row.updated_at = now
            db.flush()
            db.add(
                build_entry(
                    action="auth.sign_in",
                    target_kind="user",
                    target_id=user.id,
                    actor_id=user.id,
                    actor_email=user.email,
                    details={"method": "dev"},
                )
            )
            db.commit()

    def authenticate_google(self, identity: OIDCIdentity) -> User | None:
        """Verify allow-list membership, bind/match google_sub, and audit-log outcome (ADR 0008)."""
        email = normalize_email(identity.email)
        if not identity.email_verified:
            self._audit.record(
                action="auth.sign_in_refused",
                target_kind="user",
                actor_email=email,
                details={"reason": "email_not_verified", "google_sub": identity.sub},
            )
            return None
        if not self._check_domain(email):
            self._audit.record(
                action="auth.sign_in_refused",
                target_kind="user",
                actor_email=email,
                details={"reason": "domain_not_allowed", "google_sub": identity.sub},
            )
            return None

        now = utcnow()
        email_changed: tuple[str, str, str] | None = None
        email_collision: tuple[str, str, str] | None = None
        with self._factory() as db:
            # Match on stable Google sub first (ADR 0008: emails can change or be reassigned).
            row = db.scalar(select(UserRow).where(UserRow.google_sub == identity.sub))
            if row is not None:
                if not row.active:
                    refused_id = row.id
                    refused_email = row.email
                    row = None
                    reason = "inactive"
                else:
                    if row.email != email:
                        # Ensure the new email does not collide with another user row.
                        collision = db.scalar(
                            select(UserRow).where(UserRow.email == email, UserRow.id != row.id)
                        )
                        if collision is None:
                            email_changed = (row.id, row.email, email)
                            row.email = email
                        else:
                            email_collision = (row.id, row.email, email)
                    row.last_login_at = now
                    row.updated_at = now
                    if email_changed is not None:
                        uid, old_email, new_email = email_changed
                        db.add(
                            build_entry(
                                action="auth.email_changed",
                                target_kind="user",
                                target_id=uid,
                                actor_id=uid,
                                actor_email=new_email,
                                details={"old_email": old_email, "new_email": new_email},
                            )
                        )
                    elif email_collision is not None:
                        uid, old_email, attempted_email = email_collision
                        db.add(
                            build_entry(
                                action="auth.email_change_skipped",
                                target_kind="user",
                                target_id=uid,
                                actor_id=uid,
                                actor_email=old_email,
                                details={
                                    "old_email": old_email,
                                    "attempted_email": attempted_email,
                                    "reason": "email_collision",
                                },
                            )
                        )
                    db.add(
                        build_entry(
                            action="auth.sign_in",
                            target_kind="user",
                            target_id=row.id,
                            actor_id=row.id,
                            actor_email=row.email,
                            details={"method": "google"},
                        )
                    )
                    db.commit()
                    db.refresh(row)
                    user = row_to_user(row)
                    reason = ""
            else:
                by_email = db.scalar(select(UserRow).where(UserRow.email == email))
                if by_email is None:
                    refused_id = None
                    refused_email = email
                    reason = "not_allow_listed"
                elif not by_email.active:
                    refused_id = by_email.id
                    refused_email = by_email.email
                    reason = "inactive"
                elif by_email.google_sub is not None and by_email.google_sub != identity.sub:
                    refused_id = by_email.id
                    refused_email = by_email.email
                    reason = "sub_mismatch"
                else:
                    by_email.google_sub = identity.sub
                    by_email.last_login_at = now
                    by_email.updated_at = now
                    db.add(
                        build_entry(
                            action="auth.sign_in",
                            target_kind="user",
                            target_id=by_email.id,
                            actor_id=by_email.id,
                            actor_email=by_email.email,
                            details={"method": "google"},
                        )
                    )
                    db.commit()
                    db.refresh(by_email)
                    user = row_to_user(by_email)
                    reason = ""

        if reason:
            self._audit.record(
                action="auth.sign_in_refused",
                target_kind="user",
                actor_id=refused_id,
                actor_email=refused_email,
                target_id=refused_id,
                details={"reason": reason, "google_sub": identity.sub},
            )
            return None

        return user


def get_user_service(request: Request) -> UserService:
    service: UserService = request.app.state.users
    return service
