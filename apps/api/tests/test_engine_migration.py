"""Procrastinate's schema ships in Alembic migration 0002 (ADR 0004 implementation notes)."""

from __future__ import annotations

import re
from importlib import resources
from pathlib import Path

import procrastinate
from procrastinate.schema import SchemaManager

VERSIONS = Path(__file__).resolve().parents[1] / "alembic" / "versions"
VENDORED = VERSIONS / "sql" / "procrastinate_3.12.0_schema.sql"
BASELINE = "03.12.00_51"  # the last Procrastinate migration included in the vendored schema


def test_vendored_schema_is_the_unmodified_procrastinate_schema() -> None:
    assert procrastinate.__version__ == "3.12.0", (
        f"Procrastinate version changed to {procrastinate.__version__}; "
        f"re-verify {VENDORED.name} against SchemaManager.get_schema()"
    )
    vendored = VENDORED.read_text(encoding="utf-8")
    body = vendored.split("\n\n", 1)[1]  # drop the provenance header
    assert body == SchemaManager.get_schema()


def test_every_newer_procrastinate_migration_has_an_alembic_migration() -> None:
    """Upgrading Procrastinate fails here until an Alembic migration runs its new SQL files."""
    shipped = sorted(
        entry.name
        for entry in resources.files("procrastinate.sql.migrations").iterdir()
        if entry.name.endswith(".sql")
    )
    newer = [name for name in shipped if name[: len(BASELINE)] > BASELINE]
    alembic_sources = "\n".join(path.read_text() for path in VERSIONS.glob("*.py"))
    missing = [name for name in newer if name not in alembic_sources]
    assert missing == [], f"add an Alembic migration that runs {missing}"
    assert any(re.match(rf"{re.escape(BASELINE)}_", name) for name in shipped)
