"""Storyboard scenes and media asset catalog tables (E11-S01-S08, E12, E13).

Revision ID: 0004_media_assets
Revises: 0003_export_jobs
Create Date: 2026-12-11
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004_media_assets"
down_revision: str | Sequence[str] | None = "0003_export_jobs"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSONDoc = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.create_table(
        "storyboard_scenes",
        sa.Column("id", sa.String(length=72), primary_key=True),
        sa.Column(
            "course_id",
            sa.String(length=72),
            sa.ForeignKey("courses.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "lesson_id",
            sa.String(length=72),
            sa.ForeignKey("lessons.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("scene_order", sa.Integer(), nullable=False),
        sa.Column("visual_kind", sa.String(length=32), nullable=False),
        sa.Column("target_seconds", sa.Float(), nullable=False, server_default="8.0"),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("fingerprint", sa.String(length=64), nullable=False),
        sa.Column("scene_doc", JSONDoc, nullable=False),
        sa.Column(
            "updated_by",
            sa.String(length=72),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_storyboard_scenes_course_id", "storyboard_scenes", ["course_id"])
    op.create_index("ix_storyboard_scenes_lesson_id", "storyboard_scenes", ["lesson_id"])
    op.create_index(
        "ix_storyboard_scenes_course_lesson_order",
        "storyboard_scenes",
        ["course_id", "lesson_id", "scene_order"],
    )

    op.create_table(
        "media_assets",
        sa.Column("id", sa.String(length=72), primary_key=True),
        sa.Column(
            "course_id",
            sa.String(length=72),
            sa.ForeignKey("courses.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "lesson_id",
            sa.String(length=72),
            sa.ForeignKey("lessons.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("scene_id", sa.String(length=72), nullable=True),
        sa.Column("kind", sa.String(length=40), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("mime_type", sa.String(length=120), nullable=False),
        sa.Column("storage_key", sa.Text(), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("metadata_doc", JSONDoc, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_media_assets_course_id", "media_assets", ["course_id"])
    op.create_index("ix_media_assets_lesson_id", "media_assets", ["lesson_id"])
    op.create_index("ix_media_assets_kind", "media_assets", ["kind"])


def downgrade() -> None:
    op.drop_index("ix_media_assets_kind", table_name="media_assets")
    op.drop_index("ix_media_assets_lesson_id", table_name="media_assets")
    op.drop_index("ix_media_assets_course_id", table_name="media_assets")
    op.drop_table("media_assets")

    op.drop_index("ix_storyboard_scenes_course_lesson_order", table_name="storyboard_scenes")
    op.drop_index("ix_storyboard_scenes_lesson_id", table_name="storyboard_scenes")
    op.drop_index("ix_storyboard_scenes_course_id", table_name="storyboard_scenes")
    op.drop_table("storyboard_scenes")
