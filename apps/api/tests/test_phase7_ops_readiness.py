"""Phase 7 cloud-readiness tests: GCS storage adapter, Cloud JSON logs, backup & rollback."""

from __future__ import annotations

import json
import logging
import sqlite3
import sys
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

import httpx
import pytest
from alembic import command
from alembic.config import Config
from pydantic import ValidationError
from sqlalchemy import create_engine, inspect

from onebe_api.cloud_run_jobs import CloudRunJobRunner
from onebe_api.config import Environment, LogFormat, ModelApiStyle, Settings
from onebe_api.llm.openai_compatible import OpenAICompatibleClient
from onebe_api.logging_config import CloudJsonFormatter, configure_logging
from onebe_api.main import create_app
from onebe_api.models import GamePackOverrideRow, utcnow
from onebe_api.storage import (
    GcsHttpObjectStorage,
    LocalFilesystemStorage,
    StoragePathError,
    normalize_storage_key,
)


class _FakeGcsBackend:
    """In-memory GCS JSON API + GCE metadata endpoint via httpx.MockTransport."""

    def __init__(self, *, require_auth: bool = True) -> None:
        self.require_auth = require_auth
        self.objects: dict[tuple[str, str], bytes] = {}
        self.metadata_calls = 0

    def handler(self, request: httpx.Request) -> httpx.Response:
        if request.url.host == "metadata.google.internal":
            if request.headers.get("Metadata-Flavor") != "Google":
                return httpx.Response(403, json={"error": "missing flavor"})
            self.metadata_calls += 1
            return httpx.Response(
                200,
                json={"access_token": f"gce-token-{self.metadata_calls}", "expires_in": 3600},
            )

        if self.require_auth and not request.headers.get("Authorization", "").startswith("Bearer "):
            return httpx.Response(401, json={"error": "unauthorized"})

        raw_path = request.url.raw_path.decode("ascii").split("?", 1)[0]
        if raw_path.startswith("/upload/storage/v1/b/") and request.method == "POST":
            bucket = unquote(raw_path.split("/")[5])
            query = parse_qs(urlsplit(str(request.url)).query)
            key = query["name"][0]
            self.objects[(bucket, key)] = request.content
            return httpx.Response(200, json={"bucket": bucket, "name": key})

        if raw_path.startswith("/storage/v1/b/"):
            parts = raw_path.split("/")
            bucket = unquote(parts[4])
            key = unquote(parts[6])
            if request.method == "GET":
                payload = self.objects.get((bucket, key))
                if payload is None:
                    return httpx.Response(404, json={"error": "not found"})
                query = parse_qs(urlsplit(str(request.url)).query)
                if query.get("alt") == ["media"]:
                    return httpx.Response(200, content=payload)
                return httpx.Response(
                    200, json={"bucket": bucket, "name": key, "size": len(payload)}
                )
            if request.method == "DELETE":
                existed = (bucket, key) in self.objects
                self.objects.pop((bucket, key), None)
                return httpx.Response(204 if existed else 404)

        return httpx.Response(404, json={"error": f"unhandled {request.method} {raw_path}"})


def test_gcs_http_object_storage_crud_metadata_caching_and_guards() -> None:
    backend = _FakeGcsBackend(require_auth=True)
    transport = httpx.MockTransport(backend.handler)
    storage = GcsHttpObjectStorage(bucket="onebe-staging-media", transport=transport)

    assert storage.bucket == "onebe-staging-media"
    stored = storage.put_bytes("courses/crs_1/handout.pdf", b"%PDF-1.4\nhello")
    assert stored.key == "courses/crs_1/handout.pdf"
    assert stored.size_bytes == 14
    assert len(stored.sha256) == 64

    # Subsequent calls reuse the cached metadata token instead of polling GCE metadata again.
    assert storage.exists("courses/crs_1/handout.pdf") is True
    assert storage.get_bytes("courses/crs_1/handout.pdf") == b"%PDF-1.4\nhello"
    assert backend.metadata_calls == 1

    storage.delete("courses/crs_1/handout.pdf")
    storage.delete("courses/crs_1/handout.pdf")  # idempotent 404
    assert storage.exists("courses/crs_1/handout.pdf") is False
    assert storage.exists("../bad") is False

    with pytest.raises(FileNotFoundError):
        storage.get_bytes("courses/crs_1/handout.pdf")

    for bad_key in ("", "   ", "/abs/path", "../escape", "a/../b", "win\\slash", "bad\x00key"):
        with pytest.raises(StoragePathError):
            normalize_storage_key(bad_key)
        with pytest.raises(StoragePathError):
            storage.put_bytes(bad_key, b"x")

    with pytest.raises(ValueError, match="bucket"):
        GcsHttpObjectStorage(bucket="bad/bucket")


def test_gcs_http_emulator_http_mode_and_static_token() -> None:
    backend = _FakeGcsBackend(require_auth=False)
    emulator = GcsHttpObjectStorage(
        bucket="local-bucket",
        endpoint="http://127.0.0.1:4443",
        transport=httpx.MockTransport(backend.handler),
    )
    emulator.put_bytes("exports/crs_1/exp_1.zip", b"PK\x03\x04test")
    assert emulator.get_bytes("exports/crs_1/exp_1.zip") == b"PK\x03\x04test"
    assert backend.metadata_calls == 0

    auth_backend = _FakeGcsBackend(require_auth=True)
    with_token = GcsHttpObjectStorage(
        bucket="prod-bucket",
        auth_token="explicit-bearer",
        transport=httpx.MockTransport(auth_backend.handler),
    )
    with_token.put_bytes("a/b.txt", b"ok")
    assert auth_backend.metadata_calls == 0


def test_settings_gcs_and_log_format_validation() -> None:
    local_cfg = Settings(env=Environment.LOCAL, auth_mode="dev", log_format=LogFormat.AUTO)
    assert local_cfg.structured_logging_enabled is False

    forced_json = Settings(env=Environment.LOCAL, auth_mode="dev", log_format=LogFormat.JSON)
    assert forced_json.structured_logging_enabled is True

    deployed_cfg = Settings(
        env=Environment.PRODUCTION,
        gcs_bucket="onebe-prod-media",
        gcs_endpoint="https://storage.googleapis.com",
    )
    assert deployed_cfg.structured_logging_enabled is True

    deployed_text = Settings(env=Environment.STAGING, log_format=LogFormat.TEXT)
    assert deployed_text.structured_logging_enabled is False

    with pytest.raises(ValidationError, match="ONEBE_GCS_ENDPOINT"):
        Settings(env=Environment.PRODUCTION, gcs_endpoint="http://storage.googleapis.com")

    with pytest.raises(ValidationError, match="ONEBE_GCS_BUCKET"):
        Settings(env=Environment.LOCAL, auth_mode="dev", gcs_bucket="bad/bucket")

    with pytest.raises(ValidationError, match="ONEBE_GCS_BUCKET"):
        Settings(env=Environment.LOCAL, auth_mode="dev", gcs_bucket="my bucket")


def test_create_app_wires_gcs_storage_and_cloud_json_formatter(
    caplog: pytest.LogCaptureFixture,
) -> None:
    app_local = create_app(Settings(env=Environment.LOCAL, auth_mode="dev"))
    assert isinstance(app_local.state.storage, LocalFilesystemStorage)

    app_gcs = create_app(
        Settings(
            env=Environment.STAGING,
            gcs_bucket="onebe-staging-media",
            gcs_endpoint="https://storage.googleapis.com",
            log_format=LogFormat.JSON,
        )
    )
    assert isinstance(app_gcs.state.storage, GcsHttpObjectStorage)
    assert app_gcs.state.storage.bucket == "onebe-staging-media"
    app_gcs.state.storage.close()

    with caplog.at_level(logging.INFO, logger="onebe_api.test"):
        configure_logging("INFO", json_format=True)
        logging.getLogger("onebe_api.test").info("caplog intact")
        assert "caplog intact" in caplog.text

    formatter = CloudJsonFormatter()
    try:
        raise RuntimeError("boom")
    except RuntimeError:
        record = logging.LogRecord(
            name="onebe_api.test",
            level=logging.WARNING,
            pathname=__file__,
            lineno=1,
            msg="run settled",
            args=(),
            exc_info=sys.exc_info(),
        )
        record.run_id = "run_01ABC"
        record.storage_key = "courses/crs_1/handout.pdf"
        record.api_secret = "never-log-me"
        record.api_key = "never-log-key"
    parsed = json.loads(formatter.format(record))
    assert parsed["severity"] == "WARNING"
    assert parsed["logger"] == "onebe_api.test"
    assert parsed["message"] == "run settled"
    assert parsed["run_id"] == "run_01ABC"
    assert parsed["storage_key"] == "courses/crs_1/handout.pdf"
    assert "api_secret" not in parsed
    assert "api_key" not in parsed
    assert "RuntimeError: boom" in parsed["exception"]
    assert parsed["timestamp"].endswith("Z")
    configure_logging("INFO", json_format=False)


def test_database_backup_restore_and_alembic_rollback_roundtrip(tmp_path: Path) -> None:
    primary_db = tmp_path / "primary.sqlite3"
    backup_db = tmp_path / "backup.sqlite3"
    restored_db = tmp_path / "restored.sqlite3"

    cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", f"sqlite+pysqlite:///{primary_db}")
    command.upgrade(cfg, "head")

    from sqlalchemy.orm import Session

    eng = create_engine(f"sqlite+pysqlite:///{primary_db}")
    with Session(eng) as session:
        session.add(GamePackOverrideRow(pack_id="bgmi", enabled=False, updated_at=utcnow()))
        session.commit()
    eng.dispose()

    # Consistent online backup -> verify restore into a fresh database file preserves rows.
    with sqlite3.connect(primary_db) as src, sqlite3.connect(backup_db) as dst:
        src.backup(dst)
    restored_db.write_bytes(backup_db.read_bytes())

    restored_eng = create_engine(f"sqlite+pysqlite:///{restored_db}")
    with Session(restored_eng) as session:
        row = session.get(GamePackOverrideRow, "bgmi")
        assert row is not None
        assert row.enabled is False
    restored_eng.dispose()

    # Rollback one revision (0005 -> 0004) and re-upgrade to head cleanly (E19-S04).
    command.downgrade(cfg, "-1")
    eng_down = create_engine(f"sqlite+pysqlite:///{primary_db}")
    assert "game_pack_overrides" not in set(inspect(eng_down).get_table_names())
    eng_down.dispose()

    command.upgrade(cfg, "head")
    eng_up = create_engine(f"sqlite+pysqlite:///{primary_db}")
    assert "game_pack_overrides" in set(inspect(eng_up).get_table_names())
    assert "platform_settings" in set(inspect(eng_up).get_table_names())
    eng_up.dispose()


def test_openai_compatible_fetches_and_caches_gcp_id_token() -> None:
    id_token_calls = 0
    chat_auth_headers: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal id_token_calls
        if request.url.host == "metadata.google.internal":
            assert request.headers.get("Metadata-Flavor") == "Google"
            query = parse_qs(urlsplit(str(request.url)).query)
            assert query.get("audience") == ["https://onebe-staging-vllm.a.run.app"]
            assert query.get("format") == ["full"]
            id_token_calls += 1
            return httpx.Response(200, text="eyJhbGciOiJSUzI1NiJ9.mock-id-token")
        chat_auth_headers.append(request.headers.get("Authorization", ""))
        return httpx.Response(
            200,
            json={
                "model": "google/gemma-4-12B-it-qat-w4a16-ct",
                "choices": [{"message": {"content": '{"ok": true}'}, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5},
            },
        )

    deployed = Settings(
        env=Environment.STAGING,
        model_api_style=ModelApiStyle.OPENAI,
        model_base_url="https://onebe-staging-vllm.a.run.app",
        model_id="google/gemma-4-12B-it-qat-w4a16-ct",
    )
    client = OpenAICompatibleClient.from_settings(deployed, transport=httpx.MockTransport(handler))
    schema = {
        "type": "object",
        "properties": {"ok": {"type": "boolean"}},
        "required": ["ok"],
        "additionalProperties": False,
    }
    res1 = client.generate_json(
        system="sys",
        user="hi",
        schema=schema,
        schema_name="Ping",
        max_tokens=32,
        temperature=0.0,
    )
    res2 = client.generate_json(
        system="sys",
        user="hi again",
        schema=schema,
        schema_name="Ping",
        max_tokens=32,
        temperature=0.0,
    )
    client.close()

    assert res1.document == {"ok": True}
    assert res2.document == {"ok": True}
    assert id_token_calls == 1
    assert chat_auth_headers == [
        "Bearer eyJhbGciOiJSUzI1NiJ9.mock-id-token",
        "Bearer eyJhbGciOiJSUzI1NiJ9.mock-id-token",
    ]

    local_cfg = Settings(
        env=Environment.LOCAL,
        auth_mode="dev",
        model_api_style=ModelApiStyle.OPENAI,
        model_base_url="http://127.0.0.1:8080",
        model_id="qwen3:8b",
    )
    local_client = OpenAICompatibleClient.from_settings(
        local_cfg, transport=httpx.MockTransport(handler)
    )
    local_client.generate_json(
        system="sys",
        user="local",
        schema=schema,
        schema_name="Ping",
        max_tokens=32,
        temperature=0.0,
    )
    local_client.close()
    assert id_token_calls == 1
    assert chat_auth_headers[-1] == ""


def test_cloud_run_job_runner_dispatches_worker_and_caches_token() -> None:
    metadata_calls = 0
    run_calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal metadata_calls
        if request.url.host == "metadata.google.internal":
            assert request.headers.get("Metadata-Flavor") == "Google"
            metadata_calls += 1
            return httpx.Response(200, json={"access_token": "run-tok", "expires_in": 3600})
        assert request.headers.get("Authorization") == "Bearer run-tok"
        run_calls.append(f"{request.method} {request.url.path}")
        return httpx.Response(200, json={"name": "op-123"})

    runner = CloudRunJobRunner(
        job_name="projects/onebe-prod/locations/us-central1/jobs/onebe-production-worker",
        transport=httpx.MockTransport(handler),
    )
    runner.schedule("run_01A")
    runner.schedule("run_01B")
    runner.shutdown()

    assert metadata_calls == 1
    assert run_calls == [
        "POST /v2/projects/onebe-prod/locations/us-central1/jobs/onebe-production-worker:run",
        "POST /v2/projects/onebe-prod/locations/us-central1/jobs/onebe-production-worker:run",
    ]

    with pytest.raises(ValueError, match="job_name"):
        CloudRunJobRunner(job_name="invalid-job-name")

    with pytest.raises(ValidationError, match="ONEBE_WORKER_JOB_NAME"):
        Settings(env=Environment.PRODUCTION, worker_job_name="not-a-valid-job")

    valid_cfg = Settings(
        env=Environment.PRODUCTION,
        worker_job_name="projects/onebe-prod/locations/us-central1/jobs/onebe-production-worker",
    )
    assert valid_cfg.worker_job_name is not None


def test_create_app_wires_cloud_run_job_runner_when_deployed_with_worker_job(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from onebe_api.engine import WorkflowEngine
    from onebe_api.engine.runtime import EngineRuntime

    fake_engine = object()
    fake_runtime = EngineRuntime(
        engine=fake_engine,  # type: ignore[arg-type]
        app=object(),  # type: ignore[arg-type]
        session_factory=object(),  # type: ignore[arg-type]
    )
    monkeypatch.setattr(
        "onebe_api.main.build_runtime",
        lambda *_args, **_kwargs: fake_runtime,
    )
    monkeypatch.setattr(
        "onebe_api.main.get_engine",
        lambda _url: create_engine("sqlite+pysqlite:///:memory:"),
    )
    assert WorkflowEngine is not None

    cfg = Settings(
        env=Environment.PRODUCTION,
        database_url="sqlite+pysqlite:///:memory:",
        worker_job_name="projects/onebe-prod/locations/us-central1/jobs/onebe-production-worker",
    )
    app = create_app(cfg)
    assert isinstance(app.state.run_runner, CloudRunJobRunner)
    assert (
        app.state.run_runner.job_name
        == "projects/onebe-prod/locations/us-central1/jobs/onebe-production-worker"
    )
    app.state.run_runner.shutdown()


def test_worker_dispatch_failure_recovers_queued_run_and_returns_503() -> None:
    from fastapi.testclient import TestClient

    from .conftest import sign_in
    from .test_agents_and_courses import _sample_input

    class _FlakyRunner:
        def __init__(self) -> None:
            self.fail_next = True
            self.scheduled: list[str] = []

        def schedule(self, run_id: str) -> None:
            if self.fail_next:
                self.fail_next = False
                raise RuntimeError("Cloud Run API 503")
            self.scheduled.append(run_id)

        def shutdown(self) -> None:
            pass

    app = create_app(Settings(env=Environment.LOCAL, auth_mode="dev"))
    runner = _FlakyRunner()
    app.state.courses._runner = runner

    with TestClient(app) as client:
        headers = sign_in(client, "designer")
        created = client.post(
            "/api/v1/courses",
            headers=headers,
            json=_sample_input("bgmi", "BGMI Recovery Test"),
        )
        assert created.status_code == 201
        course_id = created.json()["id"]

        failed_dispatch = client.post(
            f"/api/v1/courses/{course_id}/runs",
            headers=headers,
            json={"stage": "plan"},
        )
        assert failed_dispatch.status_code == 503
        assert failed_dispatch.headers["content-type"] == "application/problem+json"

        course = client.get(f"/api/v1/courses/{course_id}").json()
        assert course["status"] == "draft"
        runs = app.state.courses.list_runs(course_id)
        assert len(runs) == 1
        assert runs[0]["status"] == "failed"

        retried = client.post(
            f"/api/v1/courses/{course_id}/runs",
            headers=headers,
            json={"stage": "plan"},
        )
        assert retried.status_code == 202
        assert len(runner.scheduled) == 1
