"""Tests for the operational CLI (seed-admin, migrate, downgrade)."""

from __future__ import annotations

from pathlib import Path

import pytest

from onebe_api import cli
from onebe_api.db import get_engine


def test_cli_migrate_seed_admin_and_downgrade(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    db_path = tmp_path / "cli_test.db"
    db_url = f"sqlite+pysqlite:///{db_path}"
    monkeypatch.setenv("ONEBE_ENV", "test")
    monkeypatch.setenv("ONEBE_AUTH_MODE", "dev")
    monkeypatch.setenv("ONEBE_DATABASE_URL", db_url)
    get_engine.cache_clear()

    assert cli.main(["migrate"]) == 0
    assert "migrated to head" in capsys.readouterr().out

    assert cli.main(["seed-admin", "--email", "Lead@GGLife.in", "--name", "Lead Admin"]) == 0
    first_out = capsys.readouterr().out
    assert "lead@gglife.in" in first_out

    # Second call is idempotent and keeps the same user id.
    assert cli.main(["seed-admin", "--email", "lead@gglife.in", "--name", "Lead Admin v2"]) == 0
    second_out = capsys.readouterr().out
    assert first_out.split("(")[1].rstrip(")\n") == second_out.split("(")[1].rstrip(")\n")

    assert cli.main(["downgrade", "--target", "base"]) == 0
    assert "downgraded to base" in capsys.readouterr().out
    get_engine.cache_clear()


def test_cli_requires_database_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ONEBE_DATABASE_URL", raising=False)
    monkeypatch.setenv("ONEBE_ENV", "test")
    monkeypatch.setenv("ONEBE_AUTH_MODE", "dev")
    with pytest.raises(SystemExit, match="ONEBE_DATABASE_URL"):
        cli.main(["migrate"])
