"""Deterministic course and lesson thumbnail PNG generation from code (E13-S04)."""

from __future__ import annotations

from pathlib import Path

from onebe_media.models import SceneSpec, TitleCard
from onebe_media.video.render import render_scene_still


def render_course_thumbnail(
    *,
    course_title: str,
    subtitle: str | None,
    game_label: str,
    out_png: Path,
) -> float:
    """Render the 16:9 course thumbnail PNG using the brand title card template."""
    spec = SceneSpec(
        id="course_thumb",
        template="title_card",
        visual=TitleCard(title=course_title[:100], subtitle=subtitle[:160] if subtitle else None),
        duration_s=3.0,
        lesson_label=game_label[:60],
    )
    return render_scene_still(spec, out_png)


def render_lesson_thumbnail(
    *,
    lesson_id: str,
    lesson_title: str,
    module_label: str,
    subtitle: str | None,
    out_png: Path,
) -> float:
    """Render the 16:9 video thumbnail PNG for a lesson."""
    spec = SceneSpec(
        id=f"thumb_{lesson_id[:28]}",
        template="title_card",
        visual=TitleCard(title=lesson_title[:100], subtitle=subtitle[:160] if subtitle else None),
        duration_s=3.0,
        lesson_label=module_label[:60],
    )
    return render_scene_still(spec, out_png)
