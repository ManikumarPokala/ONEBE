"""Run-state helpers shared by the executor and the service: readiness, status, telemetry."""

from __future__ import annotations

import logging
from collections.abc import Iterable, Sequence
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from onebe_api.engine.types import (
    ACTIVE_RUN_STATUSES,
    DONE_STEP_STATUSES,
    RunKind,
    RunStatus,
    RunView,
    StepStatus,
    StepTelemetry,
    StepView,
)
from onebe_api.models import RunRow, RunStepRow

logger = logging.getLogger("onebe_api.engine")


def aware(value: datetime | None) -> datetime | None:
    """SQLite returns naive datetimes; every engine timestamp is UTC."""
    if value is None:
        return None
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


def lock_run(session: Session, run_id: str) -> RunRow | None:
    """Lock the run row. Every state change in a run takes this lock first (one lock order)."""
    stmt = select(RunRow).where(RunRow.id == run_id).with_for_update()
    return session.execute(stmt).scalar_one_or_none()


def run_steps(session: Session, run_id: str) -> list[RunStepRow]:
    stmt = (
        select(RunStepRow)
        .where(RunStepRow.run_id == run_id)
        .order_by(RunStepRow.order_index, RunStepRow.id)
    )
    return list(session.execute(stmt).scalars().all())


def is_ready(step: RunStepRow, by_key: dict[str, RunStepRow], now: datetime) -> bool:
    if step.status != StepStatus.PENDING:
        return False
    available = aware(step.available_at)
    if available is not None and available > now:
        return False
    return all(by_key[dep].status in DONE_STEP_STATUSES for dep in step.depends_on)


def ready_steps(steps: Sequence[RunStepRow], now: datetime) -> list[RunStepRow]:
    by_key = {step.step_key: step for step in steps}
    return [step for step in steps if is_ready(step, by_key, now)]


def lease_expired(step: RunStepRow, now: datetime) -> bool:
    expires = aware(step.lease_expires_at)
    return step.status == StepStatus.RUNNING and (expires is None or expires <= now)


def sum_step_telemetry(steps: Iterable[RunStepRow]) -> StepTelemetry:
    total = StepTelemetry()
    for step in steps:
        total = total.plus(StepTelemetry.from_doc(step.telemetry))
    return total


def run_telemetry_doc(run: RunRow, steps: Sequence[RunStepRow]) -> dict[str, Any]:
    """Run totals: tokens, GPU and render seconds summed over the run's steps (every attempt).

    `wall_seconds` is the run's elapsed time, not the sum of step times (steps overlap): it is
    accumulated per active period, so the time a failed run waits for a resume is not counted.
    """
    total = sum_step_telemetry(steps).to_doc()
    total["wall_seconds"] = float((run.telemetry or {}).get("wall_seconds", 0.0))
    return total


def refresh_run_telemetry(run: RunRow, steps: Sequence[RunStepRow]) -> None:
    run.telemetry = run_telemetry_doc(run, steps)


def close_wall_period(run: RunRow, now: datetime) -> None:
    """Add the active period that ends now to the run's wall time."""
    started = aware(run.started_at)
    telemetry = dict(run.telemetry or {})
    elapsed = max((now - started).total_seconds(), 0.0) if started else 0.0
    telemetry["wall_seconds"] = round(float(telemetry.get("wall_seconds", 0.0)) + elapsed, 6)
    run.telemetry = telemetry


def mark_run_started(run: RunRow, now: datetime) -> None:
    if run.status == RunStatus.QUEUED:
        run.status = RunStatus.RUNNING
    if run.started_at is None:
        run.started_at = now


def finish_run(run: RunRow, status: RunStatus, steps: Sequence[RunStepRow], now: datetime) -> None:
    if run.status not in ACTIVE_RUN_STATUSES:
        return
    run.status = status
    run.finished_at = now
    close_wall_period(run, now)
    refresh_run_telemetry(run, steps)
    log_run_finished(run)


def log_run_finished(run: RunRow) -> None:
    """CLAUDE.md: log tokens, GPU-seconds and render time per generation run."""
    telemetry = run.telemetry or {}
    logger.info(
        "run finished run_id=%s course_id=%s kind=%s status=%s tokens_in=%s tokens_out=%s "
        "gpu_seconds=%s render_seconds=%s wall_seconds=%s",
        run.id,
        run.course_id,
        run.kind,
        run.status,
        telemetry.get("tokens_in", 0),
        telemetry.get("tokens_out", 0),
        telemetry.get("gpu_seconds", 0.0),
        telemetry.get("render_seconds", 0.0),
        telemetry.get("wall_seconds", 0.0),
        extra={"event": "run.finished", "run_id": run.id, "telemetry": dict(telemetry)},
    )


def all_done(steps: Sequence[RunStepRow]) -> bool:
    return all(step.status in DONE_STEP_STATUSES for step in steps)


def to_view(run: RunRow, steps: Sequence[RunStepRow], now: datetime) -> RunView:
    by_key = {step.step_key: step for step in steps}
    telemetry = run_telemetry_doc(run, steps)
    started = aware(run.started_at)
    if run.status in ACTIVE_RUN_STATUSES and started is not None:
        telemetry["wall_seconds"] = round(
            telemetry["wall_seconds"] + max((now - started).total_seconds(), 0.0), 6
        )
    views = tuple(
        StepView(
            id=step.id,
            key=step.step_key,
            agent=step.agent,
            agent_name=step.agent_name,
            status=StepStatus(step.status),
            attempts=step.attempts,
            max_attempts=step.max_attempts,
            depends_on=tuple(step.depends_on),
            waiting=step.status == StepStatus.PENDING
            and any(by_key[dep].status not in DONE_STEP_STATUSES for dep in step.depends_on),
            output_schema=step.output_schema,
            output_doc=step.output_doc,
            input_hash=step.input_hash,
            error=step.error,
            telemetry=dict(step.telemetry or {}),
        )
        for step in steps
    )
    created = run.created_at if run.created_at.tzinfo else run.created_at.replace(tzinfo=UTC)
    return RunView(
        id=run.id,
        course_id=run.course_id,
        kind=RunKind(run.kind),
        status=RunStatus(run.status),
        created_at=created,
        started_at=started,
        finished_at=aware(run.finished_at),
        started_by=run.started_by,
        parent_run_id=run.parent_run_id,
        target_kind=run.target_kind,
        target_id=run.target_id,
        target_step_keys=tuple(run.target_step_keys or ()),
        instructions=run.instructions,
        telemetry=telemetry,
        steps=views,
    )
