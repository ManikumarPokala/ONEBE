"""Phase 6 export ZIP packager, manifest validation, history, and integrity tests (E13, E14)."""

from __future__ import annotations

import hashlib
import io
import json
import shutil
import subprocess
import tempfile
import zipfile
from datetime import timedelta
from typing import Any, cast

from fastapi import FastAPI
from fastapi.testclient import TestClient

from onebe_api.models import ExportJobRow, utcnow
from onebe_api.schemas import validate_document
from onebe_api.storage import LocalFilesystemStorage
from tests.conftest import sign_in
from tests.test_phase4_edit_review import _generate_full_course


def _approve_course(client: TestClient, course_id: str) -> None:
    rev_headers = sign_in(client, "reviewer")
    res = client.post(
        f"/api/v1/courses/{course_id}/reviews",
        headers=rev_headers,
        json={"decision": "approved", "comment": "Domain accuracy and guardrails verified."},
    )
    assert res.status_code == 201, res.text


def test_export_requires_approval_gate(client: TestClient) -> None:
    headers, course_id = _generate_full_course(client)
    blocked = client.post(f"/api/v1/courses/{course_id}/exports", headers=headers)
    assert blocked.status_code == 409
    assert client.get(f"/api/v1/courses/{course_id}/exports").json() == []


def test_export_builds_verifiable_zip_and_history(client: TestClient) -> None:
    headers, course_id = _generate_full_course(client)
    # Inject script/HTML special characters into a lesson title to test XSS escaping in lesson HTML.
    course = client.get(f"/api/v1/courses/{course_id}").json()
    first_lesson = course["modules"][0]["lessons"][0]
    lesson_doc = client.get(f"/api/v1/courses/{course_id}/lessons/{first_lesson['id']}").json()
    edit_res = client.put(
        f"/api/v1/courses/{course_id}/lessons/{first_lesson['id']}",
        headers=headers,
        json={
            "base_version": lesson_doc["meta"]["version"],
            "title": f"{lesson_doc['title']} <script>alert(1)</script>",
            "objective_ids": lesson_doc["objective_ids"],
            "explanation": lesson_doc["explanation"],
            "examples": lesson_doc["examples"],
            "tactical_breakdowns": lesson_doc["tactical_breakdowns"],
            "drills": lesson_doc["drills"],
            "training_routines": lesson_doc["training_routines"],
            "scenarios": lesson_doc["scenarios"],
            "claims": [
                {"text": c["text"], "source_ids": c["verification"].get("source_ids", [])}
                for c in lesson_doc.get("claims", [])
            ],
        },
    )
    assert edit_res.status_code == 200, edit_res.text

    # Produce media first, then approve and export.
    media_res = client.post(
        f"/api/v1/courses/{course_id}/media",
        headers=headers,
        json={"reuse_clips": True},
    )
    assert media_res.status_code == 200, media_res.text

    _approve_course(client, course_id)

    headers = sign_in(client, "designer")
    exp_res = client.post(f"/api/v1/courses/{course_id}/exports", headers=headers)
    assert exp_res.status_code == 202, exp_res.text
    job = exp_res.json()
    assert job["status"] == "succeeded"
    assert job["download_url"] == f"/api/v1/exports/{job['id']}/download"
    assert job["size_bytes"] > 1024
    assert len(job["sha256"]) == 64

    # History endpoint (gap G4) lists newest first and Course transitions to exported.
    history = client.get(f"/api/v1/courses/{course_id}/exports")
    assert history.status_code == 200
    assert [row["id"] for row in history.json()] == [job["id"]]
    assert client.get(f"/api/v1/courses/{course_id}").json()["status"] == "exported"

    # Viewer and all authenticated roles can download the exported ZIP.
    sign_in(client, "viewer")
    dl = client.get(job["download_url"])
    assert dl.status_code == 200
    assert dl.headers["content-type"] == "application/zip"
    assert dl.headers["etag"] == f'"{job["sha256"]}"'
    assert f"{job['id']}.zip" in dl.headers["content-disposition"]
    assert hashlib.sha256(dl.content).hexdigest() == job["sha256"]

    # Package integrity verification (E14-S03): inspect ZIP contents, manifest, formats, media.
    with zipfile.ZipFile(io.BytesIO(dl.content), "r") as zf:
        names = set(zf.namelist())
        assert "manifest.json" in names
        assert "NOTICE.txt" in names

        manifest: dict[str, Any] = json.loads(zf.read("manifest.json").decode("utf-8"))
        validate_document("export-manifest", manifest)
        assert manifest["export_id"] == job["id"]
        assert manifest["course_id"] == course_id
        assert "not affiliated" in zf.read("NOTICE.txt").decode("utf-8").lower()

        for entry in manifest["files"]:
            rel = entry["path"]
            assert rel in names, f"Missing manifest file {rel}"
            payload = zf.read(rel)
            assert len(payload) == entry["size_bytes"]
            assert hashlib.sha256(payload).hexdigest() == entry["sha256"]

            if entry["kind"] == "lesson_html":
                body = payload.decode("utf-8")
                assert "<script>alert(1)</script>" not in body
                if first_lesson["id"] in rel:
                    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in body
            elif entry["kind"] in {"handout_pdf", "slide_deck_pdf"}:
                assert payload.startswith(b"%PDF-1.4")
                assert payload.rstrip().endswith(b"%%EOF")
            elif entry["kind"] == "slide_deck_pptx":
                with zipfile.ZipFile(io.BytesIO(payload), "r") as pptx:
                    pptx_names = set(pptx.namelist())
                    assert "[Content_Types].xml" in pptx_names
                    assert "ppt/presentation.xml" in pptx_names
                    assert "ppt/slides/slide1.xml" in pptx_names
            elif entry["kind"] == "subtitles_vtt":
                assert payload.decode("utf-8").startswith("WEBVTT")
            elif entry["kind"] == "diagram_svg":
                assert b"<svg" in payload
            elif entry["kind"] == "video_mp4":
                ffprobe_bin = shutil.which("ffprobe")
                if ffprobe_bin is not None:
                    with tempfile.NamedTemporaryFile(suffix=".mp4") as tmp:
                        tmp.write(payload)
                        tmp.flush()
                        probe = subprocess.run(  # noqa: S603
                            [
                                ffprobe_bin,
                                "-v",
                                "error",
                                "-show_streams",
                                "-of",
                                "json",
                                tmp.name,
                            ],
                            capture_output=True,
                            text=True,
                            check=False,
                        )
                        if probe.returncode == 0:
                            streams = json.loads(probe.stdout).get("streams", [])
                            assert any(s.get("codec_type") == "video" for s in streams)

        assert manifest["counts"]["lessons"] >= 1
        assert manifest["counts"]["handouts_pdf"] == manifest["counts"]["lessons"]
        assert manifest["counts"]["slide_decks_pptx"] >= 1
        assert manifest["counts"]["slide_decks_pdf"] == manifest["counts"]["slide_decks_pptx"]
        assert manifest["counts"]["videos_mp4"] == manifest["counts"]["lessons"]
        assert manifest["counts"]["subtitles_vtt"] == manifest["counts"]["lessons"]


def test_export_auto_produces_media_reexports_and_handles_expiry(client: TestClient) -> None:
    headers, course_id = _generate_full_course(client)
    _approve_course(client, course_id)

    # Exporting before manual /media run auto-generates media assets cleanly.
    headers = sign_in(client, "designer")
    first = client.post(f"/api/v1/courses/{course_id}/exports", headers=headers)
    assert first.status_code == 202, first.text
    assert first.json()["manifest_summary"]["videos_mp4"] >= 1

    # Re-exporting an already exported course records a second history entry newest-first.
    second = client.post(f"/api/v1/courses/{course_id}/exports", headers=headers)
    assert second.status_code == 202, second.text
    history = client.get(f"/api/v1/courses/{course_id}/exports").json()
    assert [row["id"] for row in history] == [second.json()["id"], first.json()["id"]]

    # Expired download returns 410 Gone.
    app = cast(FastAPI, client.app)
    session_factory = app.state.session_factory
    with session_factory() as db:
        row = db.get(ExportJobRow, second.json()["id"])
        assert row is not None
        row.expires_at = utcnow() - timedelta(minutes=1)
        db.commit()
    expired_dl = client.get(second.json()["download_url"])
    assert expired_dl.status_code == 410


def test_export_download_404_and_missing_archive_410(client: TestClient) -> None:
    headers, course_id = _generate_full_course(client)
    _approve_course(client, course_id)
    headers = sign_in(client, "designer")
    created = client.post(f"/api/v1/courses/{course_id}/exports", headers=headers).json()

    # Unknown export returns 404.
    assert client.get("/api/v1/exports/exp_01JF3Q8Z9X4K2M7N5P6R8S0T9Z/download").status_code == 404

    # Removing stored ZIP file yields 410 Gone instead of 500.
    app = cast(FastAPI, client.app)
    storage: LocalFilesystemStorage = app.state.storage
    storage.delete(f"exports/{course_id}/{created['id']}.zip")
    res = client.get(created["download_url"])
    assert res.status_code == 410
