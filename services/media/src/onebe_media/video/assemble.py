"""Video assembly with the FFmpeg CLI (ADR 0007) and WebVTT subtitles.

FFmpeg runs only as a subprocess: scene clips are concatenated, encoded to the PRD format
(1920x1080, 30 fps, H.264 High, yuv420p, AAC 48 kHz stereo) and muxed with either a
narration track or digital silence. Narration is loudness-normalised to EBU R128 in two
passes (measure, then apply linearly). Bit-exact flags and stripped metadata keep the output
independent of the encoder build's identification strings.

Subtitles are timed from the narration segments (ADR 0007, option A): no alignment model.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from onebe_media.models import CueTiming
from onebe_media.telemetry import Stopwatch
from onebe_media.video import canvas as cv

LOUDNESS = {"I": -16.0, "TP": -1.5, "LRA": 11.0}  # EBU R128 targets for spoken content
AUDIO_RATE = 48_000


def ffmpeg_binary() -> str:
    path = shutil.which("ffmpeg")
    if not path:
        raise FileNotFoundError("ffmpeg is not on PATH (install the FFmpeg CLI)")
    return path


def ffprobe_binary() -> str:
    path = shutil.which("ffprobe")
    if not path:
        raise FileNotFoundError("ffprobe is not on PATH (install the FFmpeg CLI)")
    return path


def _run(args: Sequence[str]) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(list(args), capture_output=True, text=True, check=False)  # noqa: S603
    if result.returncode != 0:
        raise RuntimeError(f"{args[0]} failed ({result.returncode}):\n{result.stderr[-4000:]}")
    return result


def _measure_loudness(audio: Path) -> dict[str, str]:
    target = LOUDNESS
    result = _run(
        [
            ffmpeg_binary(),
            "-hide_banner",
            "-nostdin",
            "-i",
            str(audio),
            "-af",
            f"loudnorm=I={target['I']}:TP={target['TP']}:LRA={target['LRA']}:print_format=json",
            "-f",
            "null",
            "-",
        ]
    )
    match = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", result.stderr, re.DOTALL)
    if not match:
        raise RuntimeError("loudnorm did not report measurements")
    data: dict[str, str] = json.loads(match.group(0))
    return data


def _loudnorm_filter(measured: dict[str, str]) -> str:
    t = LOUDNESS
    return (
        f"loudnorm=I={t['I']}:TP={t['TP']}:LRA={t['LRA']}"
        f":measured_I={measured['input_i']}:measured_TP={measured['input_tp']}"
        f":measured_LRA={measured['input_lra']}:measured_thresh={measured['input_thresh']}"
        f":offset={measured['target_offset']}:linear=true"
    )


@dataclass(frozen=True, slots=True)
class AssemblyResult:
    mp4: Path
    vtt: Path | None
    duration_s: float
    assembly_wall_s: float
    loudness: dict[str, str] | None
    assembly_cpu_s: float = 0.0


def assemble(
    clips: Sequence[Path],
    mp4: Path,
    *,
    narration: Path | None = None,
    cues: Sequence[CueTiming] | None = None,
) -> AssemblyResult:
    """Concatenate scene clips into the final MP4, plus a WebVTT file when cues are given."""
    if not clips:
        raise ValueError("No clips to assemble")
    watch = Stopwatch().__enter__()
    mp4.parent.mkdir(parents=True, exist_ok=True)
    concat_list = mp4.with_suffix(".concat.txt")
    concat_list.write_text(
        "".join(f"file '{c.resolve().as_posix()}'\n" for c in clips), encoding="utf-8"
    )
    args = [
        ffmpeg_binary(),
        "-hide_banner",
        "-nostdin",
        "-y",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(concat_list),
    ]
    loudness = None
    if narration is not None:
        loudness = _measure_loudness(narration)
        args += ["-i", str(narration)]
        audio_filter = f"{_loudnorm_filter(loudness)},aresample={AUDIO_RATE},apad"
    else:
        args += ["-f", "lavfi", "-i", f"anullsrc=r={AUDIO_RATE}:cl=stereo"]
        audio_filter = f"aresample={AUDIO_RATE}"
    args += [
        "-map",
        "0:v:0",
        "-map",
        "1:a:0",
        # RGB scene clips -> BT.709 limited-range YUV, tagged to match, so players show the
        # brand colours as designed (swscale would otherwise use the BT.601 matrix).
        "-vf",
        (
            f"scale={cv.WIDTH}:{cv.HEIGHT}:flags=lanczos+accurate_rnd+full_chroma_int"
            ":out_color_matrix=bt709:out_range=tv,format=yuv420p,"
            # The RGB clips carry no colour tags, and frame properties override the -color_*
            # options below, so the frames themselves are tagged BT.709 here.
            "setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv"
        ),
        "-c:v",
        "libx264",
        "-profile:v",
        "high",
        "-preset",
        "medium",
        "-crf",
        "18",
        "-pix_fmt",
        "yuv420p",
        "-r",
        str(cv.FPS),
        "-g",
        str(cv.FPS * 2),
        "-color_primaries",
        "bt709",
        "-color_trc",
        "bt709",
        "-colorspace",
        "bt709",
        "-color_range",
        "tv",
        "-af",
        audio_filter,
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-ac",
        "2",
        "-shortest",
        "-map_metadata",
        "-1",
        "-fflags",
        "+bitexact",
        "-flags:v",
        "+bitexact",
        "-flags:a",
        "+bitexact",
        "-movflags",
        "+faststart",
        str(mp4),
    ]
    _run(args)
    concat_list.unlink(missing_ok=True)
    vtt = None
    if cues:
        vtt = mp4.with_suffix(".vtt")
        vtt.write_text(webvtt(cues), encoding="utf-8")
    watch.__exit__()
    return AssemblyResult(mp4, vtt, probe(mp4)["duration_s"], watch.wall_s, loudness, watch.cpu_s)


def probe(path: Path) -> dict[str, Any]:
    """Key stream facts from ffprobe, for QA and tests."""
    result = _run(
        [ffprobe_binary(), "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)]
    )
    data = json.loads(result.stdout)
    video = next(s for s in data["streams"] if s["codec_type"] == "video")
    audio = next((s for s in data["streams"] if s["codec_type"] == "audio"), None)
    num, den = (int(v) for v in video["r_frame_rate"].split("/"))
    return {
        "width": int(video["width"]),
        "height": int(video["height"]),
        "fps": num / den,
        "codec": video["codec_name"],
        "profile": video.get("profile"),
        "pix_fmt": video["pix_fmt"],
        "color_primaries": video.get("color_primaries"),
        "color_transfer": video.get("color_transfer"),
        "color_space": video.get("color_space"),
        "color_range": video.get("color_range"),
        "frames": int(video.get("nb_frames", 0)),
        "audio_codec": audio["codec_name"] if audio else None,
        "audio_rate": int(audio["sample_rate"]) if audio else None,
        "duration_s": float(data["format"]["duration"]),
    }


# --- WebVTT -------------------------------------------------------------------------------
def _timestamp(seconds: float) -> str:
    ms = round(seconds * 1000)
    h, rem = divmod(ms, 3_600_000)
    m, rem = divmod(rem, 60_000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}.{ms:03d}"


def _cue_text(text: str) -> str:
    """Cue payload: preserve explicit line breaks (up to 2 lines), with ``&``, ``<`` and
    ``>`` escaped (WebVTT cue text rules), keeping literal ``-->`` from ending the cue."""
    lines = [" ".join(line.split()) for line in text.splitlines() if line.strip()]
    flat = "\n".join(lines) if lines else " ".join(text.split())
    return flat.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def webvtt(cues: Iterable[CueTiming]) -> str:
    """A WebVTT document. Cues must be in order and must not overlap."""
    out = ["WEBVTT", ""]
    previous_end = 0.0
    for index, cue in enumerate(cues, start=1):
        if cue.start_s < previous_end - 1e-9:
            raise ValueError(f"cue {index} starts before cue {index - 1} ends")
        text = _cue_text(cue.text)
        out += [str(index), f"{_timestamp(cue.start_s)} --> {_timestamp(cue.end_s)}", text, ""]
        previous_end = cue.end_s
    return "\n".join(out)


def cues_from_segments(
    segments: Sequence[tuple[str, float, int]], offset_s: float = 0.0
) -> list[CueTiming]:
    """Cues from narration segments: (text, synthesised duration in s, pause_after_ms).

    Each cue lasts exactly as long as its audio; the pause after it is a gap before the next.
    """
    cues: list[CueTiming] = []
    t = offset_s
    for text, duration, pause_ms in segments:
        cues.append(CueTiming(start_s=t, end_s=t + duration, text=text))
        t += duration + pause_ms / 1000
    return cues
