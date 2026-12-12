"""Runtime settings, read from environment variables (prefix ONEBE_) or a local .env file."""

from __future__ import annotations

import re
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


class ModelApiStyle(StrEnum):
    """How the shared model client talks to the model server (ADR 0005, ADR 0015)."""

    OPENAI = "openai"  # OpenAI-compatible /v1/chat/completions: vLLM, llama.cpp server
    OLLAMA = "ollama"  # Ollama's native /api/chat (local development only)
    FAKE = "fake"  # deterministic in-process fake: tests and CI, never deployed


class TtsProviderKind(StrEnum):
    """Self-hosted TTS synthesis engine (ADR 0006, ADR 0017, B-007 resolved)."""

    KOKORO = "kokoro"  # Kokoro-82M via ONNX Runtime + espeak-ng subprocess G2P (primary)
    PIPER = "piper"  # Piper CLI subprocess fallback
    FAKE = "fake"  # deterministic in-process test double (test env only, never deployed)


class LogFormat(StrEnum):
    """Log output formatting (plain text locally, Cloud Logging JSON in GCP)."""

    AUTO = "auto"
    JSON = "json"
    TEXT = "text"


# A base URL that already ends in an API path would produce doubled paths in requests.
_ENDPOINT_PATHS = ("/v1", "/chat/completions", "/api/chat", "/api/generate")
_CLOUD_RUN_JOB_RE = r"^projects/[a-zA-Z0-9-]+/locations/[a-z0-9-]+/jobs/[a-z0-9-]+$"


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
    # Runtime & Logging
    env: Environment = Environment.PRODUCTION
    log_level: str = "INFO"
    log_format: LogFormat = LogFormat.AUTO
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
    # Optional overrides for game packs, JSON schema directories, and object storage.
    game_packs_dir: str | None = None
    contracts_schemas_dir: str | None = None
    media_storage_dir: str | None = None
    gcs_bucket: str | None = None
    gcs_endpoint: str = "https://storage.googleapis.com"
    gcs_auth_token: str | None = None
    # Shared model server (ADR 0005, ADR 0015). No endpoint or model is assumed: a client is
    # built only when both are set explicitly, so nothing calls a model by accident.
    model_api_style: ModelApiStyle = ModelApiStyle.OPENAI
    model_base_url: str | None = None  # server root, without /v1
    model_id: str | None = None
    model_timeout_seconds: float = Field(default=180.0, gt=0, le=3600)
    model_connect_timeout_seconds: float = Field(default=10.0, gt=0, le=600)
    model_schema_retries: int = Field(default=2, ge=0, le=10)  # extra attempts after invalid output
    # Ollama only: context window (num_ctx). Unset keeps Ollama's default (4096 in 0.13.5), which
    # silently truncates longer prompts. vLLM sets its window at server start (--max-model-len).
    model_context_tokens: int | None = Field(default=None, ge=512, le=262144)
    # Overall limit for one generate_json call, across all its attempts. Each attempt's timeout
    # is cut to what is left. Leave room for a Cloud Run GPU cold start (instance start plus
    # model load) on the first attempt; the engine retries ModelTimeoutError (ADR 0004).
    model_call_deadline_seconds: float = Field(default=600.0, gt=0, le=7200)
    # Record each call's wall time as GPU-seconds (an upper-bound estimate). Unset means on in
    # staging and production, which use the GCP GPU server, and off locally, where no paid GPU
    # is used and 0 is recorded. Turning it off in a deployed environment is refused.
    model_count_gpu_seconds: bool | None = None
    # Whether the API drains workflow runs in-process on a background worker thread instead of
    # handing off solely to an external `onebe_api.worker` process. Defaults to True in local/test
    # so API dev and E2E run out of the box, and False in staging/production (Cloud Run Jobs).
    engine_inline_execution: bool | None = None
    worker_job_name: str | None = None
    # Self-hosted neural TTS settings (ADR 0006, B-007 resolved 2026-12-12).
    # Unset defaults to `kokoro` in local/staging/production and `fake` in test env.
    tts_provider: TtsProviderKind | None = None
    tts_model_dir: str | None = None
    tts_default_voice: str = "bf_emma"
    tts_timeout_seconds: float = Field(default=60.0, gt=0, le=600)
    tts_max_retries: int = Field(default=2, ge=0, le=5)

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

    @model_validator(mode="after")
    def _validate_model_server(self) -> Settings:
        """Model settings: a plain server root, and only the production stack when deployed."""
        local_only = {ModelApiStyle.FAKE, ModelApiStyle.OLLAMA}
        if self.model_api_style in local_only and self.is_deployed:
            msg = (
                f"ONEBE_MODEL_API_STYLE={self.model_api_style.value} is not allowed when "
                f"ONEBE_ENV={self.env.value}"
            )
            raise ValueError(msg)
        if self.model_count_gpu_seconds is False and self.is_deployed:
            msg = (
                "ONEBE_MODEL_COUNT_GPU_SECONDS=false is not allowed when "
                f"ONEBE_ENV={self.env.value}: GPU-seconds must be logged per run"
            )
            raise ValueError(msg)
        if self.model_base_url is not None:
            parts = urlsplit(self.model_base_url)
            path = parts.path.rstrip("/")
            valid = (
                parts.scheme in {"http", "https"}
                and bool(parts.hostname)
                and not parts.username
                and not parts.password
                and not parts.query
                and not parts.fragment
                and not path.endswith(_ENDPOINT_PATHS)
                and not any(c.isspace() for c in self.model_base_url)
            )
            if not valid:
                msg = (
                    "ONEBE_MODEL_BASE_URL must be an http(s) server root without credentials, "
                    "query or an API path (/v1, /chat/completions, /api/chat), such as "
                    "http://127.0.0.1:11434"
                )
                raise ValueError(msg)
            if self.is_deployed and parts.scheme != "https":
                msg = "ONEBE_MODEL_BASE_URL must use https in deployed environments"
                raise ValueError(msg)
        if self.model_id is not None and (
            not self.model_id.strip() or self.model_id != self.model_id.strip()
        ):
            msg = "ONEBE_MODEL_ID must be a non-blank model name without surrounding spaces"
            raise ValueError(msg)
        return self

    @model_validator(mode="after")
    def _validate_gcs_settings(self) -> Settings:
        """Validate GCS bucket and endpoint URLs; deployed envs require https."""
        if self.gcs_bucket is not None:
            cleaned = self.gcs_bucket.strip()
            if (
                not cleaned
                or cleaned != self.gcs_bucket
                or "/" in cleaned
                or any(c.isspace() for c in cleaned)
            ):
                msg = "ONEBE_GCS_BUCKET must be a clean bucket name without whitespace or '/'"
                raise ValueError(msg)
        parts = urlsplit(self.gcs_endpoint)
        valid_endpoint = (
            parts.scheme in {"http", "https"}
            and bool(parts.hostname)
            and not parts.username
            and not parts.password
            and not parts.query
            and not parts.fragment
            and not any(c.isspace() for c in self.gcs_endpoint)
        )
        if not valid_endpoint:
            msg = "ONEBE_GCS_ENDPOINT must be a clean http(s) URL without credentials or query"
            raise ValueError(msg)
        if self.is_deployed and parts.scheme != "https":
            msg = "ONEBE_GCS_ENDPOINT must use https in deployed environments"
            raise ValueError(msg)
        if self.worker_job_name is not None:
            cleaned_job = self.worker_job_name.strip()
            if not re.match(_CLOUD_RUN_JOB_RE, cleaned_job) or cleaned_job != self.worker_job_name:
                msg = (
                    "ONEBE_WORKER_JOB_NAME must match "
                    "projects/<project>/locations/<region>/jobs/<job>"
                )
                raise ValueError(msg)
        return self

    @model_validator(mode="after")
    def _validate_tts_settings(self) -> Settings:
        """Disallow fake TTS in deployed environments (ADR 0006)."""
        if self.tts_provider is TtsProviderKind.FAKE and self.is_deployed:
            msg = f"ONEBE_TTS_PROVIDER=fake is not allowed when ONEBE_ENV={self.env.value}"
            raise ValueError(msg)
        return self

    @property
    def effective_tts_provider(self) -> TtsProviderKind:
        if self.tts_provider is not None:
            return self.tts_provider
        if self.env is Environment.TEST:
            return TtsProviderKind.FAKE
        return TtsProviderKind.KOKORO

    @property
    def structured_logging_enabled(self) -> bool:
        if self.log_format is LogFormat.JSON:
            return True
        if self.log_format is LogFormat.TEXT:
            return False
        return self.is_deployed

    @property
    def is_deployed(self) -> bool:
        return self.env in {Environment.STAGING, Environment.PRODUCTION}

    @property
    def inline_execution_enabled(self) -> bool:
        if self.engine_inline_execution is not None:
            return self.engine_inline_execution
        return not self.is_deployed

    @property
    def model_endpoint_configured(self) -> bool:
        return bool(self.model_base_url and self.model_id)

    @property
    def model_gpu_seconds_counted(self) -> bool:
        """Whether model calls record GPU-seconds: the explicit setting, else when deployed."""
        if self.model_count_gpu_seconds is None:
            return self.is_deployed
        return self.model_count_gpu_seconds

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
