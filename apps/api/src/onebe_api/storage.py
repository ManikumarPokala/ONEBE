"""Object storage abstraction for media and export artifacts (ADR 0003, E02-S05, E19-S01).

Provides a pluggable ``ObjectStorage`` interface with ``LocalFilesystemStorage`` for local
development, Docker Compose, and CI, and ``GcsHttpObjectStorage`` for Google Cloud Storage via
the GCS JSON API without third-party SDK dependencies.
"""

from __future__ import annotations

import hashlib
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol
from urllib.parse import quote

import httpx


class StoragePathError(ValueError):
    """Raised when an object key attempts path traversal or escapes the storage root."""


@dataclass(frozen=True, slots=True)
class StoredObject:
    key: str
    size_bytes: int
    sha256: str


def normalize_storage_key(key: str) -> str:
    """Validate and normalize a relative POSIX object key cleanly."""
    if not key or not key.strip() or "\x00" in key:
        raise StoragePathError("Storage key must be a clean non-empty path")
    if "\\" in key or key.startswith("/"):
        raise StoragePathError(f"Invalid storage key format: {key!r}")
    parts = [part for part in key.split("/") if part != ""]
    if not parts or any(part in {".", ".."} for part in parts):
        raise StoragePathError(f"Storage key escapes root: {key!r}")
    return "/".join(parts)


class ObjectStorage(Protocol):
    def put_bytes(self, key: str, data: bytes) -> StoredObject: ...

    def get_bytes(self, key: str) -> bytes: ...

    def exists(self, key: str) -> bool: ...

    def delete(self, key: str) -> None: ...


class LocalFilesystemStorage:
    """Path-traversal-safe filesystem object store rooted at a configured directory."""

    def __init__(self, root_dir: Path) -> None:
        self._root = root_dir.resolve()
        self._root.mkdir(parents=True, exist_ok=True)

    @property
    def root_dir(self) -> Path:
        return self._root

    def _safe_target(self, key: str) -> tuple[str, Path]:
        normalized = normalize_storage_key(key)
        candidate = (self._root / normalized).resolve()
        try:
            candidate.relative_to(self._root)
        except ValueError as exc:
            raise StoragePathError(f"Storage key escapes root: {key!r}") from exc
        return normalized, candidate

    def resolve_path(self, key: str) -> Path:
        _, target = self._safe_target(key)
        return target

    def put_bytes(self, key: str, data: bytes) -> StoredObject:
        normalized, target = self._safe_target(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        digest = hashlib.sha256(data).hexdigest()
        return StoredObject(key=normalized, size_bytes=len(data), sha256=digest)

    def get_bytes(self, key: str) -> bytes:
        _, target = self._safe_target(key)
        if not target.is_file():
            raise FileNotFoundError(f"Object not found in storage: {key!r}")
        return target.read_bytes()

    def exists(self, key: str) -> bool:
        try:
            _, target = self._safe_target(key)
        except StoragePathError:
            return False
        return target.is_file()

    def delete(self, key: str) -> None:
        _, target = self._safe_target(key)
        if target.is_file():
            target.unlink()


class GcsHttpObjectStorage:
    """Google Cloud Storage JSON API client with Cloud Run metadata token caching."""

    def __init__(
        self,
        *,
        bucket: str,
        endpoint: str = "https://storage.googleapis.com",
        auth_token: str | None = None,
        timeout_seconds: float = 30.0,
        metadata_url: str = (
            "http://metadata.google.internal/computeMetadata/v1/"
            "instance/service-accounts/default/token"
        ),
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        cleaned_bucket = bucket.strip()
        if not cleaned_bucket or "/" in cleaned_bucket or any(c.isspace() for c in cleaned_bucket):
            raise ValueError("GCS bucket name must be a non-empty bucket identifier")
        self._bucket = cleaned_bucket
        self._endpoint = endpoint.rstrip("/")
        self._static_token = auth_token
        self._metadata_url = metadata_url
        self._timeout = timeout_seconds
        self._transport = transport
        self._lock = threading.Lock()
        self._cached_token: str | None = None
        self._token_expires_at: float = 0.0

    @property
    def bucket(self) -> str:
        return self._bucket

    def _client(self) -> httpx.Client:
        return httpx.Client(timeout=self._timeout, transport=self._transport)

    def _auth_headers(self) -> dict[str, str]:
        if self._static_token:
            return {"Authorization": f"Bearer {self._static_token}"}
        if self._endpoint.startswith("http://"):
            # Local GCS emulators (for example fake-gcs-server) run over HTTP without GCE metadata.
            return {}
        now = time.monotonic()
        with self._lock:
            if self._cached_token and now < self._token_expires_at:
                return {"Authorization": f"Bearer {self._cached_token}"}
            with self._client() as client:
                response = client.get(
                    self._metadata_url,
                    headers={"Metadata-Flavor": "Google"},
                )
                response.raise_for_status()
                payload = response.json()
            token = str(payload["access_token"])
            expires_in = float(payload.get("expires_in", 3600))
            self._cached_token = token
            self._token_expires_at = now + max(expires_in - 60.0, 0.0)
            return {"Authorization": f"Bearer {token}"}

    def _object_url(self, normalized_key: str) -> str:
        encoded_bucket = quote(self._bucket, safe="")
        encoded_key = quote(normalized_key, safe="")
        return f"{self._endpoint}/storage/v1/b/{encoded_bucket}/o/{encoded_key}"

    def put_bytes(self, key: str, data: bytes) -> StoredObject:
        normalized = normalize_storage_key(key)
        encoded_bucket = quote(self._bucket, safe="")
        encoded_name = quote(normalized, safe="")
        url = (
            f"{self._endpoint}/upload/storage/v1/b/{encoded_bucket}/o"
            f"?uploadType=media&name={encoded_name}"
        )
        headers = {
            **self._auth_headers(),
            "Content-Type": "application/octet-stream",
        }
        with self._client() as client:
            response = client.post(url, headers=headers, content=data)
            response.raise_for_status()
        digest = hashlib.sha256(data).hexdigest()
        return StoredObject(key=normalized, size_bytes=len(data), sha256=digest)

    def get_bytes(self, key: str) -> bytes:
        normalized = normalize_storage_key(key)
        url = f"{self._object_url(normalized)}?alt=media"
        headers = self._auth_headers()
        with self._client() as client:
            response = client.get(url, headers=headers)
            if response.status_code == 404:
                raise FileNotFoundError(f"Object not found in GCS: {key!r}")
            response.raise_for_status()
            return response.content

    def exists(self, key: str) -> bool:
        try:
            normalized = normalize_storage_key(key)
        except StoragePathError:
            return False
        url = self._object_url(normalized)
        headers = self._auth_headers()
        with self._client() as client:
            response = client.get(url, headers=headers)
            if response.status_code == 404:
                return False
            response.raise_for_status()
            return True

    def delete(self, key: str) -> None:
        normalized = normalize_storage_key(key)
        url = self._object_url(normalized)
        headers = self._auth_headers()
        with self._client() as client:
            response = client.delete(url, headers=headers)
            if response.status_code == 404:
                return
            response.raise_for_status()
