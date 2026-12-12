"""Reusable motion-graphics choreography and smooth transition engine (ONEBE-STD-VID-001).

Converts narration-timed storyboard slides into an animated keyframe sequence with:
- Eased scene entrance choreography (accent bar sweeps, title glides, subject hero animations)
- Narration-synchronized progressive element reveals & active spotlighting (bullets, diagram steps,
  tactical routes, chart growth, comparison focus, pulsing markers)
- Smooth inter-scene transitions (dissolve, slide_left, wipe_left) blending cleanly into the
  opening entrance frame with monotonic route progression and exact A/V duration preservation
- Per-scene render caching, zero PNG decode churn, and pixel-entropy blank-frame detection
"""

from __future__ import annotations

import io
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

import numpy as np
from PIL import Image, ImageDraw

from onebe_api.scene_renderer import (
    LayoutTelemetry,
    MotionState,
    compose_scene_image,
    ease_in_out_cubic,
    render_scene_base,
)
from onebe_api.visual_styles import ExportProfile, VisualStyleSpec


@dataclass(frozen=True)
class TimelineSlideInput:
    """Minimal slide descriptor consumed by the motion engine."""

    scene_index: int
    scene_doc: Mapping[str, Any]
    caption_text: str | None
    duration_s: float
    progress: float


@dataclass
class MotionRenderResult:
    """Rendered frame sequence plus layout/animation telemetry."""

    frames: list[tuple[bytes, float]]
    layout_reports: list[dict[str, Any]] = field(default_factory=list)
    transition_count: int = 0
    animated_keyframe_count: int = 0
    scene_blank_flags: list[bool] = field(default_factory=list)


def _encode_png(image: Image.Image) -> bytes:
    buf = io.BytesIO()
    image.save(buf, format="PNG", compress_level=1)
    return buf.getvalue()


def _frame_pixel_std(image: Image.Image) -> float:
    """Compute luma standard deviation on a small downsampled copy to detect blank frames fast."""
    thumb = image.resize((160, 90)).convert("L")
    arr = np.asarray(thumb, dtype=np.float32)
    return float(np.std(arr))


def _blend_transition_frame(
    img_from: Image.Image,
    img_to: Image.Image,
    *,
    t: float,
    transition_style: str,
    accent_hex: str,
) -> Image.Image:
    """Generate one eased inter-scene transition frame (dissolve, slide_left, or wipe_left)."""
    e = ease_in_out_cubic(t)
    w, h = img_to.width, img_to.height
    if img_from.size != img_to.size:
        img_from = img_from.resize((w, h))

    if transition_style == "slide_left":
        shift = round(w * e)
        out = Image.new("RGB", (w, h))
        if shift < w:
            out.paste(img_from, (-shift, 0))
        if shift > 0:
            out.paste(img_to, (w - shift, 0))
        if 4 < shift < w - 4:
            d = ImageDraw.Draw(out)
            edge_x = w - shift
            d.rectangle([edge_x - 3, 0, edge_x + 3, h], fill=accent_hex)
        return out

    if transition_style == "wipe_left":
        cut = round(w * e)
        out = img_from.copy()
        if cut > 0:
            crop = img_to.crop((0, 0, cut, h))
            out.paste(crop, (0, 0))
        if 4 < cut < w - 4:
            d = ImageDraw.Draw(out)
            d.rectangle([cut - 4, 0, cut + 4, h], fill=accent_hex)
        return out

    # Default: smooth cross-dissolve
    return Image.blend(img_from, img_to, e)


def _count_visual_elements(scene_doc: Mapping[str, Any]) -> int:
    visual = scene_doc.get("visual") or {}
    kind = str(visual.get("kind") or "")
    if kind == "bullet_points":
        return max(1, len(visual.get("items") or []))
    if kind == "diagram":
        return max(1, len(visual.get("nodes") or []))
    if kind == "chart":
        cats = visual.get("categories") or []
        return max(1, len(cats))
    if kind == "comparison":
        return 2
    if kind == "tactical_map":
        return max(1, len(visual.get("paths") or []))
    return 1


def _effective_motion_key(
    visual_kind: str, motion: MotionState
) -> tuple[float, int | None, int | None, float, float]:
    """Build a cache key capturing only motion axes that visibly change this scene kind."""
    ent = round(motion.entrance, 3)
    if visual_kind in {"title_card", "callout"}:
        pulse = round(motion.pulse_phase, 2) if visual_kind == "title_card" else 0.0
        return (ent, None, None, 1.0, pulse)
    if visual_kind in {"bullet_points", "comparison"}:
        return (ent, motion.reveal_count, motion.focus_index, 1.0, 0.0)
    return (
        ent,
        motion.reveal_count,
        motion.focus_index,
        round(motion.route_progress, 3),
        round(motion.pulse_phase, 2),
    )


def build_animated_scene_frames(
    slides: Sequence[TimelineSlideInput],
    *,
    lesson_title: str,
    course_title: str,
    total_scenes: int,
    style: VisualStyleSpec,
    profile: ExportProfile,
    fast_mode: bool = False,
) -> MotionRenderResult:
    """Build an animated, beat-synchronized, smooth-transition frame timeline for FFmpeg.

    Preserves the exact total duration of ``slides`` so narration and WebVTT captions remain
    frame-accurate while adding entrance choreography, progressive reveals, and inter-scene
    transitions without visual rewinds or redundant PNG decode churn.
    """
    if not slides:
        return MotionRenderResult(frames=[])

    scene_groups: list[list[TimelineSlideInput]] = []
    for sl in slides:
        if not scene_groups or scene_groups[-1][0].scene_index != sl.scene_index:
            scene_groups.append([sl])
        else:
            scene_groups[-1].append(sl)

    entrance_steps = 2 if fast_mode else 5
    transition_steps = 2 if fast_mode else 5
    transition_dur = 0.24 if fast_mode else 0.36
    entrance_dur = 0.24 if fast_mode else 0.40

    all_frames: list[tuple[bytes, float]] = []
    layout_reports: list[dict[str, Any]] = []
    blank_flags: list[bool] = []
    transition_count = 0
    animated_keyframes = 0
    prev_scene_end_img: Image.Image | None = None

    for group in scene_groups:
        first_slide = group[0]
        scene_doc = first_slide.scene_doc
        scene_idx = first_slide.scene_index
        visual_kind = str((scene_doc.get("visual") or {}).get("kind") or "title_card")
        n_elem = _count_visual_elements(scene_doc)
        n_segs = max(1, len(group))

        base_cache: dict[tuple[float, int | None, int | None, float, float], Image.Image] = {}

        def _get_base(
            motion: MotionState,
            *,
            telemetry: LayoutTelemetry | None = None,
            _doc: Mapping[str, Any] = scene_doc,
            _idx: int = scene_idx,
            _kind: str = visual_kind,
            _cache: dict[
                tuple[float, int | None, int | None, float, float], Image.Image
            ] = base_cache,
        ) -> Image.Image:
            key = _effective_motion_key(_kind, motion)
            if telemetry is None and key in _cache:
                return _cache[key]
            img = render_scene_base(
                _doc,
                lesson_title=lesson_title,
                course_title=course_title,
                scene_index=_idx,
                total_scenes=total_scenes,
                style=style,
                profile=profile,
                motion=motion,
                telemetry=telemetry,
            )
            _cache[key] = img
            return img

        # Collect steady-state layout telemetry once on the final fully-revealed state of the scene.
        steady_telemetry = LayoutTelemetry()
        steady_motion = MotionState(
            entrance=1.0,
            reveal_count=n_elem,
            focus_index=max(0, n_elem - 1),
            route_progress=1.0,
            pulse_phase=0.5,
        )
        steady_base = _get_base(steady_motion, telemetry=steady_telemetry)
        luma_std = _frame_pixel_std(steady_base)
        is_blank = luma_std < 8.0
        blank_flags.append(is_blank)
        report = steady_telemetry.to_dict()
        report["scene_index"] = scene_idx
        report["luma_std"] = round(luma_std, 2)
        report["blank_frame_detected"] = is_blank
        layout_reports.append(report)

        last_rendered_img: Image.Image | None = None
        last_route_progress = 0.0

        for seg_idx, slide in enumerate(group):
            remaining = max(1.0 / max(1, profile.fps), float(slide.duration_s))
            frac = (seg_idx + 1) / float(n_segs)
            reveal_count = max(1, min(n_elem, round(frac * n_elem)))
            focus_index = min(n_elem - 1, int((seg_idx * n_elem) / float(n_segs)))
            route_progress = max(last_route_progress, min(1.0, 0.35 + 0.65 * frac))
            pulse_phase = (seg_idx * 0.25) % 1.0

            seg_motion = MotionState(
                entrance=1.0,
                reveal_count=reveal_count,
                focus_index=focus_index,
                route_progress=route_progress,
                pulse_phase=pulse_phase,
            )

            will_transition = (
                seg_idx == 0
                and prev_scene_end_img is not None
                and remaining > transition_dur + 0.15
            )
            will_entrance = seg_idx == 0 and (
                (remaining - (transition_dur if will_transition else 0.0)) > entrance_dur + 0.15
            )

            # 1. Inter-scene transition blends cleanly into the OPENING frame (first entrance
            #    frame if entrance runs, else seg_base) so there is zero backward snap/rewind.
            if will_transition and prev_scene_end_img is not None:
                step_d = transition_dur / transition_steps
                if will_entrance:
                    e0 = 1.0 / float(entrance_steps)
                    open_motion = MotionState(
                        entrance=e0,
                        reveal_count=1 if n_elem > 1 else n_elem,
                        focus_index=0,
                        route_progress=min(route_progress, 0.18 + 0.45 * e0),
                        pulse_phase=e0 * 0.35,
                    )
                    incoming_base = _get_base(open_motion)
                else:
                    incoming_base = _get_base(seg_motion)
                incoming_img = compose_scene_image(
                    incoming_base,
                    caption_text=slide.caption_text,
                    progress=slide.progress,
                    style=style,
                )
                for step_i in range(1, transition_steps + 1):
                    t_val = step_i / float(transition_steps + 1)
                    blended = _blend_transition_frame(
                        prev_scene_end_img,
                        incoming_img,
                        t=t_val,
                        transition_style=style.transition_style,
                        accent_hex=style.accent_primary,
                    )
                    all_frames.append((_encode_png(blended), step_d))
                    animated_keyframes += 1
                remaining -= transition_dur
                transition_count += 1

            # 2. Scene entrance choreography on seg 0 (progresses smoothly from e0 -> 1.0)
            if will_entrance:
                step_d = entrance_dur / entrance_steps
                for step_i in range(1, entrance_steps + 1):
                    e_t = step_i / float(entrance_steps)
                    ent_route = max(last_route_progress, min(route_progress, 0.18 + 0.45 * e_t))
                    ent_motion = MotionState(
                        entrance=e_t,
                        reveal_count=1 if n_elem > 1 else n_elem,
                        focus_index=0,
                        route_progress=ent_route,
                        pulse_phase=e_t * 0.35,
                    )
                    ent_img = compose_scene_image(
                        _get_base(ent_motion),
                        caption_text=slide.caption_text,
                        progress=slide.progress,
                        style=style,
                    )
                    all_frames.append((_encode_png(ent_img), step_d))
                    last_route_progress = ent_route
                    animated_keyframes += 1
                remaining -= entrance_dur

            # 3. Main segment hold (monotonic midpoint interpolation on long visual segments)
            if (
                not fast_mode
                and remaining >= 3.2
                and visual_kind in {"tactical_map", "chart", "diagram"}
            ):
                half_d = remaining / 2.0
                mid_route = max(last_route_progress, (last_route_progress + route_progress) / 2.0)
                mid_motion = MotionState(
                    entrance=1.0,
                    reveal_count=reveal_count,
                    focus_index=focus_index,
                    route_progress=mid_route,
                    pulse_phase=(pulse_phase + 0.15) % 1.0,
                )
                mid_img = compose_scene_image(
                    _get_base(mid_motion),
                    caption_text=slide.caption_text,
                    progress=max(0.0, slide.progress - 0.01),
                    style=style,
                )
                all_frames.append((_encode_png(mid_img), half_d))
                last_route_progress = mid_route
                animated_keyframes += 1
                remaining = half_d

            final_img = compose_scene_image(
                _get_base(seg_motion),
                caption_text=slide.caption_text,
                progress=slide.progress,
                style=style,
            )
            all_frames.append((_encode_png(final_img), remaining))
            last_route_progress = max(last_route_progress, route_progress)
            if seg_idx == n_segs - 1:
                last_rendered_img = final_img

        prev_scene_end_img = last_rendered_img

    return MotionRenderResult(
        frames=all_frames,
        layout_reports=layout_reports,
        transition_count=transition_count,
        animated_keyframe_count=animated_keyframes,
        scene_blank_flags=blank_flags,
    )
