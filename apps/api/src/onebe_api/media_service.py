"""Phase 5 media production service: storyboards, SVGs, PNG thumbnails, TTS WAV, WebVTT, MP4."""

from __future__ import annotations

import hashlib
import html
import json
import math
import shutil
import subprocess
import tempfile
import time
from collections.abc import Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastapi import Request
from sqlalchemy import delete, desc, select
from sqlalchemy.orm import Session, sessionmaker

from onebe_api.agents import MediaProductionAgent, evaluate_qa_report
from onebe_api.agents.media_agent import _safe_short, split_into_sentences
from onebe_api.audio_mixing import (
    AudioMixingError,
    AudioMixOptions,
    master_lesson_audio,
    verify_narration_wav,
)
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
from onebe_api.motion_engine import TimelineSlideInput, build_animated_scene_frames
from onebe_api.scene_renderer import (
    MotionState,
    compose_scene_frame,
    render_branded_thumbnail,
    render_scene_base,
)
from onebe_api.schemas import ContractValidationError, validate_document
from onebe_api.security import User
from onebe_api.storage import ObjectStorage
from onebe_api.tts import (
    DEFAULT_VOICE_ID,
    FakeTtsProvider,
    KokoroOnnxTtsProvider,
    PiperTtsProvider,
    TtsProvider,
    TtsSynthesisError,
    apply_game_lexicon,
    list_approved_voices,
    pcm16_to_wav_bytes,
    resolve_voice_profile,
)
from onebe_api.video_qa import aggregate_video_quality_reports, evaluate_video_quality
from onebe_api.visual_styles import (
    DEFAULT_EXPORT_PROFILE_ID,
    DEFAULT_VISUAL_STYLE_ID,
    EXPORT_PROFILE_MAP,
    ExportProfile,
    VisualStyleSpec,
    extract_lesson_text_summary,
    get_visual_catalog,
    resolve_export_profile,
    resolve_visual_style,
)


class MediaGenerationError(RuntimeError):
    """Raised when mandatory media, TTS, audio mixing, or video assembly fails."""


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


@dataclass(frozen=True, slots=True)
class TimedSlide:
    """One caption/visual frame window synchronized with narration audio."""

    scene_doc: Mapping[str, Any]
    scene_index: int
    caption_text: str | None
    duration_s: float
    progress: float


@dataclass(frozen=True, slots=True)
class NarrationBuildResult:
    """Complete synthesized narration track, synchronized WebVTT cues, and visual timeline."""

    vtt_text: str
    wav_bytes: bytes | None
    applied_terms: list[str]
    total_duration_s: float
    timeline: list[TimedSlide]
    speech_engine: str
    tts_provider: str
    voice: str
    speech_windows: list[tuple[float, float]]
    chunks_synthesized: int


def build_webvtt_and_wav(
    scenes: Sequence[Mapping[str, Any]],
    lexicon: Mapping[str, str],
    *,
    tts_provider: TtsProvider | None = None,
    audio_options: AudioMixOptions | None = None,
) -> NarrationBuildResult:
    """Synthesize sentence-level 48 kHz WAV narration + real-timed WebVTT + synced timeline.

    - Synthesizes each sentence individually via the configured ``TtsProvider`` so every subtitle
      cue starts when speech begins and ends when speech finishes (never relying on text-length
      estimation alone).
    - Never silently falls back to placeholder sine-wave audio or background music when narration
      is enabled; propagates ``TtsSynthesisError`` cleanly.
    """
    opts = audio_options or AudioMixOptions()
    provider: TtsProvider = tts_provider or FakeTtsProvider()
    voice_id = resolve_voice_profile(opts.voice).id

    pcm_chunks: list[bytes] = []
    cue_blocks: list[str] = ["WEBVTT", ""]
    applied_terms: list[str] = []
    raw_windows: list[tuple[Mapping[str, Any], int, str | None, float]] = []
    speech_windows: list[tuple[float, float]] = []
    cursor_s = 0.0
    chunks_synthesized = 0

    for scene_idx, scene in enumerate(scenes, start=1):
        scene_start = cursor_s
        narration = scene.get("narration") or {}
        segments = narration.get("segments") or []
        for seg in segments:
            display_text = " ".join(str(seg.get("text") or "").split()).strip()
            pause_ms = int(seg.get("pause_after_ms", 250))
            if not display_text:
                continue

            sentences = split_into_sentences(display_text) or [display_text]
            for s_idx, sentence in enumerate(sentences):
                is_last_sentence = s_idx == len(sentences) - 1
                _, terms = apply_game_lexicon(sentence, lexicon, style=provider.lexicon_style)
                applied_terms.extend(terms)

                if opts.narration_enabled:
                    synth = provider.synthesize_text(
                        sentence,
                        voice=voice_id,
                        speed=opts.speed,
                        lexicon=lexicon,
                    )
                    seg_pcm = synth.pcm_bytes
                    seg_dur = (len(seg_pcm) // 2) / float(SAMPLE_RATE)
                    if not seg_pcm or seg_dur <= 0.0:
                        raise TtsSynthesisError(
                            f"TTS provider {provider.name!r} returned empty audio for scene "
                            f"{scene_idx}"
                        )
                    pcm_chunks.append(seg_pcm)
                    chunks_synthesized += synth.chunks_count
                else:
                    # Narration explicitly disabled: pace captions for silent/music video.
                    words = max(1, len(sentence.split()))
                    seg_dur = round(max(1.2, (words / 2.6) / max(0.75, opts.speed)), 3)

                seg_start = cursor_s
                seg_end = seg_start + seg_dur
                if opts.narration_enabled:
                    speech_windows.append((seg_start, seg_end))

                chunks = split_vtt_chunks(sentence, max_lines=2, max_chars=42)
                total_w = sum(max(1, len(c)) for c in chunks)
                cue_cursor = seg_start
                for idx, chunk in enumerate(chunks):
                    weight = max(1, len(chunk)) / max(1, total_w)
                    cue_end = seg_end if idx == len(chunks) - 1 else cue_cursor + seg_dur * weight
                    escaped = html.escape(chunk, quote=False)
                    cue_blocks.append(f"{_vtt_timestamp(cue_cursor)} --> {_vtt_timestamp(cue_end)}")
                    cue_blocks.append(escaped)
                    cue_blocks.append("")
                    raw_windows.append((scene, scene_idx, chunk, max(0.0, cue_end - cue_cursor)))
                    cue_cursor = cue_end

                gap_ms = pause_ms if is_last_sentence else 160
                pause_samples = round((max(0, gap_ms) / 1000.0) * SAMPLE_RATE)
                if pause_samples > 0:
                    if opts.narration_enabled:
                        pcm_chunks.append(b"\x00\x00" * pause_samples)
                    raw_windows.append((scene, scene_idx, None, pause_samples / SAMPLE_RATE))
                cursor_s = seg_end + (pause_samples / SAMPLE_RATE)

        elapsed_s = cursor_s - scene_start
        desired_s = max(elapsed_s, float(scene.get("target_seconds") or 0.0), 3.0)
        snapped_s = math.ceil(desired_s * FPS) / FPS
        pad_samples = max(0, round((snapped_s - elapsed_s) * SAMPLE_RATE))
        if pad_samples > 0:
            if opts.narration_enabled:
                pcm_chunks.append(b"\x00\x00" * pad_samples)
            raw_windows.append((scene, scene_idx, None, pad_samples / SAMPLE_RATE))
        elif elapsed_s == 0.0:
            fallback_samples = round(snapped_s * SAMPLE_RATE)
            if opts.narration_enabled:
                pcm_chunks.append(b"\x00\x00" * fallback_samples)
            raw_windows.append((scene, scene_idx, None, fallback_samples / SAMPLE_RATE))
        cursor_s = scene_start + elapsed_s + (pad_samples / SAMPLE_RATE)

    wav_bytes: bytes | None = None
    if opts.narration_enabled:
        if not pcm_chunks:
            raise TtsSynthesisError("Lesson storyboard produced zero speakable narration audio")
        wav_bytes = pcm16_to_wav_bytes(b"".join(pcm_chunks), sample_rate=SAMPLE_RATE, channels=1)

    vtt_text = "\n".join(cue_blocks).rstrip() + "\n"

    total_dur = max(0.1, cursor_s)
    timeline: list[TimedSlide] = []
    acc = 0.0
    for sc, s_idx, cap, dur in raw_windows:
        if dur < 1.0 / FPS and timeline:
            prev = timeline[-1]
            timeline[-1] = TimedSlide(
                scene_doc=prev.scene_doc,
                scene_index=prev.scene_index,
                caption_text=prev.caption_text,
                duration_s=prev.duration_s + dur,
                progress=min(1.0, (acc + dur) / total_dur),
            )
        else:
            timeline.append(
                TimedSlide(
                    scene_doc=sc,
                    scene_index=s_idx,
                    caption_text=cap,
                    duration_s=max(1.0 / FPS, dur),
                    progress=min(1.0, (acc + dur) / total_dur),
                )
            )
        acc += dur

    engine_label = f"{provider.name}-onnx" if provider.name == "kokoro" else provider.name
    if not opts.narration_enabled:
        engine_label = "disabled"
    return NarrationBuildResult(
        vtt_text=vtt_text,
        wav_bytes=wav_bytes,
        applied_terms=list(dict.fromkeys(applied_terms)),
        total_duration_s=round(cursor_s, 3),
        timeline=timeline,
        speech_engine=engine_label,
        tts_provider=provider.name,
        voice=voice_id,
        speech_windows=speech_windows,
        chunks_synthesized=chunks_synthesized,
    )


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


def render_thumbnail_png(
    title: str,
    *,
    subtitle: str | None = None,
    kicker: str = "ONEBE",
    width: int = 1280,
    height: int = 720,
    style: VisualStyleSpec | None = None,
) -> bytes:
    """Render a branded 16:9 PNG thumbnail matching the resolved subject visual treatment."""
    return render_branded_thumbnail(
        title, subtitle=subtitle, kicker=kicker, width=width, height=height, style=style
    )


def render_lesson_mp4(
    duration_s: float,
    wav_bytes: bytes,
    *,
    scene_frames: Sequence[tuple[bytes, float]] | None = None,
    poster_png: bytes | None = None,
    vtt_text: str | None = None,
    already_mastered: bool = False,
    export_profile: ExportProfile | None = None,
) -> tuple[bytes, bool]:
    """Assemble a configurable H.264/AAC (48 kHz stereo) MP4 with animated frames and subtitles."""
    prof = export_profile or EXPORT_PROFILE_MAP[DEFAULT_EXPORT_PROFILE_ID]
    target_fps = prof.fps
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return _MINIMAL_MP4_BYTES, False
    with tempfile.TemporaryDirectory(prefix="onebe-mp4-") as tmp:
        tmp_dir = Path(tmp)
        wav_path = tmp_dir / "narration.wav"
        mp4_path = tmp_dir / "lesson.mp4"
        wav_path.write_bytes(wav_bytes)
        if scene_frames:
            concat_lines = ["ffconcat version 1.0"]
            last_path: Path | None = None
            for idx, (frame_bytes, frame_dur) in enumerate(scene_frames):
                frame_path = tmp_dir / f"frame_{idx:04d}.png"
                frame_path.write_bytes(frame_bytes)
                safe_path = frame_path.as_posix().replace("'", "'\\''")
                concat_lines.append(f"file '{safe_path}'")
                concat_lines.append(f"duration {max(1.0 / target_fps, frame_dur):.6f}")
                last_path = frame_path
            if last_path is not None:
                safe_last = last_path.as_posix().replace("'", "'\\''")
                concat_lines.append(f"file '{safe_last}'")
            concat_path = tmp_dir / "frames.ffconcat"
            concat_path.write_text("\n".join(concat_lines) + "\n", encoding="utf-8")
            video_inputs = ["-f", "concat", "-safe", "0", "-i", str(concat_path)]
            video_filter = [
                "-vf",
                (
                    f"scale={prof.width}:{prof.height}:flags=lanczos,"
                    "format=yuv420p,"
                    "setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv,"
                    f"fps={target_fps}"
                ),
            ]
            # Bounded concat + finite WAV: do not pass -shortest or subtitles.vtt truncates
            # trailing scene padding after the final spoken caption cue.
            duration_args = ["-t", f"{max(1.0 / target_fps, duration_s):.3f}"]
        elif poster_png:
            poster_path = tmp_dir / "poster.png"
            poster_path.write_bytes(poster_png)
            video_inputs = ["-loop", "1", "-framerate", str(target_fps), "-i", str(poster_path)]
            video_filter = [
                "-vf",
                (
                    f"scale={prof.width}:{prof.height}:flags=lanczos,format=yuv420p,"
                    "setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv,"
                    f"fps={target_fps}"
                ),
            ]
            duration_args = ["-shortest"]
        else:
            video_inputs = [
                "-f",
                "lavfi",
                "-i",
                (
                    f"color=c=#F2F5F4:s={prof.width}x{prof.height}:"
                    f"r={target_fps}:d={max(1.0, duration_s):.3f}"
                ),
            ]
            video_filter = ["-pix_fmt", "yuv420p"]
            duration_args = ["-t", f"{max(1.0, duration_s):.3f}"]

        has_cues = bool(vtt_text and "-->" in vtt_text)
        extra_inputs: list[str] = []
        map_args = ["-map", "0:v:0", "-map", "1:a:0"]
        sub_args: list[str] = []
        if has_cues and vtt_text is not None:
            vtt_path = tmp_dir / "subtitles.vtt"
            vtt_path.write_text(vtt_text, encoding="utf-8")
            extra_inputs = ["-i", str(vtt_path)]
            map_args.extend(["-map", "2:s:0"])
            sub_args = ["-c:s", "mov_text", "-metadata:s:s:0", "language=eng"]

        audio_filter = (
            f"aresample={prof.sample_rate},apad"
            if already_mastered
            else f"loudnorm=I=-16:TP=-1.5:LRA=11,aresample={prof.sample_rate},apad"
        )

        cmd = [
            ffmpeg,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            *video_inputs,
            "-i",
            str(wav_path),
            *extra_inputs,
            *map_args,
            *video_filter,
            "-c:v",
            prof.video_codec,
            "-profile:v",
            "high",
            "-preset",
            "ultrafast",
            "-tune",
            "stillimage",
            "-crf",
            str(prof.crf),
            "-g",
            str(target_fps * 5),
            "-x264-params",
            "scenecut=0:bframes=0:ref=1:rc-lookahead=0:threads=2",
            "-color_primaries",
            "bt709",
            "-color_trc",
            "bt709",
            "-colorspace",
            "bt709",
            "-af",
            audio_filter,
            "-c:a",
            prof.audio_codec,
            "-ar",
            str(prof.sample_rate),
            "-ac",
            str(prof.channels),
            "-b:a",
            prof.audio_bitrate,
            *sub_args,
            *duration_args,
            "-movflags",
            "+faststart",
            str(mp4_path),
        ]
        try:
            res = subprocess.run(  # noqa: S603
                cmd, capture_output=True, text=True, timeout=300, check=False
            )
        except (subprocess.TimeoutExpired, OSError) as exc:
            raise MediaGenerationError(f"FFmpeg MP4 assembly failed: {exc}") from exc
        if res.returncode != 0 or not mp4_path.is_file() or mp4_path.stat().st_size == 0:
            raise MediaGenerationError(
                f"FFmpeg MP4 assembly exited {res.returncode}: {res.stderr[-1000:]}"
            )
        return mp4_path.read_bytes(), True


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
        tts_provider: TtsProvider | None = None,
        default_voice: str = DEFAULT_VOICE_ID,
    ) -> None:
        self._factory = session_factory
        self._packs = game_packs
        self._storage = storage
        self._schemas_dir = schemas_dir
        self._agent = media_agent
        self._tts: TtsProvider = tts_provider or FakeTtsProvider()
        self._default_voice = resolve_voice_profile(default_voice).id

    def get_voice_catalog(self) -> dict[str, Any]:
        """Return active TTS provider status and approved voice options for the UI."""
        ready = (
            self._tts.is_ready
            if isinstance(self._tts, (KokoroOnnxTtsProvider, PiperTtsProvider))
            else True
        )
        return {
            "provider": self._tts.name,
            "default_voice": self._default_voice,
            "ready": ready,
            "voices": list_approved_voices(),
        }

    def get_visual_catalog(self) -> dict[str, Any]:
        """Return backend-supported subject visual styles and technical export profiles."""
        return get_visual_catalog()

    def render_scene_preview(
        self,
        course_id: str,
        scene_id: str,
        *,
        visual_style: str = "auto",
        export_profile: str = DEFAULT_EXPORT_PROFILE_ID,
    ) -> tuple[bytes, str, str]:
        """Render a live PNG preview of one storyboard scene in the selected style & format."""
        try:
            profile = resolve_export_profile(export_profile)
        except ValueError as exc:
            raise CourseValidationError(str(exc)) from exc

        with self._factory() as session:
            course, pack = self._require_course_and_pack(session, self._packs, course_id)
            scene_row = session.execute(
                select(StoryboardSceneRow).where(
                    StoryboardSceneRow.id == scene_id,
                    StoryboardSceneRow.course_id == course.id,
                )
            ).scalar_one_or_none()
            if scene_row is None:
                raise SceneNotFoundError(f"Scene {scene_id} not found on course {course_id}")
            lesson_row = session.get(LessonRow, scene_row.lesson_id)
            lesson_doc = deepcopy(lesson_row.doc) if lesson_row is not None else {}
            lesson_title = str(lesson_doc.get("title") or "Lesson")
            course_title = str(course.title or course.topic)
            total_scenes = len(
                session.scalars(
                    select(StoryboardSceneRow.id).where(
                        StoryboardSceneRow.course_id == course.id,
                        StoryboardSceneRow.lesson_id == scene_row.lesson_id,
                    )
                ).all()
            )
            scene_doc = deepcopy(scene_row.scene_doc)
            scene_order = scene_row.scene_order
            pack_name = pack.name

        try:
            style, _ = resolve_visual_style(
                visual_style,
                course_title=course_title,
                lesson_title=lesson_title,
                lesson_text=extract_lesson_text_summary(lesson_doc),
                domain_hint=pack_name,
            )
        except ValueError as exc:
            raise CourseValidationError(str(exc)) from exc

        preview_profile = (
            EXPORT_PROFILE_MAP["web_fast_720p"]
            if profile.orientation == "landscape" and profile.width > 1280
            else profile
        )
        segs = (scene_doc.get("narration") or {}).get("segments") or []
        sample_caption = _safe_short(str(segs[0].get("text") or ""), 96, "") if segs else None
        base = render_scene_base(
            scene_doc,
            lesson_title=lesson_title,
            course_title=course_title,
            scene_index=scene_order,
            total_scenes=max(1, total_scenes),
            style=style,
            profile=preview_profile,
            motion=MotionState(entrance=1.0, route_progress=1.0, pulse_phase=0.25),
        )
        png = compose_scene_frame(
            base,
            caption_text=sample_caption,
            progress=scene_order / float(max(1, total_scenes)),
            style=style,
        )
        return png, style.id, profile.id

    def preview_narration(
        self,
        course_id: str,
        *,
        lesson_id: str | None = None,
        scene_id: str | None = None,
        text: str | None = None,
        voice: str | None = None,
        speed: float = 1.0,
    ) -> tuple[bytes, float, str, str]:
        """Synthesize a short voiceover preview WAV before full MP4 generation."""
        try:
            resolved_voice = resolve_voice_profile(voice or self._default_voice).id
        except ValueError as exc:
            raise CourseValidationError(str(exc)) from exc

        with self._factory() as session:
            course, pack = self._require_course_and_pack(session, self._packs, course_id)
            lexicon = dict(pack.pronunciation_lexicon)
            sample_text = (text or "").strip()
            if not sample_text and scene_id is not None:
                scene_row = session.execute(
                    select(StoryboardSceneRow).where(
                        StoryboardSceneRow.id == scene_id,
                        StoryboardSceneRow.course_id == course.id,
                    )
                ).scalar_one_or_none()
                if scene_row is None:
                    raise SceneNotFoundError(f"Scene {scene_id} not found on course {course_id}")
                segs = (scene_row.scene_doc.get("narration") or {}).get("segments") or []
                sample_text = " ".join(
                    str(s.get("text") or "").strip() for s in segs if s.get("text")
                )
            if not sample_text and lesson_id is not None:
                lesson_row = session.execute(
                    select(LessonRow).where(
                        LessonRow.id == lesson_id,
                        LessonRow.course_id == course.id,
                    )
                ).scalar_one_or_none()
                if lesson_row is None:
                    raise LessonNotFoundError(f"Lesson {lesson_id} not found on course {course_id}")
                explanation = str(lesson_row.doc.get("explanation") or "").strip()
                sents = split_into_sentences(explanation)
                fallback_title = str(lesson_row.doc.get("title") or "")
                sample_text = " ".join(sents[:2]) if sents else fallback_title
            if not sample_text:
                sample_text = (
                    f"Welcome to {course.title or course.topic} in {pack.name}. "
                    "This is a narration voice preview."
                )

        # Cap preview to ~600 chars so preview stays responsive (~1-3s on CPU).
        preview_excerpt = sample_text[:600].strip()
        synth = self._tts.synthesize_text(
            preview_excerpt,
            voice=resolved_voice,
            speed=speed,
            lexicon=lexicon,
        )
        wav_bytes = pcm16_to_wav_bytes(synth.pcm_bytes, sample_rate=synth.sample_rate, channels=1)
        verification = verify_narration_wav(
            wav_bytes,
            expected_sample_rate=SAMPLE_RATE,
            require_real_speech=self._tts.name != "fake",
        )
        if not verification.passed:
            raise TtsSynthesisError(
                "Narration preview failed audio verification: " + "; ".join(verification.errors)
            )
        return wav_bytes, synth.duration_s, synth.provider, synth.voice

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
        course_title: str = "",
        lexicon: Mapping[str, str],
        lesson_id: str,
        lesson_title: str,
        scenes: Sequence[tuple[str, int, str, dict[str, Any]]],
        prior_fps: Mapping[str, str],
        reuse_clips: bool,
        forced_scene_ids: set[str] | None,
        tts_provider: TtsProvider | None = None,
        audio_options: AudioMixOptions | None = None,
        visual_style: VisualStyleSpec | None = None,
        visual_style_auto_detected: bool = True,
        export_profile: ExportProfile | None = None,
        lesson_doc: Mapping[str, Any] | None = None,
        domain_hint: str = "",
    ) -> tuple[
        list[tuple[str | None, str, str, str, str, bytes, dict[str, Any]]],
        set[str],
        int,
        int,
        list[str],
        dict[str, Any],
    ]:
        opts = audio_options or AudioMixOptions()
        provider: TtsProvider = tts_provider or FakeTtsProvider()
        prof = export_profile or EXPORT_PROFILE_MAP[DEFAULT_EXPORT_PROFILE_ID]
        if visual_style is None:
            style, style_cls = resolve_visual_style(
                "auto",
                course_title=course_title,
                lesson_title=lesson_title,
                lesson_text=extract_lesson_text_summary(lesson_doc),
                domain_hint=domain_hint,
            )
            style_auto = style_cls.auto_detected
        else:
            style = visual_style
            style_auto = visual_style_auto_detected

        reused_count = 0
        rendered_count = 0
        current_fps: dict[str, str] = {}
        is_default_render = (
            style.id == DEFAULT_VISUAL_STYLE_ID and prof.id == DEFAULT_EXPORT_PROFILE_ID
        )
        for s_id, _s_order, fp, _s_doc in scenes:
            composite_fp = f"{fp}:{style.id}:{prof.id}"
            current_fps[s_id] = composite_fp
            force_this = forced_scene_ids is not None and s_id in forced_scene_ids
            prior_val = prior_fps.get(s_id)
            matched = prior_val == composite_fp or (is_default_render and prior_val == fp)
            if reuse_clips and not force_this and matched:
                reused_count += 1
            else:
                rendered_count += 1

        scene_docs = [s_doc for _s_id, _s_order, _fp, s_doc in scenes]
        narration_res = build_webvtt_and_wav(
            scene_docs,
            lexicon,
            tts_provider=provider,
            audio_options=opts,
        )
        vtt_text = narration_res.vtt_text
        raw_narration_wav = narration_res.wav_bytes
        applied_terms = narration_res.applied_terms
        total_dur_s = narration_res.total_duration_s
        timeline = narration_res.timeline
        speech_engine = narration_res.speech_engine

        audio_verification_meta: dict[str, Any] = {"checked": False}
        if opts.narration_enabled:
            if not raw_narration_wav:
                raise TtsSynthesisError("Narration audio was not generated")
            wav_check = verify_narration_wav(
                raw_narration_wav,
                expected_sample_rate=SAMPLE_RATE,
                require_real_speech=provider.name != "fake",
            )
            if not wav_check.passed:
                raise TtsSynthesisError(
                    "Generated narration failed automated audio verification: "
                    + "; ".join(wav_check.errors)
                )
            audio_verification_meta = {
                "checked": True,
                "passed": wav_check.passed,
                "duration_s": wav_check.duration_s,
                "rms_dbfs": wav_check.rms_dbfs,
                "peak_dbfs": wav_check.peak_dbfs,
                "active_speech_ratio": wav_check.active_speech_ratio,
                "looks_like_speech": wav_check.looks_like_speech,
            }

        try:
            master_wav, mix_meta = master_lesson_audio(
                raw_narration_wav,
                duration_s=total_dur_s,
                options=opts,
            )
        except AudioMixingError as exc:
            raise MediaGenerationError(str(exc)) from exc

        first_vis = scene_docs[0].get("visual") or {} if scene_docs else {}
        thumb_subtitle = str(first_vis.get("subtitle") or "") or None
        thumb_bytes = render_thumbnail_png(
            lesson_title,
            subtitle=thumb_subtitle,
            kicker=course_title or "ONEBE",
            width=1280,
            height=720,
            style=style,
        )
        total_scene_count = len(scene_docs)
        motion_inputs = [
            TimelineSlideInput(
                scene_index=slide.scene_index,
                scene_doc=slide.scene_doc,
                caption_text=slide.caption_text,
                duration_s=slide.duration_s,
                progress=slide.progress,
            )
            for slide in timeline
        ]
        motion_res = build_animated_scene_frames(
            motion_inputs,
            lesson_title=lesson_title,
            course_title=course_title,
            total_scenes=total_scene_count,
            style=style,
            profile=prof,
            fast_mode=(provider.name == "fake"),
        )
        mp4_bytes, rendered_video = render_lesson_mp4(
            total_dur_s,
            master_wav,
            scene_frames=motion_res.frames,
            poster_png=thumb_bytes,
            vtt_text=vtt_text,
            already_mastered=bool(mix_meta.get("mixed_with_ffmpeg")),
            export_profile=prof,
        )
        quality_report = evaluate_video_quality(
            mp4_bytes=mp4_bytes,
            mp4_rendered_by_ffmpeg=rendered_video,
            narration_wav=raw_narration_wav,
            vtt_text=vtt_text,
            scenes=scene_docs,
            speech_windows=narration_res.speech_windows,
            audio_options=opts,
            visual_style=style,
            export_profile=prof,
            layout_reports=motion_res.layout_reports,
            transition_count=motion_res.transition_count,
            animated_keyframe_count=motion_res.animated_keyframe_count,
            lesson_doc=lesson_doc,
            require_real_speech=provider.name != "fake",
        )
        resolution_str = f"{prof.width}x{prof.height}" if rendered_video else "fallback_container"

        prefix = f"courses/{course_id}/lessons/{lesson_id}"
        audio_asset_bytes = raw_narration_wav if raw_narration_wav is not None else master_wav
        planned: list[tuple[str | None, str, str, str, str, bytes, dict[str, Any]]] = [
            (
                None,
                "audio_wav",
                f"{lesson_title} — Narration Audio (WAV)",
                "audio/wav",
                f"{prefix}/narration.wav",
                audio_asset_bytes,
                {
                    "sample_rate": SAMPLE_RATE,
                    "speech_engine": speech_engine,
                    "tts_provider": narration_res.tts_provider,
                    "voice": narration_res.voice,
                    "speed": opts.speed,
                    "narration_enabled": opts.narration_enabled,
                    "lexicon_terms": applied_terms,
                    "audio_verification": audio_verification_meta,
                },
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
                    f"{lesson_title} — Lesson Video ({prof.name})"
                    if rendered_video
                    else f"{lesson_title} — Lesson Video (MP4)"
                ),
                "video/mp4",
                f"{prefix}/lesson.mp4",
                mp4_bytes,
                {
                    "duration_s": total_dur_s,
                    "fps": prof.fps,
                    "resolution": resolution_str,
                    "export_profile": prof.id,
                    "visual_style": style.id,
                    "visual_style_auto_detected": style_auto,
                    "transition_count": motion_res.transition_count,
                    "animated_keyframe_count": motion_res.animated_keyframe_count,
                    "speech_engine": speech_engine,
                    "tts_provider": narration_res.tts_provider,
                    "voice": narration_res.voice,
                    "speed": opts.speed,
                    "narration_enabled": opts.narration_enabled,
                    "narration_volume": opts.narration_volume,
                    "music_enabled": opts.music_enabled,
                    "music_volume": opts.music_volume if opts.music_enabled else 0.0,
                    "ducking_applied": bool(mix_meta.get("ducking_applied")),
                    "reused_scene_count": reused_count,
                    "rendered_scene_count": rendered_count,
                    "technical_qa_status": quality_report["technical_status"],
                },
            ),
            (
                None,
                "thumbnail_lesson",
                f"{lesson_title} — Lesson Thumbnail",
                "image/png",
                f"{prefix}/thumbnail.png",
                thumb_bytes,
                {"width": 1280, "height": 720, "visual_style": style.id},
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
            "speech_engine": speech_engine,
            "tts_provider": narration_res.tts_provider,
            "voice": narration_res.voice,
            "speed": opts.speed,
            "narration_enabled": opts.narration_enabled,
            "narration_volume": opts.narration_volume,
            "music_enabled": opts.music_enabled,
            "music_volume": opts.music_volume,
            "ducking_applied": bool(mix_meta.get("ducking_applied")),
            "visual_style": style.id,
            "visual_style_auto_detected": style_auto,
            "export_profile": prof.id,
            "resolution": resolution_str,
            "transition_count": motion_res.transition_count,
            "animated_keyframe_count": motion_res.animated_keyframe_count,
            "chunks_synthesized": narration_res.chunks_synthesized,
            "audio_verification": audio_verification_meta,
            "quality_report": quality_report,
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
        return (
            planned,
            active_map_scene_ids,
            reused_count,
            rendered_count,
            applied_terms,
            telemetry_payload,
        )

    def produce_media(
        self,
        course_id: str,
        *,
        actor: User,
        lesson_id: str | None = None,
        scene_ids: Sequence[str] | None = None,
        reuse_clips: bool = True,
        audio_options: AudioMixOptions | None = None,
        visual_style: str = "auto",
        export_profile: str = DEFAULT_EXPORT_PROFILE_ID,
    ) -> dict[str, Any]:
        started = time.perf_counter()
        now = utcnow()
        forced = set(scene_ids) if scene_ids else None
        raw_opts = audio_options or AudioMixOptions(voice=self._default_voice)
        try:
            resolved_voice = resolve_voice_profile(raw_opts.voice).id
            resolved_profile = resolve_export_profile(export_profile)
            if visual_style.strip().lower() not in {"", "auto"}:
                resolve_visual_style(visual_style)
        except ValueError as exc:
            raise CourseValidationError(str(exc)) from exc
        opts = AudioMixOptions(
            narration_enabled=raw_opts.narration_enabled,
            voice=resolved_voice,
            speed=raw_opts.speed,
            narration_volume=raw_opts.narration_volume,
            music_enabled=raw_opts.music_enabled,
            music_volume=raw_opts.music_volume,
        )
        targets: list[
            tuple[
                str,
                str,
                dict[str, Any],
                list[tuple[str, int, str, dict[str, Any]]],
                dict[str, str],
            ]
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
            pack_name = pack.name
            pack_patch = pack.patch_version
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
                        deepcopy(lesson_row.doc),
                        scene_snaps,
                        prior_fps,
                    )
                )

            if seeded_storyboards:
                session.commit()

        # Phase 2 (no DB connection held): run TTS/FFmpeg/SVG/PNG rendering without blocking pool.
        course_style, course_style_cls = resolve_visual_style(
            visual_style,
            course_title=course_title,
            lesson_title=targets[0][1] if targets else "",
            lesson_text=extract_lesson_text_summary(targets[0][2]) if targets else "",
            domain_hint=pack_name,
        )
        course_thumb = render_thumbnail_png(
            course_title,
            subtitle=f"{pack_name} (Patch {pack_patch})",
            kicker="ONEBE Course",
            width=1280,
            height=720,
            style=course_style,
        )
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

        def _render_target(
            target: tuple[
                str,
                str,
                dict[str, Any],
                list[tuple[str, int, str, dict[str, Any]]],
                dict[str, str],
            ],
        ) -> tuple[
            str,
            list[tuple[str | None, str, str, str, str, bytes, dict[str, Any]]],
            set[str],
            int,
            int,
            int,
            list[str],
            bool,
            dict[str, Any],
        ]:
            target_lid, target_title, target_doc, scene_snaps, prior_fps = target
            lesson_style, lesson_cls = resolve_visual_style(
                visual_style,
                course_title=course_title,
                lesson_title=target_title,
                lesson_text=extract_lesson_text_summary(target_doc),
                domain_hint=pack_name,
            )
            planned, active_map_ids, reused, rendered, terms, tel = self._compute_lesson_bundle(
                course_id=course_id,
                course_title=course_title,
                lexicon=lexicon,
                lesson_id=target_lid,
                lesson_title=target_title,
                scenes=scene_snaps,
                prior_fps=prior_fps,
                reuse_clips=reuse_clips,
                forced_scene_ids=forced,
                tts_provider=self._tts,
                audio_options=opts,
                visual_style=lesson_style,
                visual_style_auto_detected=lesson_cls.auto_detected,
                export_profile=resolved_profile,
                lesson_doc=target_doc,
                domain_hint=pack_name,
            )
            return (
                target_lid,
                planned,
                active_map_ids,
                len(scene_snaps),
                reused,
                rendered,
                terms,
                bool(tel.get("ducking_applied")),
                tel,
            )

        if len(targets) > 1:
            with ThreadPoolExecutor(max_workers=min(4, len(targets))) as pool:
                computed = list(pool.map(_render_target, targets))
        else:
            computed = [_render_target(target) for target in targets]

        any_ducked = False
        last_tel: dict[str, Any] = {}
        lesson_qa_reports: list[tuple[str, Mapping[str, Any]]] = []
        for (
            target_lid,
            planned,
            active_map_ids,
            n_scenes,
            reused,
            rendered,
            terms,
            ducked,
            tel,
        ) in computed:
            total_scenes += n_scenes
            total_reused += reused
            total_rendered += rendered
            all_terms.extend(terms)
            any_ducked = any_ducked or ducked
            last_tel = tel
            if isinstance(tel.get("quality_report"), Mapping):
                lesson_qa_reports.append((target_lid, tel["quality_report"]))
            rendered_bundles.append((target_lid, planned, active_map_ids))
        aggregated_qa = aggregate_video_quality_reports(lesson_qa_reports)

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
                    metadata={"width": 1280, "height": 720},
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
                        "tts_provider": self._tts.name,
                        "voice": opts.voice,
                        "narration_enabled": opts.narration_enabled,
                        "music_enabled": opts.music_enabled,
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
                    "tts_provider": self._tts.name,
                    "voice": opts.voice,
                    "speed": opts.speed,
                    "narration_enabled": opts.narration_enabled,
                    "music_enabled": opts.music_enabled,
                    "ducking_applied": any_ducked,
                    "visual_style": str(last_tel.get("visual_style") or course_style.id),
                    "visual_style_auto_detected": bool(
                        last_tel.get("visual_style_auto_detected", course_style_cls.auto_detected)
                    ),
                    "export_profile": resolved_profile.id,
                    "resolution": str(
                        last_tel.get("resolution")
                        or f"{resolved_profile.width}x{resolved_profile.height}"
                    ),
                    "quality_report": aggregated_qa,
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
            prior_tel_row = session.execute(
                select(MediaAssetRow).where(
                    MediaAssetRow.course_id == course.id,
                    MediaAssetRow.lesson_id == lesson_row.id,
                    MediaAssetRow.kind == "telemetry_json",
                )
            ).scalar_one_or_none()
            prior_meta = (
                dict(prior_tel_row.metadata_doc)
                if prior_tel_row is not None and isinstance(prior_tel_row.metadata_doc, dict)
                else {}
            )
            snap_course_id = course.id
            snap_course_title = str(course.title or course.topic)
            snap_lesson_id = lesson_row.id
            snap_lesson_title = str(lesson_row.doc.get("title", "Lesson"))
            snap_lesson_doc = deepcopy(lesson_row.doc)
            snap_lexicon = dict(pack.pronunciation_lexicon)
            snap_pack_name = pack.name
            snap_scene_id = scene_row.id
            scene_snaps = [
                (s.id, s.scene_order, s.fingerprint, deepcopy(s.scene_doc)) for s in lesson_scenes
            ]
            session.commit()

        # Phase 2 (no DB lock held): re-render with preserved prior visual/profile/audio settings.
        prior_voice = str(prior_meta.get("voice") or self._default_voice)
        try:
            prior_voice = resolve_voice_profile(prior_voice).id
        except ValueError:
            prior_voice = self._default_voice
        preserved_opts = AudioMixOptions(
            narration_enabled=bool(prior_meta.get("narration_enabled", True)),
            voice=prior_voice,
            speed=float(prior_meta.get("speed", 1.0)),
            narration_volume=float(prior_meta.get("narration_volume", 1.0)),
            music_enabled=bool(prior_meta.get("music_enabled", False)),
            music_volume=float(prior_meta.get("music_volume", 0.18)),
        )
        raw_style = (
            "auto"
            if prior_meta.get("visual_style_auto_detected", True)
            else str(prior_meta.get("visual_style") or "auto")
        )
        try:
            preserved_style, preserved_cls = resolve_visual_style(
                raw_style,
                course_title=snap_course_title,
                lesson_title=snap_lesson_title,
                lesson_text=extract_lesson_text_summary(snap_lesson_doc),
                domain_hint=snap_pack_name,
            )
        except ValueError:
            preserved_style, preserved_cls = resolve_visual_style(
                "auto",
                course_title=snap_course_title,
                lesson_title=snap_lesson_title,
                lesson_text=extract_lesson_text_summary(snap_lesson_doc),
                domain_hint=snap_pack_name,
            )
        try:
            preserved_profile = resolve_export_profile(str(prior_meta.get("export_profile") or ""))
        except ValueError:
            preserved_profile = resolve_export_profile(DEFAULT_EXPORT_PROFILE_ID)

        planned, active_map_ids, _, _, _, _ = self._compute_lesson_bundle(
            course_id=snap_course_id,
            course_title=snap_course_title,
            lexicon=snap_lexicon,
            lesson_id=snap_lesson_id,
            lesson_title=snap_lesson_title,
            scenes=scene_snaps,
            prior_fps=prior_fps,
            reuse_clips=True,
            forced_scene_ids={snap_scene_id},
            tts_provider=self._tts,
            audio_options=preserved_opts,
            visual_style=preserved_style,
            visual_style_auto_detected=preserved_cls.auto_detected,
            export_profile=preserved_profile,
            lesson_doc=snap_lesson_doc,
            domain_hint=snap_pack_name,
        )

        # Phase 3 (short DB write): persist updated assets, QA, run record, and audit entry.
        with self._factory() as session:
            course, pack = self._require_course_and_pack(session, self._packs, course_id)
            self._upsert_computed_lesson_assets(
                session,
                course=course,
                lesson_id=snap_lesson_id,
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
                target_id=snap_scene_id,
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
                params={"scene_id": snap_scene_id, "lesson_id": snap_lesson_id},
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
