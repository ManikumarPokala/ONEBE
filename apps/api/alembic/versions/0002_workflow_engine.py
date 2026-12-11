"""Workflow engine: step leases, backoff, provenance, and the Procrastinate job queue (ADR 0004).

Adds to `run_steps`: the agent implementation name, static step parameters, the output JSON
Schema id, the lease owner, the earliest time a retry may run, and the step a regeneration
run copied its output from. Adds to `runs`: the source run of a regeneration and its target
step keys. Then installs the Procrastinate 3.12.0 schema from a vendored, unmodified copy
(`sql/procrastinate_3.12.0_schema.sql`), so the migration does not change when the package does.

Upgrading Procrastinate: add a new Alembic migration that runs each new file from
`procrastinate/sql/migrations/` in order (`procrastinate.contrib.alembic.migrations_utils.
run_procrastinate_sql`). `tests/test_engine_migration.py` fails until that is done.

Revision ID: 0002_workflow_engine
Revises: 0001_initial_schema
Create Date: 2026-12-11
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "0002_workflow_engine"
down_revision: str | Sequence[str] | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSONDoc = sa.JSON().with_variant(JSONB(), "postgresql")
PROCRASTINATE_SCHEMA = Path(__file__).parent / "sql" / "procrastinate_3.12.0_schema.sql"

DROP_PROCRASTINATE = """
DROP TABLE IF EXISTS procrastinate_events, procrastinate_periodic_defers, procrastinate_jobs,
    procrastinate_workers CASCADE;
DO $$
DECLARE r record;
BEGIN
    FOR r IN
        SELECT p.oid::regprocedure AS signature
        FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
        WHERE n.nspname = current_schema() AND p.proname LIKE 'procrastinate\\_%'
    LOOP
        EXECUTE 'DROP FUNCTION ' || r.signature || ' CASCADE';
    END LOOP;
END;
$$;
DROP TYPE IF EXISTS procrastinate_job_to_defer_v2, procrastinate_lock_mode,
    procrastinate_job_event_type, procrastinate_job_status CASCADE;
"""


def _execute_script(sql: str) -> None:
    """Run a multi-statement SQL script on the migration's own connection and transaction.

    psycopg runs a parameterless query as a script, and nothing in it is parsed for bind
    parameters, so the vendored file runs exactly as Procrastinate ships it.
    """
    dbapi_connection = op.get_bind().connection.dbapi_connection
    if dbapi_connection is None:  # pragma: no cover - Alembic always provides a connection
        raise RuntimeError("Alembic migration has no database connection")
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute(sql)
    finally:
        cursor.close()


def _is_postgres() -> bool:
    return op.get_bind().dialect.name == "postgresql"


def upgrade() -> None:
    # Batch mode keeps the CLI test's SQLite database working; on PostgreSQL it is plain ALTER.
    with op.batch_alter_table("run_steps") as batch:
        batch.add_column(
            sa.Column("agent_name", sa.String(length=80), nullable=False, server_default="")
        )
        batch.add_column(
            sa.Column("params", JSONDoc, nullable=False, server_default=sa.text("'{}'"))
        )
        batch.add_column(sa.Column("output_schema", sa.String(length=120), nullable=True))
        batch.add_column(sa.Column("lease_owner", sa.String(length=64), nullable=True))
        batch.add_column(sa.Column("available_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("source_step_id", sa.Integer(), nullable=True))
        batch.create_foreign_key(
            "fk_run_steps_source_step_id",
            "run_steps",
            ["source_step_id"],
            ["id"],
            ondelete="SET NULL",
        )
    with op.batch_alter_table("runs") as batch:
        batch.add_column(sa.Column("parent_run_id", sa.String(length=72), nullable=True))
        batch.add_column(sa.Column("target_step_keys", JSONDoc, nullable=True))
        batch.create_foreign_key(
            "fk_runs_parent_run_id", "runs", ["parent_run_id"], ["id"], ondelete="SET NULL"
        )
        batch.create_index("ix_runs_parent_run_id", ["parent_run_id"], unique=False)

    if _is_postgres():
        _execute_script(PROCRASTINATE_SCHEMA.read_text(encoding="utf-8"))


def downgrade() -> None:
    if _is_postgres():
        _execute_script(DROP_PROCRASTINATE)

    with op.batch_alter_table("runs") as batch:
        batch.drop_index("ix_runs_parent_run_id")
        batch.drop_constraint("fk_runs_parent_run_id", type_="foreignkey")
        batch.drop_column("target_step_keys")
        batch.drop_column("parent_run_id")
    with op.batch_alter_table("run_steps") as batch:
        batch.drop_constraint("fk_run_steps_source_step_id", type_="foreignkey")
        batch.drop_column("source_step_id")
        batch.drop_column("available_at")
        batch.drop_column("lease_owner")
        batch.drop_column("output_schema")
        batch.drop_column("params")
        batch.drop_column("agent_name")
