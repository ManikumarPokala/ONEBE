"""Add Phase 6 export package metadata columns and admin settings tables (E14, E20).

Revision ID: 0005_phase6_export_and_settings
Revises: 0004_media_assets
Create Date: 2026-12-12
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005_phase6_export_and_settings"
down_revision: str | Sequence[str] | None = "0004_media_assets"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSONDoc = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.add_column("export_jobs", sa.Column("storage_key", sa.Text(), nullable=True))
    op.add_column("export_jobs", sa.Column("size_bytes", sa.Integer(), nullable=True))
    op.add_column("export_jobs", sa.Column("sha256", sa.String(length=64), nullable=True))
    op.add_column("export_jobs", sa.Column("manifest_summary", JSONDoc, nullable=True))
    op.add_column("export_jobs", sa.Column("error", sa.Text(), nullable=True))

    op.create_table(
        "game_pack_overrides",
        sa.Column("pack_id", sa.String(length=40), primary_key=True),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column(
            "updated_by",
            sa.String(length=72),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "platform_settings",
        sa.Column("key", sa.String(length=64), primary_key=True),
        sa.Column("value_doc", JSONDoc, nullable=False),
        sa.Column(
            "updated_by",
            sa.String(length=72),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("platform_settings")
    op.drop_table("game_pack_overrides")
    op.drop_column("export_jobs", "error")
    op.drop_column("export_jobs", "manifest_summary")
    op.drop_column("export_jobs", "sha256")
    op.drop_column("export_jobs", "size_bytes")
    op.drop_column("export_jobs", "storage_key")
