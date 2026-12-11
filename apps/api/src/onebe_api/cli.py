"""Operational CLI: migrations, first-admin seeding and the engine worker (ADR 0003, 0004, 0008)."""

from __future__ import annotations

import argparse
import sys

from onebe_api.audit import AuditService
from onebe_api.config import Settings
from onebe_api.db import downgrade_one, get_engine, make_session_factory, upgrade_head
from onebe_api.users import UserService
from onebe_api.worker import add_arguments as add_worker_arguments
from onebe_api.worker import run as run_worker


def _require_db_url(settings: Settings) -> str:
    if not settings.database_url:
        msg = "ONEBE_DATABASE_URL must be set to run database commands."
        raise SystemExit(msg)
    return settings.database_url


def seed_admin_command(*, email: str, name: str, settings: Settings | None = None) -> str:
    """Idempotently seed or promote an Admin user and return their user id."""
    cfg = settings or Settings()
    db_url = _require_db_url(cfg)
    engine = get_engine(db_url)
    factory = make_session_factory(engine)
    audit = AuditService(factory)
    users = UserService(factory, audit, allowed_domains=cfg.allowed_domain_set)
    row = users.seed_admin(email=email, display_name=name)
    return row.id


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="onebe-api", description="ONEBE API operational CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    seed = sub.add_parser("seed-admin", help="Seed or promote an allow-listed Admin account")
    seed.add_argument("--email", required=True, help="Google email address of the Admin")
    seed.add_argument("--name", required=True, help="Display name of the Admin")

    sub.add_parser("migrate", help="Apply Alembic database migrations to head")

    down = sub.add_parser("downgrade", help="Roll back Alembic database migrations")
    down.add_argument("--target", default="-1", help="Alembic revision target (default: -1)")

    worker = sub.add_parser("worker", help="Run workflow engine jobs (ADR 0004)")
    add_worker_arguments(worker)

    args = parser.parse_args(argv)
    settings = Settings()

    if args.command == "seed-admin":
        user_id = seed_admin_command(email=args.email, name=args.name, settings=settings)
        print(f"Seeded admin {args.email.strip().lower()} ({user_id})")
        return 0

    db_url = _require_db_url(settings)
    if args.command == "worker":
        return run_worker(drain=args.drain, concurrency=args.concurrency, settings=settings)
    if args.command == "migrate":
        upgrade_head(db_url)
        print("Database migrated to head.")
        return 0
    if args.command == "downgrade":
        downgrade_one(db_url, target=args.target)
        print(f"Database downgraded to {args.target}.")
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
