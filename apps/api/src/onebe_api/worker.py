"""Workflow engine worker: `python -m onebe_api.worker` (or `onebe-api worker`).

Runs `engine` queue jobs from PostgreSQL until stopped (SIGINT/SIGTERM finish the current
jobs first). `--drain` exits once the queue has no due job, which suits a Cloud Run Job that
the API starts on demand (ADR 0004); retries scheduled for later are then picked up by the
next worker, or by the sweep at its start.
"""

from __future__ import annotations

import argparse
import logging
import sys

from onebe_api.config import Settings
from onebe_api.engine.agents import AgentRegistry
from onebe_api.engine.config import QUEUE, EngineSettings
from onebe_api.engine.runtime import build_runtime
from onebe_api.engine.schemas import SchemaRegistry

logger = logging.getLogger("onebe_api.worker")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="onebe-worker", description="Run ONEBE workflow engine jobs"
    )
    add_arguments(parser)
    return parser


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--drain", action="store_true", help="exit when no job is due instead of waiting"
    )
    parser.add_argument(
        "--concurrency",
        type=int,
        default=None,
        help="parallel jobs (ONEBE_ENGINE_WORKER_CONCURRENCY)",
    )


def run(
    *,
    drain: bool,
    concurrency: int | None,
    settings: Settings | None = None,
    engine_settings: EngineSettings | None = None,
    registry: AgentRegistry | None = None,
    schemas: SchemaRegistry | None = None,
) -> int:
    """Run the worker. The optional arguments let tests run it with fake agents."""
    cfg = settings or Settings()
    logging.basicConfig(
        level=cfg.log_level.upper(), format="%(asctime)s %(levelname)s %(name)s %(message)s"
    )
    engine_settings = engine_settings or EngineSettings()
    if concurrency is not None:
        engine_settings = EngineSettings(
            **{**engine_settings.model_dump(), "worker_concurrency": concurrency}
        )
    runtime = build_runtime(
        cfg, engine_settings=engine_settings, registry=registry, schemas=schemas
    )
    # Recover before taking new work: re-enqueue expired leases and ready steps without a job.
    recovered = runtime.engine.sweep()
    logger.info("worker starting (drain=%s), recovered %d steps", drain, len(recovered))
    if drain:
        rounds = runtime.drain(concurrency=engine_settings.worker_concurrency)
        logger.info("queue drained in %d rounds", rounds)
        return 0
    runtime.app.run_worker(
        queues=[QUEUE],
        wait=True,
        concurrency=engine_settings.worker_concurrency,
        delete_jobs="successful",
        name="onebe-engine",
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return run(drain=args.drain, concurrency=args.concurrency)


if __name__ == "__main__":
    sys.exit(main())
