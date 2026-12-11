"""Workflow engine on real PostgreSQL with real Procrastinate workers (ADR 0004, E06-S01/S02).

Run with `-m integration` when ONEBE_TEST_DATABASE_URL is configured (CI service container).
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import threading
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from alembic.autogenerate import compare_metadata
from alembic.runtime.migration import MigrationContext
from sqlalchemy import inspect, select, text
from sqlalchemy.orm import Session, sessionmaker

from onebe_api.config import Settings
from onebe_api.db import (
    alembic_include_object,
    downgrade_one,
    get_engine,
    make_session_factory,
    upgrade_head,
)
from onebe_api.engine import (
    AgentOutput,
    AgentRegistry,
    EngineSettings,
    InlineDispatcher,
    Outcome,
    RunStatus,
    StepSpec,
    StepStatus,
    get_run,
)
from onebe_api.engine.runtime import EngineRuntime, build_runtime
from onebe_api.models import Base, RunStepRow, utcnow

from .engine_support import (
    GRAPH,
    FakeAgent,
    build_engine,
    echo_doc,
    make_agents,
    make_course,
    make_schemas,
)
from .engine_worker_process import logged_registry

pytestmark = pytest.mark.integration

DATABASE_URL = os.environ.get("ONEBE_TEST_DATABASE_URL")
REQUIRED = os.environ.get("ONEBE_REQUIRE_INTEGRATION") == "1"
API_ROOT = Path(__file__).resolve().parents[1]
PROCRASTINATE_TABLES = {
    "procrastinate_jobs",
    "procrastinate_events",
    "procrastinate_periodic_defers",
    "procrastinate_workers",
}


@pytest.fixture
def pg_url() -> Iterator[str]:
    if not DATABASE_URL:
        if REQUIRED:
            pytest.fail("ONEBE_REQUIRE_INTEGRATION=1 but ONEBE_TEST_DATABASE_URL is not set")
        pytest.skip("ONEBE_TEST_DATABASE_URL not set")
    get_engine.cache_clear()
    upgrade_head(DATABASE_URL)
    with get_engine(DATABASE_URL).begin() as connection:
        connection.execute(
            text(
                "TRUNCATE run_steps, runs, course_versions, lessons, assessment_items, courses, "
                "audit_logs, sessions, users, procrastinate_events, procrastinate_periodic_defers, "
                "procrastinate_jobs, procrastinate_workers RESTART IDENTITY CASCADE"
            )
        )
    yield DATABASE_URL
    get_engine.cache_clear()


@pytest.fixture
def factory(pg_url: str) -> sessionmaker[Session]:
    return make_session_factory(get_engine(pg_url))


def _runtime(
    url: str, agents: dict[str, FakeAgent] | AgentRegistry, **settings: Any
) -> EngineRuntime:
    registry = AgentRegistry(agents.values()) if isinstance(agents, dict) else agents
    return build_runtime(
        Settings(database_url=url, _env_file=None),
        engine_settings=EngineSettings(**settings),
        registry=registry,
        schemas=make_schemas(),
    )


def _drain_worker(runtime: EngineRuntime, concurrency: int = 2) -> None:
    runtime.drain(concurrency=concurrency, max_rounds=50)
    assert runtime.due_jobs() == 0


def _start(factory: sessionmaker[Session], engine: Any, steps: Any = GRAPH) -> tuple[str, str]:
    with factory() as session:
        course_id, user_id = make_course(session)
        view = engine.start_run(
            session, course_id=course_id, kind="full", steps=steps, started_by=user_id
        )
    return view.id, course_id


def _job_count(factory: sessionmaker[Session], status: str = "todo") -> int:
    with factory() as session:
        return int(
            session.execute(
                text("SELECT count(*) FROM procrastinate_jobs WHERE status = :s"), {"s": status}
            ).scalar_one()
        )


def test_migration_installs_and_removes_the_procrastinate_schema(pg_url: str) -> None:
    engine = get_engine(pg_url)
    assert set(inspect(engine).get_table_names()) >= PROCRASTINATE_TABLES
    downgrade_one(pg_url, target="0001_initial_schema")
    inspector = inspect(engine)
    assert PROCRASTINATE_TABLES.isdisjoint(inspector.get_table_names())
    assert "lease_owner" not in {c["name"] for c in inspector.get_columns("run_steps")}
    with engine.connect() as connection:
        leftovers = connection.execute(
            text(
                "SELECT count(*) FROM pg_proc WHERE proname LIKE 'procrastinate%' "
                "UNION ALL SELECT count(*) FROM pg_type WHERE typname LIKE 'procrastinate%'"
            )
        ).scalars()
        assert list(leftovers) == [0, 0]
    upgrade_head(pg_url)
    assert set(inspect(engine).get_table_names()) >= PROCRASTINATE_TABLES
    with engine.connect() as connection:
        ctx = MigrationContext.configure(
            connection, opts={"include_object": alembic_include_object}
        )
        assert compare_metadata(ctx, Base.metadata) == []


def test_drain_completes_transient_failure_with_backoff(factory: sessionmaker[Session]) -> None:
    """`drain()` waits through retry backoff windows instead of exiting with a stuck run."""
    assert DATABASE_URL
    agents = make_agents()
    agents["research"].script = [RuntimeError("transient")]
    runtime = _runtime(DATABASE_URL, agents, backoff_base_seconds=1)
    run_id, _ = _start(factory, runtime.engine)
    runtime.drain(concurrency=2, max_rounds=50)
    with factory() as session:
        view = get_run(session, run_id)
    assert view is not None
    assert view.status is RunStatus.SUCCEEDED
    assert view.step("research").attempts == 2


def test_full_run_on_procrastinate_workers_with_a_retry(factory: sessionmaker[Session]) -> None:
    assert DATABASE_URL
    agents = make_agents()
    agents["content"].script = [RuntimeError("transient")]
    runtime = _runtime(DATABASE_URL, agents, backoff_base_seconds=0)
    run_id, _ = _start(factory, runtime.engine)
    assert _job_count(factory) == 1  # the root step, deferred in the same transaction

    _drain_worker(runtime, concurrency=3)

    with factory() as session:
        view = get_run(session, run_id)
    assert view is not None
    assert view.status is RunStatus.SUCCEEDED, [(s.key, s.status, s.error) for s in view.steps]
    assert sum(step.attempts for step in view.steps) == len(GRAPH) + 1
    assert _job_count(factory) == 0


def test_dispatch_is_transactional_and_deduplicated(factory: sessionmaker[Session]) -> None:
    assert DATABASE_URL
    runtime = _runtime(DATABASE_URL, make_agents())
    run_id, _ = _start(factory, runtime.engine)
    with factory() as session:
        step_id = session.execute(
            select(RunStepRow.id).where(RunStepRow.run_id == run_id, RunStepRow.step_key == "plan")
        ).scalar_one()
        runtime.engine.dispatcher.enqueue(session, [step_id, step_id])
        session.execute(text("SELECT 1"))  # the session is still usable after the conflict
        session.rollback()
    assert _job_count(factory) == 1  # rolled back: only the root step's job remains
    with factory() as session:
        runtime.engine.dispatcher.enqueue(session, [step_id, step_id], delay_seconds=30)
        session.commit()
    assert _job_count(factory) == 2  # one more job, not two


def test_concurrent_claims_run_a_step_once(factory: sessionmaker[Session]) -> None:
    agents = make_agents()
    gate = threading.Event()

    def slow(context: Any, inputs: Any) -> AgentOutput:
        gate.wait(5)
        return AgentOutput(doc=echo_doc(context, inputs, "v1"))

    agents["research"].script = [slow]
    engine = build_engine(factory, agents, utcnow, dispatcher=InlineDispatcher(utcnow))  # type: ignore[arg-type]
    run_id, _ = _start(factory, engine, (StepSpec("research", "research"),))
    with factory() as session:
        view = get_run(session, run_id)
    assert view is not None
    step_id = view.step("research").id

    results: list[Outcome] = []
    first = threading.Thread(target=lambda: results.append(engine.execute_step(step_id)))
    first.start()
    deadline = time.monotonic() + 5
    while not agents["research"].calls and time.monotonic() < deadline:
        time.sleep(0.02)
    results.append(engine.execute_step(step_id))  # while the first holds the lease
    gate.set()
    first.join(10)
    assert sorted(results) == sorted([Outcome.BUSY, Outcome.SUCCEEDED])
    assert len(agents["research"].calls) == 1


def test_heartbeat_keeps_a_long_step_leased(factory: sessionmaker[Session]) -> None:
    agents = make_agents()

    def long_call(context: Any, inputs: Any) -> AgentOutput:
        time.sleep(2.0)
        return AgentOutput(doc=echo_doc(context, inputs, "v1"))

    agents["research"].script = [long_call]
    engine = build_engine(
        factory,
        agents,
        utcnow,  # type: ignore[arg-type]
        dispatcher=InlineDispatcher(utcnow),
        lease_seconds=0.8,
        heartbeat_seconds=0.2,
    )
    run_id, _ = _start(factory, engine, (StepSpec("research", "research"),))
    with factory() as session:
        view = get_run(session, run_id)
    assert view is not None
    step_id = view.step("research").id
    results: list[Outcome] = []
    worker = threading.Thread(target=lambda: results.append(engine.execute_step(step_id)))
    worker.start()
    time.sleep(1.4)  # well past the original lease
    assert engine.execute_step(step_id) is Outcome.BUSY
    worker.join(10)
    assert results == [Outcome.SUCCEEDED]
    with factory() as session:
        view = get_run(session, run_id)
    assert view is not None
    assert view.step("research").attempts == 1


def test_killed_worker_resumes_without_redoing_completed_steps(
    factory: sessionmaker[Session], tmp_path: Path
) -> None:
    """E06-S01: kill -9 a worker mid-step; a new worker finishes the run from where it was."""
    assert DATABASE_URL
    log = tmp_path / "calls.log"
    log.touch()
    steps = (
        StepSpec("research", "research"),
        StepSpec("plan", "curriculum", ("research",)),
        StepSpec("qa", "qa", ("plan",)),
    )
    runtime = _runtime(DATABASE_URL, logged_registry(log), lease_seconds=2.0, heartbeat_seconds=0.5)
    run_id, _ = _start(factory, runtime.engine, steps)

    process = subprocess.Popen(  # noqa: S603 - fixed arguments, test-only helper
        [sys.executable, "-m", "tests.engine_worker_process", DATABASE_URL, str(log)],
        cwd=API_ROOT,
    )
    killed_pid = str(process.pid)
    try:
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            with factory() as session:
                plan = session.execute(
                    select(RunStepRow).where(
                        RunStepRow.run_id == run_id, RunStepRow.step_key == "plan"
                    )
                ).scalar_one()
                plan_logged = f"{killed_pid} plan" in log.read_text().splitlines()
                if plan.status == StepStatus.RUNNING and plan_logged:
                    break
            assert process.poll() is None, "the worker process exited early"
            time.sleep(0.1)
        else:
            pytest.fail("the worker never started the plan step")
    finally:
        process.send_signal(signal.SIGKILL)
        process.wait(10)

    with factory() as session:
        view = get_run(session, run_id)
    assert view is not None
    assert view.step("research").status is StepStatus.SUCCEEDED
    assert view.step("plan").status is StepStatus.RUNNING  # orphaned, lease still recorded

    time.sleep(2.5)  # let the dead worker's lease expire
    assert runtime.engine.sweep()  # the restarted worker's first act
    _drain_worker(runtime, concurrency=1)

    with factory() as session:
        view = get_run(session, run_id)
    assert view is not None
    assert view.status is RunStatus.SUCCEEDED
    calls = [line.split() for line in log.read_text().splitlines()]
    by_step: dict[str, list[str]] = {}
    for pid, key in calls:
        by_step.setdefault(key, []).append(pid)
    assert by_step["research"] == [killed_pid]  # completed before the crash, never redone
    assert by_step["plan"][0] == killed_pid
    assert len(by_step["plan"]) == 2  # reclaimed after the lease expired
    assert len(by_step["qa"]) == 1
    assert view.step("plan").attempts == 2


def test_regenerated_run_keeps_untouched_jsonb_byte_identical(
    factory: sessionmaker[Session],
) -> None:
    """E09-S03 on PostgreSQL: compare the stored JSONB text of every untouched document."""
    assert DATABASE_URL
    agents = make_agents()
    runtime = _runtime(DATABASE_URL, agents)
    _source_id, course_id = _start(factory, runtime.engine)
    _drain_worker(runtime)
    for agent in agents.values():
        agent.version = "v2"
    with factory() as session:
        regen = runtime.engine.request_regeneration(
            session,
            course_id=course_id,
            target_step_keys=["lesson:a"],
            target_kind="lesson",
            target_id="les_01JF3Q8Z9X4K2M7N5P6R8S0T1V",
            instructions="Tighter.",
            started_by=None,
        )
    _drain_worker(runtime)
    with factory() as session:
        rows = session.execute(
            text(
                "SELECT n.step_key, n.status, n.output_doc::text = s.output_doc::text AS same "
                "FROM run_steps n JOIN run_steps s ON s.id = n.source_step_id "
                "WHERE n.run_id = :run ORDER BY n.order_index"
            ),
            {"run": regen.id},
        ).all()
        view = get_run(session, regen.id)
    assert view is not None
    assert view.status is RunStatus.SUCCEEDED
    assert {key: (status, same) for key, status, same in rows} == {
        "research": ("skipped", True),
        "plan": ("skipped", True),
        "lesson:a": ("succeeded", False),
        "lesson:b": ("skipped", True),
        "quiz:a": ("succeeded", False),
        "qa": ("succeeded", False),
    }


def test_worker_entry_point_drains_the_queue(factory: sessionmaker[Session]) -> None:
    """`python -m onebe_api.worker --drain` path, in process, with fake agents."""
    assert DATABASE_URL
    from onebe_api import worker

    agents = make_agents()
    runtime = _runtime(DATABASE_URL, agents)
    run_id, _ = _start(factory, runtime.engine)
    assert (
        worker.run(
            drain=True,
            concurrency=2,
            settings=Settings(database_url=DATABASE_URL, _env_file=None),
            registry=AgentRegistry(agents.values()),
            schemas=make_schemas(),
        )
        == 0
    )
    with factory() as session:
        view = get_run(session, run_id)
    assert view is not None
    assert view.status is RunStatus.SUCCEEDED
