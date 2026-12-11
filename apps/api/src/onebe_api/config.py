"""Runtime settings, read from environment variables (prefix ONEBE_) or a local .env file."""

from __future__ import annotations

import secrets
from enum import StrEnum
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

from pydantic import Field, PrivateAttr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Environment(StrEnum):
    LOCAL = "local"
    TEST = "test"
    STAGING = "staging"
    PRODUCTION = "production"


class AuthMode(StrEnum):
    DEV = "dev"
    GOOGLE = "google"


def _env_files() -> tuple[Path, ...]:
    """The repository-root .env, when running from a checkout (README "Run it locally").

    The marker file keeps an installed copy of the package (the container image) from picking
    up an unrelated .env from whatever directory happens to sit four levels up.
    """
    root = Path(__file__).resolve().parents[4]
    return (root / ".env",) if (root / "pnpm-workspace.yaml").is_file() else ()


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="ONEBE_", env_file=_env_files(), extra="ignore")

    # Secure by default (ADR 0008): an unconfigured process is production with Google sign-in,
    # so dev sign-in exists only where ONEBE_ENV and ONEBE_AUTH_MODE are both set on purpose.
    env: Environment = Environment.PRODUCTION
    log_level: str = "INFO"
    web_origin: str = "http://localhost:5173"
    auth_mode: AuthMode = AuthMode.GOOGLE
    database_url: str | None = None
    auto_migrate: bool = False
    session_idle_seconds: int = Field(default=12 * 3600, gt=0)
    session_absolute_seconds: int = Field(default=7 * 24 * 3600, gt=0)
    # HMAC key for short-lived OIDC PKCE state cookies. Required via Secret Manager when deployed
    # with Google OIDC configured, so state cookies work across Cloud Run replicas.
    session_secret: str | None = None
    # Google OIDC settings (ADR 0008); required when auth_mode=google handles sign-in.
    google_client_id: str | None = None
    google_client_secret: str | None = None
    google_redirect_uri: str | None = None
    google_discovery_url: str = "https://accounts.google.com/.well-known/openid-configuration"
    # Optional comma-separated domain allow-filter: narrows who may be listed, never grants access.
    allowed_email_domains: str = ""
    # Optional overrides for game packs and JSON schema directories (auto-discovered by default).
    game_packs_dir: str | None = None
    contracts_schemas_dir: str | None = None

    _ephemeral_secret: str = PrivateAttr(default_factory=lambda: secrets.token_urlsafe(32))

    @model_validator(mode="after")
    def _dev_auth_only_locally(self) -> Settings:
        """ADR 0008: the app refuses to start with dev sign-in outside local and test."""
        if self.auth_mode is AuthMode.DEV and self.env not in {Environment.LOCAL, Environment.TEST}:
            msg = f"ONEBE_AUTH_MODE=dev is not allowed when ONEBE_ENV={self.env.value}"
            raise ValueError(msg)
        return self

    @model_validator(mode="after")
    def _validate_session_secret(self) -> Settings:
        """Reject weak/blank secrets and require an explicit secret for deployed Google OIDC."""
        if self.session_secret is not None:
            stripped = self.session_secret.strip()
            if len(stripped) < 32 or stripped != self.session_secret:
                msg = "ONEBE_SESSION_SECRET must be at least 32 non-whitespace characters"
                raise ValueError(msg)
        elif self.is_deployed and self.google_oidc_configured:
            msg = (
                "ONEBE_SESSION_SECRET must be set explicitly in deployed environments when "
                "Google OIDC is configured"
            )
            raise ValueError(msg)
        return self

    @model_validator(mode="after")
    def _explicit_web_origin(self) -> Settings:
        """Credentialed CORS must name exactly one origin: scheme, host and optional port."""
        parts = urlsplit(self.web_origin)
        valid = (
            parts.scheme in {"http", "https"}
            and bool(parts.hostname)
            and "*" not in self.web_origin
            and self.web_origin == f"{parts.scheme}://{parts.netloc}"
            and not parts.username
            and not any(c.isspace() for c in self.web_origin)
        )
        if not valid:
            msg = "ONEBE_WEB_ORIGIN must be a single origin such as https://onebe.example"
            raise ValueError(msg)
        return self

    @property
    def is_deployed(self) -> bool:
        return self.env in {Environment.STAGING, Environment.PRODUCTION}

    @property
    def secure_cookies(self) -> bool:
        return self.env not in {Environment.LOCAL, Environment.TEST}

    @property
    def google_oidc_configured(self) -> bool:
        return bool(
            self.google_client_id and self.google_client_secret and self.google_redirect_uri
        )

    @property
    def signing_secret(self) -> str:
        return self.session_secret if self.session_secret is not None else self._ephemeral_secret

    @property
    def allowed_domain_set(self) -> frozenset[str]:
        return frozenset(
            item.strip().lower() for item in self.allowed_email_domains.split(",") if item.strip()
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
