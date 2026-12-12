"""Cloud Run Jobs v2 execution client for dispatching external worker runs (ADR 0004, E19)."""

from __future__ import annotations

import logging
import re
import threading
import time
from urllib.parse import quote

import httpx

logger = logging.getLogger(__name__)

_JOB_NAME_RE = re.compile(r"^projects/[a-zA-Z0-9-]+/locations/[a-z0-9-]+/jobs/[a-z0-9-]+$")
_DEFAULT_METADATA_AUTH_URL = (
    "http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/token"
)


class CloudRunJobRunner:
    """Triggers a Cloud Run Job execution via the Cloud Run v2 REST API."""

    def __init__(
        self,
        *,
        job_name: str,
        endpoint: str = "https://run.googleapis.com",
        auth_token: str | None = None,
        timeout_seconds: float = 15.0,
        metadata_url: str = _DEFAULT_METADATA_AUTH_URL,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        cleaned_job = job_name.strip().lstrip("/")
        if not _JOB_NAME_RE.match(cleaned_job):
            msg = "Cloud Run job_name must match projects/<project>/locations/<region>/jobs/<job>"
            raise ValueError(msg)
        self._job_name = cleaned_job
        self._endpoint = endpoint.rstrip("/")
        cleaned_token = auth_token.strip() if auth_token is not None else ""
        self._static_token: str | None = cleaned_token or None
        self._metadata_url = metadata_url
        self._http = httpx.Client(timeout=timeout_seconds, transport=transport)
        self._lock = threading.Lock()
        self._cached_token: str | None = None
        self._token_expires_at: float = 0.0

    @property
    def job_name(self) -> str:
        return self._job_name

    def _auth_headers(self) -> dict[str, str]:
        if self._static_token:
            return {"Authorization": f"Bearer {self._static_token}"}
        if self._endpoint.startswith("http://"):
            return {}
        with self._lock:
            now = time.monotonic()
            if self._cached_token and now < self._token_expires_at:
                return {"Authorization": f"Bearer {self._cached_token}"}
            response = self._http.get(
                self._metadata_url,
                headers={"Metadata-Flavor": "Google"},
            )
            response.raise_for_status()
            payload = response.json()
            token = str(payload["access_token"])
            expires_in = float(payload.get("expires_in", 3600))
            self._cached_token = token
            self._token_expires_at = time.monotonic() + max(expires_in - 60.0, 0.0)
            return {"Authorization": f"Bearer {token}"}

    def schedule(self, run_id: str) -> None:
        """Trigger an execution of the configured Cloud Run worker job."""
        encoded_job = quote(self._job_name, safe="/")
        url = f"{self._endpoint}/v2/{encoded_job}:run"
        headers = self._auth_headers()
        response = self._http.post(url, headers=headers, json={})
        response.raise_for_status()
        logger.info("Triggered Cloud Run worker job %s for run %s", self._job_name, run_id)

    def shutdown(self) -> None:
        self._http.close()
