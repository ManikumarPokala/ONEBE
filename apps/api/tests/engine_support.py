"""Fakes and helpers for workflow engine tests: a controllable clock, scripted agents, a course."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012
from sqlalchemy.orm import Session, sessionmaker

from onebe_api.engine import (
    AgentContext,
    AgentOutput,
    AgentRegistry,
    AgentRole,
    EngineSettings,
    InlineDispatcher,
    SchemaRegistry,
    StepSpec,
    StepTelemetry,
    WorkflowEngine,
)
from onebe_api.models import CourseRow, UserRow, new_id

CONTRACTS = Path(__file__).resolve().parents[3] / "contracts"

DOC_SCHEMA_ID = "test-doc.schema.json"
DOC_SCHEMA: dict[str, Any] = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "type": "object",
    "additionalProperties": False,
    "required": ["key", "value", "inputs"],
    "properties": {
        "key": {"type": "string"},
        "value": {"type": "string"},
        "inputs": {"type": "object", "additionalProperties": {"type": "string"}},
    },
}


class FakeClock:
    def __init__(self, start: datetime | None = None) -> None:
        self.now = start or datetime(2026, 12, 11, 9, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now = self.now + timedelta(seconds=seconds)


class FakeTimer:
    """A monotonic timer that moves `step` seconds per reading pair (one agent call)."""

    def __init__(self, step: float = 2.0) -> None:
        self._value = 0.0
        self._calls = 0
        self.step = step

    def __call__(self) -> float:
        self._calls += 1
        if self._calls % 2 == 0:
            self._value += self.step
        return self._value


Behaviour = Callable[[AgentContext, Mapping[str, dict[str, Any]]], AgentOutput]


@dataclass
class Call:
    step_key: str
    attempt: int
    instructions: str | None
    previous_error: str | None
    inputs: dict[str, dict[str, Any]]


@dataclass
class FakeAgent:
    """Echoes its inputs. `version` changes its output; `script` overrides behaviour per call."""

    name: str
    role: AgentRole = AgentRole.CONTENT
    output_schema: str = DOC_SCHEMA_ID
    version: str = "v1"
    telemetry: StepTelemetry = field(default_factory=StepTelemetry)
    script: list[Behaviour | Exception] = field(default_factory=list)
    calls: list[Call] = field(default_factory=list)
    log: list[str] | None = None

    def run(self, context: AgentContext, inputs: Mapping[str, dict[str, Any]]) -> AgentOutput:
        self.calls.append(
            Call(
                context.step_key,
                context.attempt,
                context.instructions,
                context.previous_error,
                {k: dict(v) for k, v in inputs.items()},
            )
        )
        if self.log is not None:
            self.log.append(context.step_key)
        if self.script:
            action = self.script.pop(0)
            if isinstance(action, Exception):
                raise action
            return action(context, inputs)
        return AgentOutput(doc=echo_doc(context, inputs, self.version), telemetry=self.telemetry)


def echo_doc(
    context: AgentContext, inputs: Mapping[str, dict[str, Any]], version: str
) -> dict[str, Any]:
    return {
        "key": context.step_key,
        "value": f"{context.step_key}@{version}",
        "inputs": {key: str(doc.get("value")) for key, doc in sorted(inputs.items())},
    }


def invalid(context: AgentContext, inputs: Mapping[str, dict[str, Any]]) -> AgentOutput:
    return AgentOutput(
        doc={"key": context.step_key, "value": 7}, telemetry=StepTelemetry(tokens_in=5)
    )


# research -> plan -> lesson:a -> quiz:a -> qa
#                  -> lesson:b ----------->
GRAPH: tuple[StepSpec, ...] = (
    StepSpec("research", "research"),
    StepSpec("plan", "curriculum", ("research",)),
    StepSpec("lesson:a", "content", ("plan",)),
    StepSpec("lesson:b", "content", ("plan",)),
    StepSpec("quiz:a", "assessment", ("lesson:a",)),
    StepSpec("qa", "qa", ("lesson:a", "lesson:b", "quiz:a")),
)


def make_agents(log: list[str] | None = None) -> dict[str, FakeAgent]:
    roles = {
        "research": AgentRole.RESEARCH,
        "curriculum": AgentRole.CURRICULUM,
        "content": AgentRole.CONTENT,
        "assessment": AgentRole.ASSESSMENT,
        "qa": AgentRole.QA,
        "refinement": AgentRole.REFINEMENT,
    }
    return {name: FakeAgent(name=name, role=role, log=log) for name, role in roles.items()}


def make_schemas() -> SchemaRegistry:
    schemas = SchemaRegistry.with_contracts()
    schemas.register(DOC_SCHEMA_ID, DOC_SCHEMA)
    return schemas


def build_engine(
    factory: sessionmaker[Session],
    agents: Mapping[str, FakeAgent],
    clock: FakeClock,
    *,
    dispatcher: Any = None,
    timer: Callable[[], float] | None = None,
    **settings: Any,
) -> WorkflowEngine:
    return WorkflowEngine(
        session_factory=factory,
        registry=AgentRegistry(agents.values()),
        schemas=make_schemas(),
        dispatcher=dispatcher or InlineDispatcher(clock),
        settings=EngineSettings(**settings),
        clock=clock,
        timer=timer,
    )


def drain(engine: WorkflowEngine) -> int:
    dispatcher = engine.dispatcher
    assert isinstance(dispatcher, InlineDispatcher)
    return dispatcher.drain(engine.execute_step)


def make_course(session: Session, *, with_user: bool = True) -> tuple[str, str | None]:
    now = datetime.now(UTC)
    user_id = None
    if with_user:
        user_id = new_id("usr")
        session.add(
            UserRow(
                id=user_id,
                email=f"{user_id.lower()}@gglife.in",
                display_name="Engine Designer",
                roles=["designer"],
                active=True,
                created_at=now,
                updated_at=now,
            )
        )
        session.flush()
    course_id = new_id("crs")
    session.add(
        CourseRow(
            id=course_id,
            game="bgmi",
            game_patch_version="3.5",
            topic="Rotations",
            status="draft",
            version=1,
            input_doc={},
            created_by=user_id,
            created_at=now,
            updated_at=now,
        )
    )
    session.commit()
    return course_id, user_id


def run_validator() -> Draft202012Validator:
    """Validates a document against the contract's `Run` component."""
    spec = yaml.safe_load((CONTRACTS / "openapi.yaml").read_text(encoding="utf-8"))
    resources = []
    for path in (CONTRACTS / "schemas").glob("*.schema.json"):
        resource = Resource.from_contents(
            yaml.safe_load(path.read_text()), default_specification=DRAFT202012
        )
        resources += [
            (n, resource) for n in (path.name, f"schemas/{path.name}", f"./schemas/{path.name}")
        ]
    resources.append(("openapi", Resource.from_contents(spec, default_specification=DRAFT202012)))
    return Draft202012Validator(
        {"$ref": "openapi#/components/schemas/Run"},
        registry=Registry().with_resources(resources),
        format_checker=FormatChecker(),
    )


def outputs(view_steps: Sequence[Any]) -> dict[str, Any]:
    return {step.key: step.output_doc for step in view_steps}
