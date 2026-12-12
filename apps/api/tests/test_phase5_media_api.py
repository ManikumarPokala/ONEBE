"""Phase 5 PR 2 API tests: ObjectStorage, Alembic 0004, MediaProductionAgent, scenes, assets, QA."""

from __future__ import annotations

import hashlib
import io
import json
import shutil
import subprocess
import tempfile
from copy import deepcopy
from pathlib import Path
from typing import Any, cast

import pytest
from alembic import command
from alembic.config import Config
from PIL import Image
from sqlalchemy import create_engine, inspect

from onebe_api.agents import MediaProductionAgent, build_phase3_registry
from onebe_api.engine import AgentRole
from onebe_api.game_packs import GamePackRegistry
from onebe_api.llm import FakeCall, FakeModelClient, ModelConfigurationError
from onebe_api.media_service import (
    _resample_pcm16_mono,
    build_webvtt_and_wav,
    render_lesson_mp4,
)
from onebe_api.models import new_id
from onebe_api.scene_renderer import render_branded_thumbnail, render_scene_frame
from onebe_api.schemas import validate_document
from onebe_api.storage import LocalFilesystemStorage, StoragePathError

from .conftest import sign_in
from .test_agents_and_courses import _app, _openapi_validator, _sample_input, _wait_run


def _generate_full_course(client: Any, *, game: str = "bgmi") -> tuple[dict[str, str], str]:
    headers = sign_in(client, "designer")
    created = client.post(
        "/api/v1/courses",
        headers=headers,
        json=_sample_input(game, f"{game.upper()} Squad Tactics Phase 5"),
    )
    assert created.status_code == 201, created.text
    course_id = str(created.json()["id"])

    plan_run = client.post(
        f"/api/v1/courses/{course_id}/runs", headers=headers, json={"stage": "plan"}
    )
    assert plan_run.status_code == 202
    assert _wait_run(client, plan_run.json()["id"])["status"] == "succeeded"

    plan = client.get(f"/api/v1/courses/{course_id}/plan").json()
    plan["module_count"] = 2
    plan["lessons_per_module"] = 2
    assert (
        client.put(f"/api/v1/courses/{course_id}/plan", headers=headers, json=plan).status_code
        == 200
    )

    full_run = client.post(
        f"/api/v1/courses/{course_id}/runs", headers=headers, json={"stage": "full"}
    )
    assert full_run.status_code == 202
    assert _wait_run(client, full_run.json()["id"])["status"] == "succeeded"
    return headers, course_id


def test_local_filesystem_storage_roundtrip_and_traversal_guards(tmp_path: Path) -> None:
    store = LocalFilesystemStorage(tmp_path / "media")
    saved = store.put_bytes("courses/crs_1/thumbnail.png", b"\x89PNG\r\n\x1a\nhello")
    assert saved.key == "courses/crs_1/thumbnail.png"
    assert saved.size_bytes == len(b"\x89PNG\r\n\x1a\nhello")
    assert len(saved.sha256) == 64
    assert store.exists("courses/crs_1/thumbnail.png")
    assert store.get_bytes("courses/crs_1/thumbnail.png") == b"\x89PNG\r\n\x1a\nhello"

    store.delete("courses/crs_1/thumbnail.png")
    assert not store.exists("courses/crs_1/thumbnail.png")
    with pytest.raises(FileNotFoundError):
        store.get_bytes("courses/crs_1/thumbnail.png")

    for bad_key in ("", "   ", "/abs/path", "../escape.txt", "a/../b", "win\\slash", "bad\x00key"):
        with pytest.raises(StoragePathError):
            store.put_bytes(bad_key, b"x")


def test_alembic_0004_media_assets_upgrade_and_downgrade(tmp_path: Path) -> None:
    db_file = tmp_path / "alembic_test.sqlite3"
    cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", f"sqlite+pysqlite:///{db_file}")

    command.upgrade(cfg, "head")
    eng = create_engine(f"sqlite+pysqlite:///{db_file}")
    tables_up = set(inspect(eng).get_table_names())
    assert "storyboard_scenes" in tables_up
    assert "media_assets" in tables_up

    command.downgrade(cfg, "0003_export_jobs")
    eng2 = create_engine(f"sqlite+pysqlite:///{db_file}")
    tables_down = set(inspect(eng2).get_table_names())
    assert "storyboard_scenes" not in tables_down
    assert "media_assets" not in tables_down


def test_build_registry_registers_all_nine_agent_roles() -> None:
    from sqlalchemy.orm import sessionmaker

    eng = create_engine("sqlite+pysqlite:///:memory:")
    reg = build_phase3_registry(
        session_factory=sessionmaker(bind=eng),
        game_packs=GamePackRegistry.from_dir(),
        model=FakeModelClient(),
    )
    registered_roles = {reg.get(name).role for name in reg.names()}
    for role in AgentRole:
        assert role in registered_roles, f"Missing runtime agent for role {role}"
    assert isinstance(reg.get("media_production"), MediaProductionAgent)


@pytest.mark.parametrize("game", ["bgmi", "free-fire", "valorant"])
def test_media_production_and_asset_library_across_three_games(client: Any, game: str) -> None:
    headers, course_id = _generate_full_course(client, game=game)
    course = client.get(f"/api/v1/courses/{course_id}").json()
    first_lesson_id = course["modules"][0]["lessons"][0]["id"]

    # Initially empty storyboards before producing media.
    pre_scenes = client.get(f"/api/v1/courses/{course_id}/lessons/{first_lesson_id}/scenes")
    assert pre_scenes.status_code == 200
    assert pre_scenes.json() == []

    # Produce media across the course.
    prod = client.post(
        f"/api/v1/courses/{course_id}/media",
        headers=headers,
        json={"reuse_clips": True},
    )
    assert prod.status_code == 200, prod.text
    payload = prod.json()
    assert payload["course_id"] == course_id
    assert payload["scenes_count"] >= 4
    tel = payload["telemetry"]
    assert tel["tokens"] == 0
    assert tel["gpu_seconds"] == 0.0
    assert tel["tts_provider"] == "fake"
    assert tel["rendered_scene_count"] == payload["scenes_count"]
    assert tel["reused_scene_count"] == 0
    assert len(tel["lexicon_terms_applied"]) >= 1

    # Scenes validate against storyboard-scene.schema.json.
    scenes = client.get(f"/api/v1/courses/{course_id}/lessons/{first_lesson_id}/scenes").json()
    assert len(scenes) == 4
    for scene in scenes:
        validate_document("storyboard-scene", scene)

    # Verify assets & binary content for PNG thumbnails, SVG diagram, WAV, WebVTT, MP4.
    course_assets = client.get(f"/api/v1/courses/{course_id}/assets").json()
    kinds = {a["kind"] for a in course_assets}
    assert {
        "thumbnail_course",
        "thumbnail_lesson",
        "diagram_svg",
        "audio_wav",
        "subtitles_vtt",
        "video_mp4",
        "telemetry_json",
    }.issubset(kinds)

    svg_asset = next(a for a in course_assets if a["kind"] == "diagram_svg")
    svg_resp = client.get(svg_asset["content_url"])
    assert svg_resp.status_code == 200
    assert "image/svg+xml" in svg_resp.headers["content-type"]
    assert "<svg" in svg_resp.text
    assert "</svg>" in svg_resp.text

    vtt_asset = next(a for a in course_assets if a["kind"] == "subtitles_vtt")
    vtt_resp = client.get(vtt_asset["content_url"])
    assert vtt_resp.status_code == 200
    vtt_lines = vtt_resp.text.splitlines()
    assert vtt_lines[0] == "WEBVTT"
    for ln in vtt_lines:
        if "-->" not in ln and ln.strip() and not ln.startswith("WEBVTT"):
            assert len(ln) <= 42

    wav_asset = next(a for a in course_assets if a["kind"] == "audio_wav")
    wav_resp = client.get(wav_asset["content_url"])
    assert wav_resp.status_code == 200
    assert wav_resp.content[:4] == b"RIFF"

    thumb_asset = next(a for a in course_assets if a["kind"] == "thumbnail_course")
    assert thumb_asset["metadata"]["width"] == 1280
    assert thumb_asset["metadata"]["height"] == 720
    thumb_resp = client.get(thumb_asset["content_url"])
    assert thumb_resp.status_code == 200
    assert thumb_resp.content[:8] == b"\x89PNG\r\n\x1a\n"
    with Image.open(io.BytesIO(thumb_resp.content)) as thumb_img:
        assert thumb_img.size == (1280, 720)

    tel_asset = next(a for a in course_assets if a["kind"] == "telemetry_json")
    expected_engine = "espeak-ng" if shutil.which("espeak-ng") else "synthetic_fallback"
    assert tel_asset["metadata"]["speech_engine"] == expected_engine

    mp4_asset = next(a for a in course_assets if a["kind"] == "video_mp4")
    mp4_resp = client.get(mp4_asset["content_url"])
    assert mp4_resp.status_code == 200
    assert b"ftyp" in mp4_resp.content[:32]
    assert mp4_resp.headers["cache-control"] == "private, no-cache"
    assert mp4_asset["sha256"] in mp4_resp.headers["etag"]

    ffprobe_bin = shutil.which("ffprobe")
    ffmpeg_bin = shutil.which("ffmpeg")
    if game == "bgmi" and ffprobe_bin is not None and ffmpeg_bin is not None:
        with tempfile.TemporaryDirectory(prefix="onebe-verify-") as vtmp:
            mp4_file = Path(vtmp) / "lesson.mp4"
            frame_a = Path(vtmp) / "frame_a.png"
            frame_b = Path(vtmp) / "frame_b.png"
            mp4_file.write_bytes(mp4_resp.content)
            probe = subprocess.run(  # noqa: S603
                [
                    ffprobe_bin,
                    "-v",
                    "error",
                    "-show_format",
                    "-show_streams",
                    "-of",
                    "json",
                    str(mp4_file),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            assert probe.returncode == 0, probe.stderr
            probed = json.loads(probe.stdout)
            streams = probed.get("streams", [])
            assert any(
                s.get("codec_type") == "video"
                and s.get("codec_name") == "h264"
                and int(s.get("width", 0)) == 1920
                and int(s.get("height", 0)) == 1080
                for s in streams
            )
            assert any(
                s.get("codec_type") == "audio"
                and s.get("codec_name") == "aac"
                and str(s.get("sample_rate")) == "48000"
                for s in streams
            )
            assert any(
                s.get("codec_type") == "subtitle" and s.get("codec_name") == "mov_text"
                for s in streams
            )
            total_s = float(probed.get("format", {}).get("duration", 0.0))
            assert total_s >= 4.0
            subprocess.run(  # noqa: S603
                [
                    ffmpeg_bin,
                    "-y",
                    "-loglevel",
                    "error",
                    "-ss",
                    "0.5",
                    "-i",
                    str(mp4_file),
                    "-frames:v",
                    "1",
                    str(frame_a),
                ],
                check=True,
            )
            subprocess.run(  # noqa: S603
                [
                    ffmpeg_bin,
                    "-y",
                    "-loglevel",
                    "error",
                    "-ss",
                    f"{total_s * 0.65:.2f}",
                    "-i",
                    str(mp4_file),
                    "-frames:v",
                    "1",
                    str(frame_b),
                ],
                check=True,
            )
            assert hashlib.sha256(frame_a.read_bytes()).hexdigest() != (
                hashlib.sha256(frame_b.read_bytes()).hexdigest()
            )

    # Asset library search/filter API.
    filtered = client.get("/api/v1/assets", params={"game_pack_id": game, "kind": "video_mp4"})
    assert filtered.status_code == 200
    assert len(filtered.json()) >= 1
    assert all(row["game_pack_id"] == game for row in filtered.json())


def test_scene_edit_concurrency_incremental_reuse_and_scene_regeneration(client: Any) -> None:
    headers, course_id = _generate_full_course(client, game="bgmi")
    course = client.get(f"/api/v1/courses/{course_id}").json()
    lesson_id = course["modules"][0]["lessons"][0]["id"]

    # Initial media render on target lesson only.
    r1 = client.post(
        f"/api/v1/courses/{course_id}/media",
        headers=headers,
        json={"lesson_id": lesson_id, "reuse_clips": True},
    )
    assert r1.status_code == 200
    assert r1.json()["telemetry"]["rendered_scene_count"] == 4
    assert r1.json()["telemetry"]["reused_scene_count"] == 0

    scenes = client.get(f"/api/v1/courses/{course_id}/lessons/{lesson_id}/scenes").json()
    target_scene = deepcopy(scenes[0])
    sibling_before = json.dumps(scenes[2], sort_keys=True)

    # Stale base_version returns 409; server-owned fields return 400.
    assert (
        client.put(
            f"/api/v1/courses/{course_id}/scenes/{target_scene['id']}",
            headers=headers,
            json={
                "base_version": 99,
                "narration": target_scene["narration"],
                "visual": target_scene["visual"],
                "beats": target_scene["beats"],
            },
        ).status_code
        == 409
    )
    assert (
        client.put(
            f"/api/v1/courses/{course_id}/scenes/{target_scene['id']}",
            headers=headers,
            json={
                "id": target_scene["id"],
                "base_version": 1,
                "narration": target_scene["narration"],
                "visual": target_scene["visual"],
                "beats": target_scene["beats"],
            },
        ).status_code
        == 400
    )
    # Invalid beat segment / element cross-refs return 400.
    assert (
        client.put(
            f"/api/v1/courses/{course_id}/scenes/{target_scene['id']}",
            headers=headers,
            json={
                "base_version": 1,
                "narration": target_scene["narration"],
                "visual": target_scene["visual"],
                "beats": [
                    {"at_segment": "n99", "element_id": "nonexistent_el", "action": "appear"}
                ],
            },
        ).status_code
        == 400
    )
    # Malformed scene_ids in produce_media request returns 400.
    assert (
        client.post(
            f"/api/v1/courses/{course_id}/media",
            headers=headers,
            json={"scene_ids": ["not-an-id"]},
        ).status_code
        == 400
    )

    # Valid SceneEdit increments version cleanly.
    edited_visual = {**target_scene["visual"], "subtitle": "Edited opening slide"}
    put_resp = client.put(
        f"/api/v1/courses/{course_id}/scenes/{target_scene['id']}",
        headers=headers,
        json={
            "base_version": 1,
            "purpose": "Updated intro purpose",
            "target_seconds": 5.0,
            "narration": target_scene["narration"],
            "visual": edited_visual,
            "beats": target_scene["beats"],
        },
    )
    assert put_resp.status_code == 200
    assert put_resp.json()["meta"]["version"] == 2

    # Re-render reuses the 3 unchanged scenes and renders only the 1 edited scene.
    r2 = client.post(
        f"/api/v1/courses/{course_id}/media",
        headers=headers,
        json={"lesson_id": lesson_id, "reuse_clips": True},
    )
    assert r2.status_code == 200
    assert r2.json()["telemetry"]["reused_scene_count"] == 3
    assert r2.json()["telemetry"]["rendered_scene_count"] == 1

    # Single-scene AI regeneration (`target_kind='scene'`).
    regen = client.post(
        f"/api/v1/courses/{course_id}/regenerations",
        headers=headers,
        json={
            "target_kind": "scene",
            "target_id": target_scene["id"],
            "instructions": "Emphasize smoke cover discipline",
        },
    )
    assert regen.status_code == 202
    regen_data = regen.json()
    _openapi_validator("Run").validate(regen_data)
    assert regen_data["status"] == "succeeded"
    assert regen_data["kind"] == "regeneration"
    assert regen_data["steps"][0]["agent"] == "media_production"

    # Regenerating 2-segment tactical_map scene keeps valid segment & beat cross-references.
    map_regen = client.post(
        f"/api/v1/courses/{course_id}/regenerations",
        headers=headers,
        json={
            "target_kind": "scene",
            "target_id": scenes[1]["id"],
            "instructions": "Keep fallback callout concise",
        },
    )
    assert map_regen.status_code == 202
    _openapi_validator("Run").validate(map_regen.json())
    assert map_regen.json()["status"] == "succeeded"

    after_scenes = client.get(f"/api/v1/courses/{course_id}/lessons/{lesson_id}/scenes").json()
    assert after_scenes[0]["meta"]["version"] == 3
    assert "smoke cover discipline" in after_scenes[0]["visual"]["subtitle"].lower()
    map_seg_ids = {seg["id"] for seg in after_scenes[1]["narration"]["segments"]}
    assert all(b["at_segment"] in map_seg_ids for b in after_scenes[1]["beats"])
    assert json.dumps(after_scenes[2], sort_keys=True) == sibling_before

    # Verify RBAC: Reviewer/Viewer cannot produce media or edit scenes.
    viewer_headers = sign_in(client, "viewer")
    assert (
        client.post(
            f"/api/v1/courses/{course_id}/media",
            headers=viewer_headers,
            json={},
        ).status_code
        == 403
    )


def test_qa_flags_real_map_names_injected_into_tactical_map_scene(client: Any) -> None:
    headers, course_id = _generate_full_course(client, game="bgmi")
    course = client.get(f"/api/v1/courses/{course_id}").json()
    lesson_id = course["modules"][0]["lessons"][0]["id"]
    client.post(
        f"/api/v1/courses/{course_id}/media",
        headers=headers,
        json={"lesson_id": lesson_id},
    )

    scenes = client.get(f"/api/v1/courses/{course_id}/lessons/{lesson_id}/scenes").json()
    map_scene = next(sc for sc in scenes if sc["visual"]["kind"] == "tactical_map")

    # Inject banned real map name ("Erangel" + "Pochinki") via scene edit.
    bad_visual = deepcopy(map_scene["visual"])
    bad_visual["title"] = "Drop route across Erangel"
    bad_visual["markers"][0]["label"] = "Pochinki North"
    res = client.put(
        f"/api/v1/courses/{course_id}/scenes/{map_scene['id']}",
        headers=headers,
        json={
            "base_version": map_scene["meta"]["version"],
            "narration": map_scene["narration"],
            "visual": bad_visual,
            "beats": map_scene["beats"],
        },
    )
    assert res.status_code == 200

    qa = client.get(f"/api/v1/courses/{course_id}/qa-report").json()
    assert qa["summary"]["status"] == "fail"
    ip_check = next(c for c in qa["checks"] if c["check_id"] == "ip_safety.tactical_schematics")
    assert ip_check["status"] == "fail"
    assert ip_check["target"] == {"kind": "scene", "id": map_scene["id"]}
    assert "Erangel" in ip_check["message"]


def test_produce_media_refuses_draft_course_and_missing_lesson(client: Any) -> None:
    headers = sign_in(client, "designer")
    created = client.post(
        "/api/v1/courses",
        headers=headers,
        json=_sample_input("bgmi", "BGMI Draft Guards"),
    ).json()
    draft_id = created["id"]
    assert (
        client.post(f"/api/v1/courses/{draft_id}/media", headers=headers, json={}).status_code
        == 409
    )

    plan_run = client.post(
        f"/api/v1/courses/{draft_id}/runs", headers=headers, json={"stage": "plan"}
    ).json()
    _wait_run(client, plan_run["id"])
    assert (
        client.post(f"/api/v1/courses/{draft_id}/media", headers=headers, json={}).status_code
        == 409
    )

    # Missing asset returns 404.
    assert client.get(f"/api/v1/assets/{new_id('ast')}/content").status_code == 404


def test_produce_media_refuses_rejected_course_and_records_failed_scene_run(client: Any) -> None:
    headers, course_id = _generate_full_course(client, game="bgmi")
    course = client.get(f"/api/v1/courses/{course_id}").json()
    lesson_id = course["modules"][0]["lessons"][0]["id"]
    assert (
        client.post(
            f"/api/v1/courses/{course_id}/media",
            headers=headers,
            json={"lesson_id": lesson_id},
        ).status_code
        == 200
    )
    scenes = client.get(f"/api/v1/courses/{course_id}/lessons/{lesson_id}/scenes").json()
    target_id = scenes[0]["id"]

    # Simulated model failure during scene regeneration records a failed Run cleanly.
    fake_model = cast(FakeModelClient, _app(client).state.model_client)
    orig = fake_model._responses["media_scene"]

    def _boom(call: FakeCall) -> dict[str, Any]:
        del call
        raise ModelConfigurationError("simulated scene model outage")

    fake_model.respond("media_scene", _boom)
    try:
        fail_run = client.post(
            f"/api/v1/courses/{course_id}/regenerations",
            headers=headers,
            json={"target_kind": "scene", "target_id": target_id},
        )
        assert fail_run.status_code == 202
        fail_data = fail_run.json()
        _openapi_validator("Run").validate(fail_data)
        assert fail_data["status"] == "failed"
    finally:
        fake_model.respond("media_scene", orig)

    # Reject course via Domain Reviewer and verify POST /media refuses 409.
    reviewer_headers = sign_in(client, "reviewer")
    assert (
        client.post(
            f"/api/v1/courses/{course_id}/reviews",
            headers=reviewer_headers,
            json={"decision": "rejected", "comment": "Needs revisions."},
        ).status_code
        == 201
    )
    headers = sign_in(client, "designer")
    assert (
        client.post(
            f"/api/v1/courses/{course_id}/media",
            headers=headers,
            json={"lesson_id": lesson_id},
        ).status_code
        == 409
    )


def test_scene_renderer_covers_all_seven_visual_kinds_and_thumbnail() -> None:
    def _scene(idx: int, vis: dict[str, Any], target_seconds: float = 6.0) -> dict[str, Any]:
        doc = {
            "id": new_id("scn"),
            "lesson_id": "les_01J00000000000000000000001",
            "order": idx,
            "purpose": f"Exercise {vis['kind']} rendering.",
            "template_version": "1.0.0",
            "target_seconds": target_seconds,
            "narration": {
                "segments": [
                    {
                        "id": "n1",
                        "text": "Hold off-angles and communicate enemy pushes clearly.",
                        "pause_after_ms": 250,
                    }
                ]
            },
            "visual": vis,
            "beats": [],
            "meta": {
                "run_id": "run_01J00000000000000000000001",
                "version": 1,
                "generated_at": "2026-12-12T00:00:00Z",
            },
        }
        validate_document("storyboard-scene", doc)
        return doc

    visual_samples: list[dict[str, Any]] = [
        {"kind": "title_card", "title": "BGMI TDM Basics", "subtitle": "Warehouse positioning"},
        {
            "kind": "bullet_points",
            "heading": "Six Key Arena Fundamentals",
            "items": [
                {"id": "b1", "text": "Pre-aim common head-glitches before wide swinging lanes."},
                {"id": "b2", "text": "Reset behind center containers after taking opening tags."},
                {"id": "b3", "text": "Share short lane callouts so teammates pinch together."},
                {"id": "b4", "text": "Track enemy spawn flips early when teammates push deep."},
                {"id": "b5", "text": "Reload only inside covered pockets with crossfire cover."},
                {"id": "b6", "text": "Switch cleanly to secondary utility before re-peeking."},
            ],
        },
        {
            "kind": "tactical_map",
            "title": "Warehouse Lane Hold",
            "zones": [
                {
                    "id": "z_spawn",
                    "label": "Left Spawn",
                    "polygon": [[0.06, 0.35], [0.24, 0.35], [0.24, 0.65], [0.06, 0.65]],
                    "style": "safe",
                },
                {
                    "id": "z_mid",
                    "label": "Mid Container",
                    "polygon": [[0.42, 0.36], [0.58, 0.36], [0.58, 0.62], [0.42, 0.62]],
                    "style": "cover",
                },
                {
                    "id": "z_enemy",
                    "label": "Enemy Push",
                    "polygon": [[0.76, 0.35], [0.94, 0.35], [0.94, 0.65], [0.76, 0.65]],
                    "style": "danger",
                },
            ],
            "markers": [
                {"id": "m_a", "at": [0.18, 0.50], "role": "ally", "label": "Entry"},
                {"id": "m_o", "at": [0.50, 0.48], "role": "objective", "label": "Pivot"},
                {"id": "m_e", "at": [0.82, 0.52], "role": "enemy", "label": "Anchor"},
            ],
            "paths": [
                {
                    "id": "p_rot",
                    "points": [[0.18, 0.50], [0.36, 0.48], [0.49, 0.48]],
                    "style": "movement",
                    "label": "Safe wrap",
                }
            ],
        },
        {
            "kind": "diagram",
            "title": "Six-Step Top-Down Loop",
            "layout": "flow_tb",
            "nodes": [
                {"id": "n1", "label": "Spawn check"},
                {"id": "n2", "label": "Pre-aim lane"},
                {"id": "n3", "label": "Burst peek"},
                {"id": "n4", "label": "Call tag"},
                {"id": "n5", "label": "Pinch trade"},
                {"id": "n6", "label": "Reset cover"},
            ],
            "edges": [
                {"id": "e1", "from": "n1", "to": "n2", "label": "ready"},
                {"id": "e2", "from": "n3", "to": "n4", "label": "call"},
            ],
        },
        {
            "kind": "diagram",
            "title": "Trade Cycle",
            "layout": "cycle",
            "nodes": [
                {"id": "c1", "label": "Scout"},
                {"id": "c2", "label": "Engage"},
                {"id": "c3", "label": "Disengage"},
            ],
            "edges": [{"id": "ce1", "from": "c1", "to": "c2"}],
        },
        {
            "kind": "diagram",
            "title": "Anchor Hub",
            "layout": "radial",
            "nodes": [
                {"id": "r0", "label": "IGL Call"},
                {"id": "r1", "label": "Left"},
                {"id": "r2", "label": "Center"},
                {"id": "r3", "label": "Right"},
            ],
            "edges": [{"id": "re1", "from": "r0", "to": "r1"}],
        },
        {
            "kind": "chart",
            "title": "Weapon TTK Comparison",
            "chart_type": "bar",
            "x_label": "Weapon",
            "y_label": "Time to kill (ms)",
            "categories": ["M416", "AKM", "UMP45", "Vector"],
            "series": [
                {"id": "s1", "name": "Chest", "values": [420, 390, 460, 410]},
                {"id": "s2", "name": "Head", "values": [240, 210, 280, 250]},
            ],
        },
        {
            "kind": "chart",
            "title": "Lane Control Trend",
            "chart_type": "line",
            "categories": ["0m", "1m", "2m", "3m", "4m"],
            "series": [{"id": "s_line", "name": "Control %", "values": [40, 55, 52, 68, 74]}],
        },
        {
            "kind": "chart",
            "title": "Round Utility Split",
            "chart_type": "stacked_bar",
            "categories": ["Early", "Mid", "Late"],
            "series": [
                {"id": "s_smoke", "name": "Smoke", "values": [2, 3, 1]},
                {"id": "s_frag", "name": "Frag", "values": [1, 2, 3]},
            ],
        },
        {
            "kind": "comparison",
            "title": "Peek Discipline",
            "left": {
                "id": "col_do",
                "heading": "Do",
                "tone": "do",
                "points": [
                    "Jiggle-peek corner cover cleanly.",
                    "Reset after every short burst.",
                    "Hold crossfire with a teammate.",
                    "Call opponent health loudly.",
                    "Swap angles after getting spotted.",
                ],
            },
            "right": {
                "id": "col_dont",
                "heading": "Avoid",
                "tone": "dont",
                "points": [
                    "Wide swing into two lanes.",
                    "Reload in open lane space.",
                    "Re-peek on low armor twice.",
                    "Hold silence after losing a duel.",
                    "Tunnel vision on distant spawns.",
                ],
            },
        },
        {
            "kind": "callout",
            "tone": "tip",
            "text": "Run ten 3-burst peeks before reloading behind center cover.",
        },
    ]

    rendered_hashes: set[str] = set()
    for idx, vis in enumerate(visual_samples, start=1):
        scene_doc = _scene(idx, vis)
        frame = render_scene_frame(
            scene_doc,
            lesson_title="Module 1.3 — Tactical Positioning",
            course_title="BGMI Beginner: TDM",
            caption_text="Hold off-angles and communicate enemy pushes clearly.",
            progress=idx / len(visual_samples),
            scene_index=idx,
            total_scenes=len(visual_samples),
        )
        with Image.open(io.BytesIO(frame)) as img:
            assert img.size == (1920, 1080)
        rendered_hashes.add(hashlib.sha256(frame).hexdigest())
    assert len(rendered_hashes) == len(visual_samples)

    # Guard edge cases on unvalidated direct calls (empty chart series / empty diagram).
    empty_chart = render_scene_frame(
        {
            "visual": {
                "kind": "chart",
                "title": "Empty",
                "chart_type": "line",
                "series": [{"id": "e", "name": "None", "values": []}],
            }
        },
        lesson_title="Edge Check",
        course_title="Edge Course",
    )
    with Image.open(io.BytesIO(empty_chart)) as img:
        assert img.size == (1920, 1080)

    thumb = render_branded_thumbnail(
        "BGMI Beginner: TDM",
        subtitle="Battlegrounds Mobile India (Patch 3.7)",
        kicker="ONEBE Course",
    )
    with Image.open(io.BytesIO(thumb)) as thumb_img:
        assert thumb_img.size == (1280, 720)


def test_render_lesson_mp4_preserves_target_duration_and_handles_fallback_and_odd_pcm(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Odd-byte PCM buffer is safely truncated rather than raising struct.error.
    pcm_out, pcm_dur = _resample_pcm16_mono(b"\x01\x02\x03", 22050, 48000, min_duration_s=0.90)
    assert len(pcm_out) % 2 == 0
    assert pcm_dur >= 0.90

    padded_scene = {
        "id": new_id("scn"),
        "lesson_id": "les_01J00000000000000000000001",
        "order": 1,
        "purpose": "Verify padded MP4 is not truncated to final subtitle cue.",
        "template_version": "1.0.0",
        "target_seconds": 6.0,
        "narration": {"segments": [{"id": "n1", "text": "Short intro.", "pause_after_ms": 250}]},
        "visual": {"kind": "title_card", "title": "Short Cue", "subtitle": "Long Pad"},
        "beats": [],
        "meta": {
            "run_id": "run_01J00000000000000000000001",
            "version": 1,
            "generated_at": "2026-12-12T00:00:00Z",
        },
    }
    validate_document("storyboard-scene", padded_scene)

    vtt_text, wav_bytes, _terms, dur_s, timeline, _engine = build_webvtt_and_wav([padded_scene], {})
    assert dur_s >= 5.9
    frames = [
        (
            render_scene_frame(
                slide.scene_doc,
                lesson_title="Duration Check",
                caption_text=slide.caption_text,
                progress=slide.progress,
                scene_index=slide.scene_index,
                total_scenes=1,
            ),
            slide.duration_s,
        )
        for slide in timeline
    ]
    mp4_bytes, rendered_1080p = render_lesson_mp4(
        dur_s, wav_bytes, scene_frames=frames, vtt_text=vtt_text
    )
    ffprobe_bin = shutil.which("ffprobe")
    if rendered_1080p and ffprobe_bin is not None:
        with tempfile.NamedTemporaryFile(suffix=".mp4") as tmp:
            tmp.write(mp4_bytes)
            tmp.flush()
            probe = subprocess.run(  # noqa: S603
                [ffprobe_bin, "-v", "error", "-show_format", "-of", "json", tmp.name],
                capture_output=True,
                text=True,
                check=True,
            )
            actual_dur = float(json.loads(probe.stdout)["format"]["duration"])
            assert actual_dur >= 5.8

    orig_which = shutil.which
    monkeypatch.setattr(
        shutil, "which", lambda cmd: None if cmd == "espeak-ng" else orig_which(cmd)
    )
    _v2, _w2, _t2, _d2, _tl2, fallback_engine = build_webvtt_and_wav([padded_scene], {})
    assert fallback_engine == "synthetic_fallback"
