"""Deterministic course and lesson thumbnail PNG generation from code (E13-S04)."""

from __future__ import annotations

import re
from pathlib import Path

from onebe_media.models import SceneSpec, TitleCard
from onebe_media.video.render import render_scene_still


def _safe_element_id(prefix: str, raw: str) -> str:
    cleaned = re.sub(r"[^a-z0-9_]", "_", raw.lower()).strip("_") or "item"
    head = f"{prefix}_{cleaned}"[:40]
    return head if head[0].isalpha() else f"x_{head[:38]}"


def _non_empty(value: str, fallback: str, max_len: int) -> str:
    trimmed = value[:max_len].strip()
    return trimmed or fallback


def render_course_thumbnail(
    *,
    course_title: str,
    subtitle: str | None,
    game_label: str,
    out_png: Path,
) -> float:
    """Render the 16:9 course thumbnail PNG using the brand title card template."""
    sub = subtitle[:160].strip() if subtitle else None
    spec = SceneSpec(
        id="course_thumb",
        template="title_card",
        visual=TitleCard(
            title=_non_empty(course_title, "Course", 100),
            subtitle=sub or None,
        ),
        duration_s=3.0,
        lesson_label=_non_empty(game_label, "ONEBE", 60),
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
    sub = subtitle[:160].strip() if subtitle else None
    spec = SceneSpec(
        id=_safe_element_id("thumb", lesson_id),
        template="title_card",
        visual=TitleCard(
            title=_non_empty(lesson_title, "Lesson", 100),
            subtitle=sub or None,
        ),
        duration_s=3.0,
        lesson_label=_non_empty(module_label, "Lesson", 60),
    )
    return render_scene_still(spec, out_png)
