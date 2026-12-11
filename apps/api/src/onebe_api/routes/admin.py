"""Admin endpoints for user allow-list management and audit log inspection (E03-S02, E03-S03)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field, field_validator

from onebe_api.admin_settings import AdminSettingsService, get_admin_settings_service
from onebe_api.audit import AuditService, InvalidCursorError, get_audit_service
from onebe_api.config import ModelApiStyle
from onebe_api.csrf import verify_csrf
from onebe_api.models import AuditLogRow, UserRow
from onebe_api.security import (
    Role,
    SessionBackend,
    User,
    get_session_store,
    require_roles,
)
from onebe_api.users import UserService, get_user_service, validate_email_address

router = APIRouter(prefix="/api/v1", tags=["admin"])


def _utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


def _utc_required(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


def _validate_unique_roles(roles: list[Role]) -> list[Role]:
    if len(set(roles)) != len(roles):
        msg = "Roles must not contain duplicates"
        raise ValueError(msg)
    return roles


class UserRecordOut(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    email: str
    display_name: str
    roles: list[Role]
    active: bool
    google_bound: bool
    created_at: datetime
    last_login_at: datetime | None = None

    @classmethod
    def from_row(cls, row: UserRow) -> UserRecordOut:
        return cls(
            id=row.id,
            email=row.email,
            display_name=row.display_name,
            roles=[Role(r) for r in row.roles],
            active=row.active,
            google_bound=row.google_sub is not None,
            created_at=_utc_required(row.created_at),
            last_login_at=_utc(row.last_login_at),
        )


class UserInviteIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=3, max_length=320)
    display_name: str = Field(min_length=1, max_length=120, pattern=r"\S")
    roles: list[Role] = Field(min_length=1)

    @field_validator("email")
    @classmethod
    def _valid_email(cls, value: str) -> str:
        return validate_email_address(value)

    @field_validator("roles")
    @classmethod
    def _unique_roles(cls, value: list[Role]) -> list[Role]:
        return _validate_unique_roles(value)


class UserUpdateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str | None = Field(default=None, min_length=1, max_length=120, pattern=r"\S")
    roles: list[Role] | None = Field(default=None, min_length=1)
    active: bool | None = None

    @field_validator("roles")
    @classmethod
    def _unique_roles(cls, value: list[Role] | None) -> list[Role] | None:
        if value is not None:
            return _validate_unique_roles(value)
        return value


class AuditLogEntryOut(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    actor_id: str | None = None
    actor_email: str | None = None
    action: str
    target_kind: str
    target_id: str | None = None
    details: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime

    @classmethod
    def from_row(cls, row: AuditLogRow) -> AuditLogEntryOut:
        return cls(
            id=row.id,
            actor_id=row.actor_id,
            actor_email=row.actor_email,
            action=row.action,
            target_kind=row.target_kind,
            target_id=row.target_id,
            details=dict(row.details) if row.details else {},
            created_at=_utc_required(row.created_at),
        )


class AuditLogPageOut(BaseModel):
    model_config = ConfigDict(frozen=True)

    items: list[AuditLogEntryOut]
    next_cursor: str | None = None


@router.get("/users", response_model=list[UserRecordOut])
def list_users(
    _: Annotated[User, Depends(require_roles(Role.ADMIN))],
    users: Annotated[UserService, Depends(get_user_service)],
) -> list[UserRecordOut]:
    return [UserRecordOut.from_row(row) for row in users.list_users()]


@router.post(
    "/users",
    response_model=UserRecordOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf)],
)
def invite_user(
    body: UserInviteIn,
    actor: Annotated[User, Depends(require_roles(Role.ADMIN))],
    users: Annotated[UserService, Depends(get_user_service)],
) -> UserRecordOut:
    row = users.invite_user(
        email=body.email,
        display_name=body.display_name,
        roles=body.roles,
        actor=actor,
    )
    return UserRecordOut.from_row(row)


@router.put(
    "/users/{user_id}",
    response_model=UserRecordOut,
    dependencies=[Depends(verify_csrf)],
)
def update_user(
    user_id: str,
    body: UserUpdateIn,
    actor: Annotated[User, Depends(require_roles(Role.ADMIN))],
    users: Annotated[UserService, Depends(get_user_service)],
    sessions: Annotated[SessionBackend, Depends(get_session_store)],
) -> UserRecordOut:
    if body.display_name is None and body.roles is None and body.active is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "At least one field must be provided")
    row = users.update_user(
        user_id=user_id,
        display_name=body.display_name,
        roles=body.roles,
        active=body.active,
        actor=actor,
        sessions=sessions,
    )
    return UserRecordOut.from_row(row)


class ModelSettingsUpdateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model_api_style: ModelApiStyle
    model_base_url: str | None = None
    model_id: str | None = Field(default=None, max_length=200)
    monthly_budget_usd: float = Field(ge=1.0, le=100_000.0)
    platform_monthly_usd: float = Field(ge=0.0, le=10_000.0)
    gpu_rate_usd_per_hour: float = Field(ge=0.0, le=100.0)


@router.get("/settings/models", response_model=dict[str, Any])
def get_model_settings(
    _: Annotated[User, Depends(require_roles(Role.ADMIN))],
    admin_settings: Annotated[AdminSettingsService, Depends(get_admin_settings_service)],
) -> dict[str, Any]:
    return admin_settings.get_model_settings()


@router.put(
    "/settings/models",
    response_model=dict[str, Any],
    dependencies=[Depends(verify_csrf)],
)
def update_model_settings(
    body: ModelSettingsUpdateIn,
    actor: Annotated[User, Depends(require_roles(Role.ADMIN))],
    admin_settings: Annotated[AdminSettingsService, Depends(get_admin_settings_service)],
) -> dict[str, Any]:
    return admin_settings.update_model_settings(
        model_api_style=body.model_api_style,
        model_base_url=body.model_base_url,
        model_id=body.model_id,
        monthly_budget_usd=body.monthly_budget_usd,
        platform_monthly_usd=body.platform_monthly_usd,
        gpu_rate_usd_per_hour=body.gpu_rate_usd_per_hour,
        actor=actor,
    )


@router.get("/settings/cost", response_model=dict[str, Any])
def get_cost_summary(
    _: Annotated[User, Depends(require_roles(Role.ADMIN))],
    admin_settings: Annotated[AdminSettingsService, Depends(get_admin_settings_service)],
    month: Annotated[str | None, Query(pattern=r"\S")] = None,
) -> dict[str, Any]:
    return admin_settings.get_cost_summary(month=month)


@router.get("/audit-logs", response_model=AuditLogPageOut)
def list_audit_logs(
    _: Annotated[User, Depends(require_roles(Role.ADMIN))],
    audit: Annotated[AuditService, Depends(get_audit_service)],
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    action: Annotated[str | None, Query(pattern=r"\S")] = None,
    cursor: Annotated[str | None, Query(pattern=r"\S")] = None,
) -> AuditLogPageOut:
    try:
        rows, next_cursor = audit.list_entries(limit=limit, action=action, cursor=cursor)
    except InvalidCursorError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return AuditLogPageOut(
        items=[AuditLogEntryOut.from_row(r) for r in rows],
        next_cursor=next_cursor,
    )
