"""Database connectivity. Schema and migrations arrive in Phase 3 (E03-S05)."""

from __future__ import annotations

from functools import lru_cache

from sqlalchemy import Engine, create_engine, text


@lru_cache
def get_engine(url: str) -> Engine:
    return create_engine(url, pool_pre_ping=True, pool_size=5, max_overflow=0)


def ping(url: str) -> None:
    """Raise if the database cannot be reached."""
    with get_engine(url).connect() as connection:
        connection.execute(text("SELECT 1"))
