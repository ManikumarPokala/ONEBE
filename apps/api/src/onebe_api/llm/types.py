"""The model client interface shared by every runtime agent (ADR 0004, ADR 0005)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal, Protocol, runtime_checkable

GpuSecondsBasis = Literal["none", "wall_clock"]


@dataclass(frozen=True, slots=True)
class ModelTelemetry:
    """What one `generate_json` call consumed, summed over all of its attempts.

    `gpu_seconds` is 0 with basis "none" when no paid GPU is used (local development, fakes).
    On the GCP GPU server the basis is "wall_clock": the call's wall time, an upper-bound
    estimate of the GPU time it held (CLAUDE.md: log tokens and GPU-seconds per run).
    """

    model_id: str
    api_style: str
    tokens_in: int
    tokens_out: int
    wall_seconds: float
    gpu_seconds: float
    attempts: int
    usage_reported: bool = True
    gpu_seconds_basis: GpuSecondsBasis = "none"

    def as_run_telemetry(self) -> dict[str, int | float]:
        """The keys of the contract's `Telemetry` object (contracts/openapi.yaml), for totals."""
        return {
            "tokens_in": self.tokens_in,
            "tokens_out": self.tokens_out,
            "gpu_seconds": round(self.gpu_seconds, 3),
            "wall_seconds": round(self.wall_seconds, 3),
        }

    def as_step_telemetry(self) -> dict[str, Any]:
        """A JSON object for `run_steps.telemetry`: the totals plus how they were measured."""
        return {
            **self.as_run_telemetry(),
            "model_id": self.model_id,
            "api_style": self.api_style,
            "attempts": self.attempts,
            "usage_reported": self.usage_reported,
            "gpu_seconds_basis": self.gpu_seconds_basis,
        }


@dataclass(frozen=True, slots=True)
class ModelResult:
    """A schema-valid document and how it was produced."""

    document: Any
    raw_text: str
    model_id: str
    telemetry: ModelTelemetry

    @property
    def tokens_in(self) -> int:
        return self.telemetry.tokens_in

    @property
    def tokens_out(self) -> int:
        return self.telemetry.tokens_out

    @property
    def wall_seconds(self) -> float:
        return self.telemetry.wall_seconds

    @property
    def gpu_seconds(self) -> float:
        return self.telemetry.gpu_seconds

    @property
    def attempts(self) -> int:
        return self.telemetry.attempts


@runtime_checkable
class ModelClient(Protocol):
    """One structured call: a system and user prompt in, a document valid against `schema` out.

    `schema` is a self-contained JSON Schema (draft 2020-12; only local `#/...` references).
    Implementations validate every output before returning it and raise
    `ModelOutputInvalidError` when the output stays invalid (ADR 0004).
    """

    @property
    def model_id(self) -> str: ...

    def generate_json(
        self,
        *,
        system: str,
        user: str,
        schema: dict[str, Any],
        schema_name: str,
        max_tokens: int,
        temperature: float,
    ) -> ModelResult: ...
