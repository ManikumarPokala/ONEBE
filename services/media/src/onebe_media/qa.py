"""Automated media QA (E11-S07) and content-policy guardrails (E11-S08, GAME_IP_POLICY).

Runs deterministic FFmpeg/FFprobe inspection on assembled MP4 + WebVTT files and validates
abstract visual scenes against real map/location names and talking-head/avatar rules.
"""

from __future__ import annotations

import re
import subprocess
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from onebe_media.video.assemble import ffmpeg_binary, probe

_ALLOWED_VISUAL_KINDS = frozenset(
    {
        "title_card",
        "bullet_points",
        "tactical_map",
        "diagram",
        "chart",
        "comparison",
        "callout",
    }
)
_BANNED_AVATAR_PATTERN = re.compile(
    r"\b(?:avatar|talking[\s_-]?head|lip[\s_-]?sync|presenter[\s_-]?video|heygen|d-id)\b",
    flags=re.IGNORECASE,
)
_TIME_RE = re.compile(r"^(\d{2}):(\d{2}):(\d{2})\.(\d{3})\s+-->\s+(\d{2}):(\d{2}):(\d{2})\.(\d{3})")


@dataclass(frozen=True, slots=True)
class VttCue:
    start_s: float
    end_s: float
    lines: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class VideoQaReport:
    passed: bool
    errors: tuple[str, ...]
    width: int
    height: int
    fps: float
    video_codec: str
    pix_fmt: str
    audio_codec: str | None
    audio_rate: int | None
    duration_s: float
    integrated_lufs: float | None
    true_peak_dbtp: float | None
    vtt_cue_count: int
    max_vtt_delta_s: float | None


def _hms_to_seconds(h: str, m: str, s: str, ms: str) -> float:
    return int(h) * 3600.0 + int(m) * 60.0 + int(s) + int(ms) / 1000.0


def parse_vtt_cues(vtt_text: str) -> list[VttCue]:
    """Parse a WebVTT document into timed cues preserving cue lines."""
    blocks = re.split(r"\r?\n\s*\r?\n", vtt_text.strip())
    cues: list[VttCue] = []
    for block in blocks:
        lines = [ln.rstrip("\r") for ln in block.splitlines() if ln.strip()]
        if not lines or lines[0].startswith("WEBVTT"):
            continue
        ts_idx = 0
        match = _TIME_RE.match(lines[0])
        if not match and len(lines) > 1:
            ts_idx = 1
            match = _TIME_RE.match(lines[1])
        if not match:
            continue
        start_s = _hms_to_seconds(*match.groups()[:4])
        end_s = _hms_to_seconds(*match.groups()[4:])
        payload = tuple(lines[ts_idx + 1 :])
        cues.append(VttCue(start_s=start_s, end_s=end_s, lines=payload))
    return cues


def measure_ebur128(media_path: Path) -> tuple[float | None, float | None]:
    """Measure Integrated loudness (LUFS) and True Peak (dBTP/dBFS) using FFmpeg ``ebur128``."""
    res = subprocess.run(  # noqa: S603
        [
            ffmpeg_binary(),
            "-hide_banner",
            "-nostdin",
            "-i",
            str(media_path),
            "-af",
            "ebur128=peak=true",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode != 0:
        return None, None
    lufs_match = re.search(
        r"Integrated loudness:\s*I:\s*([-+]?\d+(?:\.\d+)?)\s*LUFS",
        res.stderr,
        flags=re.MULTILINE,
    )
    peak_match = re.search(
        r"True peak:\s*Peak:\s*([-+]?\d+(?:\.\d+)?)\s*dB",
        res.stderr,
        flags=re.MULTILINE,
    )
    lufs = float(lufs_match.group(1)) if lufs_match else None
    peak = float(peak_match.group(1)) if peak_match else None
    return lufs, peak


def verify_decode(media_path: Path) -> str | None:
    """Decode the full video/audio stream with FFmpeg; return error details or ``None``."""
    res = subprocess.run(  # noqa: S603
        [ffmpeg_binary(), "-v", "error", "-i", str(media_path), "-f", "null", "-"],
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode != 0 or res.stderr.strip():
        return res.stderr.strip() or f"ffmpeg decode exited {res.returncode}"
    return None


def check_video_qa(
    mp4: Path,
    expected_scene_count: int,
    *,
    scene_clips: Sequence[Path] | None = None,
    vtt: Path | None = None,
    segment_starts_s: Sequence[float] | None = None,
    target_lufs: float = -16.0,
    lufs_tolerance: float = 1.0,
    max_true_peak_dbtp: float = -1.0,
    max_vtt_sync_delta_s: float = 0.100,
) -> VideoQaReport:
    """Verify final MP4 + WebVTT against ADR 0007 / E11-S07 / E12-S03 quality thresholds."""
    errors: list[str] = []
    if not mp4.exists() or mp4.stat().st_size == 0:
        raise FileNotFoundError(f"Video file missing or empty: {mp4}")

    info = probe(mp4)
    width = int(info["width"])
    height = int(info["height"])
    fps = float(info["fps"])
    video_codec = str(info["codec"])
    pix_fmt = str(info["pix_fmt"])
    audio_codec = str(info["audio_codec"]) if info.get("audio_codec") else None
    audio_rate = int(info["audio_rate"]) if info.get("audio_rate") is not None else None
    duration_s = float(info["duration_s"])

    if (width, height) != (1920, 1080):
        errors.append(f"Expected 1920x1080, got {width}x{height}")
    if abs(fps - 30.0) > 0.05:
        errors.append(f"Expected 30 fps, got {fps}")
    if video_codec != "h264":
        errors.append(f"Expected h264 video codec, got {video_codec}")
    if pix_fmt != "yuv420p":
        errors.append(f"Expected yuv420p pixel format, got {pix_fmt}")
    if audio_codec != "aac":
        errors.append(f"Expected aac audio codec, got {audio_codec}")
    if audio_rate != 48_000:
        errors.append(f"Expected 48000 Hz audio, got {audio_rate}")
    if duration_s <= 0:
        errors.append(f"Expected positive duration, got {duration_s}")

    if scene_clips is not None:
        if len(scene_clips) != expected_scene_count:
            errors.append(
                f"Clip count {len(scene_clips)} != expected scenes {expected_scene_count}"
            )
        for clip in scene_clips:
            if not clip.exists() or clip.stat().st_size == 0:
                errors.append(f"Missing or empty scene clip: {clip}")

    decode_err = verify_decode(mp4)
    if decode_err:
        errors.append(f"Decode check failed: {decode_err}")

    lufs, peak = measure_ebur128(mp4)
    if lufs is None:
        errors.append("ebur128 did not report integrated loudness")
    elif abs(lufs - target_lufs) > lufs_tolerance:
        errors.append(
            f"Integrated loudness {lufs:.2f} LUFS outside {target_lufs} +- {lufs_tolerance}"
        )
    if peak is None:
        errors.append("ebur128 did not report true peak")
    elif peak > max_true_peak_dbtp:
        errors.append(f"True peak {peak:.2f} exceeds {max_true_peak_dbtp:.2f} dBTP")

    vtt_cues: list[VttCue] = []
    max_delta: float | None = None
    if vtt is not None:
        if not vtt.exists():
            errors.append(f"Missing WebVTT file: {vtt}")
        else:
            vtt_cues = parse_vtt_cues(vtt.read_text(encoding="utf-8"))
            if not vtt_cues:
                errors.append("WebVTT file has no cues")
            prev_end = 0.0
            for idx, cue in enumerate(vtt_cues):
                if cue.end_s <= cue.start_s:
                    errors.append(
                        f"VTT cue {idx} non-positive duration ({cue.start_s}->{cue.end_s})"
                    )
                if cue.start_s < prev_end - 0.002:
                    errors.append(
                        f"VTT cue {idx} overlaps previous cue ({cue.start_s} < {prev_end})"
                    )
                prev_end = cue.end_s
                if len(cue.lines) > 2:
                    errors.append(f"VTT cue {idx} exceeds 2 lines ({len(cue.lines)})")
                for ln in cue.lines:
                    if len(ln) > 42:
                        errors.append(f"VTT cue {idx} line exceeds 42 chars ({len(ln)}): {ln!r}")
            if segment_starts_s:
                deltas = [
                    min(abs(cue.start_s - target) for cue in vtt_cues)
                    for target in segment_starts_s
                ]
                max_delta = max(deltas, default=0.0)
                if max_delta > max_vtt_sync_delta_s:
                    errors.append(
                        f"Max VTT sync delta {max_delta:.3f}s exceeds {max_vtt_sync_delta_s:.3f}s"
                    )

    return VideoQaReport(
        passed=not errors,
        errors=tuple(errors),
        width=width,
        height=height,
        fps=fps,
        video_codec=video_codec,
        pix_fmt=pix_fmt,
        audio_codec=audio_codec,
        audio_rate=audio_rate,
        duration_s=duration_s,
        integrated_lufs=lufs,
        true_peak_dbtp=peak,
        vtt_cue_count=len(vtt_cues),
        max_vtt_delta_s=max_delta,
    )


def _walk_strings(value: Any) -> list[str]:
    out: list[str] = []
    if isinstance(value, str):
        out.append(value)
    elif isinstance(value, Mapping):
        for v in value.values():
            out.extend(_walk_strings(v))
    elif isinstance(value, Sequence) and not isinstance(value, (bytes, bytearray)):
        for v in value:
            out.extend(_walk_strings(v))
    return out


def check_tactical_map_names(
    scene_doc: Mapping[str, Any],
    *,
    maps: Sequence[str],
    locations: Sequence[str],
    generic_terms: Sequence[str] = (),
) -> list[str]:
    """Flag real map or location names leaked into tactical_map visuals (guardrail 3)."""
    visual = scene_doc.get("visual")
    if not isinstance(visual, Mapping) or visual.get("kind") != "tactical_map":
        return []
    allowed = {term.casefold() for term in generic_terms}
    banned = [name for name in (*maps, *locations) if name and name.casefold() not in allowed]
    if not banned:
        return []
    pattern = re.compile(
        "|".join(
            rf"(?<!\w){re.escape(name)}(?!\w)" for name in sorted(banned, key=len, reverse=True)
        ),
        flags=re.IGNORECASE,
    )
    findings: list[str] = []
    for text in _walk_strings(visual):
        for match in pattern.finditer(text):
            findings.append(
                f"tactical_map contains real map/location name {match.group(0)!r} in {text!r}"
            )
    return findings


def check_no_avatars(scenes: Sequence[Mapping[str, Any]]) -> list[str]:
    """Ensure scenes use allowed abstract visuals and zero avatar or lip-sync patterns."""
    findings: list[str] = []
    for idx, scene in enumerate(scenes):
        scene_id = str(scene.get("id") or f"scene-{idx + 1}")
        visual = scene.get("visual")
        if not isinstance(visual, Mapping):
            findings.append(f"{scene_id}: missing visual block")
            continue
        kind = str(visual.get("kind") or "")
        if kind not in _ALLOWED_VISUAL_KINDS:
            findings.append(
                f"{scene_id}: disallowed visual kind {kind!r} (no presenter/avatar scenes)"
            )
        for text in _walk_strings(visual):
            m = _BANNED_AVATAR_PATTERN.search(text)
            if m:
                findings.append(f"{scene_id}: disallowed presenter/avatar reference {m.group(0)!r}")
    return findings
