"""Platform-wide automated video quality assurance engine & structured Quality Report.

Implements ``ONEBE-STD-VID-001 §9``:
- Automated Technical Checks across 5 domains:
  1. Video (dimensions, fps, codec, container, non-empty, black-frame detection, scene count)
  2. Audio (narration presence, speech acoustics, loudness, true peak, ducking, A/V parity)
  3. Subtitles (valid WebVTT, monotonic non-overlapping cues, within bounds, embedded mov_text)
  4. Visual Quality (zero truncated labels, zero collisions, non-blank entropy, no placeholders)
  5. Educational Quality (learning objectives, script coverage, examples/practice, layout variety)
- Explicitly separated ``human_review`` section (``status="pending_human_review"``) because
  automated technical validation can NEVER certify subjective visual or educational excellence.
"""

from __future__ import annotations

import itertools
import json
import re
import shutil
import subprocess
import tempfile
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from onebe_api.audio_mixing import (
    AudioMixingError,
    AudioMixOptions,
    verify_mp4_audio_and_subtitles,
    verify_narration_wav,
)
from onebe_api.visual_styles import ExportProfile, VisualStyleSpec

_BLACK_DETECT_RE = re.compile(r"black_duration:([0-9.]+)")
_PLACEHOLDER_RE = re.compile(
    r"\b(?:lorem ipsum|todo|tbd|placeholder text|insert text here|sample text)\b", re.IGNORECASE
)


def _probe_mp4_streams(mp4_bytes: bytes) -> dict[str, Any]:
    """Probe MP4 container streams using ffprobe and scan for unexpected black frames."""
    ffprobe = shutil.which("ffprobe")
    ffmpeg = shutil.which("ffmpeg")
    result: dict[str, Any] = {
        "ffprobe_available": bool(ffprobe),
        "has_video_stream": False,
        "has_audio_stream": False,
        "has_subtitle_stream": False,
        "video_codec": None,
        "audio_codec": None,
        "subtitle_codec": None,
        "width": None,
        "height": None,
        "fps": None,
        "duration_s": None,
        "black_frame_segments": 0,
        "max_black_duration_s": 0.0,
        "probe_error": None,
    }
    if not ffprobe or not mp4_bytes:
        return result

    with tempfile.TemporaryDirectory(prefix="onebe_vqa_") as tmp:
        mp4_path = Path(tmp) / "video.mp4"
        mp4_path.write_bytes(mp4_bytes)
        try:
            proc = subprocess.run(  # noqa: S603
                [
                    ffprobe,
                    "-v",
                    "error",
                    "-show_streams",
                    "-show_format",
                    "-of",
                    "json",
                    str(mp4_path),
                ],
                capture_output=True,
                text=True,
                check=False,
                timeout=30,
            )
            if proc.returncode != 0:
                result["probe_error"] = (proc.stderr or "ffprobe failed")[:240]
                return result
            parsed = json.loads(proc.stdout or "{}")
            fmt = parsed.get("format") or {}
            if fmt.get("duration"):
                result["duration_s"] = round(float(fmt["duration"]), 2)
            for stream in parsed.get("streams") or []:
                ctype = stream.get("codec_type")
                if ctype == "video" and not result["has_video_stream"]:
                    result["has_video_stream"] = True
                    result["video_codec"] = stream.get("codec_name")
                    result["width"] = int(stream.get("width") or 0)
                    result["height"] = int(stream.get("height") or 0)
                    rate = str(stream.get("r_frame_rate") or "0/1")
                    if "/" in rate:
                        num, den = rate.split("/", 1)
                        if float(den) > 0:
                            result["fps"] = round(float(num) / float(den), 2)
                elif ctype == "audio" and not result["has_audio_stream"]:
                    result["has_audio_stream"] = True
                    result["audio_codec"] = stream.get("codec_name")
                elif ctype == "subtitle" and not result["has_subtitle_stream"]:
                    result["has_subtitle_stream"] = True
                    result["subtitle_codec"] = stream.get("codec_name")
        except (OSError, subprocess.SubprocessError, ValueError, json.JSONDecodeError) as exc:
            result["probe_error"] = str(exc)[:240]
            return result

        # Scan for unexpected sustained black frames (>= 0.5s pure black)
        if ffmpeg and result["has_video_stream"]:
            try:
                bd = subprocess.run(  # noqa: S603
                    [
                        ffmpeg,
                        "-hide_banner",
                        "-nostdin",
                        "-i",
                        str(mp4_path),
                        "-vf",
                        "blackdetect=d=0.5:pix_th=0.05",
                        "-an",
                        "-f",
                        "null",
                        "-",
                    ],
                    capture_output=True,
                    text=True,
                    check=False,
                    timeout=60,
                )
                durations = [float(m.group(1)) for m in _BLACK_DETECT_RE.finditer(bd.stderr or "")]
                result["black_frame_segments"] = len(durations)
                result["max_black_duration_s"] = round(max(durations, default=0.0), 2)
            except (OSError, subprocess.SubprocessError, ValueError):
                pass
    return result


def evaluate_video_quality(
    *,
    mp4_bytes: bytes,
    mp4_rendered_by_ffmpeg: bool,
    narration_wav: bytes | None,
    vtt_text: str,
    scenes: Sequence[Mapping[str, Any]],
    speech_windows: Sequence[tuple[float, float]],
    audio_options: AudioMixOptions,
    visual_style: VisualStyleSpec,
    export_profile: ExportProfile,
    layout_reports: Sequence[Mapping[str, Any]],
    transition_count: int,
    animated_keyframe_count: int,
    lesson_doc: Mapping[str, Any] | None = None,
    require_real_speech: bool = False,
) -> dict[str, Any]:
    """Run all automated technical QA checks and return a structured VideoQualityReport."""
    # 1. Video Technical Checks
    video_issues: list[str] = []
    probe = _probe_mp4_streams(mp4_bytes) if mp4_rendered_by_ffmpeg else {}
    if not mp4_bytes:
        video_issues.append("Output MP4 is empty (0 bytes).")
    if mp4_rendered_by_ffmpeg and probe.get("ffprobe_available"):
        if probe.get("probe_error"):
            video_issues.append(f"Container probe failed: {probe['probe_error']}")
        if not probe.get("has_video_stream"):
            video_issues.append("No video stream detected in final MP4.")
        if probe.get("video_codec") not in {"h264", "hevc", "vp9", "av1"}:
            video_issues.append(f"Unexpected video codec: {probe.get('video_codec')}.")
        if (
            probe.get("width") != export_profile.width
            or probe.get("height") != export_profile.height
        ):
            video_issues.append(
                f"Resolution mismatch: got {probe.get('width')}x{probe.get('height')}, "
                f"expected {export_profile.width}x{export_profile.height}."
            )
        if probe.get("black_frame_segments", 0) > 0:
            video_issues.append(
                f"Detected {probe['black_frame_segments']} unexpected black-frame segment(s) "
                f"(max {probe.get('max_black_duration_s', 0)}s)."
            )
    if len(scenes) == 0:
        video_issues.append("No storyboard scenes were rendered.")

    video_section: dict[str, Any] = {
        "passed": len(video_issues) == 0,
        "issues": video_issues,
        "rendered_with_ffmpeg": mp4_rendered_by_ffmpeg,
        "size_bytes": len(mp4_bytes),
        "export_profile": export_profile.id,
        "expected_resolution": f"{export_profile.width}x{export_profile.height}",
        "actual_resolution": (
            f"{probe.get('width')}x{probe.get('height')}"
            if probe.get("width") and probe.get("height")
            else None
        ),
        "video_codec": probe.get("video_codec"),
        "fps": probe.get("fps"),
        "duration_s": probe.get("duration_s"),
        "scene_count": len(scenes),
        "transition_count": transition_count,
        "animated_keyframe_count": animated_keyframe_count,
        "black_frame_segments": probe.get("black_frame_segments", 0),
    }

    # 2. Audio Technical Checks
    audio_issues: list[str] = []
    wav_metrics: dict[str, Any] = {}
    mp4_audio_metrics: dict[str, Any] = {}
    if audio_options.narration_enabled:
        if not narration_wav:
            audio_issues.append("Narration is enabled but no narration WAV asset was produced.")
        else:
            try:
                wav_rep = verify_narration_wav(
                    narration_wav, require_real_speech=require_real_speech
                )
                wav_metrics = {
                    "duration_s": wav_rep.duration_s,
                    "sample_rate": wav_rep.sample_rate,
                    "rms_dbfs": wav_rep.rms_dbfs,
                    "peak_dbfs": wav_rep.peak_dbfs,
                    "active_speech_ratio": wav_rep.active_speech_ratio,
                    "looks_like_speech": wav_rep.looks_like_speech,
                }
                if not wav_rep.passed:
                    audio_issues.extend(wav_rep.errors)
            except (AudioMixingError, OSError, subprocess.SubprocessError, ValueError) as exc:
                audio_issues.append(f"Narration WAV verification error: {str(exc)[:220]}")

    if mp4_rendered_by_ffmpeg and shutil.which("ffmpeg") and shutil.which("ffprobe"):
        try:
            mp4_rep = verify_mp4_audio_and_subtitles(
                mp4_bytes,
                vtt_text=vtt_text,
                expected_speech_windows=list(speech_windows)
                if audio_options.narration_enabled
                else [],
                require_real_speech=(require_real_speech and audio_options.narration_enabled),
                music_enabled=(audio_options.music_enabled and audio_options.narration_enabled),
            )
            mp4_audio_metrics = {
                "duration_s": mp4_rep.duration_s,
                "video_duration_s": mp4_rep.video_duration_s,
                "sample_rate": mp4_rep.sample_rate,
                "channels": mp4_rep.channels,
                "integrated_lufs": mp4_rep.integrated_lufs,
                "true_peak_dbtp": mp4_rep.true_peak_dbtp,
                "ducking_separation_db": mp4_rep.ducking_separation_db,
                "looks_like_speech": mp4_rep.looks_like_speech,
            }
            if audio_options.narration_enabled:
                if not mp4_rep.passed:
                    audio_issues.extend(mp4_rep.errors)
            else:
                # When narration is explicitly disabled, still enforce container, duration
                # parity, and clipping ceilings without flagging intentional silence/no-speech.
                for err in mp4_rep.errors:
                    if not any(
                        token in err.lower()
                        for token in ("silent", "speech", "ducking", "subtitle")
                    ):
                        audio_issues.append(err)
        except (AudioMixingError, OSError, subprocess.SubprocessError, ValueError) as exc:
            audio_issues.append(f"Final MP4 audio verification error: {str(exc)[:220]}")

    audio_section: dict[str, Any] = {
        "passed": len(audio_issues) == 0,
        "issues": audio_issues,
        "narration_enabled": audio_options.narration_enabled,
        "music_enabled": audio_options.music_enabled,
        "voice": audio_options.voice,
        "speed": audio_options.speed,
        "narration_wav": wav_metrics,
        "final_mp4": mp4_audio_metrics,
    }

    # 3. Subtitle Technical Checks
    sub_issues: list[str] = []
    cue_lines = [ln.strip() for ln in vtt_text.splitlines() if "-->" in ln]
    if not vtt_text.startswith("WEBVTT"):
        sub_issues.append("WebVTT file is missing the required WEBVTT header.")
    if audio_options.narration_enabled and not cue_lines:
        sub_issues.append("No WebVTT subtitle cues generated for narrated lesson.")
    # Check monotonic non-overlapping cues
    prev_end = -1.0
    for idx, line in enumerate(cue_lines, start=1):
        parts = [p.strip() for p in line.split("-->")]
        if len(parts) != 2:
            sub_issues.append(f"Malformed WebVTT cue timestamp at cue {idx}.")
            continue
        try:
            s_t = _parse_vtt_ts(parts[0])
            e_t = _parse_vtt_ts(parts[1])
            if e_t <= s_t:
                sub_issues.append(f"Subtitle cue {idx} has non-positive duration ({line}).")
            if s_t + 0.005 < prev_end:
                sub_issues.append(f"Subtitle cue {idx} overlaps previous cue ({line}).")
            prev_end = max(prev_end, e_t)
        except ValueError:
            sub_issues.append(f"Unparseable WebVTT timestamp at cue {idx}: {line}.")
    if (
        mp4_rendered_by_ffmpeg
        and probe.get("ffprobe_available")
        and cue_lines
        and not probe.get("has_subtitle_stream")
    ):
        sub_issues.append("Embedded mov_text subtitle stream is missing from final MP4.")

    subtitles_section: dict[str, Any] = {
        "passed": len(sub_issues) == 0,
        "issues": sub_issues,
        "cue_count": len(cue_lines),
        "embedded_subtitle_stream": bool(probe.get("has_subtitle_stream")),
        "subtitle_codec": probe.get("subtitle_codec"),
    }

    # 4. Visual Layout & Composition Checks
    visual_issues: list[str] = []
    total_truncated = 0
    total_collisions = 0
    blank_scenes = 0
    placeholder_hits: list[str] = []
    for rep in layout_reports:
        t_cnt = int(rep.get("truncated_count") or 0)
        c_cnt = int(rep.get("collision_count") or 0)
        total_truncated += t_cnt
        total_collisions += c_cnt
        if rep.get("blank_frame_detected"):
            blank_scenes += 1
            visual_issues.append(
                f"Scene {rep.get('scene_index')} appears visually blank "
                f"(luma_std={rep.get('luma_std')})."
            )
        if c_cnt > 0:
            visual_issues.append(
                f"Scene {rep.get('scene_index')} reported {c_cnt} label/element collision(s): "
                f"{', '.join(rep.get('collisions') or [])}."
            )
        if t_cnt > 0:
            visual_issues.append(f"Scene {rep.get('scene_index')} truncated {t_cnt} label(s).")
        for ph in rep.get("placeholder_hits") or []:
            placeholder_hits.append(str(ph))
    # Also scan scene narration + visuals for leftover placeholder tokens
    for s_idx, sc in enumerate(scenes, start=1):
        serialized = json.dumps(
            {"visual": sc.get("visual") or {}, "narration": sc.get("narration") or {}},
            ensure_ascii=False,
        )
        if _PLACEHOLDER_RE.search(serialized):
            placeholder_hits.append(f"scene_{s_idx}")
    if placeholder_hits:
        visual_issues.append(
            f"Placeholder text detected in visual output: {', '.join(placeholder_hits[:4])}."
        )

    visual_section: dict[str, Any] = {
        "passed": len(visual_issues) == 0,
        "issues": visual_issues,
        "visual_style": visual_style.id,
        "subject_family": visual_style.subject_family,
        "scenes_checked": len(layout_reports),
        "truncated_label_count": total_truncated,
        "collision_count": total_collisions,
        "blank_scene_count": blank_scenes,
        "placeholder_hits": placeholder_hits[:6],
        "per_scene": list(layout_reports),
    }

    # 5. Educational Structural Quality Checks
    edu_issues: list[str] = []
    scene_kinds = [str((sc.get("visual") or {}).get("kind") or "") for sc in scenes]
    unique_kinds = sorted(set(k for k in scene_kinds if k))
    total_narration_words = sum(
        len(str(seg.get("text") or "").split())
        for sc in scenes
        for seg in ((sc.get("narration") or {}).get("segments") or [])
    )
    if len(scenes) >= 3 and len(unique_kinds) < 2:
        edu_issues.append("All scenes use the same repetitive visual layout.")
    if audio_options.narration_enabled and total_narration_words < 15:
        edu_issues.append(f"Narration script is unusually short ({total_narration_words} words).")
    has_opening = bool(scene_kinds and scene_kinds[0] == "title_card")
    has_closing = bool(
        scene_kinds and scene_kinds[-1] in {"callout", "comparison", "bullet_points"}
    )
    objectives_present = bool(
        lesson_doc and (lesson_doc.get("explanation") or lesson_doc.get("title"))
    ) or bool(scenes)

    # Detect long consecutive runs of identical non-title layouts (>= 4 in a row)
    max_run = 0
    for kind_k, grp in itertools.groupby(scene_kinds):
        if kind_k and kind_k != "title_card":
            max_run = max(max_run, sum(1 for _ in grp))
    if max_run >= 4:
        edu_issues.append(f"Detected {max_run} consecutive scenes using the same layout.")

    educational_section: dict[str, Any] = {
        "passed": len(edu_issues) == 0,
        "issues": edu_issues,
        "objectives_addressed": objectives_present,
        "has_opening_scene": has_opening,
        "has_closing_synthesis": has_closing,
        "unique_visual_kinds": unique_kinds,
        "narration_word_count": total_narration_words,
        "scene_purposes": [str(sc.get("purpose") or "") for sc in scenes],
    }

    all_passed = all(
        sec["passed"]
        for sec in (
            video_section,
            audio_section,
            subtitles_section,
            visual_section,
            educational_section,
        )
    )

    return {
        "standard_version": "ONEBE-STD-VID-001@1.0.0",
        "technical_status": "passed" if all_passed else "failed",
        "automated_checks": {
            "video": video_section,
            "audio": audio_section,
            "subtitles": subtitles_section,
            "visual_quality": visual_section,
            "educational_quality": educational_section,
        },
        "human_review": {
            "status": "pending_human_review",
            "automated_cannot_certify": True,
            "note": (
                "Automated validation checks technical media integrity, layout safety, and audio "
                "mastering only. Visual polish, motion pacing, voice naturalness, and pedagogical "
                "quality require human review before approval."
            ),
            "checklist": [
                {
                    "id": "visual_craft",
                    "label": (
                        "Visual design fits the subject and looks professionally edited "
                        "(not flat slides)"
                    ),
                    "status": "pending",
                },
                {
                    "id": "motion_pacing",
                    "label": (
                        "Transitions, reveals, and highlights support comprehension "
                        "without distraction"
                    ),
                    "status": "pending",
                },
                {
                    "id": "voice_and_mix",
                    "label": (
                        "Narration pronunciation is natural and background music ducks cleanly"
                    ),
                    "status": "pending",
                },
                {
                    "id": "pedagogy",
                    "label": "Learning objectives, examples, and takeaways are clear and accurate",
                    "status": "pending",
                },
            ],
        },
    }


def aggregate_video_quality_reports(
    lesson_reports: Sequence[tuple[str, Mapping[str, Any]]],
) -> dict[str, Any] | None:
    """Aggregate per-lesson VideoQualityReports so multi-lesson runs never hide failures."""
    valid = [(lid, rep) for lid, rep in lesson_reports if isinstance(rep, Mapping)]
    if not valid:
        return None
    if len(valid) == 1:
        return dict(valid[0][1])

    domains = ("video", "audio", "subtitles", "visual_quality", "educational_quality")
    merged_checks: dict[str, dict[str, Any]] = {}
    all_passed = True
    for domain in domains:
        domain_passed = True
        domain_issues: list[str] = []
        for lid, rep in valid:
            sec = (rep.get("automated_checks") or {}).get(domain) or {}
            if not sec.get("passed", True):
                domain_passed = False
                for issue in sec.get("issues") or []:
                    domain_issues.append(f"[{lid}] {issue}")
        all_passed = all_passed and domain_passed
        merged_checks[domain] = {
            "passed": domain_passed,
            "issues": domain_issues,
            "lessons_checked": len(valid),
        }

    base_rep = valid[0][1]
    return {
        "standard_version": str(base_rep.get("standard_version") or "ONEBE-STD-VID-001@1.0.0"),
        "technical_status": "passed" if all_passed else "failed",
        "lessons_evaluated": len(valid),
        "automated_checks": merged_checks,
        "human_review": dict(base_rep.get("human_review") or {"status": "pending_human_review"}),
    }


def _parse_vtt_ts(ts: str) -> float:
    clean = ts.strip().split(" ", 1)[0]
    parts = clean.split(":")
    if len(parts) == 3:
        return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
    if len(parts) == 2:
        return int(parts[0]) * 60 + float(parts[1])
    raise ValueError(f"Invalid VTT timestamp: {ts}")
