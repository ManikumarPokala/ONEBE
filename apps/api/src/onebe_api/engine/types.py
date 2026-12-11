"""Run and step definitions for the durable step engine (ADR 0004).

The status values and agent roles are the ones `contracts/openapi.yaml` exposes on `Run`, so a
stored run can be returned by the API without translation.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any


class RunKind(StrEnum):
    PLAN = "plan"
    FULL = "full"
    REGENERATION = "regeneration"


class RunStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


ACTIVE_RUN_STATUSES = frozenset({RunStatus.QUEUED, RunStatus.RUNNING})


class StepStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    # Not executed in this run. In a regeneration run: the output was carried over unchanged
    # from the source run (ADR 0004 implementation notes).
    SKIPPED = "skipped"


# A dependency in one of these states has an output its dependants can read.
DONE_STEP_STATUSES = frozenset({StepStatus.SUCCEEDED, StepStatus.SKIPPED})


class AgentRole(StrEnum):
    """The nine logical agent roles of PRD §9 (contract `Run.steps[].agent`)."""

    ORCHESTRATOR = "orchestrator"
    RESEARCH = "research"
    INSTRUCTIONAL_DESIGN = "instructional_design"
    CURRICULUM = "curriculum"
    CONTENT = "content"
    ASSESSMENT = "assessment"
    MEDIA_PRODUCTION = "media_production"
    QA = "qa"
    REFINEMENT = "refinement"


TELEMETRY_KEYS = ("tokens_in", "tokens_out", "gpu_seconds", "render_seconds", "wall_seconds")


@dataclass(frozen=True)
class StepTelemetry:
    """Cost and latency of one agent call (PRD §9, §12; CLAUDE.md logging rule)."""

    tokens_in: int = 0
    tokens_out: int = 0
    gpu_seconds: float = 0.0
    render_seconds: float = 0.0
    wall_seconds: float = 0.0

    def __post_init__(self) -> None:
        for name in TELEMETRY_KEYS:
            if getattr(self, name) < 0:
                msg = f"telemetry {name} must not be negative"
                raise ValueError(msg)

    def plus(self, other: StepTelemetry) -> StepTelemetry:
        return StepTelemetry(
            tokens_in=self.tokens_in + other.tokens_in,
            tokens_out=self.tokens_out + other.tokens_out,
            gpu_seconds=self.gpu_seconds + other.gpu_seconds,
            render_seconds=self.render_seconds + other.render_seconds,
            wall_seconds=self.wall_seconds + other.wall_seconds,
        )

    def to_doc(self) -> dict[str, Any]:
        return {
            "tokens_in": self.tokens_in,
            "tokens_out": self.tokens_out,
            "gpu_seconds": round(self.gpu_seconds, 6),
            "render_seconds": round(self.render_seconds, 6),
            "wall_seconds": round(self.wall_seconds, 6),
        }

    @classmethod
    def from_doc(cls, doc: Mapping[str, Any] | None) -> StepTelemetry:
        doc = doc or {}
        return cls(
            tokens_in=int(doc.get("tokens_in", 0)),
            tokens_out=int(doc.get("tokens_out", 0)),
            gpu_seconds=float(doc.get("gpu_seconds", 0.0)),
            render_seconds=float(doc.get("render_seconds", 0.0)),
            wall_seconds=float(doc.get("wall_seconds", 0.0)),
        )


@dataclass(frozen=True)
class StepSpec:
    """One node of a run's DAG, as the caller (the Orchestrator code) defines it.

    `key` is stable and unique within the run, for example `lesson:les_01J…:content`.
    `agent` is the registered agent name. `params` are static inputs (for example the lesson
    id); upstream outputs are passed separately, keyed by dependency key.
    """

    key: str
    agent: str
    depends_on: tuple[str, ...] = ()
    params: Mapping[str, Any] = field(default_factory=dict)
    max_attempts: int | None = None


@dataclass(frozen=True)
class StepView:
    id: int
    key: str
    agent: str
    agent_name: str
    status: StepStatus
    attempts: int
    max_attempts: int
    depends_on: tuple[str, ...]
    waiting: bool
    output_schema: str | None
    output_doc: dict[str, Any] | None
    input_hash: str | None
    error: str | None
    telemetry: dict[str, Any]

    def to_contract(self) -> dict[str, Any]:
        """The `Run.steps[]` item of contracts/openapi.yaml."""
        item: dict[str, Any] = {
            "key": self.key,
            "agent": self.agent,
            "status": self.status.value,
            "attempts": self.attempts,
        }
        if self.error and self.error.strip():
            item["error"] = self.error
        return item


@dataclass(frozen=True)
class RunView:
    id: str
    course_id: str
    kind: RunKind
    status: RunStatus
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    started_by: str | None
    parent_run_id: str | None
    target_kind: str | None
    target_id: str | None
    target_step_keys: tuple[str, ...]
    instructions: str | None
    telemetry: dict[str, Any]
    steps: tuple[StepView, ...]

    def step(self, key: str) -> StepView:
        for item in self.steps:
            if item.key == key:
                return item
        raise KeyError(key)

    def to_contract(self) -> dict[str, Any]:
        """The `Run` schema of contracts/openapi.yaml."""
        return {
            "id": self.id,
            "course_id": self.course_id,
            "kind": self.kind.value,
            "status": self.status.value,
            "created_at": self.created_at.isoformat().replace("+00:00", "Z"),
            "steps": [step.to_contract() for step in self.steps],
            "telemetry": dict(self.telemetry),
        }
