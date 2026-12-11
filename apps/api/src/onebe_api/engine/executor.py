"""The step executor: claim, run, validate, persist, fan out (ADR 0004, E06-S01, E06-S02, E06-S04).

One call handles one step in three short transactions, so no database lock is held while an
agent runs:

1. Claim. Lock the run row, then the step row (`FOR UPDATE SKIP LOCKED`). A step is claimable
   when it is pending, due and all its dependencies are done, or when it is running with an
   expired lease (its worker died). Claiming increments `attempts` and writes a lease: an owner
   token and an expiry, which a heartbeat thread renews while the agent runs.
2. Run the agent outside any transaction and validate its document against the step's JSON
   Schema.
3. Finish. Lock the run, then the step, and apply the result only if this worker still owns
   the lease. On success, store the output and enqueue the dependants that became ready. On
   failure, record the error and either schedule a retry with backoff or fail the step and the
   run; dependants stay pending. Run telemetry is re-aggregated in the same transaction.
"""

from __future__ import annotations

import logging
import secrets
import socket
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from enum import StrEnum
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.orm import Session, sessionmaker

from onebe_api.engine.agents import (
    Agent,
    AgentContext,
    AgentOutput,
    AgentRegistry,
    InvalidAgentOutputError,
    PermanentAgentError,
    UnknownAgentError,
)
from onebe_api.engine.config import EngineSettings
from onebe_api.engine.dispatch import Dispatcher
from onebe_api.engine.graph import input_hash
from onebe_api.engine.schemas import SchemaRegistry
from onebe_api.engine.state import (
    aware,
    finish_run,
    is_ready,
    lease_expired,
    lock_run,
    mark_run_started,
    refresh_run_telemetry,
    run_steps,
)
from onebe_api.engine.types import (
    ACTIVE_RUN_STATUSES,
    DONE_STEP_STATUSES,
    AgentRole,
    RunKind,
    RunStatus,
    StepStatus,
    StepTelemetry,
)
from onebe_api.models import RunRow, RunStepRow, utcnow

logger = logging.getLogger("onebe_api.engine")

MAX_ERROR_CHARS = 4000


class Outcome(StrEnum):
    SUCCEEDED = "succeeded"
    REUSED = "reused"  # regeneration: inputs unchanged, output carried over without a call
    RETRY_SCHEDULED = "retry_scheduled"
    FAILED = "failed"
    NOT_READY = "not_ready"  # dependencies not done, or a retry not yet due
    BUSY = "busy"  # another worker holds the step (row lock or a live lease)
    NOOP = "noop"  # nothing to do: unknown step, finished step or inactive run
    LEASE_LOST = "lease_lost"  # the lease expired and another worker reclaimed the step


@dataclass(frozen=True)
class _Claim:
    step_id: int
    run_id: str
    token: str
    agent: Agent
    context: AgentContext
    inputs: dict[str, dict[str, Any]]


def _worker_prefix() -> str:
    return f"{socket.gethostname()[:32]}:{threading.get_native_id()}"


class _Heartbeat:
    """Renews a step lease while its agent runs, so only a dead worker's lease expires."""

    def __init__(
        self,
        factory: sessionmaker[Session],
        step_id: int,
        token: str,
        settings: EngineSettings,
        clock: Callable[[], datetime],
    ) -> None:
        self._factory = factory
        self._step_id = step_id
        self._token = token
        self._settings = settings
        self._clock = clock
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, name=f"lease-{step_id}", daemon=True)

    def __enter__(self) -> _Heartbeat:
        self._thread.start()
        return self

    def __exit__(self, *_: object) -> None:
        self._stop.set()
        self._thread.join(timeout=self._settings.heartbeat_seconds)

    def _loop(self) -> None:
        while not self._stop.wait(self._settings.heartbeat_seconds):
            try:
                if not self.renew():
                    logger.warning("lost lease while renewing heartbeat for step %s", self._step_id)
            except Exception:  # a failed renewal must not kill the agent; the next one retries
                logger.exception("lease renewal failed for step %s", self._step_id)

    def renew(self) -> bool:
        expires = self._clock() + timedelta(seconds=self._settings.lease_seconds)
        with self._factory() as session:
            result = session.execute(
                update(RunStepRow)
                .where(
                    RunStepRow.id == self._step_id,
                    RunStepRow.lease_owner == self._token,
                    RunStepRow.status == StepStatus.RUNNING.value,
                )
                .values(lease_expires_at=expires)
            )
            session.commit()
            return bool(getattr(result, "rowcount", 0))


class StepExecutor:
    def __init__(
        self,
        *,
        session_factory: sessionmaker[Session],
        registry: AgentRegistry,
        schemas: SchemaRegistry,
        dispatcher: Dispatcher,
        settings: EngineSettings,
        clock: Callable[[], datetime] = utcnow,
        timer: Callable[[], float] = time.monotonic,
    ) -> None:
        self._factory = session_factory
        self._registry = registry
        self._schemas = schemas
        self._dispatcher = dispatcher
        self._settings = settings
        self._clock = clock
        self._timer = timer

    # ----------------------------------------------------------------- public entry point
    def execute(self, step_id: int) -> Outcome:
        claim = self._claim(step_id)
        if isinstance(claim, Outcome):
            return claim
        output: AgentOutput | None = None
        failure: BaseException | None = None
        started = self._timer()
        with _Heartbeat(self._factory, step_id, claim.token, self._settings, self._clock):
            try:
                result = claim.agent.run(claim.context, claim.inputs)
                if not isinstance(result, AgentOutput) or not isinstance(result.doc, dict):
                    msg = f"agent {claim.agent.name!r} must return AgentOutput with a dict doc"
                    raise PermanentAgentError(msg)
                errors = self._schemas.errors(claim.context.output_schema, result.doc)
                if errors:
                    failure = InvalidAgentOutputError(
                        f"output does not match {claim.context.output_schema}: "
                        + "; ".join(errors),
                        result.telemetry,
                    )
                else:
                    output = result
            except Exception as exc:  # any agent failure is recorded on the step, never lost
                failure = exc
        wall = max(self._timer() - started, 0.0)
        return self._finish(claim, output, failure, wall)

    # ---------------------------------------------------------------------------- claim
    def _claim(self, step_id: int) -> _Claim | Outcome:
        now = self._clock()
        with self._factory() as session:
            run_id = session.execute(
                select(RunStepRow.run_id).where(RunStepRow.id == step_id)
            ).scalar_one_or_none()
            if run_id is None:
                return Outcome.NOOP
            run = lock_run(session, run_id)
            step = session.execute(
                select(RunStepRow).where(RunStepRow.id == step_id).with_for_update(skip_locked=True)
            ).scalar_one_or_none()
            if run is None:
                return Outcome.NOOP
            if step is None:
                return Outcome.BUSY
            if run.status not in ACTIVE_RUN_STATUSES:
                return Outcome.NOOP

            steps = run_steps(session, run.id)
            by_key = {item.step_key: item for item in steps}
            reclaim = False
            if step.status == StepStatus.RUNNING:
                if not lease_expired(step, now):
                    return Outcome.BUSY
                reclaim = True
                logger.warning(
                    "reclaiming step %s (%s) after its lease expired", step.id, step.step_key
                )
                if step.attempts >= step.max_attempts:
                    self._fail_step(
                        session,
                        run,
                        step,
                        steps,
                        now,
                        "The worker running the final attempt stopped responding (lease expired).",
                    )
                    session.commit()
                    return Outcome.FAILED
            elif step.status != StepStatus.PENDING:
                return Outcome.NOOP
            elif not is_ready(step, by_key, now):
                if step.available_at is not None and all(
                    dep in by_key and by_key[dep].status in DONE_STEP_STATUSES
                    for dep in step.depends_on
                ):
                    avail = aware(step.available_at)
                    now_utc = aware(now)
                    if avail is not None and now_utc is not None:
                        remaining = (avail - now_utc).total_seconds()
                        if remaining > 0:
                            self._dispatcher.enqueue(session, [step.id], delay_seconds=remaining)
                            session.commit()
                return Outcome.NOT_READY

            mark_run_started(run, now)
            try:
                agent = self._registry.get(step.agent_name)
            except UnknownAgentError as exc:
                self._fail_step(session, run, step, steps, now, str(exc))
                session.commit()
                return Outcome.FAILED
            schema_id = step.output_schema or agent.output_schema
            if schema_id not in self._schemas:
                message = f"no JSON Schema registered as {schema_id!r}"
                self._fail_step(session, run, step, steps, now, message)
                session.commit()
                return Outcome.FAILED
            inputs = {dep: dict(by_key[dep].output_doc or {}) for dep in step.depends_on}
            digest = input_hash(
                agent_name=step.agent_name,
                output_schema=schema_id,
                params=step.params or {},
                inputs=inputs,
            )
            targets = set(run.target_step_keys or ())
            is_target = step.step_key in targets

            if (
                not reclaim
                and run.kind == RunKind.REGENERATION
                and not is_target
                and self._reuse_source_output(session, run, step, steps, digest, now)
            ):
                session.commit()
                return Outcome.REUSED

            token = f"{_worker_prefix()}:{secrets.token_hex(8)}"[:64]
            step.status = StepStatus.RUNNING
            step.attempts += 1
            step.lease_owner = token
            step.lease_expires_at = now + timedelta(seconds=self._settings.lease_seconds)
            step.available_at = None
            step.input_hash = digest
            step.output_schema = schema_id
            if step.started_at is None:
                step.started_at = now
            context = AgentContext(
                run_id=run.id,
                course_id=run.course_id,
                run_kind=RunKind(run.kind),
                step_key=step.step_key,
                agent_name=step.agent_name,
                role=AgentRole(step.agent),
                params=dict(step.params or {}),
                attempt=step.attempts,
                max_attempts=step.max_attempts,
                input_hash=digest,
                output_schema=schema_id,
                instructions=run.instructions if is_target else None,
                previous_error=step.error,
            )
            session.commit()
            return _Claim(step.id, run.id, token, agent, context, inputs)

    def _reuse_source_output(
        self,
        session: Session,
        run: RunRow,
        step: RunStepRow,
        steps: list[RunStepRow],
        digest: str,
        now: datetime,
    ) -> bool:
        """A stale dependant whose inputs came out unchanged keeps its previous output."""
        if step.source_step_id is None:
            return False
        source = session.get(RunStepRow, step.source_step_id)
        if (
            source is None
            or source.status not in DONE_STEP_STATUSES
            or source.output_doc is None
            or source.input_hash != digest
        ):
            return False
        step.output_doc = source.output_doc
        step.input_hash = digest
        step.status = StepStatus.SKIPPED
        step.finished_at = now
        self._after_done(session, run, step, steps, now)
        return True

    # --------------------------------------------------------------------------- finish
    def _finish(
        self,
        claim: _Claim,
        output: AgentOutput | None,
        failure: BaseException | None,
        wall: float,
    ) -> Outcome:
        now = self._clock()
        with self._factory() as session:
            run = lock_run(session, claim.run_id)
            step = session.execute(
                select(RunStepRow).where(RunStepRow.id == claim.step_id).with_for_update()
            ).scalar_one_or_none()
            if (
                run is None
                or step is None
                or step.status != StepStatus.RUNNING
                or step.lease_owner != claim.token
            ):
                logger.warning(
                    "discarding the result of step %s: its lease was lost", claim.step_id
                )
                return Outcome.LEASE_LOST

            if output is not None:
                attempt = output.telemetry
            elif isinstance(failure, InvalidAgentOutputError):
                attempt = failure.telemetry
            else:
                attempt = StepTelemetry()
            attempt = replace(attempt, wall_seconds=wall)
            step.telemetry = StepTelemetry.from_doc(step.telemetry).plus(attempt).to_doc()
            step.lease_owner = None
            step.lease_expires_at = None
            steps = run_steps(session, run.id)

            if output is not None and failure is None:
                step.output_doc = output.doc
                step.status = StepStatus.SUCCEEDED
                step.error = None
                step.finished_at = now
                self._after_done(session, run, step, steps, now)
                outcome = Outcome.SUCCEEDED
            else:
                message = _describe(failure)
                retryable = not isinstance(failure, PermanentAgentError)
                if retryable and step.attempts < step.max_attempts:
                    delay = self._settings.backoff_seconds(step.attempts)
                    step.status = StepStatus.PENDING
                    step.error = message
                    step.available_at = now + timedelta(seconds=delay)
                    if run.status in ACTIVE_RUN_STATUSES:
                        self._dispatcher.enqueue(session, [step.id], delay_seconds=delay)
                    logger.info(
                        "step %s attempt %s/%s failed, retrying in %.1fs: %s",
                        step.step_key,
                        step.attempts,
                        step.max_attempts,
                        delay,
                        message,
                    )
                    outcome = Outcome.RETRY_SCHEDULED
                else:
                    self._fail_step(session, run, step, steps, now, message)
                    outcome = Outcome.FAILED
            refresh_run_telemetry(run, steps)
            session.commit()
            return outcome

    def _after_done(
        self,
        session: Session,
        run: RunRow,
        step: RunStepRow,
        steps: list[RunStepRow],
        now: datetime,
    ) -> None:
        if run.status not in ACTIVE_RUN_STATUSES:
            refresh_run_telemetry(run, steps)
            return
        by_key = {item.step_key: item for item in steps}
        ready = [
            item.id
            for item in steps
            if step.step_key in item.depends_on and is_ready(item, by_key, now)
        ]
        if ready:
            self._dispatcher.enqueue(session, ready)
        if all(item.status in DONE_STEP_STATUSES for item in steps):
            finish_run(run, RunStatus.SUCCEEDED, steps, now)
        else:
            refresh_run_telemetry(run, steps)

    def _fail_step(
        self,
        session: Session,
        run: RunRow,
        step: RunStepRow,
        steps: list[RunStepRow],
        now: datetime,
        message: str,
    ) -> None:
        step.status = StepStatus.FAILED
        step.error = message[:MAX_ERROR_CHARS]
        step.finished_at = now
        step.lease_owner = None
        step.lease_expires_at = None
        logger.warning(
            "step %s failed after %s attempts: %s", step.step_key, step.attempts, message
        )
        finish_run(run, RunStatus.FAILED, steps, now)
        refresh_run_telemetry(run, steps)

    # ---------------------------------------------------------------------------- sweep
    def sweep(self) -> list[int]:
        """Enqueue steps that are runnable but may have no job: expired leases and ready steps.

        Covers a worker that died mid-step and a job lost between commit and dispatch. Jobs for
        steps that turn out not to be claimable are no-ops, so over-enqueueing is safe.
        """
        now = self._clock()
        enqueued: list[int] = []
        with self._factory() as session:
            runs = session.execute(
                select(RunRow.id).where(RunRow.status.in_([s.value for s in ACTIVE_RUN_STATUSES]))
            ).scalars()
            for run_id in list(runs):
                steps = run_steps(session, run_id)
                by_key = {item.step_key: item for item in steps}
                due = [
                    item.id
                    for item in steps
                    if lease_expired(item, now) or is_ready(item, by_key, now)
                ]
                if due:
                    self._dispatcher.enqueue(session, due)
                    enqueued.extend(due)
            session.commit()
        if enqueued:
            logger.info("sweep enqueued steps %s", enqueued)
        return enqueued


def _describe(failure: BaseException | None) -> str:
    if failure is None:
        return "The agent returned no output."
    text = str(failure).strip() or type(failure).__name__
    if not isinstance(failure, InvalidAgentOutputError | PermanentAgentError):
        text = f"{type(failure).__name__}: {text}"
    return text[:MAX_ERROR_CHARS]
