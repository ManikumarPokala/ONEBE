"""Workflow engine behaviour with fake agents on in-memory SQLite (ADR 0004, E06, E09-S03)."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import timedelta
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from onebe_api.db import build_engine as build_db_engine
from onebe_api.db import create_sqlite_schema, make_session_factory
from onebe_api.engine import (
    AgentOutput,
    CourseNotFoundError,
    InlineDispatcher,
    InvalidGraphError,
    Outcome,
    PermanentAgentError,
    RegenerationSourceError,
    RunConflictError,
    RunKind,
    RunStateError,
    RunStatus,
    StepSpec,
    StepStatus,
    StepTelemetry,
    UnknownAgentError,
    UnknownSchemaError,
    course_telemetry,
    get_run,
    list_runs,
)
from onebe_api.engine.graph import canonical_json
from onebe_api.models import AuditLogRow, RunStepRow

from .engine_support import (
    CONTRACTS,
    GRAPH,
    FakeAgent,
    FakeClock,
    FakeTimer,
    build_engine,
    drain,
    invalid,
    make_agents,
    make_course,
    run_validator,
)


@pytest.fixture
def factory() -> Iterator[sessionmaker[Session]]:
    engine = build_db_engine("sqlite+pysqlite:///:memory:")
    create_sqlite_schema(engine)
    yield make_session_factory(engine)
    engine.dispose()


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


def _start(
    factory: sessionmaker[Session],
    engine: Any,
    steps: tuple[StepSpec, ...] = GRAPH,
    kind: RunKind = RunKind.FULL,
) -> tuple[str, str, str | None]:
    with factory() as session:
        course_id, user_id = make_course(session)
        view = engine.start_run(
            session, course_id=course_id, kind=kind, steps=steps, started_by=user_id
        )
    return view.id, course_id, user_id


def _view(factory: sessionmaker[Session], run_id: str, clock: FakeClock | None = None) -> Any:
    with factory() as session:
        view = get_run(session, run_id, now=clock() if clock else None)
    assert view is not None
    return view


def _audit_actions(factory: sessionmaker[Session]) -> list[str]:
    with factory() as session:
        rows = session.execute(select(AuditLogRow).order_by(AuditLogRow.created_at)).scalars()
        return [row.action for row in rows]


def _validate_contract(view: Any) -> None:
    if (CONTRACTS / "openapi.yaml").exists():
        run_validator().validate(view.to_contract())


# ------------------------------------------------------------------------- ordering
def test_dag_runs_every_step_after_its_dependencies(
    factory: sessionmaker[Session], clock: FakeClock
) -> None:
    log: list[str] = []
    engine = build_engine(factory, make_agents(log), clock)
    run_id, _course_id, _user_id = _start(factory, engine)

    queued = _view(factory, run_id)
    assert queued.status is RunStatus.QUEUED
    assert [step.key for step in queued.steps] == [spec.key for spec in GRAPH]
    _validate_contract(queued)

    assert drain(engine) == 6
    position = {key: index for index, key in enumerate(log)}
    for spec in GRAPH:
        for dep in spec.depends_on:
            assert position[dep] < position[spec.key], (dep, spec.key)
    assert sorted(log) == sorted(spec.key for spec in GRAPH)

    view = _view(factory, run_id)
    assert view.status is RunStatus.SUCCEEDED
    assert all(step.status is StepStatus.SUCCEEDED for step in view.steps)
    assert all(step.attempts == 1 for step in view.steps)
    assert view.step("qa").output_doc["inputs"] == {
        "lesson:a": "lesson:a@v1",
        "lesson:b": "lesson:b@v1",
        "quiz:a": "quiz:a@v1",
    }
    assert view.step("plan").agent == "curriculum"
    assert all(len(step.input_hash or "") == 64 for step in view.steps)
    assert view.finished_at is not None
    _validate_contract(view)
    assert _audit_actions(factory) == ["run.started"]


def test_start_run_rejects_invalid_requests(
    factory: sessionmaker[Session], clock: FakeClock
) -> None:
    agents = make_agents()
    agents["broken"] = FakeAgent(name="broken", output_schema="missing.schema.json")
    engine = build_engine(factory, agents, clock)
    with factory() as session:
        course_id, user_id = make_course(session)

        def start(steps: list[StepSpec], course: str = course_id) -> None:
            engine.start_run(
                session, course_id=course, kind="full", steps=steps, started_by=user_id
            )

        cases: list[tuple[list[StepSpec], type[Exception], str]] = [
            ([], InvalidGraphError, "at least one"),
            ([StepSpec("a", "research"), StepSpec("a", "research")], InvalidGraphError, "dup"),
            ([StepSpec("a", "research", ("b",))], InvalidGraphError, "unknown step"),
            ([StepSpec("a", "research", ("a",))], InvalidGraphError, "itself"),
            (
                [StepSpec("a", "research", ("b",)), StepSpec("b", "research", ("a",))],
                InvalidGraphError,
                "cycle",
            ),
            ([StepSpec("bad key!", "research")], InvalidGraphError, "invalid step key"),
            ([StepSpec("a", "research", max_attempts=0)], InvalidGraphError, "max_attempts"),
            ([StepSpec("a", "nobody")], UnknownAgentError, "nobody"),
            ([StepSpec("a", "broken")], UnknownSchemaError, "missing"),
        ]
        for steps, error, match in cases:
            with pytest.raises(error, match=match):
                start(steps)
            session.rollback()
        with pytest.raises(CourseNotFoundError):
            start([StepSpec("a", "research")], course="crs_01JF3Q8Z9X4K2M7N5P6R8S0T1V")
        with pytest.raises(ValueError, match="request_regeneration"):
            engine.start_run(
                session, course_id=course_id, kind="regeneration", steps=GRAPH, started_by=None
            )

        start([StepSpec("a", "research")])
        with pytest.raises(RunConflictError):
            start([StepSpec("a", "research")])


# --------------------------------------------------------------------------- retries
def test_failed_attempt_retries_with_backoff_then_succeeds(
    factory: sessionmaker[Session], clock: FakeClock
) -> None:
    agents = make_agents()
    agents["research"].script = [RuntimeError("model server timed out")]
    engine = build_engine(factory, agents, clock, backoff_base_seconds=5)
    run_id, *_ = _start(factory, engine)

    drain(engine)
    view = _view(factory, run_id)
    research = view.step("research")
    assert research.status is StepStatus.PENDING
    assert research.attempts == 1
    assert research.error == "RuntimeError: model server timed out"
    assert view.status is RunStatus.RUNNING
    assert view.step("plan").waiting

    clock.advance(4.9)
    assert drain(engine) == 0  # the retry is not due yet
    clock.advance(0.2)
    drain(engine)

    view = _view(factory, run_id)
    assert view.status is RunStatus.SUCCEEDED
    assert view.step("research").attempts == 2
    assert view.step("research").error is None
    assert agents["research"].calls[1].previous_error == "RuntimeError: model server timed out"


def test_retry_exhaustion_fails_the_run_and_dependants_stay_waiting(
    factory: sessionmaker[Session], clock: FakeClock
) -> None:
    agents = make_agents()
    agents["content"].script = [ValueError(f"bad {n}") for n in range(3)]
    engine = build_engine(factory, agents, clock, backoff_base_seconds=5, backoff_max_seconds=8)
    steps = (
        StepSpec("research", "research"),
        StepSpec("lesson:a", "content", ("research",), max_attempts=3),
        StepSpec("quiz:a", "assessment", ("lesson:a",)),
        StepSpec("side", "qa", ("research",)),
    )
    run_id, *_ = _start(factory, engine, steps)
    dispatcher = engine.dispatcher

    drain(engine)
    delays = []
    for _ in range(2):
        due = dispatcher.next_due()  # type: ignore[attr-defined]
        assert due is not None
        delays.append((due - clock.now).total_seconds())
        clock.advance(delays[-1])
        drain(engine)
    assert delays == [5.0, 8.0]  # 5 * 2**0, then 5 * 2**1 capped at 8

    view = _view(factory, run_id)
    assert view.status is RunStatus.FAILED
    lesson = view.step("lesson:a")
    assert lesson.status is StepStatus.FAILED
    assert lesson.attempts == 3
    assert lesson.error == "ValueError: bad 2"
    quiz = view.step("quiz:a")
    assert quiz.status is StepStatus.PENDING
    assert quiz.waiting
    assert view.step("side").status is StepStatus.SUCCEEDED
    assert agents["assessment"].calls == []
    assert view.to_contract()["steps"][1]["error"] == "ValueError: bad 2"
    _validate_contract(view)


def test_permanent_agent_error_fails_without_retrying(
    factory: sessionmaker[Session], clock: FakeClock
) -> None:
    agents = make_agents()
    agents["research"].script = [PermanentAgentError("game pack not found")]
    engine = build_engine(factory, agents, clock)
    run_id, *_ = _start(factory, engine)
    drain(engine)
    view = _view(factory, run_id)
    assert view.status is RunStatus.FAILED
    assert view.step("research").attempts == 1
    assert view.step("research").error == "game pack not found"


def test_schema_invalid_output_is_never_stored_and_fails_the_step(
    factory: sessionmaker[Session], clock: FakeClock
) -> None:
    agents = make_agents()
    agents["research"].script = [invalid, invalid]
    engine = build_engine(factory, agents, clock, backoff_base_seconds=0)
    steps = (StepSpec("research", "research", max_attempts=2), StepSpec("plan", "curriculum"))
    run_id, *_ = _start(factory, engine, steps)
    drain(engine)

    view = _view(factory, run_id)
    research = view.step("research")
    assert research.status is StepStatus.FAILED
    assert research.output_doc is None
    assert research.error is not None
    assert research.error.startswith("output does not match test-doc.schema.json")
    assert "value: 7 is not of type 'string'" in research.error
    # The second attempt was given the validation errors as a repair hint.
    hint = agents["research"].calls[1].previous_error
    assert hint is not None
    assert "inputs" in hint
    # Tokens spent on rejected output still count.
    assert research.telemetry["tokens_in"] == 10
    assert view.status is RunStatus.FAILED


def test_agent_returning_the_wrong_type_fails_permanently(
    factory: sessionmaker[Session], clock: FakeClock
) -> None:
    agents = make_agents()
    agents["research"].script = [lambda ctx, inputs: "not an output"]  # type: ignore[list-item,return-value]
    engine = build_engine(factory, agents, clock)
    run_id, *_ = _start(factory, engine)
    drain(engine)
    view = _view(factory, run_id)
    assert view.step("research").status is StepStatus.FAILED
    assert "must return AgentOutput" in (view.step("research").error or "")


def test_unregistered_agent_at_execution_fails_the_step(
    factory: sessionmaker[Session], clock: FakeClock
) -> None:
    agents = make_agents()
    engine = build_engine(factory, agents, clock)
    run_id, *_ = _start(factory, engine)
    with factory() as session:
        row = session.execute(
            select(RunStepRow).where(RunStepRow.step_key == "research")
        ).scalar_one()
        row.agent_name = "retired"
        plan = session.execute(select(RunStepRow).where(RunStepRow.step_key == "plan")).scalar_one()
        plan.output_schema = "retired.schema.json"
        session.commit()
    drain(engine)
    view = _view(factory, run_id)
    assert view.status is RunStatus.FAILED
    assert "retired" in (view.step("research").error or "")

    # A schema that disappeared between start and execution also fails the step at once.
    with factory() as session:
        row = session.execute(
            select(RunStepRow).where(RunStepRow.step_key == "research")
        ).scalar_one()
        row.agent_name = "research"
        session.commit()
        engine.resume_run(session, run_id=run_id, requested_by=None)
    drain(engine)
    view = _view(factory, run_id)
    assert view.step("research").status is StepStatus.SUCCEEDED
    assert view.step("plan").status is StepStatus.FAILED
    assert view.step("plan").attempts == 0
    assert "retired.schema.json" in (view.step("plan").error or "")


# ---------------------------------------------------------------------------- resume
def test_resume_requeues_only_failed_and_waiting_steps(
    factory: sessionmaker[Session], clock: FakeClock
) -> None:
    log: list[str] = []
    agents = make_agents(log)
    agents["content"].script = [PermanentAgentError("lesson:a broke")]
    engine = build_engine(factory, agents, clock)
    run_id, _, user_id = _start(factory, engine)
    drain(engine)

    failed = _view(factory, run_id)
    assert failed.status is RunStatus.FAILED
    done_before = {s.key: s.output_doc for s in failed.steps if s.status is StepStatus.SUCCEEDED}
    assert {"research", "plan"} <= set(done_before)
    executed_before = list(log)

    with factory() as session:
        resumed = engine.resume_run(session, run_id=run_id, requested_by=user_id)
    assert resumed.status is RunStatus.QUEUED
    drain(engine)

    view = _view(factory, run_id)
    assert view.status is RunStatus.SUCCEEDED
    rerun = log[len(executed_before) :]
    assert set(rerun).isdisjoint(done_before)  # succeeded steps never re-executed
    assert "research" not in rerun
    assert "plan" not in rerun
    for key, doc in done_before.items():
        assert canonical_json(view.step(key).output_doc) == canonical_json(doc)
        assert view.step(key).attempts == 1
    assert _audit_actions(factory) == ["run.started", "run.resumed"]

    with factory() as session, pytest.raises(RunStateError):
        engine.resume_run(session, run_id=run_id, requested_by=user_id)


def test_resume_of_unknown_run_raises(factory: sessionmaker[Session], clock: FakeClock) -> None:
    from onebe_api.engine import RunNotFoundError

    engine = build_engine(factory, make_agents(), clock)
    with factory() as session, pytest.raises(RunNotFoundError):
        engine.resume_run(session, run_id="run_01JF3Q8Z9X4K2M7N5P6R8S0T1V", requested_by=None)


def test_resume_resets_orphaned_expired_lease_steps(
    factory: sessionmaker[Session], clock: FakeClock
) -> None:
    """An orphaned step whose final attempt lost its worker resets cleanly on resume."""
    agents = make_agents()
    agents["content"].script = [PermanentAgentError("lesson:a broke")]
    engine = build_engine(factory, agents, clock, lease_seconds=60, heartbeat_seconds=20)
    steps = (
        StepSpec("research", "research", max_attempts=1),
        StepSpec("lesson:a", "content", max_attempts=1),
        StepSpec("qa", "qa", ("research", "lesson:a")),
    )
    run_id, _, user_id = _start(factory, engine, steps)
    research_id = _view(factory, run_id).step("research").id
    lesson_id = _view(factory, run_id).step("lesson:a").id

    # Worker 1 claims research on its sole allowed attempt (1/1) and hangs; worker 2 fails lesson:a.
    assert not isinstance(engine.executor._claim(research_id), Outcome)
    assert engine.execute_step(lesson_id) is Outcome.FAILED
    clock.advance(61)  # worker 1's lease expires on the orphaned final attempt

    with factory() as session:
        resumed = engine.resume_run(session, run_id=run_id, requested_by=user_id)
    assert resumed.step("research").status is StepStatus.PENDING
    assert resumed.step("research").attempts == 0

    drain(engine)
    view = _view(factory, run_id)
    assert view.status is RunStatus.SUCCEEDED
    assert view.step("research").status is StepStatus.SUCCEEDED
    assert view.step("lesson:a").status is StepStatus.SUCCEEDED


# ------------------------------------------------------------------------- leases
def test_expired_lease_is_reclaimed_and_a_late_result_is_discarded(
    factory: sessionmaker[Session], clock: FakeClock
) -> None:
    agents = make_agents()
    engine = build_engine(factory, agents, clock, lease_seconds=60, heartbeat_seconds=20)
    run_id, *_ = _start(factory, engine, (StepSpec("research", "research"),))
    research_id = _view(factory, run_id).step("research").id
    engine.dispatcher.clear()  # type: ignore[attr-defined]

    # A worker claims the step and then dies without finishing it.
    crashed = engine.executor._claim(research_id)
    assert not isinstance(crashed, Outcome)
    assert _view(factory, run_id).step("research").status is StepStatus.RUNNING

    assert engine.execute_step(research_id) is Outcome.BUSY  # the lease is still live
    assert engine.sweep() == []
    clock.advance(61)
    assert engine.sweep() == [research_id]
    drain(engine)

    view = _view(factory, run_id)
    assert view.status is RunStatus.SUCCEEDED
    assert view.step("research").attempts == 2
    # If the "dead" worker comes back, its result no longer applies.
    late = AgentOutput(doc={"key": "x", "value": "late", "inputs": {}})
    assert engine.executor._finish(crashed, late, None, 1.0) is Outcome.LEASE_LOST
    assert _view(factory, run_id).step("research").output_doc["value"] == "research@v1"


def test_lease_expiring_on_the_final_attempt_fails_the_step(
    factory: sessionmaker[Session], clock: FakeClock
) -> None:
    engine = build_engine(factory, make_agents(), clock, lease_seconds=60, heartbeat_seconds=20)
    run_id, *_ = _start(factory, engine, (StepSpec("research", "research", max_attempts=1),))
    research_id = _view(factory, run_id).step("research").id
    assert not isinstance(engine.executor._claim(research_id), Outcome)
    clock.advance(61)
    assert engine.execute_step(research_id) is Outcome.FAILED
    view = _view(factory, run_id)
    assert view.status is RunStatus.FAILED
    assert "lease expired" in (view.step("research").error or "")


def test_jobs_for_unknown_finished_or_unready_steps_are_noops(
    factory: sessionmaker[Session], clock: FakeClock
) -> None:
    engine = build_engine(factory, make_agents(), clock)
    run_id, *_ = _start(factory, engine)
    view = _view(factory, run_id)
    assert engine.execute_step(999_999) is Outcome.NOOP
    assert engine.execute_step(view.step("plan").id) is Outcome.NOT_READY
    drain(engine)
    assert engine.execute_step(view.step("plan").id) is Outcome.NOOP


# -------------------------------------------------------------- targeted regeneration
def _snapshot(factory: sessionmaker[Session], run_id: str) -> dict[str, str]:
    with factory() as session:
        rows = session.execute(select(RunStepRow).where(RunStepRow.run_id == run_id)).scalars()
        return {
            row.step_key: canonical_json(
                {
                    "output": row.output_doc,
                    "hash": row.input_hash,
                    "status": row.status,
                    "attempts": row.attempts,
                    "telemetry": row.telemetry,
                }
            )
            for row in rows
        }


def test_targeted_regeneration_changes_only_the_target_and_its_dependants(
    factory: sessionmaker[Session], clock: FakeClock
) -> None:
    """E09-S03: everything outside the target's subtree stays byte-identical."""
    log: list[str] = []
    agents = make_agents(log)
    engine = build_engine(factory, agents, clock)
    source_id, course_id, user_id = _start(factory, engine)
    drain(engine)
    source_before = _snapshot(factory, source_id)
    source_view = _view(factory, source_id)

    # Every agent would now produce different output if it ran.
    for agent in agents.values():
        agent.version = "v2"
    log.clear()
    with factory() as session:
        regen = engine.request_regeneration(
            session,
            course_id=course_id,
            target_step_keys=["lesson:a"],
            target_kind="lesson",
            target_id="les_01JF3Q8Z9X4K2M7N5P6R8S0T1V",
            instructions="Use a shorter opening.",
            started_by=user_id,
        )
    assert regen.kind is RunKind.REGENERATION
    assert regen.parent_run_id == source_id
    assert {s.key for s in regen.steps if s.status is StepStatus.SKIPPED} == {
        "research",
        "plan",
        "lesson:b",
    }
    drain(engine)

    stale = {"lesson:a", "quiz:a", "qa"}
    assert sorted(log) == sorted(stale)  # only the target subtree ran
    view = _view(factory, regen.id)
    assert view.status is RunStatus.SUCCEEDED
    for step in view.steps:
        original = source_view.step(step.key)
        if step.key in stale:
            assert step.status is StepStatus.SUCCEEDED
            assert step.output_doc != original.output_doc
        else:
            assert step.status is StepStatus.SKIPPED
            assert step.attempts == 0
            assert canonical_json(step.output_doc) == canonical_json(original.output_doc)
            assert step.input_hash == original.input_hash
    # The source run is untouched.
    assert _snapshot(factory, source_id) == source_before
    # Instructions go to the target only.
    content_calls = {call.step_key: call for call in agents["content"].calls}
    assert content_calls["lesson:a"].instructions == "Use a shorter opening."
    assert all(call.instructions is None for call in agents["qa"].calls)
    assert _audit_actions(factory) == ["run.started", "run.regeneration_requested"]
    _validate_contract(view)

    with factory() as session:
        history = list_runs(session, course_id)
    assert [run.id for run in history] == [regen.id, source_id]


def test_regeneration_reuses_dependants_whose_inputs_did_not_change(
    factory: sessionmaker[Session], clock: FakeClock
) -> None:
    log: list[str] = []
    agents = make_agents(log)
    engine = build_engine(factory, agents, clock)
    _, course_id, user_id = _start(factory, engine)
    drain(engine)
    log.clear()
    with factory() as session:
        regen = engine.request_regeneration(
            session,
            course_id=course_id,
            target_step_keys=["lesson:b"],
            target_kind="lesson",
            target_id="les_01JF3Q8Z9X4K2M7N5P6R8S0T1V",
            instructions=None,
            started_by=user_id,
        )
    drain(engine)
    # lesson:b came out identical, so qa's inputs hash the same and it was not called.
    assert log == ["lesson:b"]
    view = _view(factory, regen.id)
    assert view.status is RunStatus.SUCCEEDED
    assert view.step("qa").status is StepStatus.SKIPPED


def test_regeneration_with_an_agent_override(
    factory: sessionmaker[Session], clock: FakeClock
) -> None:
    agents = make_agents()
    engine = build_engine(factory, agents, clock)
    _, course_id, user_id = _start(factory, engine)
    drain(engine)
    with factory() as session:
        regen = engine.request_regeneration(
            session,
            course_id=course_id,
            target_step_keys=["quiz:a"],
            target_kind="assessment_item",
            target_id="itm_01JF3Q8Z9X4K2M7N5P6R8S0T1V",
            instructions="Harder distractors.",
            started_by=user_id,
            agent_overrides={"quiz:a": "refinement"},
        )
    assert regen.step("quiz:a").agent == "refinement"
    drain(engine)
    assert [call.step_key for call in agents["refinement"].calls] == ["quiz:a"]
    assert agents["assessment"].calls[-1].instructions is None


def test_regeneration_errors(factory: sessionmaker[Session], clock: FakeClock) -> None:
    agents = make_agents()
    agents["content"].script = [PermanentAgentError("no")]
    engine = build_engine(factory, agents, clock)
    run_id, course_id, user_id = _start(factory, engine)

    def regenerate(session: Session, targets: list[str], **extra: Any) -> None:
        engine.request_regeneration(
            session,
            course_id=course_id,
            target_step_keys=targets,
            target_kind="lesson",
            target_id="les_01JF3Q8Z9X4K2M7N5P6R8S0T1V",
            instructions=None,
            started_by=user_id,
            **extra,
        )

    with factory() as session:
        with pytest.raises(RunConflictError):
            regenerate(session, ["lesson:a"])  # the full run is still active
        drain(engine)  # ...and then fails
        with pytest.raises(RegenerationSourceError):
            regenerate(session, ["lesson:a"])  # no succeeded run yet
        engine.resume_run(session, run_id=run_id, requested_by=user_id)
        drain(engine)
        with pytest.raises(RegenerationSourceError):
            regenerate(session, ["lesson:z"])
        with pytest.raises(InvalidGraphError, match="at least one"):
            regenerate(session, [])
        with pytest.raises(InvalidGraphError, match="not regenerated"):
            regenerate(session, ["lesson:b"], agent_overrides={"research": "refinement"})
        with pytest.raises(CourseNotFoundError):
            engine.request_regeneration(
                session,
                course_id="crs_01JF3Q8Z9X4K2M7N5P6R8S0T1V",
                target_step_keys=["lesson:a"],
                target_kind="lesson",
                target_id="les_01JF3Q8Z9X4K2M7N5P6R8S0T1V",
                instructions=None,
                started_by=None,
            )


# ------------------------------------------------------------------------- telemetry
def test_telemetry_is_aggregated_per_step_run_and_course(
    factory: sessionmaker[Session], clock: FakeClock
) -> None:
    agents = make_agents()
    for agent in agents.values():
        agent.telemetry = StepTelemetry(tokens_in=100, tokens_out=40, gpu_seconds=1.5)
    agents["research"].script = [
        RuntimeError("flaky"),
        lambda ctx, inputs: AgentOutput(
            doc={"key": "research", "value": "r", "inputs": {}},
            telemetry=StepTelemetry(tokens_in=10, tokens_out=5, gpu_seconds=0.5),
        ),
    ]
    engine = build_engine(factory, agents, clock, timer=FakeTimer(step=2.0), backoff_base_seconds=0)
    run_id, course_id, _ = _start(factory, engine)
    started = clock.now
    drain(engine)
    clock.advance(30)  # wall time is measured at finish, not after it
    view = _view(factory, run_id)

    research = view.step("research").telemetry
    assert research == {
        "tokens_in": 10,
        "tokens_out": 5,
        "gpu_seconds": 0.5,
        "render_seconds": 0.0,
        "wall_seconds": 4.0,  # two attempts, 2 s each
    }
    assert view.telemetry["tokens_in"] == 10 + 5 * 100
    assert view.telemetry["tokens_out"] == 5 + 5 * 40
    assert view.telemetry["gpu_seconds"] == pytest.approx(0.5 + 5 * 1.5)
    assert view.telemetry["wall_seconds"] == (view.finished_at - started).total_seconds()
    _validate_contract(view)

    with factory() as session:
        totals = course_telemetry(session, course_id)
    assert totals["tokens_in"] == view.telemetry["tokens_in"]
    assert totals["gpu_seconds"] == pytest.approx(view.telemetry["gpu_seconds"])


def test_live_wall_time_and_resume_periods(
    factory: sessionmaker[Session], clock: FakeClock
) -> None:
    agents = make_agents()
    agents["curriculum"].script = [PermanentAgentError("stop")]
    engine = build_engine(factory, agents, clock)
    run_id, _, user_id = _start(factory, engine)
    dispatcher = engine.dispatcher
    research_id = _view(factory, run_id).step("research").id
    dispatcher.clear()  # type: ignore[attr-defined]
    assert not isinstance(engine.executor._claim(research_id), Outcome)
    clock.advance(10)
    live = _view(factory, run_id, clock)
    assert live.telemetry["wall_seconds"] == 10.0  # live, while running
    clock.advance(600)
    engine.sweep()
    drain(engine)
    failed = _view(factory, run_id)
    assert failed.status is RunStatus.FAILED
    first_period = failed.telemetry["wall_seconds"]
    assert first_period == 610.0

    clock.advance(3600)  # waiting for a resume is not run time
    with factory() as session:
        engine.resume_run(session, run_id=run_id, requested_by=user_id)
    drain(engine)
    view = _view(factory, run_id)
    assert view.status is RunStatus.SUCCEEDED
    assert view.telemetry["wall_seconds"] == first_period


def test_run_views_expose_contract_fields(factory: sessionmaker[Session], clock: FakeClock) -> None:
    engine = build_engine(factory, make_agents(), clock)
    run_id, course_id, _ = _start(factory, engine, kind=RunKind.PLAN)
    with factory() as session:
        assert engine.get_run(session, run_id) is not None
        assert engine.get_run(session, "run_01JF3Q8Z9X4K2M7N5P6R8S0T1V") is None
        assert [run.id for run in engine.list_runs(session, course_id)] == [run_id]
    document = _view(factory, run_id).to_contract()
    assert document["kind"] == "plan"
    assert document["created_at"].endswith("Z")
    assert set(document["telemetry"]) == {
        "tokens_in",
        "tokens_out",
        "gpu_seconds",
        "render_seconds",
        "wall_seconds",
    }
    with pytest.raises(KeyError):
        _view(factory, run_id).step("nope")


def test_early_retry_claim_reenqueues_for_remaining_delay(
    factory: sessionmaker[Session], clock: FakeClock
) -> None:
    """An early retry job (clock skew vs available_at) re-enqueues itself instead of dropping."""
    agents = make_agents()
    agents["research"].script = [RuntimeError("transient")]
    engine = build_engine(factory, agents, clock, backoff_base_seconds=5)
    run_id, *_ = _start(factory, engine)

    # Execute orchestrator, then research attempt 1 (schedules retry 5s later).
    dispatcher = engine.dispatcher
    assert isinstance(dispatcher, InlineDispatcher)
    dispatcher.drain(engine.executor.execute)
    research_id = _view(factory, run_id).step("research").id

    # Claim slightly before available_at (clock skew): returns NOT_READY and re-enqueues.
    clock.advance(2)
    before_count = len(dispatcher.pending())
    assert engine.execute_step(research_id) is Outcome.NOT_READY
    assert len(dispatcher.pending()) == before_count + 1
    assert any(due == clock() + timedelta(seconds=3) for due, _ in dispatcher.pending())

    # Advancing past remaining 3s completes the run.
    clock.advance(3)
    drain(engine)
    assert _view(factory, run_id).status is RunStatus.SUCCEEDED
    assert _view(factory, run_id).step("research").attempts == 2
