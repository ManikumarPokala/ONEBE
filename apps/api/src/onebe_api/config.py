"""Runtime settings, read from environment variables (prefix ONEBE_) or a local .env file."""

from __future__ import annotations

from enum import StrEnum
from functools import lru_cache

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Environment(StrEnum):
    LOCAL = "local"
    TEST = "test"
    STAGING = "staging"
    PRODUCTION = "production"


class AuthMode(StrEnum):
    DEV = "dev"
    GOOGLE = "google"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="ONEBE_", env_file=".env", extra="ignore")

    env: Environment = Environment.LOCAL
    log_level: str = "INFO"
    web_origin: str = "http://localhost:5173"
    auth_mode: AuthMode = AuthMode.DEV
    database_url: str | None = None
    session_idle_seconds: int = Field(default=12 * 3600, gt=0)
    session_absolute_seconds: int = Field(default=7 * 24 * 3600, gt=0)

    @model_validator(mode="after")
    def _dev_auth_only_locally(self) -> Settings:
        """ADR 0008: the app refuses to start with dev sign-in outside local and test."""
        if self.auth_mode is AuthMode.DEV and self.env not in {Environment.LOCAL, Environment.TEST}:
            msg = f"ONEBE_AUTH_MODE=dev is not allowed when ONEBE_ENV={self.env.value}"
            raise ValueError(msg)
        return self

    @property
    def secure_cookies(self) -> bool:
        return self.env not in {Environment.LOCAL, Environment.TEST}


@lru_cache
def get_settings() -> Settings:
    return Settings()
