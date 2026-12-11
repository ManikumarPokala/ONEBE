"""Durable step engine for generation runs (ADR 0004).

Public interface for the courses/runs API (see ADR 0004 "Implementation notes"):

- `WorkflowEngine.start_run(session, course_id=, kind=, steps=, started_by=)`
- `WorkflowEngine.resume_run(session, run_id=, requested_by=)`
- `WorkflowEngine.request_regeneration(session, course_id=, target_step_keys=, target_kind=,
  target_id=, instructions=, started_by=)`
- `get_run(session, run_id)`, `list_runs(session, course_id)`, `course_telemetry(...)`
- `RunView.to_contract()` gives the contract `Run` document.

Agents implement `Agent` and are registered in `agents.default_registry()`.
"""

from onebe_api.engine.agents import (
    Agent,
    AgentContext,
    AgentError,
    AgentOutput,
    AgentRegistry,
    PermanentAgentError,
    UnknownAgentError,
    default_registry,
)
from onebe_api.engine.config import EngineSettings
from onebe_api.engine.dispatch import Dispatcher, InlineDispatcher, ProcrastinateDispatcher
from onebe_api.engine.executor import Outcome, StepExecutor
from onebe_api.engine.graph import InvalidGraphError
from onebe_api.engine.schemas import SchemaRegistry, UnknownSchemaError
from onebe_api.engine.service import (
    CourseNotFoundError,
    EngineError,
    RegenerationSourceError,
    RunConflictError,
    RunNotFoundError,
    RunStateError,
    WorkflowEngine,
    course_telemetry,
    get_run,
    list_runs,
)
from onebe_api.engine.types import (
    AgentRole,
    RunKind,
    RunStatus,
    RunView,
    StepSpec,
    StepStatus,
    StepTelemetry,
    StepView,
)

__all__ = [
    "Agent",
    "AgentContext",
    "AgentError",
    "AgentOutput",
    "AgentRegistry",
    "AgentRole",
    "CourseNotFoundError",
    "Dispatcher",
    "EngineError",
    "EngineSettings",
    "InlineDispatcher",
    "InvalidGraphError",
    "Outcome",
    "PermanentAgentError",
    "ProcrastinateDispatcher",
    "RegenerationSourceError",
    "RunConflictError",
    "RunKind",
    "RunNotFoundError",
    "RunStateError",
    "RunStatus",
    "RunView",
    "SchemaRegistry",
    "StepExecutor",
    "StepSpec",
    "StepStatus",
    "StepTelemetry",
    "StepView",
    "UnknownAgentError",
    "UnknownSchemaError",
    "WorkflowEngine",
    "course_telemetry",
    "default_registry",
    "get_run",
    "list_runs",
]
