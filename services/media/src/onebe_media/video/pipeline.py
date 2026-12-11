"""Render a lesson video: every scene clip, then assembly, with telemetry (CLAUDE.md:
log tokens, GPU-seconds and render time per generation run)."""

from __future__ import annotations

import hashlib
import json
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from onebe_media import TEMPLATE_VERSION
from onebe_media.models import CueTiming, SceneSpec
from onebe_media.video import canvas as cv
from onebe_media.video.assemble import assemble, probe
from onebe_media.video.render import CLIP_EXTENSION, SceneRender, render_scene


def spec_fingerprint(spec: SceneSpec) -> str:
    """Stable hash of ``TEMPLATE_VERSION`` and ``spec`` for incremental clip reuse (E11-S04)."""
    payload = f"{TEMPLATE_VERSION}:{spec.model_dump_json()}".encode()
    return hashlib.sha256(payload).hexdigest()


def render_video(
    specs: Sequence[SceneSpec],
    out_dir: Path,
    name: str = "lesson",
    *,
    narration: Path | None = None,
    cues: Sequence[CueTiming] | None = None,
    reuse_clips: bool = False,
) -> dict[str, Any]:
    """Render ``specs`` in order into ``out_dir/<name>.mp4`` (and ``.vtt``).

    When ``reuse_clips=True``, existing clips whose ``<id>.sha256`` matches ``spec`` are
    reused instead of re-invoking Manim (E11-S04 single-scene regeneration).
    Returns the telemetry dict, also written to ``out_dir/<name>.telemetry.json``.
    """
    start = time.perf_counter()
    clips_dir = out_dir / "clips"
    clips_dir.mkdir(parents=True, exist_ok=True)

    scenes: list[SceneRender] = []
    reused_ids: set[str] = set()
    fingerprints: dict[str, str] = {}
    for spec in specs:
        fp = spec_fingerprint(spec)
        fingerprints[spec.id] = fp
        clip_path = clips_dir / f"{spec.id}{CLIP_EXTENSION}"
        fp_path = clips_dir / f"{spec.id}.sha256"
        if (
            reuse_clips
            and clip_path.exists()
            and fp_path.exists()
            and fp_path.read_text(encoding="utf-8").strip() == fp
        ):
            clip_info = probe(clip_path)
            frames = round(float(clip_info.get("duration_s", spec.duration_s)) * cv.FPS)
            scenes.append(
                SceneRender(
                    scene_id=spec.id,
                    template=spec.template,
                    path=clip_path,
                    frames=frames,
                    render_wall_s=0.0,
                    render_cpu_s=0.0,
                )
            )
            reused_ids.add(spec.id)
        else:
            rendered = render_scene(spec, clips_dir)
            fp_path.write_text(fp + "\n", encoding="utf-8")
            scenes.append(rendered)

    result = assemble(
        [s.path for s in scenes], out_dir / f"{name}.mp4", narration=narration, cues=cues
    )
    scene_telemetry = [
        {
            **s.telemetry(),
            "reused": s.scene_id in reused_ids,
            "fingerprint": fingerprints[s.scene_id],
        }
        for s in scenes
    ]
    telemetry: dict[str, Any] = {
        "template_version": TEMPLATE_VERSION,
        "video": result.mp4.name,
        "subtitles": result.vtt.name if result.vtt else None,
        "scenes": scene_telemetry,
        "reused_scene_count": len(reused_ids),
        "rendered_scene_count": len(scenes) - len(reused_ids),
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
