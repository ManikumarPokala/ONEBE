"""Audit log persistence and query service (PRD §12, E03-S03)."""

from __future__ import annotations

from typing import Any

from fastapi import Request
from sqlalchemy import desc, select
from sqlalchemy.orm import Session, sessionmaker

from onebe_api.models import AuditLogRow, new_id, utcnow


class InvalidCursorError(ValueError):
    """Raised when a pagination cursor does not reference a known audit record."""


def build_entry(
    *,
    action: str,
    target_kind: str,
    actor_id: str | None = None,
    actor_email: str | None = None,
    target_id: str | None = None,
    details: dict[str, Any] | None = None,
) -> AuditLogRow:
    """Build an audit record for a caller that adds it to its own transaction."""
    return AuditLogRow(
        id=new_id("aud"),
        actor_id=actor_id,
        actor_email=actor_email,
        action=action,
        target_kind=target_kind,
        target_id=target_id,
        details=dict(details) if details else {},
        created_at=utcnow(),
    )


class AuditService:
    """Writes immutable audit records and supports Admin inspection."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._factory = session_factory

    def record(
        self,
        *,
        action: str,
        target_kind: str,
        actor_id: str | None = None,
        actor_email: str | None = None,
        target_id: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> AuditLogRow:
        row = build_entry(
            action=action,
            target_kind=target_kind,
            actor_id=actor_id,
            actor_email=actor_email,
            target_id=target_id,
            details=details,
        )
        with self._factory() as db:
            db.add(row)
            db.commit()
            db.refresh(row)
        return row

    def list_entries(
        self,
        *,
        limit: int = 50,
        action: str | None = None,
        cursor: str | None = None,
    ) -> tuple[list[AuditLogRow], str | None]:
        with self._factory() as db:
            stmt = select(AuditLogRow).order_by(desc(AuditLogRow.created_at), desc(AuditLogRow.id))
            if action:
                stmt = stmt.where(AuditLogRow.action == action)
            if cursor:
                anchor = db.get(AuditLogRow, cursor)
                if anchor is None:
                    raise InvalidCursorError("Unknown audit log cursor")
                stmt = stmt.where(
                    (AuditLogRow.created_at < anchor.created_at)
                    | ((AuditLogRow.created_at == anchor.created_at) & (AuditLogRow.id < anchor.id))
                )
            rows = list(db.scalars(stmt.limit(limit + 1)).all())
        if len(rows) > limit:
            return rows[:limit], rows[limit - 1].id
        return rows, None


def get_audit_service(request: Request) -> AuditService:
    service: AuditService = request.app.state.audit
    return service
