"""Object storage abstraction for media artifacts (ADR 0003, E02-S05).

Provides a pluggable ``ObjectStorage`` interface with ``LocalFilesystemStorage`` for local
development, Docker Compose, and CI. Production swaps cleanly to GCS via configuration without
creating GCP resources before Hard Stop 2 approval.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


class StoragePathError(ValueError):
    """Raised when an object key attempts path traversal or escapes the storage root."""


@dataclass(frozen=True, slots=True)
class StoredObject:
    key: str
    size_bytes: int
    sha256: str


class ObjectStorage(Protocol):
    def put_bytes(self, key: str, data: bytes) -> StoredObject: ...

    def get_bytes(self, key: str) -> bytes: ...

    def exists(self, key: str) -> bool: ...

    def delete(self, key: str) -> None: ...

    def resolve_path(self, key: str) -> Path: ...


class LocalFilesystemStorage:
    """Path-traversal-safe filesystem object store rooted at a configured directory."""

    def __init__(self, root_dir: Path) -> None:
        self._root = root_dir.resolve()
        self._root.mkdir(parents=True, exist_ok=True)

    @property
    def root_dir(self) -> Path:
        return self._root

    def _safe_target(self, key: str) -> tuple[str, Path]:
        if not key or not key.strip() or "\x00" in key:
            raise StoragePathError("Storage key must be a clean non-empty path")
        if "\\" in key or key.startswith("/"):
            raise StoragePathError(f"Invalid storage key format: {key!r}")
        parts = [part for part in key.split("/") if part != ""]
        if not parts or any(part in {".", ".."} for part in parts):
            raise StoragePathError(f"Storage key escapes root: {key!r}")
        normalized = "/".join(parts)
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
