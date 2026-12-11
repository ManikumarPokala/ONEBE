"""Render a lesson video: every scene clip, then assembly, with telemetry (CLAUDE.md:
log tokens, GPU-seconds and render time per generation run)."""

from __future__ import annotations

import json
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from onebe_media import TEMPLATE_VERSION
from onebe_media.models import CueTiming, SceneSpec
from onebe_media.video.assemble import assemble, probe
from onebe_media.video.render import render_scene


def render_video(
    specs: Sequence[SceneSpec],
    out_dir: Path,
    name: str = "lesson",
    *,
    narration: Path | None = None,
    cues: Sequence[CueTiming] | None = None,
) -> dict[str, Any]:
    """Render ``specs`` in order into ``out_dir/<name>.mp4`` (and ``.vtt``).

    Returns the telemetry dict, also written to ``out_dir/<name>.telemetry.json``. Scenes
    render serially here; production runs one Cloud Run Jobs task per scene (ADR 0007).
    """
    start = time.perf_counter()
    clips_dir = out_dir / "clips"
    scenes = [render_scene(spec, clips_dir) for spec in specs]
    result = assemble(
        [s.path for s in scenes], out_dir / f"{name}.mp4", narration=narration, cues=cues
    )
    telemetry: dict[str, Any] = {
        "template_version": TEMPLATE_VERSION,
        "video": result.mp4.name,
        "subtitles": result.vtt.name if result.vtt else None,
        "scenes": [s.telemetry() for s in scenes],
        "scene_render_wall_s": round(sum(s.render_wall_s for s in scenes), 3),
        "scene_render_cpu_s": round(sum(s.render_cpu_s for s in scenes), 3),
        "assembly_wall_s": round(result.assembly_wall_s, 3),
        "assembly_cpu_s": round(result.assembly_cpu_s, 3),
        "video_render_wall_s": round(time.perf_counter() - start, 3),
        "duration_s": round(result.duration_s, 3),
        "output": probe(result.mp4),
        "loudness_input": result.loudness,
        # Code-rendered templates use no model and no GPU (CLAUDE.md Rule 1).
        "tokens": 0,
        "gpu_seconds": 0.0,
    }
    (out_dir / f"{name}.telemetry.json").write_text(
        json.dumps(telemetry, indent=2) + "\n", encoding="utf-8"
    )
    return telemetry
