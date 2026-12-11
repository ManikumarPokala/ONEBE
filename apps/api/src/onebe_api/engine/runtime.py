"""Builds the production engine and its Procrastinate app from settings (API and worker)."""

from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import UTC, datetime

import procrastinate
from sqlalchemy import text
from sqlalchemy.orm import Session, sessionmaker

from onebe_api.config import Settings
from onebe_api.db import build_engine, make_session_factory
from onebe_api.engine.agents import AgentRegistry, default_registry
from onebe_api.engine.config import QUEUE, EngineSettings
from onebe_api.engine.dispatch import ProcrastinateDispatcher
from onebe_api.engine.queue import build_app, psycopg_connector
from onebe_api.engine.schemas import SchemaRegistry
from onebe_api.engine.service import WorkflowEngine

DUE_JOBS = text(
    "SELECT count(*) FROM procrastinate_jobs WHERE queue_name = :queue AND status = 'todo' "
    "AND (scheduled_at IS NULL OR scheduled_at <= now())"
)
NEXT_RETRY_AT = text(
    "SELECT min(s.available_at) FROM run_steps s JOIN runs r ON r.id = s.run_id "
    "WHERE r.status IN ('queued', 'running') AND s.status = 'pending' "
    "AND s.available_at IS NOT NULL"
)


@dataclass(frozen=True)
class EngineRuntime:
    engine: WorkflowEngine
    app: procrastinate.App
    session_factory: sessionmaker[Session]

    def due_jobs(self) -> int:
        with self.session_factory() as session:
            return int(session.execute(DUE_JOBS, {"queue": QUEUE}).scalar_one())

    def next_retry_delay_seconds(self) -> float | None:
        with self.session_factory() as session:
            next_at = session.execute(NEXT_RETRY_AT).scalar_one_or_none()
        if next_at is None:
            return None
        if next_at.tzinfo is None:
            next_at = next_at.replace(tzinfo=UTC)
        return float(max((next_at - datetime.now(UTC)).total_seconds(), 0.0))

    def drain(self, *, concurrency: int, max_rounds: int = 10_000) -> int:
        """Run jobs until active runs finish (including delayed retries), then return round count.

        Procrastinate's `wait=False` stops as soon as one fetch comes back empty, which happens
        while a step is still running or when the only remaining work is a delayed retry. Repeating
        and sleeping through any pending retry backoff prevents Cloud Run Job drain runs from
        leaving an active run stuck in `running`.
        """
        rounds = 0
        while rounds < max_rounds:
            rounds += 1
            self.app.run_worker(
                queues=[QUEUE],
                wait=False,
                concurrency=concurrency,
                delete_jobs="successful",
                listen_notify=False,
                install_signal_handlers=False,
                name="onebe-engine-drain",
            )
            if self.due_jobs() > 0:
                continue
            delay = self.next_retry_delay_seconds()
            if delay is None:
                break
            time.sleep(min(delay + 0.05, self.engine.settings.backoff_max_seconds + 1.0))
            if self.due_jobs() == 0:
                self.engine.sweep()
        return rounds


def build_runtime(
    settings: Settings,
    *,
    engine_settings: EngineSettings | None = None,
    registry: AgentRegistry | None = None,
    schemas: SchemaRegistry | None = None,
) -> EngineRuntime:
    """The engine plus a Procrastinate app on `ONEBE_DATABASE_URL`.

    The API uses `runtime.engine` to start, resume and regenerate runs (jobs are deferred on
    the request's own connection, so it never opens the app). The worker opens `runtime.app`
    and runs its jobs.
    """
    if not settings.database_url:
        msg = "ONEBE_DATABASE_URL must be set to use the workflow engine."
        raise SystemExit(msg)
    cfg = engine_settings or EngineSettings()
    holder: list[WorkflowEngine] = []
    app = build_app(
        connector=psycopg_connector(settings.database_url),
        engine=lambda: holder[0],
        settings=cfg,
    )
    # Each running job holds at most one session at a time, plus one for its lease heartbeat.
    db_engine = build_engine(settings.database_url, pool_size=2 * cfg.worker_concurrency + 2)
    factory = make_session_factory(db_engine)
    engine = WorkflowEngine(
        session_factory=factory,
        registry=registry or default_registry(),
        schemas=schemas or SchemaRegistry.with_contracts(),
        dispatcher=ProcrastinateDispatcher(app),
        settings=cfg,
    )
    holder.append(engine)
    return EngineRuntime(engine=engine, app=app, session_factory=factory)
