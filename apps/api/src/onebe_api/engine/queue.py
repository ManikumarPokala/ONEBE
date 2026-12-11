"""Procrastinate wiring: the job queue on the existing PostgreSQL (ADR 0004).

Two tasks run on the `engine` queue: `onebe.engine.execute_step(step_id)` and the periodic
`onebe.engine.sweep`. Procrastinate's own retry is off: retries are step state (attempts,
backoff, error) owned by the engine, so they survive a resume and show on the monitor.
"""

from __future__ import annotations

from collections.abc import Callable

import procrastinate
from procrastinate.connector import BaseConnector
from sqlalchemy.engine import make_url

from onebe_api.engine.config import QUEUE, EngineSettings
from onebe_api.engine.dispatch import EXECUTE_STEP_TASK, SWEEP_TASK
from onebe_api.engine.service import WorkflowEngine

EngineProvider = Callable[[], WorkflowEngine]


def conninfo_from_url(database_url: str) -> str:
    """Turn the SQLAlchemy URL (`postgresql+psycopg://…`) into a libpq connection string."""
    url = make_url(database_url)
    if url.get_backend_name() != "postgresql":
        msg = "the workflow engine queue needs PostgreSQL (ONEBE_DATABASE_URL)"
        raise ValueError(msg)
    return url.set(drivername="postgresql").render_as_string(hide_password=False)


def build_app(
    *,
    connector: BaseConnector,
    engine: EngineProvider | None = None,
    settings: EngineSettings | None = None,
) -> procrastinate.App:
    """A Procrastinate app with the engine tasks. `engine` is needed only where jobs run."""
    cfg = settings or EngineSettings()
    app = procrastinate.App(connector=connector)

    def _engine() -> WorkflowEngine:
        if engine is None:
            msg = "this Procrastinate app only defers jobs; run them with onebe_api.worker"
            raise RuntimeError(msg)
        return engine()

    @app.task(name=EXECUTE_STEP_TASK, queue=QUEUE)
    def execute_step(step_id: int) -> str:
        return _engine().execute_step(step_id).value

    @app.periodic(cron=cfg.sweep_cron, periodic_id="sweep")
    @app.task(name=SWEEP_TASK, queue=QUEUE, queueing_lock="onebe.engine.sweep")
    def sweep(timestamp: int) -> int:
        return len(_engine().sweep())

    return app


def psycopg_connector(database_url: str) -> BaseConnector:
    return procrastinate.PsycopgConnector(conninfo=conninfo_from_url(database_url))
