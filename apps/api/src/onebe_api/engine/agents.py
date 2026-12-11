"""The agent interface and registry (ADR 0004: agents are plain Python classes).

An agent is deterministic code around, at most, one structured model call. The engine owns
everything else: ordering, persistence, schema validation, retries, leases and telemetry. An
agent therefore only turns its inputs into a document and reports what the call cost.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable

from onebe_api.engine.types import AgentRole, RunKind, StepTelemetry


@dataclass(frozen=True)
class AgentContext:
    """What an agent knows about the step it is running.

    `instructions` carries the designer's regeneration instructions, and is set only on the
    regeneration target steps. `previous_error` is the last attempt's failure, including JSON
    Schema validation errors, so an agent can feed it back to the model as a repair hint.
    """

    run_id: str
    course_id: str
    run_kind: RunKind
    step_key: str
    agent_name: str
    role: AgentRole
    params: Mapping[str, Any]
    attempt: int
    max_attempts: int
    input_hash: str
    output_schema: str
    instructions: str | None = None
    previous_error: str | None = None


@dataclass(frozen=True)
class AgentOutput:
    doc: dict[str, Any]
    telemetry: StepTelemetry = field(default_factory=StepTelemetry)


class AgentError(Exception):
    """An agent failure that is worth retrying (the default for any exception)."""


class PermanentAgentError(AgentError):
    """An agent failure that retrying cannot fix: the step fails without further attempts."""


class InvalidAgentOutputError(AgentError):
    """Raised by the engine when an agent's document fails its JSON Schema."""

    def __init__(self, message: str, telemetry: StepTelemetry) -> None:
        super().__init__(message)
        self.telemetry = telemetry


@runtime_checkable
class Agent(Protocol):
    """One runtime agent implementation.

    `name` is the registry key stored on each step (`run_steps.agent_name`). `role` is one of
    the nine PRD §9 roles, shown on the generation monitor. `output_schema` names the JSON
    Schema in the engine's `SchemaRegistry` that every output must match before it is stored.
    `inputs` maps each dependency's step key to that step's validated output.
    """

    @property
    def name(self) -> str: ...

    @property
    def role(self) -> AgentRole: ...

    @property
    def output_schema(self) -> str: ...

    def run(self, context: AgentContext, inputs: Mapping[str, dict[str, Any]]) -> AgentOutput: ...


class UnknownAgentError(LookupError):
    pass


class AgentRegistry:
    """Maps agent names to implementations. The API and the worker build the same registry."""

    def __init__(self, agents: Iterable[Agent] = ()) -> None:
        self._agents: dict[str, Agent] = {}
        for agent in agents:
            self.register(agent)

    def register(self, agent: Agent) -> None:
        if not isinstance(agent, Agent):
            msg = f"{agent!r} does not implement the Agent protocol"
            raise TypeError(msg)
        if not agent.name or len(agent.name) > 80:
            msg = "agent name must be 1 to 80 characters"
            raise ValueError(msg)
        if agent.name in self._agents:
            msg = f"agent {agent.name!r} is already registered"
            raise ValueError(msg)
        AgentRole(agent.role)
        self._agents[agent.name] = agent

    def get(self, name: str) -> Agent:
        try:
            return self._agents[name]
        except KeyError:
            msg = f"no agent registered as {name!r}"
            raise UnknownAgentError(msg) from None

    def __contains__(self, name: object) -> bool:
        return name in self._agents

    def names(self) -> list[str]:
        return sorted(self._agents)


def default_registry() -> AgentRegistry:
    """The production registry. Runtime agents are added here in the agents PR (Phase 3)."""
    return AgentRegistry()
