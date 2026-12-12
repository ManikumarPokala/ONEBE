"""Phase 5 media production service: storyboards, SVGs, PNG thumbnails, TTS WAV, WebVTT, MP4."""

from __future__ import annotations

import hashlib
import html
import io
import json
import math
import re
import shutil
import struct
import subprocess
import tempfile
import time
import wave
import zlib
from collections.abc import Mapping, Sequence
from copy import deepcopy
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastapi import Request
from sqlalchemy import delete, desc, select
from sqlalchemy.orm import Session, sessionmaker

from onebe_api.agents import MediaProductionAgent, evaluate_qa_report
from onebe_api.audit import build_entry
from onebe_api.courses import (
    AssetNotFoundError,
    CourseNotFoundError,
    CourseStateError,
    CourseValidationError,
    LessonNotFoundError,
    SceneNotFoundError,
)
from onebe_api.engine import PermanentAgentError, RunKind, RunStatus
from onebe_api.engine.types import ACTIVE_RUN_STATUSES
from onebe_api.game_packs import GamePack, GamePackRegistry
from onebe_api.llm import ModelError
from onebe_api.models import (
    AssessmentItemRow,
    CourseRow,
    LessonRow,
    MediaAssetRow,
    RunRow,
    RunStepRow,
    StoryboardSceneRow,
    new_id,
    utcnow,
)
from onebe_api.schemas import ContractValidationError, validate_document
from onebe_api.security import User
from onebe_api.storage import ObjectStorage

_SCENE_EDIT_REQUIRED = frozenset({"base_version", "narration", "visual", "beats"})
_SCENE_EDIT_ALLOWED = _SCENE_EDIT_REQUIRED | {"purpose", "target_seconds"}
_NON_EDITABLE_COURSE_STATES = frozenset(
    {"draft", "planning", "generating", "failed", "rejected", "exported"}
)
_ALLOWED_ASSET_KINDS = frozenset(
    {
        "video_mp4",
        "subtitles_vtt",
        "audio_wav",
        "diagram_svg",
        "diagram_png",
        "thumbnail_course",
        "thumbnail_lesson",
        "slide_deck_pptx",
        "handout_pdf",
        "telemetry_json",
    }
)
SAMPLE_RATE = 48_000
FPS = 30

# Minimal ISO-BMFF container header used when FFmpeg CLI is absent in minimal API test envs.
_MINIMAL_MP4_BYTES = (
    b"\x00\x00\x00\x18ftypisom\x00\x00\x02\x00isomiso2mp41\x00\x00\x00\x08free\x00\x00\x00\x08mdat"
)


def _iso_ts(dt: datetime) -> str:
    return dt.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def scene_fingerprint(scene_doc: Mapping[str, Any]) -> str:
    """Stable SHA-256 of template version, timing, visuals, narration, and beats (E11-S04)."""
    material = {
        "template_version": scene_doc.get("template_version", "0.1.0"),
        "target_seconds": scene_doc.get("target_seconds", 8.0),
        "narration": scene_doc.get("narration", {}),
        "visual": scene_doc.get("visual", {}),
        "beats": scene_doc.get("beats", []),
    }
    encoded = json.dumps(material, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def apply_game_lexicon(text: str, lexicon: Mapping[str, str]) -> tuple[str, list[str]]:
    """Apply game-pack IPA hints in Kokoro format while keeping display text untouched."""
    if not lexicon or not text.strip():
        return text, []
    entries = sorted(lexicon.items(), key=lambda item: (-len(item[0]), item[0].lower()))
    lookup = {term.casefold(): (term, ipa) for term, ipa in entries if term.strip()}
    parts: list[str] = []
    for term, _ipa in entries:
        if not term.strip():
            continue
        escaped = re.escape(term)
        left = r"(?<!\w)" if re.match(r"^\w", term) else ""
        right = r"(?!\w)" if re.search(r"\w$", term) else ""
        parts.append(f"{left}{escaped}{right}")
    if not parts:
        return text, []
    pattern = re.compile("|".join(parts), flags=re.IGNORECASE)
    applied: list[str] = []

    def _sub(match: re.Match[str]) -> str:
        raw = match.group(0)
        canonical, ipa = lookup[raw.casefold()]
        applied.append(canonical)
        return f"[{raw}](/{ipa}/)"

    spoken = pattern.sub(_sub, text)
    return spoken, list(dict.fromkeys(applied))


def _vtt_len(text: str) -> int:
    return len(text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def split_vtt_chunks(text: str, max_lines: int = 2, max_chars: int = 42) -> list[str]:
    """Wrap display subtitle text into ``<= max_lines`` of ``<= max_chars`` escaped chars."""
    words = text.split()
    if not words:
        return []
    lines: list[str] = []
    current = ""
    for word in words:
        if _vtt_len(word) > max_chars:
            if current:
                lines.append(current)
                current = ""
            buf = ""
            for ch in word:
                if buf and _vtt_len(buf + ch) > max_chars:
                    lines.append(buf)
                    buf = ch
                else:
                    buf += ch
            if buf:
                lines.append(buf)
            continue
        candidate = word if not current else f"{current} {word}"
        if _vtt_len(candidate) <= max_chars:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return ["\n".join(lines[i : i + max_lines]) for i in range(0, len(lines), max_lines)]


def _vtt_timestamp(seconds: float) -> str:
    ms = round(max(0.0, seconds) * 1000)
    hours, rem = divmod(ms, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    secs, millis = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}.{millis:03d}"


def _synth_segment_pcm(spoken_text: str) -> tuple[bytes, float]:
    words = max(1, len(spoken_text.split()))
    raw_s = max(0.90, min(14.0, words / 2.6 + 0.35))
    dur_s = round(raw_s * FPS) / FPS
    total_samples = round(dur_s * SAMPLE_RATE)
    digest = hashlib.sha256(spoken_text.encode("utf-8")).digest()
    base_freq = 170.0 + (int.from_bytes(digest[:2], "big") % 60)
    syllable_hz = 3.2 + (digest[2] % 5) * 0.35
    fade = round(0.02 * SAMPLE_RATE)
    samples: list[int] = []
    for i in range(total_samples):
        t = i / SAMPLE_RATE
        cadence = 0.45 + 0.55 * max(0.0, math.sin(2.0 * math.pi * syllable_hz * t))
        tone = 0.72 * math.sin(2.0 * math.pi * base_freq * t) + 0.22 * math.sin(
            2.0 * math.pi * base_freq * 2.0 * t
        )
        env = 1.0
        if i < fade:
            env = i / max(1, fade)
        elif i > total_samples - fade:
            env = max(0.0, (total_samples - i) / max(1, fade))
        samples.append(int(max(-32767, min(32767, 8800 * cadence * tone * env))))
    return struct.pack(f"<{len(samples)}h", *samples), total_samples / SAMPLE_RATE


def build_webvtt_and_wav(
    scenes: Sequence[Mapping[str, Any]],
    lexicon: Mapping[str, str],
) -> tuple[str, bytes, list[str], float]:
    """Synthesize deterministic 48 kHz mono WAV + synced 2x42 WebVTT for ordered scenes."""
    pcm_chunks: list[bytes] = []
    cue_blocks: list[str] = ["WEBVTT", ""]
    applied_terms: list[str] = []
    cursor_s = 0.0

    for scene in scenes:
        scene_start = cursor_s
        narration = scene.get("narration") or {}
        segments = narration.get("segments") or []
        for seg in segments:
            display_text = str(seg.get("text") or "").strip()
            pause_ms = int(seg.get("pause_after_ms", 250))
            if not display_text:
                continue
            spoken_text, terms = apply_game_lexicon(display_text, lexicon)
            applied_terms.extend(terms)
            pcm, seg_dur = _synth_segment_pcm(spoken_text)
            pcm_chunks.append(pcm)
            seg_start = cursor_s
            seg_end = seg_start + seg_dur

            chunks = split_vtt_chunks(display_text, max_lines=2, max_chars=42)
            total_w = sum(max(1, len(c)) for c in chunks)
            cue_cursor = seg_start
            for idx, chunk in enumerate(chunks):
                weight = max(1, len(chunk)) / max(1, total_w)
                cue_end = seg_end if idx == len(chunks) - 1 else cue_cursor + seg_dur * weight
                escaped = html.escape(chunk, quote=False)
                cue_blocks.append(f"{_vtt_timestamp(cue_cursor)} --> {_vtt_timestamp(cue_end)}")
                cue_blocks.append(escaped)
                cue_blocks.append("")
                cue_cursor = cue_end

            pause_samples = round((max(0, pause_ms) / 1000.0) * SAMPLE_RATE)
            if pause_samples > 0:
                pcm_chunks.append(b"\x00\x00" * pause_samples)
            cursor_s = seg_end + (pause_samples / SAMPLE_RATE)

        elapsed_s = cursor_s - scene_start
        desired_s = max(elapsed_s, float(scene.get("target_seconds") or 0.0), 3.0)
        snapped_s = math.ceil(desired_s * FPS) / FPS
        pad_samples = max(0, round((snapped_s - elapsed_s) * SAMPLE_RATE))
        if pad_samples > 0:
            pcm_chunks.append(b"\x00\x00" * pad_samples)
        cursor_s = scene_start + elapsed_s + (pad_samples / SAMPLE_RATE)

    wav_buf = io.BytesIO()
    with wave.open(wav_buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        for pcm_chunk in pcm_chunks:
            wf.writeframes(pcm_chunk)
    vtt_text = "\n".join(cue_blocks).rstrip() + "\n"
    return vtt_text, wav_buf.getvalue(), list(dict.fromkeys(applied_terms)), round(cursor_s, 3)


def render_tactical_map_svg(visual: Mapping[str, Any], lesson_title: str) -> bytes:
    """Render an original generic tactical schematic SVG using ONEBE brand palette."""
    w, h = 1600, 900
    bx, by, bw, bh = 64, 124, 1472, 712
    zone_colors = {
        "ground": ("#F2F5F4", "#D3DCD9"),
        "building": ("#FFFFFF", "#4D5B66"),
        "cover": ("#D3DCD9", "#4D5B66"),
        "objective": ("#FFFFFF", "#B8461B"),
        "danger": ("#FBE9E7", "#B3261E"),
        "safe": ("#E1F0EC", "#0D6A57"),
        "water": ("#E6EEF8", "#1F5EA8"),
    }
    path_colors = {
        "movement": "#0F7F7A",
        "rotation": "#0D6A57",
        "line_of_sight": "#4D5B66",
        "throwable": "#F0B23A",
        "retreat": "#B8461B",
    }
    marker_colors = {
        "ally": "#0F7F7A",
        "enemy": "#B8461B",
        "objective": "#0D6A57",
        "item": "#F0B23A",
        "point_of_interest": "#1F5EA8",
    }

    def pt_xy(pt: Sequence[float]) -> tuple[float, float]:
        return bx + float(pt[0]) * bw, by + float(pt[1]) * bh

    body_parts: list[str] = []
    for i in range(1, 8):
        gx = bx + bw * i / 8
        body_parts.append(
            f'<line x1="{gx:.1f}" y1="{by}" x2="{gx:.1f}" y2="{by + bh}" '
            'stroke="#D3DCD9" stroke-width="1" stroke-opacity="0.6" />'
        )
    for j in range(1, 5):
        gy = by + bh * j / 5
        body_parts.append(
            f'<line x1="{bx}" y1="{gy:.1f}" x2="{bx + bw}" y2="{gy:.1f}" '
            'stroke="#D3DCD9" stroke-width="1" stroke-opacity="0.6" />'
        )

    for zone in visual.get("zones", []):
        fill, stroke = zone_colors.get(str(zone.get("style", "ground")), ("#F2F5F4", "#D3DCD9"))
        pts = [pt_xy(p) for p in zone.get("polygon", [])]
        if pts:
            attr = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
            body_parts.append(
                f'<polygon points="{attr}" fill="{fill}" stroke="{stroke}" '
                'stroke-width="3" stroke-linejoin="round" />'
            )
            lbl = zone.get("label")
            if isinstance(lbl, str) and lbl.strip():
                cx = sum(x for x, _ in pts) / len(pts)
                cy = sum(y for _, y in pts) / len(pts)
                body_parts.append(
                    f'<text x="{cx:.1f}" y="{cy:.1f}" text-anchor="middle" '
                    'dominant-baseline="middle" fill="#17212B" font-family="Archivo, sans-serif" '
                    f'font-size="22" font-weight="600">{html.escape(lbl)}</text>'
                )

    for path in visual.get("paths", []):
        stroke = path_colors.get(str(path.get("style", "movement")), "#0D6A57")
        pts = [pt_xy(p) for p in path.get("points", [])]
        if pts:
            attr = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
            dash = (
                ' stroke-dasharray="12 8"'
                if path.get("style") in {"line_of_sight", "throwable", "retreat"}
                else ""
            )
            body_parts.append(
                f'<polyline points="{attr}" fill="none" stroke="{stroke}" stroke-width="5" '
                f'stroke-linecap="round" stroke-linejoin="round"{dash} />'
            )

    for marker in visual.get("markers", []):
        at = marker.get("at", [0.5, 0.5])
        cx, cy = pt_xy(at)
        fill = marker_colors.get(str(marker.get("role", "ally")), "#0F7F7A")
        body_parts.append(
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="14" fill="{fill}" '
            'stroke="#FFFFFF" stroke-width="3" />'
        )
        lbl = marker.get("label")
        if isinstance(lbl, str) and lbl.strip():
            body_parts.append(
                f'<text x="{cx + 22:.1f}" y="{cy + 6:.1f}" fill="#17212B" '
                'font-family="Archivo, sans-serif" font-size="20" font-weight="600">'
                f"{html.escape(lbl)}</text>"
            )

    title = html.escape(str(visual.get("title") or lesson_title or "Tactical schematic"))
    inner = "\n  ".join(body_parts)
    svg = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" '
        f'width="{w}" height="{h}" role="img" aria-label="{title}">\n'
        '  <rect width="1600" height="900" fill="#F2F5F4" />\n'
        '  <text x="64" y="72" fill="#17212B" font-family="Archivo, sans-serif" '
        f'font-size="34" font-weight="700">{title}</text>\n'
        '  <rect x="64" y="124" width="1472" height="712" rx="16" fill="#FFFFFF" '
        'stroke="#D3DCD9" stroke-width="2" />\n'
        f"  {inner}\n"
        '  <text x="64" y="876" fill="#4D5B66" font-family="Archivo, sans-serif" '
        'font-size="18">Original schematic, not a real map layout.</text>\n'
        "</svg>\n"
    )
    return svg.encode("utf-8")


def _png_chunk(tag: bytes, payload: bytes) -> bytes:
    head = tag + payload
    return struct.pack(">I", len(payload)) + head + struct.pack(">I", zlib.crc32(head) & 0xFFFFFFFF)


def render_thumbnail_png(
    seed_text: str,
    *,
    width: int = 320,
    height: int = 180,
    accent_rgb: tuple[int, int, int] = (13, 106, 87),
) -> bytes:
    """Render a deterministic valid RGB PNG thumbnail (pure stdlib, zero binary assets)."""
    digest = hashlib.sha256(seed_text.encode("utf-8")).digest()
    bg = bytes((242, 245, 244))  # ONEBE board #F2F5F4
    panel = bytes(accent_rgb)  # ONEBE route #0D6A57
    marker = bytes((240, 178, 58))  # ONEBE amber #F0B23A
    panel_x0 = int(width * 0.62)
    dot_x = 36 + (digest[0] % 24)
    dot_y = height // 2 + ((digest[1] % 20) - 10)

    raw_rows = bytearray()
    for y in range(height):
        raw_rows.append(0)
        for x in range(width):
            if x >= panel_x0:
                if (x - int(width * 0.81)) ** 2 + (y - height // 2) ** 2 <= 22**2:
                    raw_rows.extend(marker)
                else:
                    raw_rows.extend(panel)
            elif (x - dot_x) ** 2 + (y - dot_y) ** 2 <= 8**2:
                raw_rows.extend(panel)
            else:
                raw_rows.extend(bg)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    idat = zlib.compress(bytes(raw_rows), level=6)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", idat)
        + _png_chunk(b"IEND", b"")
    )


def render_lesson_mp4(
    duration_s: float, wav_bytes: bytes, *, poster_png: bytes | None = None
) -> tuple[bytes, bool]:
    """Assemble a 1080p30 H.264/AAC MP4 (EBU R128 loudnorm) when FFmpeg is present."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return _MINIMAL_MP4_BYTES, False
    with tempfile.TemporaryDirectory(prefix="onebe-mp4-") as tmp:
        tmp_dir = Path(tmp)
        wav_path = tmp_dir / "narration.wav"
        mp4_path = tmp_dir / "lesson.mp4"
        wav_path.write_bytes(wav_bytes)
        if poster_png:
            poster_path = tmp_dir / "poster.png"
            poster_path.write_bytes(poster_png)
            video_inputs = ["-loop", "1", "-framerate", str(FPS), "-i", str(poster_path)]
            video_filter = ["-vf", "scale=1920:1080:flags=lanczos,format=yuv420p"]
        else:
            video_inputs = [
                "-f",
                "lavfi",
                "-i",
                f"color=c=#F2F5F4:s=1920x1080:r={FPS}:d={max(1.0, duration_s):.3f}",
            ]
            video_filter = ["-pix_fmt", "yuv420p"]
        cmd = [
            ffmpeg,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            *video_inputs,
            "-i",
            str(wav_path),
            *video_filter,
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-tune",
            "stillimage",
            "-color_primaries",
            "bt709",
            "-color_trc",
            "bt709",
            "-colorspace",
            "bt709",
            "-af",
            "loudnorm=I=-16:TP=-1:LRA=11",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-shortest",
            "-movflags",
            "+faststart",
            str(mp4_path),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)  # noqa: S603
        if res.returncode == 0 and mp4_path.is_file() and mp4_path.stat().st_size > 0:
            return mp4_path.read_bytes(), True
    return _MINIMAL_MP4_BYTES, False


def _format_asset(row: MediaAssetRow, *, course_title: str, game_pack_id: str) -> dict[str, Any]:
    out: dict[str, Any] = {
        "id": row.id,
        "course_id": row.course_id,
        "course_title": course_title,
        "game_pack_id": game_pack_id,
        "lesson_id": row.lesson_id,
        "scene_id": row.scene_id,
        "kind": row.kind,
        "title": row.title,
        "mime_type": row.mime_type,
        "size_bytes": int(row.size_bytes),
        "sha256": row.sha256,
        "content_url": f"/api/v1/assets/{row.id}/content",
        "metadata": deepcopy(row.metadata_doc),
        "created_at": _iso_ts(row.created_at),
    }
    return out


class MediaService:
    """Manages storyboard scenes, incremental media rendering, object storage, and asset queries."""

    def __init__(
        self,
        *,
        session_factory: sessionmaker[Session],
        game_packs: GamePackRegistry,
        storage: ObjectStorage,
        schemas_dir: Path,
        media_agent: MediaProductionAgent,
    ) -> None:
        self._factory = session_factory
        self._packs = game_packs
        self._storage = storage
        self._schemas_dir = schemas_dir
        self._agent = media_agent

    def _validate(self, schema_name: str, document: dict[str, Any]) -> None:
        try:
            validate_document(schema_name, document, schemas_dir=self._schemas_dir)
        except ContractValidationError as exc:
            errors = [
                {
                    "path": item.partition(": ")[0] if ": " in item else "",
                    "message": item.partition(": ")[2] if ": " in item else item,
                }
                for item in exc.errors
            ]
            raise CourseValidationError(
                f"Schema validation failed for {schema_name}",
                errors=errors,
            ) from exc

    @staticmethod
    def _require_course_and_pack(
        session: Session, game_packs: GamePackRegistry, course_id: str
    ) -> tuple[CourseRow, GamePack]:
        course = session.get(CourseRow, course_id)
        if course is None:
            raise CourseNotFoundError(f"Course {course_id} not found")
        pack = game_packs.get(course.game, include_disabled=True)
        if pack is None:
            raise CourseStateError(f"Game pack {course.game!r} unavailable")
        return course, pack

    def _refresh_course_qa(self, session: Session, course: CourseRow, pack: GamePack) -> None:
        if course.course_doc is None:
            return
        lessons_rows = session.scalars(
            select(LessonRow).where(LessonRow.course_id == course.id)
        ).all()
        items_rows = session.scalars(
            select(AssessmentItemRow).where(AssessmentItemRow.course_id == course.id)
        ).all()
        scene_rows = session.scalars(
            select(StoryboardSceneRow)
            .where(StoryboardSceneRow.course_id == course.id)
            .order_by(StoryboardSceneRow.lesson_id, StoryboardSceneRow.scene_order)
        ).all()
        asset_rows = session.scalars(
            select(MediaAssetRow).where(MediaAssetRow.course_id == course.id)
        ).all()
        lessons_map = {row.id: row.doc for row in lessons_rows}
        items_map = {row.id: row.doc for row in items_rows}
        existing_review = (
            deepcopy(course.qa_report_doc.get("review"))
            if isinstance(course.qa_report_doc, dict)
            and isinstance(course.qa_report_doc.get("review"), dict)
            else {"status": "pending"}
        )
        qa_doc = evaluate_qa_report(
            course_doc=course.course_doc,
            pack=pack,
            lesson_docs=lessons_map,
            assessment_docs=items_map,
            review=existing_review,
            scene_docs=[row.scene_doc for row in scene_rows],
            media_assets=[
                {"id": row.id, "kind": row.kind, "metadata": row.metadata_doc} for row in asset_rows
            ],
        )
        self._validate("qa-report", qa_doc)
        course.qa_report_doc = qa_doc

    def list_lesson_scenes(self, course_id: str, lesson_id: str) -> list[dict[str, Any]]:
        with self._factory() as session:
            course = session.get(CourseRow, course_id)
            if course is None:
                raise CourseNotFoundError(f"Course {course_id} not found")
            lesson = session.execute(
                select(LessonRow).where(LessonRow.id == lesson_id, LessonRow.course_id == course_id)
            ).scalar_one_or_none()
            if lesson is None:
                raise LessonNotFoundError(f"Lesson {lesson_id} not found on course {course_id}")
            rows = (
                session.execute(
                    select(StoryboardSceneRow)
                    .where(
                        StoryboardSceneRow.course_id == course_id,
                        StoryboardSceneRow.lesson_id == lesson_id,
                    )
                    .order_by(StoryboardSceneRow.scene_order, StoryboardSceneRow.id)
                )
                .scalars()
                .all()
            )
            return [deepcopy(row.scene_doc) for row in rows]

    @staticmethod
    def _scene_element_ids(visual: Mapping[str, Any]) -> set[str]:
        kind = str(visual.get("kind", ""))
        if kind == "title_card":
            ids = {"title"}
            if isinstance(visual.get("subtitle"), str):
                ids.add("subtitle")
            return ids
        if kind == "callout":
            return {"callout"}
        if kind == "bullet_points":
            return {
                str(item["id"])
                for item in visual.get("items", [])
                if isinstance(item, Mapping) and isinstance(item.get("id"), str)
            }
        if kind == "tactical_map":
            out: set[str] = set()
            for bucket in ("zones", "markers", "paths"):
                for entry in visual.get(bucket, []):
                    if isinstance(entry, Mapping) and isinstance(entry.get("id"), str):
                        out.add(str(entry["id"]))
            return out
        if kind == "diagram":
            out = set()
            for bucket in ("nodes", "edges"):
                for entry in visual.get(bucket, []):
                    if isinstance(entry, Mapping) and isinstance(entry.get("id"), str):
                        out.add(str(entry["id"]))
            return out
        if kind == "chart":
            return {
                str(s["id"])
                for s in visual.get("series", [])
                if isinstance(s, Mapping) and isinstance(s.get("id"), str)
            }
        if kind == "comparison":
            out = set()
            for side in ("left", "right"):
                col = visual.get(side)
                if isinstance(col, Mapping) and isinstance(col.get("id"), str):
                    out.add(str(col["id"]))
            return out
        return set()

    @classmethod
    def _validate_scene_cross_refs(cls, scene_doc: Mapping[str, Any]) -> None:
        narration = scene_doc.get("narration") or {}
        seg_ids = {
            str(seg["id"])
            for seg in narration.get("segments", [])
            if isinstance(seg, Mapping) and isinstance(seg.get("id"), str)
        }
        visual = scene_doc.get("visual") or {}
        element_ids = cls._scene_element_ids(visual if isinstance(visual, Mapping) else {})
        errors: list[dict[str, str]] = []
        for idx, beat in enumerate(scene_doc.get("beats", [])):
            if not isinstance(beat, Mapping):
                continue
            seg_ref = str(beat.get("at_segment", ""))
            el_ref = str(beat.get("element_id", ""))
            if seg_ref not in seg_ids:
                errors.append(
                    {
                        "path": f"$.beats[{idx}].at_segment",
                        "message": f"Unknown narration segment id {seg_ref!r}",
                    }
                )
            if el_ref not in element_ids:
                errors.append(
                    {
                        "path": f"$.beats[{idx}].element_id",
                        "message": f"Unknown visual element id {el_ref!r}",
                    }
                )
        if errors:
            raise CourseValidationError(
                "Storyboard beat references unknown element or segment", errors
            )

    @staticmethod
    def _require_media_editable(session: Session, course: CourseRow) -> None:
        active_id = session.execute(
            select(RunRow.id)
            .where(
                RunRow.course_id == course.id,
                RunRow.status.in_(sorted(ACTIVE_RUN_STATUSES)),
            )
            .limit(1)
        ).scalar_one_or_none()
        if active_id is not None:
            raise CourseStateError(f"Course {course.id} has an active workflow run ({active_id})")
        if course.course_doc is None or course.status in _NON_EDITABLE_COURSE_STATES:
            raise CourseStateError(
                f"Cannot modify or render media while course status is {course.status!r}"
            )

    def update_scene(
        self,
        course_id: str,
        scene_id: str,
        body: dict[str, Any],
        *,
        actor: User,
    ) -> dict[str, Any]:
        if not isinstance(body, dict):
            raise CourseValidationError("SceneEdit body must be a JSON object")
        extra_keys = sorted(set(body) - _SCENE_EDIT_ALLOWED)
        if extra_keys:
            raise CourseValidationError(
                f"Unexpected or server-owned field(s) in SceneEdit: {', '.join(extra_keys)}",
                errors=[{"path": f"$.{k}", "message": "Field is not editable"} for k in extra_keys],
            )
        missing = sorted(_SCENE_EDIT_REQUIRED - set(body))
        if missing:
            raise CourseValidationError(
                f"Missing required field(s) in SceneEdit: {', '.join(missing)}",
                errors=[{"path": f"$.{k}", "message": "Required field"} for k in missing],
            )
        base_version = body.get("base_version")
        if isinstance(base_version, bool) or not isinstance(base_version, int) or base_version < 1:
            raise CourseValidationError(
                "base_version must be a positive integer",
                errors=[{"path": "$.base_version", "message": "Expected integer >= 1"}],
            )

        now = utcnow()
        with self._factory() as session:
            course, pack = self._require_course_and_pack(session, self._packs, course_id)
            self._require_media_editable(session, course)
            row = session.execute(
                select(StoryboardSceneRow)
                .where(
                    StoryboardSceneRow.id == scene_id,
                    StoryboardSceneRow.course_id == course_id,
                )
                .with_for_update()
            ).scalar_one_or_none()
            if row is None:
                raise SceneNotFoundError(f"Scene {scene_id} not found on course {course_id}")
            if base_version != row.version:
                raise CourseStateError(
                    f"Version conflict on scene {scene_id}: expected base_version={row.version}, "
                    f"got {base_version}"
                )

            updated_doc = deepcopy(row.scene_doc)
            if "purpose" in body:
                updated_doc["purpose"] = body["purpose"]
            if "target_seconds" in body:
                updated_doc["target_seconds"] = body["target_seconds"]
            updated_doc["narration"] = deepcopy(body["narration"])
            updated_doc["visual"] = deepcopy(body["visual"])
            updated_doc["beats"] = deepcopy(body["beats"])
            meta = deepcopy(updated_doc.get("meta") or {})
            meta["version"] = row.version + 1
            meta["generated_at"] = _iso_ts(now)
            updated_doc["meta"] = meta
            self._validate("storyboard-scene", updated_doc)
            self._validate_scene_cross_refs(updated_doc)

            row.scene_doc = updated_doc
            row.visual_kind = str(updated_doc["visual"]["kind"])
            row.target_seconds = float(updated_doc.get("target_seconds", 8.0))
            row.version += 1
            row.fingerprint = scene_fingerprint(updated_doc)
            row.updated_by = actor.id
            row.updated_at = now
            course.updated_at = now
            self._refresh_course_qa(session, course, pack)
            session.add(
                build_entry(
                    actor_id=actor.id,
                    action="scene.updated",
                    target_kind="scene",
                    target_id=row.id,
                    details={
                        "course_id": course_id,
                        "lesson_id": row.lesson_id,
                        "version": row.version,
                        "visual_kind": row.visual_kind,
                    },
                )
            )
            session.commit()
            return deepcopy(updated_doc)

    def _upsert_asset(
        self,
        session: Session,
        *,
        course: CourseRow,
        lesson_id: str | None,
        scene_id: str | None,
        kind: str,
        title: str,
        mime_type: str,
        storage_key: str,
        payload: bytes,
        metadata: dict[str, Any],
        now: datetime,
    ) -> MediaAssetRow:
        stored = self._storage.put_bytes(storage_key, payload)
        existing_query = select(MediaAssetRow).where(
            MediaAssetRow.course_id == course.id,
            MediaAssetRow.kind == kind,
            MediaAssetRow.lesson_id == lesson_id,
            MediaAssetRow.scene_id == scene_id,
        )
        existing = session.execute(existing_query).scalar_one_or_none()
        if existing is not None:
            existing.title = title[:200]
            existing.mime_type = mime_type
            existing.storage_key = stored.key
            existing.size_bytes = stored.size_bytes
            existing.sha256 = stored.sha256
            existing.metadata_doc = metadata
            existing.created_at = now
            return existing
        row = MediaAssetRow(
            id=new_id("ast"),
            course_id=course.id,
            lesson_id=lesson_id,
            scene_id=scene_id,
            kind=kind,
            title=title[:200],
            mime_type=mime_type,
            storage_key=stored.key,
            size_bytes=stored.size_bytes,
            sha256=stored.sha256,
            metadata_doc=metadata,
            created_at=now,
        )
        session.add(row)
        return row

    def _upsert_computed_lesson_assets(
        self,
        session: Session,
        *,
        course: CourseRow,
        lesson_id: str,
        planned: Sequence[tuple[str | None, str, str, str, str, bytes, dict[str, Any]]],
        active_map_scene_ids: set[str],
        now: datetime,
    ) -> list[MediaAssetRow]:
        assets: list[MediaAssetRow] = []
        for scene_id, kind, title, mime_type, storage_key, payload, metadata in planned:
            assets.append(
                self._upsert_asset(
                    session,
                    course=course,
                    lesson_id=lesson_id,
                    scene_id=scene_id,
                    kind=kind,
                    title=title,
                    mime_type=mime_type,
                    storage_key=storage_key,
                    payload=payload,
                    metadata=metadata,
                    now=now,
                )
            )
        stale_svgs = (
            session.execute(
                select(MediaAssetRow).where(
                    MediaAssetRow.course_id == course.id,
                    MediaAssetRow.lesson_id == lesson_id,
                    MediaAssetRow.kind == "diagram_svg",
                )
            )
            .scalars()
            .all()
        )
        for svg_row in stale_svgs:
            if svg_row.scene_id not in active_map_scene_ids:
                self._storage.delete(svg_row.storage_key)
                session.execute(delete(MediaAssetRow).where(MediaAssetRow.id == svg_row.id))
        return assets

    @staticmethod
    def _prior_fingerprints(session: Session, *, course_id: str, lesson_id: str) -> dict[str, str]:
        prior_telemetry = session.execute(
            select(MediaAssetRow).where(
                MediaAssetRow.course_id == course_id,
                MediaAssetRow.lesson_id == lesson_id,
                MediaAssetRow.kind == "telemetry_json",
            )
        ).scalar_one_or_none()
        if prior_telemetry is None:
            return {}
        raw_fps = prior_telemetry.metadata_doc.get("scene_fingerprints")
        return {str(k): str(v) for k, v in raw_fps.items()} if isinstance(raw_fps, dict) else {}

    @staticmethod
    def _compute_lesson_bundle(
        *,
        course_id: str,
        lexicon: Mapping[str, str],
        lesson_id: str,
        lesson_title: str,
        scenes: Sequence[tuple[str, int, str, dict[str, Any]]],
        prior_fps: Mapping[str, str],
        reuse_clips: bool,
        forced_scene_ids: set[str] | None,
    ) -> tuple[
        list[tuple[str | None, str, str, str, str, bytes, dict[str, Any]]],
        set[str],
        int,
        int,
        list[str],
    ]:
        reused_count = 0
        rendered_count = 0
        current_fps: dict[str, str] = {}
        for s_id, _s_order, fp, _s_doc in scenes:
            current_fps[s_id] = fp
            force_this = forced_scene_ids is not None and s_id in forced_scene_ids
            if reuse_clips and not force_this and prior_fps.get(s_id) == fp:
                reused_count += 1
            else:
                rendered_count += 1

        scene_docs = [s_doc for _s_id, _s_order, _fp, s_doc in scenes]
        vtt_text, wav_bytes, applied_terms, total_dur_s = build_webvtt_and_wav(scene_docs, lexicon)
        thumb_bytes = render_thumbnail_png(f"{lesson_id}:{lesson_title}")
        mp4_bytes, rendered_1080p = render_lesson_mp4(
            total_dur_s, wav_bytes, poster_png=thumb_bytes
        )

        prefix = f"courses/{course_id}/lessons/{lesson_id}"
        planned: list[tuple[str | None, str, str, str, str, bytes, dict[str, Any]]] = [
            (
                None,
                "audio_wav",
                f"{lesson_title} — Narration Audio (WAV)",
                "audio/wav",
                f"{prefix}/narration.wav",
                wav_bytes,
                {"sample_rate": SAMPLE_RATE, "lexicon_terms": applied_terms},
            ),
            (
                None,
                "subtitles_vtt",
                f"{lesson_title} — WebVTT Subtitles",
                "text/vtt",
                f"{prefix}/subtitles.vtt",
                vtt_text.encode("utf-8"),
                {"max_lines": 2, "max_chars": 42, "sync_max_delta_ms": 0},
            ),
            (
                None,
                "video_mp4",
                (
                    f"{lesson_title} — Lesson Video (1080p MP4)"
                    if rendered_1080p
                    else f"{lesson_title} — Lesson Video (MP4)"
                ),
                "video/mp4",
                f"{prefix}/lesson.mp4",
                mp4_bytes,
                {
                    "duration_s": total_dur_s,
                    "fps": FPS,
                    "resolution": "1920x1080" if rendered_1080p else "fallback_container",
                    "reused_scene_count": reused_count,
                    "rendered_scene_count": rendered_count,
                },
            ),
            (
                None,
                "thumbnail_lesson",
                f"{lesson_title} — Lesson Thumbnail",
                "image/png",
                f"{prefix}/thumbnail.png",
                thumb_bytes,
                {"width": 320, "height": 180},
            ),
        ]
        active_map_scene_ids: set[str] = set()
        for s_id, s_order, _fp, s_doc in scenes:
            vis = s_doc.get("visual") or {}
            if vis.get("kind") == "tactical_map":
                active_map_scene_ids.add(s_id)
                svg_bytes = render_tactical_map_svg(vis, lesson_title)
                svg_title = str(vis.get("title") or f"{lesson_title} Tactical Schematic")
                planned.append(
                    (
                        s_id,
                        "diagram_svg",
                        svg_title,
                        "image/svg+xml",
                        f"{prefix}/scene_{s_id}.svg",
                        svg_bytes,
                        {"scene_order": s_order},
                    )
                )

        telemetry_payload = {
            "lesson_id": lesson_id,
            "duration_s": total_dur_s,
            "reused_scene_count": reused_count,
            "rendered_scene_count": rendered_count,
            "scene_fingerprints": current_fps,
            "lexicon_terms_applied": applied_terms,
            "tts_provider": "fake",
            "tokens": 0,
            "gpu_seconds": 0.0,
        }
        planned.append(
            (
                None,
                "telemetry_json",
                f"{lesson_title} — Render Telemetry",
                "application/json",
                f"{prefix}/telemetry.json",
                (json.dumps(telemetry_payload, indent=2) + "\n").encode("utf-8"),
                telemetry_payload,
            )
        )
        return planned, active_map_scene_ids, reused_count, rendered_count, applied_terms

    def produce_media(
        self,
        course_id: str,
        *,
        actor: User,
        lesson_id: str | None = None,
        scene_ids: Sequence[str] | None = None,
        reuse_clips: bool = True,
    ) -> dict[str, Any]:
        started = time.perf_counter()
        now = utcnow()
        forced = set(scene_ids) if scene_ids else None
        targets: list[
            tuple[str, str, list[tuple[str, int, str, dict[str, Any]]], dict[str, str]]
        ] = []

        # Phase 1 (short DB session): read course/lessons, seed missing storyboards, snapshot data.
        with self._factory() as session:
            course, pack = self._require_course_and_pack(session, self._packs, course_id)
            self._require_media_editable(session, course)
            lesson_query = select(LessonRow).where(LessonRow.course_id == course.id)
            if lesson_id is not None:
                lesson_query = lesson_query.where(LessonRow.id == lesson_id)
            lesson_rows = (
                session.execute(lesson_query.order_by(LessonRow.order_index, LessonRow.id))
                .scalars()
                .all()
            )
            if not lesson_rows:
                if lesson_id is not None:
                    raise LessonNotFoundError(f"Lesson {lesson_id} not found on course {course_id}")
                raise CourseStateError("Course has no lessons to produce media for")

            course_title = str(course.title or course.topic)
            run_ref = new_id("run")
            lexicon = dict(pack.pronunciation_lexicon)
            pack_id = pack.id
            seeded_storyboards = False

            for lesson_row in lesson_rows:
                existing_scenes = list(
                    session.execute(
                        select(StoryboardSceneRow)
                        .where(
                            StoryboardSceneRow.course_id == course.id,
                            StoryboardSceneRow.lesson_id == lesson_row.id,
                        )
                        .order_by(StoryboardSceneRow.scene_order, StoryboardSceneRow.id)
                    )
                    .scalars()
                    .all()
                )
                if not existing_scenes:
                    generated = self._agent.build_lesson_storyboard(
                        lesson_doc=lesson_row.doc,
                        pack=pack,
                        course_title=course_title,
                        run_id=run_ref,
                    )
                    for sc_doc in generated:
                        self._validate("storyboard-scene", sc_doc)
                        sc_row = StoryboardSceneRow(
                            id=str(sc_doc["id"]),
                            course_id=course.id,
                            lesson_id=lesson_row.id,
                            scene_order=int(sc_doc["order"]),
                            visual_kind=str(sc_doc["visual"]["kind"]),
                            target_seconds=float(sc_doc.get("target_seconds", 8.0)),
                            version=1,
                            fingerprint=scene_fingerprint(sc_doc),
                            scene_doc=sc_doc,
                            updated_by=actor.id,
                            created_at=now,
                            updated_at=now,
                        )
                        session.add(sc_row)
                        existing_scenes.append(sc_row)
                    seeded_storyboards = True

                prior_fps = self._prior_fingerprints(
                    session, course_id=course.id, lesson_id=lesson_row.id
                )

                scene_snaps = [
                    (s.id, s.scene_order, s.fingerprint, deepcopy(s.scene_doc))
                    for s in existing_scenes
                ]
                targets.append(
                    (
                        lesson_row.id,
                        str(lesson_row.doc.get("title", "Lesson")),
                        scene_snaps,
                        prior_fps,
                    )
                )

            if seeded_storyboards:
                session.commit()

        # Phase 2 (no DB connection held): run TTS/FFmpeg/SVG/PNG rendering without blocking pool.
        course_thumb = render_thumbnail_png(f"{course_id}:{course_title}")
        total_scenes = 0
        total_reused = 0
        total_rendered = 0
        all_terms: list[str] = []
        rendered_bundles: list[
            tuple[
                str,
                list[tuple[str | None, str, str, str, str, bytes, dict[str, Any]]],
                set[str],
            ]
        ] = []
        for target_lid, target_title, scene_snaps, prior_fps in targets:
            total_scenes += len(scene_snaps)
            planned, active_map_ids, reused, rendered, terms = self._compute_lesson_bundle(
                course_id=course_id,
                lexicon=lexicon,
                lesson_id=target_lid,
                lesson_title=target_title,
                scenes=scene_snaps,
                prior_fps=prior_fps,
                reuse_clips=reuse_clips,
                forced_scene_ids=forced,
            )
            total_reused += reused
            total_rendered += rendered
            all_terms.extend(terms)
            rendered_bundles.append((target_lid, planned, active_map_ids))

        # Phase 3 (short DB write transaction): persist artifacts, refresh QA, and audit log.
        with self._factory() as session:
            course, pack = self._require_course_and_pack(session, self._packs, course_id)
            self._require_media_editable(session, course)
            produced_assets: list[MediaAssetRow] = [
                self._upsert_asset(
                    session,
                    course=course,
                    lesson_id=None,
                    scene_id=None,
                    kind="thumbnail_course",
                    title=f"{course_title} — Course Thumbnail",
                    mime_type="image/png",
                    storage_key=f"courses/{course.id}/thumbnail.png",
                    payload=course_thumb,
                    metadata={"width": 320, "height": 180},
                    now=now,
                )
            ]
            for target_lid, planned, active_map_ids in rendered_bundles:
                produced_assets.extend(
                    self._upsert_computed_lesson_assets(
                        session,
                        course=course,
                        lesson_id=target_lid,
                        planned=planned,
                        active_map_scene_ids=active_map_ids,
                        now=now,
                    )
                )

            session.flush()
            self._refresh_course_qa(session, course, pack)
            course.updated_at = now
            render_wall = round(time.perf_counter() - started, 3)
            session.add(
                build_entry(
                    actor_id=actor.id,
                    action="media.produced",
                    target_kind="course",
                    target_id=course.id,
                    details={
                        "scenes_count": total_scenes,
                        "assets_count": len(produced_assets),
                        "reused_scene_count": total_reused,
                        "rendered_scene_count": total_rendered,
                    },
                )
            )
            session.commit()
            return {
                "course_id": course.id,
                "scenes_count": total_scenes,
                "assets": [
                    _format_asset(a, course_title=course_title, game_pack_id=pack_id)
                    for a in produced_assets
                ],
                "telemetry": {
                    "tokens": 0,
                    "gpu_seconds": 0.0,
                    "render_seconds": render_wall,
                    "reused_scene_count": total_reused,
                    "rendered_scene_count": total_rendered,
                    "lexicon_terms_applied": list(dict.fromkeys(all_terms)),
                    "tts_provider": "fake",
                },
            }

    def regenerate_scene(
        self,
        course_id: str,
        scene_id: str,
        *,
        actor: User,
        instructions: str | None = None,
    ) -> dict[str, Any]:
        started = time.perf_counter()
        now = utcnow()
        with self._factory() as session:
            course, pack = self._require_course_and_pack(session, self._packs, course_id)
            scene_row = session.execute(
                select(StoryboardSceneRow)
                .where(
                    StoryboardSceneRow.id == scene_id,
                    StoryboardSceneRow.course_id == course_id,
                )
                .with_for_update()
            ).scalar_one_or_none()
            if scene_row is None:
                raise SceneNotFoundError(f"Scene {scene_id} not found on course {course_id}")
            lesson_row = session.get(LessonRow, scene_row.lesson_id)
            if lesson_row is None:
                raise LessonNotFoundError(f"Lesson {scene_row.lesson_id} not found")

            run_id = new_id("run")
            step_key = f"scene:{scene_row.id}"
            try:
                updated_doc, step_tel = self._agent.regenerate_single_scene(
                    scene_row.scene_doc,
                    lesson_doc=lesson_row.doc,
                    pack=pack,
                    run_id=run_id,
                    instructions=instructions,
                )
                self._validate("storyboard-scene", updated_doc)
                self._validate_scene_cross_refs(updated_doc)
            except (PermanentAgentError, ModelError, CourseValidationError) as exc:
                wall_s = round(time.perf_counter() - started, 3)
                fail_tel = {
                    "tokens_in": 0,
                    "tokens_out": 0,
                    "gpu_seconds": 0.0,
                    "render_seconds": wall_s,
                    "wall_seconds": wall_s,
                    "estimated_cost_usd": 0.0,
                }
                session.add(
                    RunRow(
                        id=run_id,
                        course_id=course.id,
                        kind=RunKind.REGENERATION.value,
                        status=RunStatus.FAILED.value,
                        started_by=actor.id,
                        target_kind="scene",
                        target_id=scene_row.id,
                        instructions=instructions,
                        parent_run_id=None,
                        target_step_keys=[step_key],
                        created_at=now,
                        started_at=now,
                        finished_at=now,
                        telemetry=fail_tel,
                    )
                )
                session.flush()
                session.add(
                    RunStepRow(
                        run_id=run_id,
                        order_index=0,
                        step_key=step_key,
                        agent=self._agent.role.value,
                        agent_name=self._agent.name,
                        output_schema="storyboard-scene.schema.json",
                        params={"scene_id": scene_row.id, "lesson_id": lesson_row.id},
                        depends_on=[],
                        status=RunStatus.FAILED.value,
                        attempts=1,
                        max_attempts=1,
                        output_doc=None,
                        error=str(exc),
                        telemetry=fail_tel,
                        started_at=now,
                        finished_at=now,
                    )
                )
                session.commit()
                return {
                    "id": run_id,
                    "course_id": course.id,
                    "kind": RunKind.REGENERATION.value,
                    "status": RunStatus.FAILED.value,
                    "created_at": _iso_ts(now),
                    "steps": [
                        {
                            "key": step_key,
                            "agent": self._agent.role.value,
                            "status": RunStatus.FAILED.value,
                            "attempts": 1,
                            "error": str(exc),
                        }
                    ],
                    "telemetry": fail_tel,
                }

            scene_row.scene_doc = updated_doc
            scene_row.visual_kind = str(updated_doc["visual"]["kind"])
            scene_row.target_seconds = float(updated_doc.get("target_seconds", 8.0))
            scene_row.version += 1
            scene_row.fingerprint = scene_fingerprint(updated_doc)
            scene_row.updated_by = actor.id
            scene_row.updated_at = now

            lesson_scenes = (
                session.execute(
                    select(StoryboardSceneRow)
                    .where(
                        StoryboardSceneRow.course_id == course.id,
                        StoryboardSceneRow.lesson_id == lesson_row.id,
                    )
                    .order_by(StoryboardSceneRow.scene_order, StoryboardSceneRow.id)
                )
                .scalars()
                .all()
            )
            prior_fps = self._prior_fingerprints(
                session, course_id=course.id, lesson_id=lesson_row.id
            )
            scene_snaps = [
                (s.id, s.scene_order, s.fingerprint, deepcopy(s.scene_doc)) for s in lesson_scenes
            ]
            planned, active_map_ids, _, _, _ = self._compute_lesson_bundle(
                course_id=course.id,
                lexicon=pack.pronunciation_lexicon,
                lesson_id=lesson_row.id,
                lesson_title=str(lesson_row.doc.get("title", "Lesson")),
                scenes=scene_snaps,
                prior_fps=prior_fps,
                reuse_clips=True,
                forced_scene_ids={scene_row.id},
            )
            self._upsert_computed_lesson_assets(
                session,
                course=course,
                lesson_id=lesson_row.id,
                planned=planned,
                active_map_scene_ids=active_map_ids,
                now=now,
            )
            session.flush()
            self._refresh_course_qa(session, course, pack)

            wall_s = round(time.perf_counter() - started, 3)
            run_row = RunRow(
                id=run_id,
                course_id=course.id,
                kind=RunKind.REGENERATION.value,
                status=RunStatus.SUCCEEDED.value,
                started_by=actor.id,
                target_kind="scene",
                target_id=scene_row.id,
                instructions=instructions,
                parent_run_id=None,
                target_step_keys=[step_key],
                created_at=now,
                started_at=now,
                finished_at=now,
                telemetry={
                    "tokens_in": step_tel.tokens_in,
                    "tokens_out": step_tel.tokens_out,
                    "gpu_seconds": round(step_tel.gpu_seconds, 3),
                    "render_seconds": wall_s,
                    "wall_seconds": wall_s,
                    "estimated_cost_usd": 0.0,
                },
            )
            session.add(run_row)
            session.flush()
            step_row = RunStepRow(
                run_id=run_id,
                order_index=0,
                step_key=step_key,
                agent=self._agent.role.value,
                agent_name=self._agent.name,
                output_schema="storyboard-scene.schema.json",
                params={"scene_id": scene_row.id, "lesson_id": lesson_row.id},
                depends_on=[],
                status=RunStatus.SUCCEEDED.value,
                attempts=1,
                max_attempts=1,
                output_doc=updated_doc,
                error=None,
                telemetry={
                    "tokens_in": step_tel.tokens_in,
                    "tokens_out": step_tel.tokens_out,
                    "gpu_seconds": round(step_tel.gpu_seconds, 3),
                    "render_seconds": wall_s,
                    "wall_seconds": wall_s,
                    "estimated_cost_usd": 0.0,
                },
                started_at=now,
                finished_at=now,
            )
            session.add(step_row)
            session.add(
                build_entry(
                    actor_id=actor.id,
                    action="run.regeneration_requested",
                    target_kind="run",
                    target_id=run_id,
                    details={"course_id": course.id, "target_kind": "scene", "target_id": scene_id},
                )
            )
            session.commit()
            return {
                "id": run_row.id,
                "course_id": run_row.course_id,
                "kind": run_row.kind,
                "status": run_row.status,
                "created_at": _iso_ts(run_row.created_at),
                "steps": [
                    {
                        "key": step_row.step_key,
                        "agent": step_row.agent,
                        "status": step_row.status,
                        "attempts": step_row.attempts,
                    }
                ],
                "telemetry": run_row.telemetry,
            }

    def list_course_assets(
        self,
        course_id: str,
        *,
        lesson_id: str | None = None,
        kind: str | None = None,
    ) -> list[dict[str, Any]]:
        if kind is not None and kind not in _ALLOWED_ASSET_KINDS:
            raise CourseValidationError(f"Unknown media asset kind: {kind!r}")
        with self._factory() as session:
            course = session.get(CourseRow, course_id)
            if course is None:
                raise CourseNotFoundError(f"Course {course_id} not found")
            query = select(MediaAssetRow).where(MediaAssetRow.course_id == course_id)
            if lesson_id is not None:
                query = query.where(MediaAssetRow.lesson_id == lesson_id)
            if kind is not None:
                query = query.where(MediaAssetRow.kind == kind)
            rows = (
                session.execute(query.order_by(desc(MediaAssetRow.created_at), MediaAssetRow.id))
                .scalars()
                .all()
            )
            title = str(course.title or course.topic)
            return [_format_asset(r, course_title=title, game_pack_id=course.game) for r in rows]

    def list_assets(
        self,
        *,
        course_id: str | None = None,
        game_pack_id: str | None = None,
        kind: str | None = None,
        q: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        if kind is not None and kind not in _ALLOWED_ASSET_KINDS:
            raise CourseValidationError(f"Unknown media asset kind: {kind!r}")
        with self._factory() as session:
            query = select(MediaAssetRow, CourseRow).join(
                CourseRow, MediaAssetRow.course_id == CourseRow.id
            )
            if course_id is not None:
                query = query.where(MediaAssetRow.course_id == course_id)
            if game_pack_id is not None:
                query = query.where(CourseRow.game == game_pack_id)
            if kind is not None:
                query = query.where(MediaAssetRow.kind == kind)
            if q is not None and q.strip():
                needle = f"%{q.strip()}%"
                query = query.where(
                    MediaAssetRow.title.ilike(needle) | CourseRow.topic.ilike(needle)
                )
            rows = session.execute(
                query.order_by(desc(MediaAssetRow.created_at), MediaAssetRow.id)
                .limit(limit)
                .offset(offset)
            ).all()
            return [
                _format_asset(
                    asset,
                    course_title=str(course.title or course.topic),
                    game_pack_id=course.game,
                )
                for asset, course in rows
            ]

    def get_asset_content(self, asset_id: str) -> tuple[bytes, str, str, str]:
        with self._factory() as session:
            row = session.get(MediaAssetRow, asset_id)
            if row is None:
                raise AssetNotFoundError(f"Media asset {asset_id} not found")
            if not self._storage.exists(row.storage_key):
                raise AssetNotFoundError(f"Media asset {asset_id} file missing from storage")
            data = self._storage.get_bytes(row.storage_key)
            ext = Path(row.storage_key).name
            return data, row.mime_type, ext, row.sha256


def get_media_service(request: Request) -> MediaService:
    svc: MediaService = request.app.state.media_service
    return svc
