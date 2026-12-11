"""Engine tuning, read from environment variables with the prefix ONEBE_ENGINE_."""

from __future__ import annotations

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

QUEUE = "engine"


class EngineSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="ONEBE_ENGINE_", extra="ignore")

    # A claimed step is owned for this long; the worker renews it while the agent runs, so
    # it only expires when the worker dies. Another worker then reclaims the step.
    lease_seconds: float = Field(default=300.0, gt=0)
    heartbeat_seconds: float = Field(default=60.0, gt=0)
    # Attempts per step, unless a step says otherwise (ADR 0004, E06-S02).
    default_max_attempts: int = Field(default=3, ge=1, le=20)
    # Retry backoff: base * 2 ** (attempt - 1), capped.
    backoff_base_seconds: float = Field(default=5.0, ge=0)
    backoff_max_seconds: float = Field(default=300.0, ge=0)
    # How often the worker sweeps for expired leases and ready steps without a queued job.
    sweep_cron: str = "* * * * *"
    worker_concurrency: int = Field(default=4, ge=1, le=64)

    @model_validator(mode="after")
    def _heartbeat_inside_lease(self) -> EngineSettings:
        if self.heartbeat_seconds >= self.lease_seconds:
            msg = "ONEBE_ENGINE_HEARTBEAT_SECONDS must be shorter than ONEBE_ENGINE_LEASE_SECONDS"
            raise ValueError(msg)
        return self

    def backoff_seconds(self, attempt: int) -> float:
        delay: float = self.backoff_base_seconds * (2 ** max(attempt - 1, 0))
        return float(min(delay, self.backoff_max_seconds))
