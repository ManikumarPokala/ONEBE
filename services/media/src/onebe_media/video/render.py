"""Render scene clips and stills with Manim CE, with render-time telemetry.

Each scene renders to its own lossless intermediate clip (H.264 RGB at QP 0 in a QuickTime
container, ADR 0007), so a changed scene re-renders alone and only the cheap assembly step
re-runs. Manim's cache is disabled: every render starts from the spec.
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from manim import Scene, tempconfig

from onebe_media import fonts
from onebe_media.models import SceneSpec, TacticalMap
from onebe_media.telemetry import Stopwatch
from onebe_media.theme import theme
from onebe_media.video import canvas as cv
from onebe_media.video.scenes import BrandScene, DiagramStill, LogoStill

CLIP_EXTENSION = ".mov"


@dataclass(frozen=True, slots=True)
class SceneRender:
    scene_id: str
    template: str
    path: Path
    frames: int
    render_wall_s: float
    render_cpu_s: float = 0.0

    def telemetry(self) -> dict[str, Any]:
        return {
            "scene_id": self.scene_id,
            "template": self.template,
            "frames": self.frames,
            "duration_s": self.frames / cv.FPS,
            "render_wall_s": round(self.render_wall_s, 3),
            "render_cpu_s": round(self.render_cpu_s, 3),
        }


def _config(
    work: Path,
    name: str,
    *,
    still: bool,
    transparent: bool = False,
    size: tuple[int, int] = (cv.WIDTH, cv.HEIGHT),
) -> dict[str, Any]:
    cfg: dict[str, Any] = {
        "pixel_width": size[0],
        "pixel_height": size[1],
        "frame_rate": cv.FPS,
        "background_color": theme().color("board"),
        "media_dir": str(work),
        "output_file": name,
        "disable_caching": True,
        "verbosity": "WARNING",
        "progress_bar": "none",
        "transparent": transparent,
    }
    if still:
        cfg.update({"write_to_movie": False, "save_last_frame": True, "format": "png"})
    else:
        cfg.update(
            {
                "write_to_movie": True,
                "save_last_frame": False,
                "format": "mov",
                "video_codec": "libx264rgb",
                "pixel_format": "rgb24",
                "video_encoder_options": {"qp": "0", "preset": "veryfast"},
            }
        )
    return cfg


def _run(scene_factory: Any, cfg: dict[str, Any]) -> tuple[Scene, Stopwatch]:
    fonts.register_for_pango()
    with Stopwatch() as sw, tempconfig(cfg):
        scene = scene_factory()
        scene.render()
    return scene, sw


def render_scene(spec: SceneSpec, out_dir: Path) -> SceneRender:
    """Render one scene to ``out_dir/<id>.mov`` and return its telemetry."""
    out_dir.mkdir(parents=True, exist_ok=True)
    work = out_dir / ".manim" / spec.id
    shutil.rmtree(work, ignore_errors=True)
    scene, sw = _run(lambda: BrandScene(spec), _config(work, spec.id, still=False))
    produced = Path(scene.renderer.file_writer.movie_file_path)
    target = out_dir / f"{spec.id}{CLIP_EXTENSION}"
    shutil.move(produced, target)
    shutil.rmtree(work, ignore_errors=True)
    frames = round(spec.duration_s * cv.FPS)
    return SceneRender(spec.id, spec.template, target, frames, sw.wall_s, sw.cpu_s)


def render_scene_still(spec: SceneSpec, png: Path) -> float:
    """The scene's final frame as a PNG (route fully drawn). Returns wall seconds."""
    work = png.parent / ".manim" / f"{spec.id}-still"
    scene, sw = _run(lambda: BrandScene(spec, still=True), _config(work, png.stem, still=True))
    png.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(Path(scene.renderer.file_writer.image_file_path), png)
    shutil.rmtree(work, ignore_errors=True)
    return sw.wall_s


def render_diagram_png(data: TacticalMap, png: Path, width: int = 1920) -> float:
    """The tactics board alone, 16:9, transparent outside its rounded corners."""
    work = png.parent / ".manim" / f"{png.stem}-diagram"
    size = (width, round(width * 9 / 16))
    scene, sw = _run(
        lambda: DiagramStill(data), _config(work, png.stem, still=True, transparent=True, size=size)
    )
    png.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(Path(scene.renderer.file_writer.image_file_path), png)
    shutil.rmtree(work, ignore_errors=True)
    return sw.wall_s


def render_logo_png(
    png: Path, layout: str = "horizontal", variant: str = "full", include_letters: bool = True
) -> float:
    """The lockup (or mark, without letters) as a transparent PNG cropped to its drawing."""
    from PIL import Image

    work = png.parent / ".manim" / f"{png.stem}-logo"
    scene, sw = _run(
        lambda: LogoStill(layout, variant, include_letters),
        _config(work, png.stem, still=True, transparent=True, size=(3840, 2160)),
    )
    png.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(scene.renderer.file_writer.image_file_path) as image:
        rgba = image.convert("RGBA")
        bbox = rgba.getchannel("A").getbbox()
        (rgba.crop(bbox) if bbox else rgba).save(png, optimize=True)
    shutil.rmtree(work, ignore_errors=True)
    return sw.wall_s
