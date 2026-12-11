"""Render tests: Manim + FFmpeg. Slow, so marked ``render`` (``pytest -m render``)."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

import pytest

from onebe_media.samples import DIAGRAM, scene_specs
from onebe_media.video.assemble import cues_from_segments, ffmpeg_binary, probe
from onebe_media.video.pipeline import render_video
from onebe_media.video.render import render_diagram_png, render_scene

from .test_vtt import parse_vtt

pytestmark = pytest.mark.render


def _short_specs() -> list[Any]:
    specs = {s.id: s for s in scene_specs()}
    return [
        specs["title"].model_copy(update={"duration_s": 3.0}),
        specs["diagram"].model_copy(update={"duration_s": 3.0}),
    ]


@pytest.fixture(scope="module")
def video(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, dict[str, Any]]:
    out = tmp_path_factory.mktemp("video")
    cues = cues_from_segments([("A covered route.", 1.2, 300), ("Then the target.", 1.1, 0)], 0.5)
    telemetry = render_video(_short_specs(), out, "short", cues=cues)
    return out, telemetry


def test_mp4_matches_the_prd_format(video: tuple[Path, dict[str, Any]]) -> None:
    out, _ = video
    facts = probe(out / "short.mp4")
    assert (facts["width"], facts["height"]) == (1920, 1080)
    assert facts["fps"] == 30
    assert facts["codec"] == "h264"
    assert facts["pix_fmt"] == "yuv420p"
    # Tagged BT.709 throughout, so players convert the brand colours as designed.
    assert facts["color_primaries"] == "bt709"
    assert facts["color_transfer"] == "bt709"
    assert facts["color_space"] == "bt709"
    assert facts["color_range"] == "tv"
    assert facts["audio_codec"] == "aac"
    assert facts["audio_rate"] == 48000
    assert facts["frames"] == 180  # 2 x 3 s at 30 fps, frame exact
    assert facts["duration_s"] == pytest.approx(6.0, abs=0.05)


def test_vtt_is_written_and_parses(video: tuple[Path, dict[str, Any]]) -> None:
    out, _ = video
    cues = parse_vtt((out / "short.vtt").read_text(encoding="utf-8"))
    assert [c[2] for c in cues] == ["A covered route.", "Then the target."]
    assert cues[0][0] == pytest.approx(0.5)
    assert cues[1][0] == pytest.approx(2.0)


def test_telemetry_records_render_time(video: tuple[Path, dict[str, Any]]) -> None:
    out, telemetry = video
    assert [s["scene_id"] for s in telemetry["scenes"]] == ["title", "diagram"]
    assert all(s["render_wall_s"] > 0 and s["frames"] == 90 for s in telemetry["scenes"])
    assert all(s["render_cpu_s"] > 0 for s in telemetry["scenes"])
    assert telemetry["scene_render_cpu_s"] > 0
    assert telemetry["assembly_cpu_s"] > 0  # FFmpeg child processes count
    assert telemetry["video_render_wall_s"] >= telemetry["scene_render_wall_s"] > 0
    assert telemetry["assembly_wall_s"] > 0
    assert telemetry["tokens"] == 0
    assert telemetry["gpu_seconds"] == 0
    assert (out / "short.telemetry.json").is_file()


def _frame_hashes(path: Path) -> list[str]:
    result = subprocess.run(
        [ffmpeg_binary(), "-v", "error", "-i", str(path), "-map", "0:v:0", "-f", "framemd5", "-"],
        capture_output=True,
        text=True,
        check=True,
    )
    return [
        line.rsplit(",", 1)[-1].strip()
        for line in result.stdout.splitlines()
        if line and not line.startswith("#")
    ]


def test_same_scene_renders_identically_twice(tmp_path: Path) -> None:
    spec = _short_specs()[1]
    first = render_scene(spec, tmp_path / "a")
    second = render_scene(spec, tmp_path / "b")
    a, b = _frame_hashes(first.path), _frame_hashes(second.path)
    assert len(a) == 90
    assert len(set(a)) > 1  # the route animates, so frames differ over time
    assert a == b


def test_narration_is_loudness_normalised(tmp_path: Path) -> None:
    tone = tmp_path / "narration.wav"
    subprocess.run(
        [
            ffmpeg_binary(),
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=220:duration=2.5:sample_rate=48000",
            "-af",
            "volume=-30dB",
            str(tone),
        ],
        check=True,
    )
    spec = _short_specs()[0]
    telemetry = render_video([spec], tmp_path, "narrated", narration=tone)
    assert telemetry["loudness_input"]["input_i"]
    assert float(telemetry["loudness_input"]["input_i"]) < -30
    facts = probe(tmp_path / "narrated.mp4")
    assert facts["audio_codec"] == "aac"
    assert facts["frames"] == 90
    stats = subprocess.run(
        [
            ffmpeg_binary(),
            "-hide_banner",
            "-i",
            str(tmp_path / "narrated.mp4"),
            "-t",
            "2.4",
            "-af",
            "ebur128",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    integrated = float(stats.stderr.rsplit("I:", 1)[1].split("LUFS")[0])
    assert integrated == pytest.approx(-16, abs=2.0)


def test_diagram_png_for_slides_and_handout(tmp_path: Path) -> None:
    from PIL import Image

    png = tmp_path / "diagram.png"
    render_diagram_png(DIAGRAM, png, width=960)
    with Image.open(png) as image:
        assert image.size == (960, 540)
        assert image.mode == "RGBA"
