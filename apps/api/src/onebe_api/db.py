"""Database engine, session factory and Alembic migration helpers (ADR 0003)."""

from __future__ import annotations

import threading
from functools import lru_cache
from pathlib import Path
from typing import Any

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import ConnectionPoolEntry, StaticPool

from onebe_api.models import Base

API_ROOT = Path(__file__).resolve().parents[2]


def _enable_sqlite_fks(dbapi_conn: object, _record: object) -> None:
    cursor = getattr(dbapi_conn, "cursor", None)
    if callable(cursor):
        cur = cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()


class _SerializedStaticPool(StaticPool):
    """Serialize shared :memory: SQLite connection checkouts across threads safely."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._checkout_lock = threading.RLock()

    def _do_get(self) -> ConnectionPoolEntry:
        self._checkout_lock.acquire()
        try:
            return super()._do_get()
        except Exception:
            self._checkout_lock.release()
            raise

    def _do_return_conn(self, record: ConnectionPoolEntry) -> None:
        try:
            super()._do_return_conn(record)
        finally:
            self._checkout_lock.release()


def build_engine(url: str, *, pool_size: int = 5) -> Engine:
    """Create a SQLAlchemy engine for PostgreSQL or a SQLite test database."""
    if url.startswith("sqlite"):
        if ":memory:" in url:
            engine = create_engine(
                url,
                connect_args={"check_same_thread": False},
                poolclass=_SerializedStaticPool,
            )
        else:
            engine = create_engine(url, connect_args={"check_same_thread": False})
        event.listen(engine, "connect", _enable_sqlite_fks)
        return engine
    return create_engine(url, pool_pre_ping=True, pool_size=pool_size, max_overflow=0)


@lru_cache
def get_engine(url: str) -> Engine:
    return build_engine(url)


def make_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, expire_on_commit=False)


def ping(url: str) -> None:
    """Raise if the database cannot be reached."""
    with get_engine(url).connect() as connection:
        connection.execute(text("SELECT 1"))


def create_sqlite_schema(engine: Engine) -> None:
    """Create all tables for an ephemeral in-memory SQLite test database."""
    Base.metadata.create_all(engine)


def _alembic_root() -> Path:
    for candidate in (API_ROOT, Path.cwd(), Path("/app")):
        if (candidate / "alembic").is_dir():
            return candidate
    return API_ROOT


def alembic_include_object(
    object_: object,
    name: str | None,
    type_: str,
    reflected: bool,
    compare_to: object,
) -> bool:
    """Exclude Procrastinate-managed tables and their indexes from Alembic autogenerate."""
    del type_, reflected, compare_to
    if name and name.startswith("procrastinate_"):
        return False
    table = getattr(object_, "table", None)
    table_name = getattr(table, "name", None)
    return not (isinstance(table_name, str) and table_name.startswith("procrastinate_"))


def alembic_config(database_url: str) -> Config:
    """Build an Alembic Config pointing at apps/api/alembic and the given database URL."""
    root = _alembic_root()
    ini_path = root / "alembic.ini"
    cfg = Config(str(ini_path)) if ini_path.is_file() else Config()
    cfg.set_main_option("script_location", str(root / "alembic"))
    cfg.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
    return cfg


def upgrade_head(database_url: str) -> None:
    """Run Alembic migrations up to head."""
    command.upgrade(alembic_config(database_url), "head")


def downgrade_one(database_url: str, target: str = "-1") -> None:
    """Roll back Alembic migrations by one step (or to `target`)."""
    command.downgrade(alembic_config(database_url), target)
