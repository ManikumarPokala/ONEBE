"""Unit tests for engine building blocks: graph, settings, registry, dispatch and queue wiring."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest
from procrastinate.testing import InMemoryConnector

from onebe_api import cli, worker
from onebe_api.engine import (
    AgentRegistry,
    AgentRole,
    EngineSettings,
    InlineDispatcher,
    StepSpec,
    StepTelemetry,
    UnknownAgentError,
)
from onebe_api.engine.dispatch import EXECUTE_STEP_TASK, SWEEP_TASK
from onebe_api.engine.graph import (
    InvalidGraphError,
    canonical_json,
    descendants,
    input_hash,
    topological_order,
    validate_specs,
)
from onebe_api.engine.queue import build_app, conninfo_from_url

from .engine_support import GRAPH, FakeAgent, FakeClock


def test_topological_order_is_deterministic_and_keeps_caller_order() -> None:
    ordered = [spec.key for spec in validate_specs(list(reversed(GRAPH)))]
    assert ordered == ["research", "plan", "lesson:b", "lesson:a", "quiz:a", "qa"]
    assert topological_order({"b": [], "a": []}) == ["b", "a"]
    with pytest.raises(InvalidGraphError, match="cycle through a, b"):
        topological_order({"a": ["b"], "b": ["a"], "c": []})


def test_descendants_cover_the_transitive_subtree() -> None:
    graph = {spec.key: spec.depends_on for spec in GRAPH}
    assert descendants(graph, ["lesson:a"]) == {"lesson:a", "quiz:a", "qa"}
    assert descendants(graph, ["research"]) == set(graph)
    assert descendants(graph, ["qa"]) == {"qa"}


def test_input_hash_depends_on_content_not_key_order() -> None:
    base: dict[str, Any] = {
        "agent_name": "content",
        "output_schema": "lesson.schema.json",
        "params": {"lesson": "a", "n": 1},
        "inputs": {"plan": {"x": 1, "y": [1, 2]}},
    }
    same = dict(base, params={"n": 1, "lesson": "a"}, inputs={"plan": {"y": [1, 2], "x": 1}})
    assert input_hash(**base) == input_hash(**same)
    assert input_hash(**base) != input_hash(**dict(base, inputs={"plan": {"x": 2, "y": [1, 2]}}))
    assert canonical_json({"b": 1, "a": "é"}) == '{"a":"é","b":1}'


def test_graph_size_limit() -> None:
    specs = [StepSpec(f"s{n}", "research") for n in range(2001)]
    with pytest.raises(InvalidGraphError, match="at most"):
        validate_specs(specs)
    with pytest.raises(InvalidGraphError, match="twice"):
        validate_specs([StepSpec("a", "x"), StepSpec("b", "x", ("a", "a"))])


def test_engine_settings() -> None:
    settings = EngineSettings(backoff_base_seconds=5, backoff_max_seconds=60)
    assert [settings.backoff_seconds(n) for n in (1, 2, 3, 4, 5)] == [5, 10, 20, 40, 60]
    with pytest.raises(ValueError, match="HEARTBEAT"):
        EngineSettings(lease_seconds=10, heartbeat_seconds=10)


def test_step_telemetry() -> None:
    total = StepTelemetry(tokens_in=1, gpu_seconds=0.5).plus(StepTelemetry(tokens_out=2))
    assert StepTelemetry.from_doc(total.to_doc()) == total
    assert StepTelemetry.from_doc(None) == StepTelemetry()
    with pytest.raises(ValueError, match="negative"):
        StepTelemetry(tokens_in=-1)


def test_agent_registry() -> None:
    registry = AgentRegistry([FakeAgent(name="content")])
    assert "content" in registry
    assert registry.names() == ["content"]
    with pytest.raises(UnknownAgentError):
        registry.get("missing")
    with pytest.raises(ValueError, match="already registered"):
        registry.register(FakeAgent(name="content"))
    with pytest.raises(ValueError, match="1 to 80"):
        registry.register(FakeAgent(name=""))
    with pytest.raises(ValueError, match="not a valid AgentRole"):
        registry.register(FakeAgent(name="odd", role="presenter"))  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="Agent protocol"):
        registry.register(object())  # type: ignore[arg-type]
    assert AgentRole.MEDIA_PRODUCTION.value == "media_production"


def test_inline_dispatcher_respects_due_times() -> None:
    clock = FakeClock(datetime(2026, 12, 11, tzinfo=UTC))
    dispatcher = InlineDispatcher(clock)
    ran: list[int] = []
    dispatcher.enqueue(None, [1, 2])  # type: ignore[arg-type]
    dispatcher.enqueue(None, [3], delay_seconds=10)  # type: ignore[arg-type]
    assert dispatcher.drain(ran.append) == 2
    assert ran == [1, 2]
    assert [step for _, step in dispatcher.pending()] == [3]
    clock.advance(10)
    dispatcher.drain(ran.append)
    assert ran == [1, 2, 3]
    assert dispatcher.next_due() is None

    def loop(step_id: int) -> None:
        dispatcher.enqueue(None, [step_id])  # type: ignore[arg-type]

    dispatcher.enqueue(None, [9])  # type: ignore[arg-type]
    with pytest.raises(RuntimeError, match="did not settle"):
        dispatcher.drain(loop, max_jobs=5)


def test_conninfo_from_sqlalchemy_url() -> None:
    assert (
        conninfo_from_url("postgresql+psycopg://onebe:secret@db:5432/onebe")
        == "postgresql://onebe:secret@db:5432/onebe"
    )
    with pytest.raises(ValueError, match="PostgreSQL"):
        conninfo_from_url("sqlite+pysqlite:///:memory:")


def test_procrastinate_app_registers_engine_tasks() -> None:
    calls: list[tuple[str, Any]] = []

    class Engine:
        def execute_step(self, step_id: int) -> Any:
            calls.append(("execute", step_id))
            return type("O", (), {"value": "succeeded"})()

        def sweep(self) -> list[int]:
            calls.append(("sweep", None))
            return [1, 2]

    app = build_app(connector=InMemoryConnector(), engine=lambda: Engine())  # type: ignore[arg-type,return-value]
    assert {EXECUTE_STEP_TASK, SWEEP_TASK} <= set(app.tasks)
    assert app.tasks[EXECUTE_STEP_TASK](step_id=7) == "succeeded"
    assert app.tasks[SWEEP_TASK](timestamp=0) == 2
    assert calls == [("execute", 7), ("sweep", None)]

    defer_only = build_app(connector=InMemoryConnector())
    with pytest.raises(RuntimeError, match="only defers jobs"):
        defer_only.tasks[EXECUTE_STEP_TASK](step_id=1)


def test_worker_command_line(monkeypatch: pytest.MonkeyPatch) -> None:
    args = worker.build_parser().parse_args(["--drain", "--concurrency", "2"])
    assert args.drain is True
    assert args.concurrency == 2
    seen: dict[str, Any] = {}

    def fake_run(**kwargs: Any) -> int:
        seen.update(kwargs)
        return 0

    monkeypatch.setattr(worker, "run", fake_run)
    assert worker.main(["--drain"]) == 0
    assert seen == {"drain": True, "concurrency": None}

    monkeypatch.setattr(cli, "run_worker", fake_run)
    monkeypatch.setenv("ONEBE_DATABASE_URL", "postgresql+psycopg://onebe@localhost/onebe")
    assert cli.main(["worker", "--concurrency", "3"]) == 0
    assert seen["concurrency"] == 3
    assert seen["drain"] is False


def test_worker_needs_a_database(monkeypatch: pytest.MonkeyPatch) -> None:
    from onebe_api.config import Settings

    with pytest.raises(SystemExit, match="ONEBE_DATABASE_URL"):
        worker.run(
            drain=True, concurrency=None, settings=Settings(database_url=None, _env_file=None)
        )
