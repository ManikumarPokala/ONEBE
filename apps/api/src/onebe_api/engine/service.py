"""Public interface of the workflow engine (ADR 0004 implementation notes).

The courses/runs API calls these functions; it never touches `runs` or `run_steps` directly.
Every mutating method commits the session it is given, together with the jobs it enqueues and
the audit record it writes, so the three succeed or fail as one.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from datetime import datetime
from typing import Any

from sqlalchemy import desc, select
from sqlalchemy.orm import Session, sessionmaker

from onebe_api.audit import build_entry
from onebe_api.engine.agents import AgentRegistry
from onebe_api.engine.config import EngineSettings
from onebe_api.engine.dispatch import Dispatcher
from onebe_api.engine.executor import Outcome, StepExecutor
from onebe_api.engine.graph import InvalidGraphError, descendants, validate_specs
from onebe_api.engine.schemas import SchemaRegistry, UnknownSchemaError
from onebe_api.engine.state import (
    lease_expired,
    lock_run,
    ready_steps,
    run_steps,
    to_view,
)
from onebe_api.engine.types import (
    ACTIVE_RUN_STATUSES,
    DONE_STEP_STATUSES,
    TELEMETRY_KEYS,
    AgentRole,
    RunKind,
    RunStatus,
    RunView,
    StepSpec,
    StepStatus,
)
from onebe_api.models import CourseRow, RunRow, RunStepRow, UserRow, new_id, utcnow


class EngineError(Exception):
    """Base class for errors the API maps to Problem responses."""


class CourseNotFoundError(EngineError, LookupError):
    pass


class RunNotFoundError(EngineError, LookupError):
    pass


class RunConflictError(EngineError):
    """The course already has a queued or running run (contract: 409 Conflict)."""


class RunStateError(EngineError):
    """The run is not in a state that allows the request (for example resuming a success)."""


class RegenerationSourceError(EngineError):
    """No succeeded run holds the requested target steps."""


class WorkflowEngine:
    def __init__(
        self,
        *,
        session_factory: sessionmaker[Session],
        registry: AgentRegistry,
        schemas: SchemaRegistry,
        dispatcher: Dispatcher,
        settings: EngineSettings | None = None,
        clock: Callable[[], datetime] = utcnow,
        timer: Callable[[], float] | None = None,
    ) -> None:
        self.registry = registry
        self.schemas = schemas
        self.dispatcher = dispatcher
        self.settings = settings or EngineSettings()
        self._clock = clock
        extra: dict[str, Any] = {"timer": timer} if timer is not None else {}
        self.executor = StepExecutor(
            session_factory=session_factory,
            registry=registry,
            schemas=schemas,
            dispatcher=dispatcher,
            settings=self.settings,
            clock=clock,
            **extra,
        )

    # ---------------------------------------------------------------------- start a run
    def start_run(
        self,
        session: Session,
        *,
        course_id: str,
        kind: RunKind | str,
        steps: Sequence[StepSpec],
        started_by: str | None,
    ) -> RunView:
        """Create a `plan` or `full` run from a step graph and enqueue its root steps.

        Raises CourseNotFoundError, RunConflictError, InvalidGraphError, UnknownAgentError or
        UnknownSchemaError. Audit action: `run.started`.
        """
        run_kind = RunKind(kind)
        if run_kind is RunKind.REGENERATION:
            msg = "use request_regeneration for regeneration runs"
            raise ValueError(msg)
        self._require_course(session, course_id)
        self._require_no_active_run(session, course_id)
        ordered = validate_specs(steps)
        now = self._clock()
        run = RunRow(
            id=new_id("run"),
            course_id=course_id,
            kind=run_kind.value,
            status=RunStatus.QUEUED.value,
            started_by=started_by,
            telemetry=_zero_telemetry(),
            created_at=now,
        )
        session.add(run)
        rows = []
        for index, spec in enumerate(ordered):
            agent = self.registry.get(spec.agent)
            self._require_schema(agent.output_schema)
            rows.append(
                RunStepRow(
                    run_id=run.id,
                    step_key=spec.key,
                    agent=AgentRole(agent.role).value,
                    agent_name=agent.name,
                    order_index=index,
                    depends_on=list(spec.depends_on),
                    params=dict(spec.params),
                    status=StepStatus.PENDING.value,
                    attempts=0,
                    max_attempts=spec.max_attempts or self.settings.default_max_attempts,
                    output_schema=agent.output_schema,
                    telemetry={},
                )
            )
        session.add_all(rows)
        session.flush()
        self.dispatcher.enqueue(session, [row.id for row in ready_steps(rows, now)])
        session.add(
            self._audit(
                session,
                "run.started",
                run,
                started_by,
                {"kind": run_kind.value, "steps": len(rows)},
            )
        )
        session.commit()
        return to_view(run, rows, now)

    # ---------------------------------------------------------------------------- resume
    def resume_run(self, session: Session, *, run_id: str, requested_by: str | None) -> RunView:
        """Re-queue a failed run's failed and waiting steps. Succeeded steps are never re-run.

        Failed steps return to `pending` with a fresh attempt budget; their telemetry keeps
        accumulating. Raises RunNotFoundError or RunStateError. Audit action: `run.resumed`.
        """
        now = self._clock()
        run = lock_run(session, run_id)
        if run is None:
            raise RunNotFoundError(run_id)
        if run.status != RunStatus.FAILED:
            msg = f"only a failed run can be resumed (run {run_id} is {run.status})"
            raise RunStateError(msg)
        self._require_course(session, run.course_id)
        self._require_no_active_run(session, run.course_id)
        steps = run_steps(session, run.id)
        failed = [
            step.step_key
            for step in steps
            if step.status == StepStatus.FAILED or lease_expired(step, now)
        ]
        for step in steps:
            if step.status == StepStatus.FAILED or lease_expired(step, now):
                step.status = StepStatus.PENDING.value
                step.attempts = 0
                step.error = None
                step.finished_at = None
                step.lease_owner = None
                step.lease_expires_at = None
            if step.status == StepStatus.PENDING:
                step.available_at = None
        run.status = RunStatus.QUEUED.value
        run.started_at = None  # the next claim opens a new wall-time period
        run.finished_at = None
        session.flush()
        due = ready_steps(steps, now)
        self.dispatcher.enqueue(session, [step.id for step in due])
        session.add(
            self._audit(session, "run.resumed", run, requested_by, {"failed_steps": failed})
        )
        session.commit()
        return to_view(run, steps, now)

    # ------------------------------------------------------------ targeted regeneration
    def request_regeneration(
        self,
        session: Session,
        *,
        course_id: str,
        target_step_keys: Sequence[str],
        target_kind: str,
        target_id: str,
        instructions: str | None,
        started_by: str | None,
        source_run_id: str | None = None,
        agent_overrides: Mapping[str, str] | None = None,
    ) -> RunView:
        """Start a regeneration run that re-executes only the targets and their dependants.

        The source is `source_run_id` or the course's latest succeeded run containing the
        targets. Its step graph is copied: the targets and their transitive dependants become
        `pending`, every other step is `skipped` and carries the source output unchanged. The
        source run is not modified. `agent_overrides` maps a stale step key to another agent
        (for example the refinement agent for a target). Raises CourseNotFoundError,
        RunConflictError, RegenerationSourceError or UnknownAgentError. Audit action:
        `run.regeneration_requested`.
        """
        targets = list(dict.fromkeys(target_step_keys))
        if not targets:
            raise InvalidGraphError("a regeneration needs at least one target step")
        self._require_course(session, course_id)
        self._require_no_active_run(session, course_id)
        source = self._regeneration_source(session, course_id, targets, source_run_id)
        source_steps = run_steps(session, source.id)
        stale = descendants({s.step_key: s.depends_on for s in source_steps}, targets)
        overrides = dict(agent_overrides or {})
        unknown = set(overrides) - stale
        if unknown:
            raise InvalidGraphError(
                f"agent overrides for steps that are not regenerated: {unknown}"
            )
        now = self._clock()
        run = RunRow(
            id=new_id("run"),
            course_id=course_id,
            kind=RunKind.REGENERATION.value,
            status=RunStatus.QUEUED.value,
            started_by=started_by,
            parent_run_id=source.id,
            target_kind=target_kind,
            target_id=target_id,
            target_step_keys=targets,
            instructions=instructions,
            telemetry=_zero_telemetry(),
            created_at=now,
        )
        session.add(run)
        rows = []
        for src in source_steps:
            row = RunStepRow(
                run_id=run.id,
                step_key=src.step_key,
                agent=src.agent,
                agent_name=src.agent_name,
                order_index=src.order_index,
                depends_on=list(src.depends_on),
                params=dict(src.params or {}),
                attempts=0,
                max_attempts=src.max_attempts,
                output_schema=src.output_schema,
                telemetry={},
                source_step_id=src.id,
            )
            if src.step_key in stale:
                agent = self.registry.get(overrides.get(src.step_key, src.agent_name))
                self._require_schema(agent.output_schema)
                row.agent = AgentRole(agent.role).value
                row.agent_name = agent.name
                row.output_schema = agent.output_schema
                row.status = StepStatus.PENDING.value
            else:
                row.status = StepStatus.SKIPPED.value
                row.output_doc = src.output_doc
                row.input_hash = src.input_hash
            rows.append(row)
        session.add_all(rows)
        session.flush()
        self.dispatcher.enqueue(session, [row.id for row in ready_steps(rows, now)])
        session.add(
            self._audit(
                session,
                "run.regeneration_requested",
                run,
                started_by,
                {
                    "source_run_id": source.id,
                    "target_kind": target_kind,
                    "target_id": target_id,
                    "target_step_keys": targets,
                    "stale_steps": sorted(stale),
                    "has_instructions": bool(instructions),
                },
            )
        )
        session.commit()
        return to_view(run, rows, now)

    # ------------------------------------------------------------------- worker helpers
    def execute_step(self, step_id: int) -> Outcome:
        return self.executor.execute(step_id)

    def sweep(self) -> list[int]:
        return self.executor.sweep()

    # ------------------------------------------------------------------------ queries
    def get_run(self, session: Session, run_id: str) -> RunView | None:
        return get_run(session, run_id, now=self._clock())

    def list_runs(self, session: Session, course_id: str) -> list[RunView]:
        return list_runs(session, course_id, now=self._clock())

    # ------------------------------------------------------------------------ helpers
    def _require_schema(self, schema_id: str) -> None:
        if schema_id not in self.schemas:
            msg = f"no JSON Schema registered as {schema_id!r}"
            raise UnknownSchemaError(msg)

    @staticmethod
    def _require_course(session: Session, course_id: str) -> None:
        """Lock the course row: run creation and resume are serialised per course, so two
        concurrent requests cannot both pass the one-active-run check."""
        course = session.execute(
            select(CourseRow.id).where(CourseRow.id == course_id).with_for_update()
        ).first()
        if course is None:
            raise CourseNotFoundError(course_id)

    @staticmethod
    def _require_no_active_run(session: Session, course_id: str) -> None:
        active = session.execute(
            select(RunRow.id).where(
                RunRow.course_id == course_id,
                RunRow.status.in_([status.value for status in ACTIVE_RUN_STATUSES]),
            )
        ).first()
        if active is not None:
            msg = f"course {course_id} already has an active run ({active[0]})"
            raise RunConflictError(msg)

    @staticmethod
    def _regeneration_source(
        session: Session, course_id: str, targets: list[str], source_run_id: str | None
    ) -> RunRow:
        stmt = select(RunRow).where(
            RunRow.course_id == course_id, RunRow.status == RunStatus.SUCCEEDED.value
        )
        if source_run_id is not None:
            stmt = stmt.where(RunRow.id == source_run_id)
        stmt = stmt.where(RunRow.kind.in_([RunKind.FULL.value, RunKind.REGENERATION.value]))
        for candidate in session.execute(
            stmt.order_by(desc(RunRow.created_at), desc(RunRow.id))
        ).scalars():
            steps = run_steps(session, candidate.id)
            keys = {step.step_key for step in steps}
            if set(targets) <= keys and all(s.status in DONE_STEP_STATUSES for s in steps):
                return candidate
        msg = f"no succeeded run of course {course_id} contains steps {targets}"
        raise RegenerationSourceError(msg)

    @staticmethod
    def _audit(
        session: Session,
        action: str,
        run: RunRow,
        actor_id: str | None,
        details: dict[str, Any],
    ) -> Any:
        actor = session.get(UserRow, actor_id) if actor_id else None
        return build_entry(
            action=action,
            target_kind="run",
            target_id=run.id,
            actor_id=actor.id if actor else None,
            actor_email=actor.email if actor else None,
            details={"course_id": run.course_id, **details},
        )


# ---------------------------------------------------------------------- read functions
def get_run(session: Session, run_id: str, *, now: datetime | None = None) -> RunView | None:
    """The run with its steps in execution order and live telemetry; None if unknown."""
    run = session.get(RunRow, run_id)
    if run is None:
        return None
    return to_view(run, run_steps(session, run.id), now or utcnow())


def list_runs(session: Session, course_id: str, *, now: datetime | None = None) -> list[RunView]:
    """The course's runs, newest first (contract `listRuns`)."""
    runs = session.execute(
        select(RunRow)
        .where(RunRow.course_id == course_id)
        .order_by(desc(RunRow.created_at), desc(RunRow.id))
    ).scalars()
    moment = now or utcnow()
    return [to_view(run, run_steps(session, run.id), moment) for run in runs]


def course_telemetry(session: Session, course_id: str) -> dict[str, Any]:
    """Totals over every run of a course (E06-S05, E18-S02), from the stored run totals."""
    totals: dict[str, Any] = _zero_telemetry()
    for telemetry in session.execute(
        select(RunRow.telemetry).where(RunRow.course_id == course_id)
    ).scalars():
        for key in TELEMETRY_KEYS:
            totals[key] += (telemetry or {}).get(key, 0)
    for key in ("gpu_seconds", "render_seconds", "wall_seconds"):
        totals[key] = round(float(totals[key]), 6)
    return totals


def _zero_telemetry() -> dict[str, Any]:
    return {
        "tokens_in": 0,
        "tokens_out": 0,
        "gpu_seconds": 0.0,
        "render_seconds": 0.0,
        "wall_seconds": 0.0,
    }
