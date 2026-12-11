"""Phase 3 runtime agents sharing one ModelClient and WorkflowEngine (ADR 0004, E06-S03)."""

from onebe_api.agents.fake_responses import install_fake_responders
from onebe_api.agents.runtime import (
    AssessmentAgent,
    ContentAgent,
    CurriculumAgent,
    InstructionalDesignAgent,
    OrchestratorAgent,
    QaAgent,
    ResearchAgent,
    build_full_steps,
    build_phase3_registry,
    build_plan_steps,
    verify_claims,
)
from onebe_api.agents.schemas import build_phase3_schemas

__all__ = [
    "AssessmentAgent",
    "ContentAgent",
    "CurriculumAgent",
    "InstructionalDesignAgent",
    "OrchestratorAgent",
    "QaAgent",
    "ResearchAgent",
    "build_full_steps",
    "build_phase3_registry",
    "build_phase3_schemas",
    "build_plan_steps",
    "install_fake_responders",
    "verify_claims",
]
