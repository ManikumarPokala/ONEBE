"""SQLAlchemy 2.0 ORM models for ONEBE (ADR 0003, ADR 0004, ADR 0008).

Contract documents are stored as JSONB in PostgreSQL and plain JSON in in-memory SQLite tests.
"""

from __future__ import annotations

import secrets
import time
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

JSONDoc = JSON().with_variant(JSONB(), "postgresql")


def utcnow() -> datetime:
    return datetime.now(UTC)


_CROCKFORD = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"


def _encode_crockford(value: int, length: int) -> str:
    chars = ["0"] * length
    for idx in range(length - 1, -1, -1):
        chars[idx] = _CROCKFORD[value & 0x1F]
        value >>= 5
    return "".join(chars)


def new_id(prefix: str) -> str:
    """Generate a contract-valid prefixed ULID (`^[a-z]{2,5}_[0-9A-HJKMNP-TV-Z]{26}$`)."""
    ts_ms = int(time.time() * 1000)
    rand_bits = secrets.randbits(80)
    return f"{prefix}_{_encode_crockford(ts_ms, 10)}{_encode_crockford(rand_bits, 16)}"


class Base(DeclarativeBase):
    pass


class UserRow(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(72), primary_key=True)
    email: Mapped[str] = mapped_column(String(320), unique=True, nullable=False, index=True)
    google_sub: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    roles: Mapped[list[str]] = mapped_column(JSONDoc, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class SessionRow(Base):
    __tablename__ = "sessions"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(
        String(72), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )


class AuditLogRow(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(72), primary_key=True)
    actor_id: Mapped[str | None] = mapped_column(
        String(72), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    actor_email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    action: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    target_kind: Mapped[str] = mapped_column(String(48), nullable=False)
    target_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    details: Mapped[dict[str, Any]] = mapped_column(JSONDoc, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )


class CourseRow(Base):
    __tablename__ = "courses"

    id: Mapped[str] = mapped_column(String(72), primary_key=True)
    game: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    game_patch_version: Mapped[str] = mapped_column(String(64), nullable=False)
    topic: Mapped[str] = mapped_column(String(240), nullable=False)
    title: Mapped[str | None] = mapped_column(String(240), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    input_doc: Mapped[dict[str, Any]] = mapped_column(JSONDoc, nullable=False)
    plan_doc: Mapped[dict[str, Any] | None] = mapped_column(JSONDoc, nullable=True)
    course_doc: Mapped[dict[str, Any] | None] = mapped_column(JSONDoc, nullable=True)
    qa_report_doc: Mapped[dict[str, Any] | None] = mapped_column(JSONDoc, nullable=True)
    created_by: Mapped[str | None] = mapped_column(
        String(72), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )


class CourseVersionRow(Base):
    __tablename__ = "course_versions"
    __table_args__ = (UniqueConstraint("course_id", "version", name="uq_course_versions_num"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    course_id: Mapped[str] = mapped_column(
        String(72), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    snapshot: Mapped[dict[str, Any]] = mapped_column(JSONDoc, nullable=False)
    actor_id: Mapped[str | None] = mapped_column(
        String(72), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reason: Mapped[str] = mapped_column(String(120), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class LessonRow(Base):
    __tablename__ = "lessons"
    __table_args__ = (Index("ix_lessons_course_order", "course_id", "module_id", "order_index"),)

    id: Mapped[str] = mapped_column(String(72), primary_key=True)
    course_id: Mapped[str] = mapped_column(
        String(72), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    module_id: Mapped[str] = mapped_column(String(72), nullable=False)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    doc: Mapped[dict[str, Any]] = mapped_column(JSONDoc, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class AssessmentItemRow(Base):
    __tablename__ = "assessment_items"
    __table_args__ = (Index("ix_assessment_course_order", "course_id", "module_id", "order_index"),)

    id: Mapped[str] = mapped_column(String(72), primary_key=True)
    course_id: Mapped[str] = mapped_column(
        String(72), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    module_id: Mapped[str] = mapped_column(String(72), nullable=False)
    lesson_id: Mapped[str | None] = mapped_column(String(72), nullable=True)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    doc: Mapped[dict[str, Any]] = mapped_column(JSONDoc, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class RunRow(Base):
    __tablename__ = "runs"

    id: Mapped[str] = mapped_column(String(72), primary_key=True)
    course_id: Mapped[str] = mapped_column(
        String(72), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    started_by: Mapped[str | None] = mapped_column(
        String(72), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    target_kind: Mapped[str | None] = mapped_column(String(32), nullable=True)
    target_id: Mapped[str | None] = mapped_column(String(72), nullable=True)
    instructions: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Regeneration runs: the run whose step graph was copied, and the step keys regenerated.
    parent_run_id: Mapped[str | None] = mapped_column(
        String(72), ForeignKey("runs.id", ondelete="SET NULL"), nullable=True, index=True
    )
    target_step_keys: Mapped[list[str] | None] = mapped_column(JSONDoc, nullable=True)
    telemetry: Mapped[dict[str, Any]] = mapped_column(JSONDoc, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class RunStepRow(Base):
    __tablename__ = "run_steps"
    __table_args__ = (UniqueConstraint("run_id", "step_key", name="uq_run_steps_key"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(
        String(72), ForeignKey("runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    step_key: Mapped[str] = mapped_column(String(120), nullable=False)
    # Contract agent role (Run.steps[].agent) and the registered implementation that runs it.
    agent: Mapped[str] = mapped_column(String(48), nullable=False)
    agent_name: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    params: Mapped[dict[str, Any]] = mapped_column(JSONDoc, nullable=False, default=dict)
    output_schema: Mapped[str | None] = mapped_column(String(120), nullable=True)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    depends_on: Mapped[list[str]] = mapped_column(JSONDoc, nullable=False, default=list)
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    input_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    output_doc: Mapped[dict[str, Any] | None] = mapped_column(JSONDoc, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    telemetry: Mapped[dict[str, Any]] = mapped_column(JSONDoc, nullable=False, default=dict)
    lease_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    lease_owner: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # Earliest time the next attempt may run (retry backoff).
    available_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Regeneration runs: the step whose output this row carries over or replaces.
    source_step_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("run_steps.id", ondelete="SET NULL"), nullable=True
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ExportJobRow(Base):
    __tablename__ = "export_jobs"

    id: Mapped[str] = mapped_column(String(72), primary_key=True)
    course_id: Mapped[str] = mapped_column(
        String(72), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    course_version: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    requested_by: Mapped[str | None] = mapped_column(
        String(72), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    download_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    storage_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    manifest_summary: Mapped[dict[str, Any] | None] = mapped_column(JSONDoc, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class GamePackOverrideRow(Base):
    __tablename__ = "game_pack_overrides"

    pack_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False)
    updated_by: Mapped[str | None] = mapped_column(
        String(72), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class PlatformSettingRow(Base):
    __tablename__ = "platform_settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value_doc: Mapped[dict[str, Any]] = mapped_column(JSONDoc, nullable=False)
    updated_by: Mapped[str | None] = mapped_column(
        String(72), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class StoryboardSceneRow(Base):
    __tablename__ = "storyboard_scenes"
    __table_args__ = (
        Index(
            "ix_storyboard_scenes_course_lesson_order",
            "course_id",
            "lesson_id",
            "scene_order",
        ),
    )

    id: Mapped[str] = mapped_column(String(72), primary_key=True)
    course_id: Mapped[str] = mapped_column(
        String(72), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    lesson_id: Mapped[str] = mapped_column(
        String(72), ForeignKey("lessons.id", ondelete="CASCADE"), nullable=False, index=True
    )
    scene_order: Mapped[int] = mapped_column(Integer, nullable=False)
    visual_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    target_seconds: Mapped[float] = mapped_column(Float, nullable=False, default=8.0)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    scene_doc: Mapped[dict[str, Any]] = mapped_column(JSONDoc, nullable=False)
    updated_by: Mapped[str | None] = mapped_column(
        String(72), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class MediaAssetRow(Base):
    __tablename__ = "media_assets"

    id: Mapped[str] = mapped_column(String(72), primary_key=True)
    course_id: Mapped[str] = mapped_column(
        String(72), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    lesson_id: Mapped[str | None] = mapped_column(
        String(72), ForeignKey("lessons.id", ondelete="CASCADE"), nullable=True, index=True
    )
    scene_id: Mapped[str | None] = mapped_column(String(72), nullable=True)
    kind: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(120), nullable=False)
    storage_key: Mapped[str] = mapped_column(Text, nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    metadata_doc: Mapped[dict[str, Any]] = mapped_column(JSONDoc, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
