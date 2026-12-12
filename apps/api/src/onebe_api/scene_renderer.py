"""Subject-aware, responsive, motion-capable ONEBE storyboard scene renderer (Pillow + Archivo).

Renders every schema-valid ``storyboard-scene.schema.json`` visual kind (``title_card``,
``bullet_points``, ``tactical_map``, ``diagram``, ``chart``, ``comparison``, ``callout``) across
all configurable export profiles (16:9 1080p/720p/4K, 9:16 portrait, 1:1 square) and subject-aware
visual styles (``programming_studio``, ``ai_ml_lab``, ``math_science_board``, ``business_briefing``,
``gaming_tactical``, ``language_studio``, ``editorial_clean``).

Eliminates static-slide defects (header/badge collisions, heading/motif overlap, tactical map
label collisions, mid-word truncation, and oversized empty boxes) while emitting structured
``LayoutTelemetry`` for automated visual QA.
"""

from __future__ import annotations

import contextlib
import io
import itertools
import math
import re
import threading
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from onebe_api.visual_styles import (
    DEFAULT_EXPORT_PROFILE_ID,
    DEFAULT_VISUAL_STYLE_ID,
    EXPORT_PROFILE_MAP,
    VISUAL_STYLE_MAP,
    ExportProfile,
    VisualStyleSpec,
)

WIDTH = 1920
HEIGHT = 1080

# Legacy ONEBE palette constants retained for backward compatibility with existing callers/tests.
BG_BOARD = "#F2F5F4"
BG_SURFACE = "#FFFFFF"
INK = "#17212B"
MUTED = "#4D5B66"
ROUTE = "#0D6A57"
TEAL = "#0F7F7A"
AMBER = "#F0B23A"
EMBER = "#B8461B"
DANGER = "#B3261E"
INFO = "#1F5EA8"
GRID = "#D3DCD9"
SAFE_TINT = "#E1F0EC"
DANGER_TINT = "#FBE9E7"
INFO_TINT = "#E6EEF8"
GOLD_TINT = "#FDF6E2"

FreeFont = ImageFont.FreeTypeFont | ImageFont.ImageFont
_FONT_CACHE = threading.local()

_PLACEHOLDER_PATTERNS = re.compile(
    r"\b(?:lorem ipsum|todo|tbd|placeholder text|insert text here|sample text)\b", re.IGNORECASE
)
_CODE_LINE_HINT = re.compile(
    r"(?:\bdef\s+\w+|\bclass\s+\w+|\bimport\s+\w+|\bSELECT\s+|\bconst\s+|\blet\s+|=>|^\$\s+|`[^`]+`|\(\)\s*[:{]|;\s*$)"
)
_MATH_LINE_HINT = re.compile(r"(?:[=≈≠≤≥∑∫√±\u00d7÷→]|f\([a-z]\)|\^[0-9a-z]|\\[a-z]+)")


@dataclass(frozen=True)
class MotionState:
    """Declarative motion state driving beat-synchronized progressive animations."""

    entrance: float = 1.0  # 0.0 -> 1.0 cubic ease-out scene entrance
    reveal_count: int | None = None  # Number of revealed list/diagram/comparison items
    focus_index: int | None = None  # 0-based active spotlight index
    route_progress: float = 1.0  # 0.0 -> 1.0 animated route / arrow / chart growth
    pulse_phase: float = 0.0  # 0.0 -> 1.0 beacon / cursor pulse phase


@dataclass
class LayoutTelemetry:
    """Measured layout facts recorded during rendering for automated visual QA."""

    scene_kind: str = "title_card"
    visual_style: str = DEFAULT_VISUAL_STYLE_ID
    width: int = WIDTH
    height: int = HEIGHT
    element_count: int = 0
    truncated_labels: list[str] = field(default_factory=list)
    collisions: list[str] = field(default_factory=list)
    placeholder_hits: list[str] = field(default_factory=list)
    placed_boxes: list[tuple[float, float, float, float]] = field(default_factory=list)

    def record_text(self, text: str) -> None:
        if _PLACEHOLDER_PATTERNS.search(text):
            self.placeholder_hits.append(text[:80])

    def to_dict(self) -> dict[str, Any]:
        return {
            "scene_kind": self.scene_kind,
            "visual_style": self.visual_style,
            "width": self.width,
            "height": self.height,
            "element_count": self.element_count,
            "truncated_count": len(self.truncated_labels),
            "truncated_labels": self.truncated_labels[:6],
            "collision_count": len(self.collisions),
            "collisions": self.collisions[:6],
            "placeholder_hits": self.placeholder_hits[:6],
        }


def ease_out_cubic(t: float) -> float:
    clamped = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - clamped) ** 3


def ease_in_out_cubic(t: float) -> float:
    clamped = max(0.0, min(1.0, t))
    if clamped < 0.5:
        return 4.0 * clamped * clamped * clamped
    return 1.0 - ((-2.0 * clamped + 2.0) ** 3) / 2.0


def _hex_to_rgb(color: str) -> tuple[int, int, int]:
    c = color.lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    return int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)


def _blend_hex(c1: str, c2: str, t: float) -> str:
    r1, g1, b1 = _hex_to_rgb(c1)
    r2, g2, b2 = _hex_to_rgb(c2)
    f = max(0.0, min(1.0, t))
    r = round(r1 + (r2 - r1) * f)
    g = round(g1 + (g2 - g1) * f)
    b = round(b1 + (b2 - b1) * f)
    return f"#{r:02X}{g:02X}{b:02X}"


@cache
def _resolve_archivo_path() -> Path | None:
    rel = Path("design/brand/fonts/archivo/Archivo[wdth,wght].ttf")
    here = Path(__file__).resolve()
    candidates = [
        Path.cwd() / rel,
        Path("/app") / rel,
        *(parent / rel for parent in here.parents),
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


@cache
def _resolve_mono_font_path() -> Path | None:
    for candidate in (
        "/System/Library/Fonts/Supplemental/Courier New Bold.ttf",
        "/System/Library/Fonts/Menlo.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
    ):
        p = Path(candidate)
        if p.is_file():
            return p
    return None


def _font(size: int, weight: int = 500, *, mono: bool = False) -> FreeFont:
    safe_size = max(10, int(size))
    cache_map: dict[tuple[int, int, bool], FreeFont] | None = getattr(_FONT_CACHE, "fonts", None)
    if cache_map is None:
        cache_map = {}
        _FONT_CACHE.fonts = cache_map
    key = (safe_size, weight, mono)
    cached = cache_map.get(key)
    if cached is not None:
        return cached
    loaded: FreeFont | None = None
    if mono:
        mono_path = _resolve_mono_font_path()
        if mono_path is not None:
            with contextlib.suppress(OSError):
                loaded = ImageFont.truetype(str(mono_path), size=safe_size)
    if loaded is None:
        font_path = _resolve_archivo_path()
        if font_path is not None:
            ttf = ImageFont.truetype(str(font_path), size=safe_size)
            with contextlib.suppress(OSError):
                ttf.set_variation_by_axes([float(weight), 100.0])
            loaded = ttf
        else:
            for fallback in (
                "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
                if weight >= 600
                else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                "DejaVuSans.ttf",
            ):
                if Path(fallback).is_file() or fallback == "DejaVuSans.ttf":
                    try:
                        loaded = ImageFont.truetype(fallback, size=safe_size)
                        break
                    except OSError:
                        continue
            if loaded is None:
                loaded = ImageFont.load_default()
    cache_map[key] = loaded
    return loaded


def _text_size(draw: ImageDraw.ImageDraw, text: str, font: FreeFont) -> tuple[float, float]:
    box = draw.textbbox((0, 0), text, font=font)
    return float(box[2] - box[0]), float(box[3] - box[1])


def _wrap_lines(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: FreeFont,
    max_width: float,
    *,
    max_lines: int = 12,
    telemetry: LayoutTelemetry | None = None,
    allow_ellipsis: bool = True,
    record_truncation: bool = True,
) -> list[str]:
    clean = " ".join(text.split()).strip()
    if not clean:
        return []
    if telemetry is not None:
        telemetry.record_text(clean)
    lines: list[str] = []
    words = clean.split(" ")
    current = ""
    truncated = False
    single_word_overflow = False
    for idx, word in enumerate(words):
        candidate = word if not current else f"{current} {word}"
        w, _ = _text_size(draw, candidate, font)
        if w <= max_width or not current:
            if not current and w > max_width:
                single_word_overflow = True
            current = candidate
        else:
            lines.append(current)
            current = word
            if len(lines) >= max_lines:
                truncated = True
                break
        if idx == len(words) - 1 and current and len(lines) < max_lines:
            lines.append(current)
            current = ""
    if current and len(lines) < max_lines:
        lines.append(current)
    elif current or truncated:
        if lines and allow_ellipsis:
            tail = lines[-1]
            # Trim cleanly on word boundary where possible instead of mid-word clipping.
            while tail and _text_size(draw, f"{tail}…", font)[0] > max_width:
                tail = tail.rsplit(" ", 1)[0].rstrip(",;:-") if " " in tail else tail[:-1].rstrip()
            lines[-1] = f"{tail}…" if tail else "…"
        if telemetry is not None and record_truncation:
            telemetry.truncated_labels.append(clean[:60])
    if single_word_overflow and telemetry is not None and record_truncation:
        telemetry.truncated_labels.append(clean[:60])
    return lines


def _draw_wrapped(
    draw: ImageDraw.ImageDraw,
    pos: tuple[float, float],
    text: str,
    *,
    font: FreeFont,
    fill: str,
    max_width: float,
    line_height: float,
    max_lines: int = 6,
    anchor_x: str = "left",
    telemetry: LayoutTelemetry | None = None,
    allow_ellipsis: bool = True,
) -> float:
    x, y = pos
    lines = _wrap_lines(
        draw,
        text,
        font,
        max_width,
        max_lines=max_lines,
        telemetry=telemetry,
        allow_ellipsis=allow_ellipsis,
    )
    for line in lines:
        w, _ = _text_size(draw, line, font)
        if anchor_x == "center":
            lx = x - w / 2.0
        elif anchor_x == "right":
            lx = x - w
        else:
            lx = x
        draw.text((lx, y), line, font=font, fill=fill)
        y += line_height
    return y


def _rects_overlap(
    a: tuple[float, float, float, float], b: tuple[float, float, float, float], pad: float = 4.0
) -> bool:
    return not (
        a[2] + pad <= b[0] or b[2] + pad <= a[0] or a[3] + pad <= b[1] or b[3] + pad <= a[1]
    )


def _place_non_overlapping_box(
    candidates: Sequence[tuple[float, float, float, float]],
    bounds: tuple[float, float, float, float],
    occupied: list[tuple[float, float, float, float]],
    *,
    telemetry: LayoutTelemetry | None = None,
    label_name: str = "",
) -> tuple[float, float, float, float]:
    """Pick the first candidate box inside bounds that does not collide with occupied boxes."""
    bx0, by0, bx1, by1 = bounds
    clamped_candidates: list[tuple[float, float, float, float]] = []
    for x0, y0, x1, y1 in candidates:
        w = x1 - x0
        h = y1 - y0
        cx0 = max(bx0 + 6.0, min(bx1 - 6.0 - w, x0))
        cy0 = max(by0 + 6.0, min(by1 - 6.0 - h, y0))
        clamped_candidates.append((cx0, cy0, cx0 + w, cy0 + h))

    for cand in clamped_candidates:
        if not any(_rects_overlap(cand, occ) for occ in occupied):
            occupied.append(cand)
            return cand

    # Fallback: pick candidate with smallest overlap area and nudge vertically if needed.
    best = clamped_candidates[0]
    best_overlap = float("inf")
    for cand in clamped_candidates:
        area = 0.0
        for occ in occupied:
            ix = max(0.0, min(cand[2], occ[2]) - max(cand[0], occ[0]))
            iy = max(0.0, min(cand[3], occ[3]) - max(cand[1], occ[1]))
            area += ix * iy
        if area < best_overlap:
            best_overlap = area
            best = cand
    if best_overlap > 0.0 and telemetry is not None:
        telemetry.collisions.append(label_name or "label_overlap")
    occupied.append(best)
    return best


def _draw_shadow_card(
    draw: ImageDraw.ImageDraw,
    rect: tuple[float, float, float, float],
    *,
    radius: int,
    fill: str,
    outline: str,
    width: int,
    style: VisualStyleSpec,
    shadow_offset: int = 6,
) -> None:
    x0, y0, x1, y1 = rect
    shadow_col = (
        _blend_hex(style.bg_canvas, "#000000", 0.45)
        if style.is_dark
        else _blend_hex(style.bg_canvas, "#0F172A", 0.10)
    )
    draw.rounded_rectangle(
        [x0 + shadow_offset, y0 + shadow_offset, x1 + shadow_offset, y1 + shadow_offset],
        radius=radius,
        fill=shadow_col,
    )
    draw.rounded_rectangle([x0, y0, x1, y1], radius=radius, fill=fill, outline=outline, width=width)


def _draw_styled_background(
    draw: ImageDraw.ImageDraw,
    w: int,
    h: int,
    style: VisualStyleSpec,
) -> None:
    """Draw a subtle, subject-appropriate studio backdrop without distracting noise."""
    draw.rectangle([0, 0, w, h], fill=style.bg_canvas)
    u = min(w, h) / 1080.0
    pat = style.background_pattern

    # Subtle top-bar studio gradient accent strip
    top_strip_h = max(4, int(6 * u))
    draw.rectangle([0, 0, w, top_strip_h], fill=style.accent_primary)

    if pat in {"blueprint_grid", "tactical_radar"}:
        step = max(36, int(72 * u))
        for gx in range(step, w, step):
            draw.line([(gx, top_strip_h), (gx, h)], fill=style.grid, width=1)
        for gy in range(step, h, step):
            draw.line([(0, gy), (w, gy)], fill=style.grid, width=1)
        if pat == "tactical_radar":
            cx, cy = int(w * 0.84), int(h * 0.24)
            ring_col = _blend_hex(style.bg_canvas, style.accent_primary, 0.16)
            for rr in (int(120 * u), int(230 * u), int(340 * u)):
                draw.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=ring_col, width=2)
    elif pat in {"code_matrix", "editorial_mesh", "neural_nodes"}:
        step = max(40, int(64 * u))
        dot_col = _blend_hex(style.bg_canvas, style.border, 0.65)
        r = max(1, int(2 * u))
        for gx in range(step // 2, w, step):
            for gy in range(step // 2, h, step):
                draw.ellipse([gx - r, gy - r, gx + r, gy + r], fill=dot_col)
        if pat == "neural_nodes":
            glow_col = _blend_hex(style.bg_canvas, style.accent_secondary, 0.18)
            pts = [
                (int(w * 0.78), int(h * 0.16)),
                (int(w * 0.90), int(h * 0.24)),
                (int(w * 0.85), int(h * 0.36)),
                (int(w * 0.94), int(h * 0.44)),
            ]
            for a, b in itertools.pairwise(pts):
                draw.line([a, b], fill=glow_col, width=max(1, int(2 * u)))
            for px, py in pts:
                pr = max(4, int(7 * u))
                draw.ellipse([px - pr, py - pr, px + pr, py + pr], fill=glow_col)
    elif pat == "warm_linen":
        band_col = _blend_hex(style.bg_canvas, style.grid, 0.45)
        step = max(48, int(90 * u))
        for gy in range(step, h, step):
            draw.line([(0, gy), (w, gy)], fill=band_col, width=1)


def _draw_vector_icon(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    r: float,
    kind: str,
    *,
    fill: str,
) -> None:
    """Draw pure-vector geometric icons without relying on Unicode font glyph coverage."""
    stroke = max(2, round(r * 0.28))
    if kind == "star":
        pts: list[tuple[float, float]] = []
        for i in range(10):
            ang = -math.pi / 2.0 + i * math.pi / 5.0
            rad = r if i % 2 == 0 else r * 0.45
            pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
        draw.polygon(pts, fill=fill)
    elif kind == "diamond":
        pts = [(cx, cy - r), (cx + r * 0.82, cy), (cx, cy + r), (cx - r * 0.82, cy)]
        draw.polygon(pts, fill=fill)
    elif kind == "bang":
        bar_w = max(2.0, r * 0.24)
        draw.rounded_rectangle(
            [cx - bar_w, cy - r * 0.85, cx + bar_w, cy + r * 0.25], radius=2, fill=fill
        )
        dr = max(2.0, r * 0.24)
        draw.ellipse([cx - dr, cy + r * 0.50 - dr, cx + dr, cy + r * 0.50 + dr], fill=fill)
    elif kind == "check":
        draw.line(
            [
                (cx - r * 0.72, cy + r * 0.05),
                (cx - r * 0.18, cy + r * 0.58),
                (cx + r * 0.78, cy - r * 0.55),
            ],
            fill=fill,
            width=stroke,
            joint="curve",
        )
    elif kind == "cross":
        d = r * 0.62
        draw.line([(cx - d, cy - d), (cx + d, cy + d)], fill=fill, width=stroke)
        draw.line([(cx - d, cy + d), (cx + d, cy - d)], fill=fill, width=stroke)
    else:
        dr = max(3.0, r * 0.42)
        draw.ellipse([cx - dr, cy - dr, cx + dr, cy + dr], fill=fill)


def _draw_logo_mark(
    draw: ImageDraw.ImageDraw,
    x: float,
    y: float,
    size: float,
    *,
    style: VisualStyleSpec | None = None,
) -> None:
    """Geometric ONEBE route emblem (code-generated, matching brand/mark.svg)."""
    primary = style.accent_primary if style else ROUTE
    secondary = style.accent_secondary if style else AMBER
    dot_ink = style.bg_canvas if (style and style.is_dark) else INK
    r = size * 0.16
    start = (x + size * 0.18, y + size * 0.80)
    corner = (x + size * 0.18, y + size * 0.28)
    end = (x + size * 0.78, y + size * 0.28)
    draw.line([start, corner, end], fill=primary, width=max(3, int(size * 0.14)), joint="curve")
    draw.ellipse([start[0] - r, start[1] - r, start[0] + r, start[1] + r], fill=primary)
    outer_r = size * 0.22
    inner_r = size * 0.08
    draw.ellipse(
        [end[0] - outer_r, end[1] - outer_r, end[0] + outer_r, end[1] + outer_r],
        fill=secondary,
    )
    draw.ellipse(
        [end[0] - inner_r, end[1] - inner_r, end[0] + inner_r, end[1] + inner_r],
        fill=dot_ink,
    )


def _draw_header(
    draw: ImageDraw.ImageDraw,
    *,
    w: int,
    h: int,
    kicker: str,
    title: str,
    scene_index: int,
    total_scenes: int,
    style: VisualStyleSpec,
    motion: MotionState,
    telemetry: LayoutTelemetry | None = None,
    draw_title: bool = True,
) -> float:
    """Collision-free responsive header measuring right badges BEFORE clamping breadcrumb text."""
    u = min(w, h) / 1080.0
    pad_x = max(36.0, w * 0.05)
    top_y = max(28.0, 46.0 * u)

    _draw_logo_mark(draw, pad_x, top_y, max(28.0, 38.0 * u), style=style)

    # Measure right-side Scene badge first so kicker NEVER collides with it.
    right_limit = w - pad_x
    if total_scenes > 0:
        badge = f"Scene {scene_index} / {total_scenes}"
        b_font = _font(max(16, int(22 * u)), 600)
        bw, bh = _text_size(draw, badge, b_font)
        pill_w = bw + 32.0 * u
        pill_h = max(32.0, bh + 18.0 * u)
        bx0 = w - pad_x - pill_w
        by0 = top_y + (38.0 * u - pill_h) / 2.0
        draw.rounded_rectangle(
            [bx0, by0, bx0 + pill_w, by0 + pill_h],
            radius=max(8, int(10 * u)),
            fill=style.tint_primary,
            outline=style.accent_primary,
            width=max(1, int(2 * u)),
        )
        draw.text(
            (bx0 + 16.0 * u, by0 + (pill_h - bh) / 2.0 - 2.0 * u),
            badge,
            font=b_font,
            fill=style.accent_primary,
        )
        right_limit = bx0 - 24.0 * u

    kicker_x = pad_x + max(36.0, 52.0 * u)
    max_kicker_w = max(120.0, right_limit - kicker_x)
    kicker_font = _font(max(16, int(24 * u)), 600)
    kicker_lines = _wrap_lines(
        draw,
        kicker,
        kicker_font,
        max_kicker_w,
        max_lines=1,
        telemetry=telemetry,
        record_truncation=False,
    )
    if kicker_lines:
        draw.text(
            (kicker_x, top_y + 4.0 * u),
            kicker_lines[0],
            font=kicker_font,
            fill=style.ink_secondary,
        )

    if not draw_title:
        return top_y + max(48.0, 62.0 * u)

    slide_y = (1.0 - ease_out_cubic(motion.entrance)) * 18.0 * u
    title_y = top_y + max(48.0, 62.0 * u) + slide_y
    title_size = max(28, int((48 if h > w else 50) * u))
    y_after = _draw_wrapped(
        draw,
        (pad_x, title_y),
        title,
        font=_font(title_size, 700),
        fill=style.ink_primary,
        max_width=w - 2.0 * pad_x,
        line_height=title_size * 1.18,
        max_lines=2,
        telemetry=telemetry,
    )
    # Subtle animated accent underline bar under the title
    bar_w = max(48.0, 140.0 * u) * max(0.15, ease_out_cubic(motion.entrance))
    bar_y = y_after + 6.0 * u
    draw.rounded_rectangle(
        [pad_x, bar_y, pad_x + bar_w, bar_y + max(4.0, 5.0 * u)],
        radius=3,
        fill=style.accent_primary,
    )
    return bar_y + max(18.0, 22.0 * u)


def _draw_hero_motif(
    draw: ImageDraw.ImageDraw,
    rect: tuple[float, float, float, float],
    *,
    style: VisualStyleSpec,
    motion: MotionState,
) -> None:
    """Render subject-appropriate hero artwork inside the title card showcase panel."""
    x0, y0, x1, y1 = rect
    pw, ph = x1 - x0, y1 - y0
    u = min(pw, ph) / 620.0
    e = ease_out_cubic(motion.entrance)
    motif = style.hero_motif

    draw.rounded_rectangle(
        [x0, y0, x1, y1],
        radius=max(16, int(24 * u)),
        fill=style.bg_accent_panel,
        outline=style.accent_primary if style.is_dark else style.bg_accent_panel,
        width=max(2, int(3 * u)),
    )
    # Subtle interior grid lines
    g_col = _blend_hex(style.bg_accent_panel, "#FFFFFF", 0.08)
    step = max(36, int(72 * u))
    for gx in range(int(x0 + step), int(x1), step):
        draw.line([(gx, y0 + 8), (gx, y1 - 8)], fill=g_col, width=1)
    for gy in range(int(y0 + step), int(y1), step):
        draw.line([(x0 + 8, gy), (x1 - 8, gy)], fill=g_col, width=1)

    if motif == "terminal":
        # Dark IDE / Terminal chrome window
        wx0, wy0 = x0 + pw * 0.10, y0 + ph * 0.18 + (1.0 - e) * 28.0 * u
        wx1, wy1 = x1 - pw * 0.10, y1 - ph * 0.18 + (1.0 - e) * 28.0 * u
        draw.rounded_rectangle(
            [wx0, wy0, wx1, wy1],
            radius=max(10, int(14 * u)),
            fill="#0A101D",
            outline=style.accent_primary,
            width=max(2, int(2 * u)),
        )
        bar_h = max(24.0, 34.0 * u)
        draw.rounded_rectangle(
            [wx0, wy0, wx1, wy0 + bar_h], radius=max(10, int(14 * u)), fill="#162238"
        )
        for idx, dot_c in enumerate(("#F87171", "#FBBF24", "#34D399")):
            dx = wx0 + (18.0 + idx * 18.0) * u
            dy = wy0 + bar_h / 2.0
            dr = max(4.0, 5.5 * u)
            draw.ellipse([dx - dr, dy - dr, dx + dr, dy + dr], fill=dot_c)
        code_lines = [
            ("$ onebe run --lesson", "#38BDF8"),
            ("def solve(state):", "#A78BFA"),
            ("  metrics = evaluate(state)", "#E2E8F0"),
            ("  return optimize(metrics)", "#34D399"),
            ("[OK] checks passed [0 errors]", "#34D399"),
        ]
        m_font = _font(max(13, int(20 * u)), 600, mono=True)
        ly = wy0 + bar_h + 24.0 * u
        visible_n = max(1, round(len(code_lines) * max(0.35, e)))
        for ln, col in code_lines[:visible_n]:
            draw.text((wx0 + 22.0 * u, ly), ln, font=m_font, fill=col)
            ly += max(22.0, 34.0 * u)
    elif motif == "neural":
        layers = [3, 4, 4, 2]
        lx_positions = [x0 + pw * (0.18 + 0.64 * i / (len(layers) - 1)) for i in range(len(layers))]
        node_pos: list[list[tuple[float, float]]] = []
        for li, count in enumerate(layers):
            col_pts = []
            for ni in range(count):
                ny = y0 + ph * (0.24 + 0.52 * (ni + 0.5) / count)
                col_pts.append((lx_positions[li], ny))
            node_pos.append(col_pts)
        edge_col = _blend_hex(style.bg_accent_panel, style.accent_primary, 0.42)
        for l_a, l_b in itertools.pairwise(node_pos):
            for pa in l_a:
                for pb in l_b:
                    mid_x = pa[0] + (pb[0] - pa[0]) * e
                    mid_y = pa[1] + (pb[1] - pa[1]) * e
                    draw.line([pa, (mid_x, mid_y)], fill=edge_col, width=max(1, int(2 * u)))
        nr = max(8.0, 14.0 * u)
        for li, col_pts in enumerate(node_pos):
            col = style.accent_primary if li % 2 == 0 else style.accent_secondary
            for px, py in col_pts:
                draw.ellipse(
                    [px - nr, py - nr, px + nr, py + nr],
                    fill=col,
                    outline="#FFFFFF",
                    width=max(2, int(2 * u)),
                )
    elif motif == "blueprint":
        ax0, ay0 = x0 + pw * 0.14, y0 + ph * 0.18
        ax1, ay1 = x1 - pw * 0.12, y1 - ph * 0.18
        draw.line([(ax0, ay1), (ax1, ay1)], fill="#FFFFFF", width=max(2, int(3 * u)))
        draw.line([(ax0, ay0), (ax0, ay1)], fill="#FFFFFF", width=max(2, int(3 * u)))
        # Smooth mathematical curve drawn progressively with entrance e
        pts = []
        steps = 36
        limit = max(2, int(steps * max(0.25, e)))
        for s in range(limit + 1):
            t = s / steps
            px = ax0 + t * (ax1 - ax0)
            py = ay1 - (0.18 + 0.62 * (0.5 + 0.42 * math.sin(t * math.pi * 1.75 - 0.4))) * (
                ay1 - ay0
            )
            pts.append((px, py))
        if len(pts) >= 2:
            draw.line(pts, fill="#38BDF8", width=max(4, int(6 * u)), joint="curve")
            tx, ty = pts[-1]
            r = max(7.0, 11.0 * u)
            draw.ellipse(
                [tx - r, ty - r, tx + r, ty + r], fill="#FBBF24", outline="#FFFFFF", width=2
            )
        draw.text(
            (ax0 + 18.0 * u, ay0 + 8.0 * u),
            "f(x) = a · sin(ωx) + c",
            font=_font(max(16, int(24 * u)), 600, mono=True),
            fill="#E0F2FE",
        )
    elif motif == "executive":
        bx0, by0 = x0 + pw * 0.14, y0 + ph * 0.22
        bx1, by1 = x1 - pw * 0.14, y1 - ph * 0.20
        heights = [0.34, 0.52, 0.66, 0.88]
        bw = (bx1 - bx0) / (len(heights) * 1.65)
        gap = bw * 0.65
        for idx, frac in enumerate(heights):
            rx0 = bx0 + idx * (bw + gap)
            bar_h = (by1 - by0) * frac * max(0.2, e)
            col = style.accent_secondary if idx == len(heights) - 1 else "#34D399"
            draw.rounded_rectangle(
                [rx0, by1 - bar_h, rx0 + bw, by1],
                radius=max(6, int(8 * u)),
                fill=col,
            )
        draw.line([(bx0 - 8, by1), (bx1 + 8, by1)], fill="#FFFFFF", width=max(2, int(3 * u)))
        # Growth trend polyline above bars
        trend = [
            (bx0 + idx * (bw + gap) + bw / 2.0, by1 - (by1 - by0) * (frac + 0.08) * max(0.2, e))
            for idx, frac in enumerate(heights)
        ]
        draw.line(trend, fill="#FDE68A", width=max(3, int(4 * u)))
    elif motif == "tactical":
        cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        max_r = min(pw, ph) * 0.34
        for mult in (0.35, 0.68, 1.0):
            rr = max_r * mult
            draw.ellipse(
                [cx - rr, cy - rr, cx + rr, cy + rr],
                outline=_blend_hex(style.bg_accent_panel, style.accent_primary, 0.55),
                width=max(2, int(2 * u)),
            )
        draw.line(
            [(cx - max_r * 1.1, cy), (cx + max_r * 1.1, cy)],
            fill=_blend_hex(style.bg_accent_panel, "#FFFFFF", 0.2),
            width=1,
        )
        draw.line(
            [(cx, cy - max_r * 1.1), (cx, cy + max_r * 1.1)],
            fill=_blend_hex(style.bg_accent_panel, "#FFFFFF", 0.2),
            width=1,
        )
        p1 = (cx - max_r * 0.62, cy + max_r * 0.45)
        p2 = (cx - max_r * 0.05, cy - max_r * 0.20)
        p3 = (cx + max_r * 0.58, cy - max_r * 0.35)
        _draw_partial_polyline(
            draw,
            [p1, p2, p3],
            progress=max(0.25, e),
            fill=style.accent_primary,
            width=max(5, int(8 * u)),
        )
        dr = max(8.0, 12.0 * u)
        draw.ellipse([p1[0] - dr, p1[1] - dr, p1[0] + dr, p1[1] + dr], fill="#FFFFFF")
        pr = dr * (1.55 + 0.25 * math.sin(motion.pulse_phase * math.tau))
        draw.ellipse(
            [p3[0] - pr, p3[1] - pr, p3[0] + pr, p3[1] + pr],
            outline=style.accent_secondary,
            width=max(3, int(4 * u)),
        )
        draw.ellipse(
            [p3[0] - dr, p3[1] - dr, p3[0] + dr, p3[1] + dr],
            fill=style.accent_secondary,
        )
    elif motif == "language":
        cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        # Audio pronunciation waveform bars
        bars = [0.28, 0.55, 0.85, 0.48, 0.96, 0.68, 0.42, 0.78, 0.52, 0.30]
        bw = pw * 0.042
        gap = pw * 0.025
        total_w = len(bars) * bw + (len(bars) - 1) * gap
        sx = cx - total_w / 2.0
        for idx, amp in enumerate(bars):
            bh = ph * 0.36 * amp * max(0.25, e)
            col = "#FDE68A" if idx % 2 == 0 else "#FFFFFF"
            bx = sx + idx * (bw + gap)
            draw.rounded_rectangle(
                [bx, cy - bh / 2.0, bx + bw, cy + bh / 2.0],
                radius=max(4, int(bw / 2.0)),
                fill=col,
            )
    else:
        # Refined ONEBE route motif
        stroke = max(12, int(36 * u))
        p1 = (x0 + pw * 0.26, y0 + ph * 0.68)
        p2 = (x0 + pw * 0.26, y0 + ph * 0.38)
        p3 = (x0 + pw * 0.72, y0 + ph * 0.38)
        _draw_partial_polyline(
            draw, [p1, p2, p3], progress=max(0.25, e), fill="#FFFFFF", width=stroke
        )
        dot_r = max(14.0, 26.0 * u)
        draw.ellipse([p1[0] - dot_r, p1[1] - dot_r, p1[0] + dot_r, p1[1] + dot_r], fill="#FFFFFF")
        outer_r = max(28.0, 56.0 * u)
        inner_r = max(10.0, 18.0 * u)
        draw.ellipse(
            [p3[0] - outer_r, p3[1] - outer_r, p3[0] + outer_r, p3[1] + outer_r],
            fill=style.accent_secondary,
        )
        draw.ellipse(
            [p3[0] - inner_r, p3[1] - inner_r, p3[0] + inner_r, p3[1] + inner_r],
            fill=style.bg_accent_panel,
        )


def _draw_partial_polyline(
    draw: ImageDraw.ImageDraw,
    pts: Sequence[tuple[float, float]],
    *,
    progress: float,
    fill: str,
    width: int,
    dashed: bool = False,
    arrow_at_end: bool = False,
) -> tuple[float, float] | None:
    """Draw a polyline from 0..progress (0.0 to 1.0) with optional dashes and leading arrow."""
    if len(pts) < 2 or progress <= 0.0:
        return None
    seg_lens = [math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in itertools.pairwise(pts)]
    total = sum(seg_lens)
    if total <= 1e-6:
        return None
    target_len = total * max(0.05, min(1.0, progress))
    drawn: list[tuple[float, float]] = [pts[0]]
    acc = 0.0
    last_ang = 0.0
    for (a, b), slen in zip(itertools.pairwise(pts), seg_lens, strict=True):
        if slen <= 1e-6:
            continue
        last_ang = math.atan2(b[1] - a[1], b[0] - a[0])
        if acc + slen <= target_len:
            drawn.append(b)
            acc += slen
        else:
            frac = (target_len - acc) / slen
            drawn.append((a[0] + (b[0] - a[0]) * frac, a[1] + (b[1] - a[1]) * frac))
            break

    if len(drawn) < 2:
        return None

    if dashed:
        for p_a, p_b in itertools.pairwise(drawn):
            dist = math.hypot(p_b[0] - p_a[0], p_b[1] - p_a[1])
            steps = max(1, int(dist / max(14.0, width * 3.0)))
            for k in range(0, steps, 2):
                t0 = k / steps
                t1 = min(1.0, (k + 1) / steps)
                draw.line(
                    [
                        (p_a[0] + (p_b[0] - p_a[0]) * t0, p_a[1] + (p_b[1] - p_a[1]) * t0),
                        (p_a[0] + (p_b[0] - p_a[0]) * t1, p_a[1] + (p_b[1] - p_a[1]) * t1),
                    ],
                    fill=fill,
                    width=width,
                )
    else:
        draw.line(drawn, fill=fill, width=width, joint="curve")

    tip = drawn[-1]
    if arrow_at_end:
        ah = max(12.0, width * 2.1)
        head = [
            (tip[0] + ah * 0.55 * math.cos(last_ang), tip[1] + ah * 0.55 * math.sin(last_ang)),
            (
                tip[0] - ah * math.cos(last_ang - 0.52),
                tip[1] - ah * math.sin(last_ang - 0.52),
            ),
            (
                tip[0] - ah * math.cos(last_ang + 0.52),
                tip[1] - ah * math.sin(last_ang + 0.52),
            ),
        ]
        draw.polygon(head, fill=fill)
    return tip


def _render_title_card(
    draw: ImageDraw.ImageDraw,
    visual: Mapping[str, Any],
    *,
    kicker: str,
    w: int,
    h: int,
    style: VisualStyleSpec,
    motion: MotionState,
    telemetry: LayoutTelemetry | None = None,
) -> None:
    u = min(w, h) / 1080.0
    e = ease_out_cubic(motion.entrance)
    pad_x = max(44.0, w * 0.06)
    is_tall = h >= w - 60

    _draw_styled_background(draw, w, h, style)

    # Brand lockup + subject pill
    top_y = max(36.0, 56.0 * u)
    _draw_logo_mark(draw, pad_x, top_y, max(32.0, 46.0 * u), style=style)
    draw.text(
        (pad_x + max(42.0, 62.0 * u), top_y + 4.0 * u),
        "ONEBE",
        font=_font(max(20, int(34 * u)), 800),
        fill=style.ink_primary,
    )
    # Subject family pill
    subj_lbl = style.subject_family.upper()
    sf = _font(max(13, int(18 * u)), 700)
    sw, sh = _text_size(draw, subj_lbl, sf)
    pill_x0 = w - pad_x - sw - 28.0 * u
    if pill_x0 > pad_x + 220.0 * u:
        draw.rounded_rectangle(
            [pill_x0, top_y + 2.0 * u, w - pad_x, top_y + sh + 20.0 * u],
            radius=max(8, int(10 * u)),
            fill=style.tint_primary,
            outline=style.accent_primary,
            width=max(1, int(2 * u)),
        )
        draw.text(
            (pill_x0 + 14.0 * u, top_y + 9.0 * u), subj_lbl, font=sf, fill=style.accent_primary
        )

    title = str(visual.get("title") or kicker)
    subtitle = str(visual.get("subtitle") or "").strip()

    if is_tall:
        text_y = top_y + max(72.0, 108.0 * u) + (1.0 - e) * 24.0 * u
        text_w = w - 2.0 * pad_x
        k_lines = _wrap_lines(
            draw,
            kicker,
            _font(max(18, int(28 * u)), 600),
            text_w,
            max_lines=1,
            telemetry=telemetry,
            record_truncation=False,
        )
        if k_lines:
            draw.text(
                (pad_x, text_y),
                k_lines[0],
                font=_font(max(18, int(28 * u)), 600),
                fill=style.accent_primary,
            )
            text_y += 42.0 * u
        next_y = _draw_wrapped(
            draw,
            (pad_x, text_y),
            title,
            font=_font(max(34, int(64 * u)), 800),
            fill=style.ink_primary,
            max_width=text_w,
            line_height=max(42.0, 76.0 * u),
            max_lines=3,
            telemetry=telemetry,
        )
        if subtitle:
            next_y = _draw_wrapped(
                draw,
                (pad_x, next_y + 18.0 * u),
                subtitle,
                font=_font(max(20, int(30 * u)), 400),
                fill=style.ink_secondary,
                max_width=text_w,
                line_height=max(26.0, 40.0 * u),
                max_lines=3,
                telemetry=telemetry,
            )
        hero_top = max(next_y + 36.0 * u, h * 0.44)
        hero_bot = h - max(180.0, 210.0 * u)
        if hero_bot - hero_top > 180.0:
            _draw_hero_motif(
                draw, (pad_x, hero_top, w - pad_x, hero_bot), style=style, motion=motion
            )
    else:
        # Landscape 16:9: Left editorial column + right hero visual showcase card
        split_x = w * 0.58
        text_w = split_x - pad_x - 44.0 * u
        slide_offset = (1.0 - e) * 28.0 * u
        text_y = h * 0.25 + slide_offset

        # Accent pill bar above title
        draw.rounded_rectangle(
            [pad_x, text_y - 26.0 * u, pad_x + 96.0 * u * max(0.2, e), text_y - 18.0 * u],
            radius=4,
            fill=style.accent_secondary,
        )
        k_lines = _wrap_lines(
            draw,
            kicker,
            _font(max(16, int(28 * u)), 600),
            text_w,
            max_lines=1,
            telemetry=telemetry,
            record_truncation=False,
        )
        if k_lines:
            draw.text(
                (pad_x, text_y),
                k_lines[0],
                font=_font(max(16, int(28 * u)), 600),
                fill=style.accent_primary,
            )
        next_y = _draw_wrapped(
            draw,
            (pad_x, text_y + 46.0 * u),
            title,
            font=_font(max(30, int(68 * u)), 800),
            fill=style.ink_primary,
            max_width=text_w,
            line_height=max(36.0, 80.0 * u),
            max_lines=3,
            telemetry=telemetry,
        )
        if subtitle:
            _draw_wrapped(
                draw,
                (pad_x, next_y + 22.0 * u),
                subtitle,
                font=_font(max(18, int(30 * u)), 400),
                fill=style.ink_secondary,
                max_width=text_w,
                line_height=max(24.0, 42.0 * u),
                max_lines=3,
                telemetry=telemetry,
            )
        hero_rect = (split_x, top_y + 64.0 * u, w - pad_x, h - max(152.0, 174.0 * u))
        _draw_hero_motif(draw, hero_rect, style=style, motion=motion)

    if telemetry is not None:
        telemetry.element_count += 3


def _render_code_panel(
    draw: ImageDraw.ImageDraw,
    *,
    rect: tuple[float, float, float, float],
    heading: str,
    lines_text: Sequence[str],
    style: VisualStyleSpec,
    motion: MotionState,
    telemetry: LayoutTelemetry | None = None,
) -> None:
    """Render an authentic dark IDE / terminal code panel for Programming lessons."""
    x0, y0, x1, y1 = rect
    u = min(x1 - x0, y1 - y0) / 680.0
    _draw_shadow_card(
        draw,
        rect,
        radius=max(12, int(16 * u)),
        fill="#0B1324",
        outline=style.accent_primary,
        width=max(2, int(2 * u)),
        style=style,
    )
    bar_h = max(36.0, 44.0 * u)
    draw.rounded_rectangle([x0, y0, x1, y0 + bar_h], radius=max(12, int(16 * u)), fill="#152238")
    draw.rectangle([x0, y0 + bar_h - 12.0, x1, y0 + bar_h], fill="#152238")
    for idx, dc in enumerate(("#F87171", "#FBBF24", "#34D399")):
        dx = x0 + (22.0 + idx * 22.0) * u
        dy = y0 + bar_h / 2.0
        dr = max(5.0, 6.0 * u)
        draw.ellipse([dx - dr, dy - dr, dx + dr, dy + dr], fill=dc)
    tab_font = _font(max(14, int(18 * u)), 600, mono=True)
    draw.text(
        (x0 + 96.0 * u, y0 + (bar_h - 20.0 * u) / 2.0), heading[:48], font=tab_font, fill="#94A3B8"
    )

    n = len(lines_text)
    reveal_n = n if motion.reveal_count is None else max(1, min(n, motion.reveal_count))
    focus = motion.focus_index if motion.focus_index is not None else (reveal_n - 1)
    avail_h = (y1 - y0) - bar_h - 36.0 * u
    row_h = min(104.0 * u, max(54.0 * u, avail_h / max(1, n)))
    m_font = _font(max(16, int(24 * u)), 500, mono=True)
    num_font = _font(max(14, int(20 * u)), 600, mono=True)

    cy = y0 + bar_h + 18.0 * u
    for idx, line in enumerate(lines_text):
        is_revealed = idx < reveal_n
        is_active = idx == focus
        if is_active:
            draw.rounded_rectangle(
                [x0 + 12.0 * u, cy - 6.0 * u, x1 - 12.0 * u, cy + row_h - 10.0 * u],
                radius=8,
                fill="#1D3252",
            )
            draw.rectangle(
                [x0 + 12.0 * u, cy - 6.0 * u, x0 + 18.0 * u, cy + row_h - 10.0 * u],
                fill=style.accent_primary,
            )
        num_col = style.accent_primary if is_active else "#475569"
        txt_col = "#F8FAFC" if is_active else ("#CBD5E1" if is_revealed else "#334155")
        draw.text((x0 + 28.0 * u, cy + 6.0 * u), f"{idx + 1:02d}", font=num_font, fill=num_col)
        _draw_wrapped(
            draw,
            (x0 + 78.0 * u, cy + 4.0 * u),
            line,
            font=m_font,
            fill=txt_col,
            max_width=(x1 - x0) - 108.0 * u,
            line_height=max(22.0, 30.0 * u),
            max_lines=2,
            telemetry=telemetry,
        )
        cy += row_h
        if telemetry is not None:
            telemetry.element_count += 1


def _render_bullet_points(
    draw: ImageDraw.ImageDraw,
    visual: Mapping[str, Any],
    *,
    kicker: str,
    scene_index: int,
    total_scenes: int,
    w: int,
    h: int,
    style: VisualStyleSpec,
    motion: MotionState,
    telemetry: LayoutTelemetry | None = None,
) -> None:
    u = min(w, h) / 1080.0
    pad_x = max(36.0, w * 0.05)
    is_tall = h >= w - 60
    heading = str(visual.get("heading") or "Key Concepts")
    items = list(visual.get("items") or [])[:6]
    item_texts = [
        str(it.get("text") or "").strip() for it in items if str(it.get("text") or "").strip()
    ]
    n_items = len(item_texts)

    _draw_styled_background(draw, w, h, style)
    y_after_hdr = _draw_header(
        draw,
        w=w,
        h=h,
        kicker=kicker,
        title=heading,
        scene_index=scene_index,
        total_scenes=total_scenes,
        style=style,
        motion=motion,
        telemetry=telemetry,
        draw_title=is_tall,
    )

    bottom_safe = h - max(156.0, 174.0 * u)
    code_mode = (
        style.id == "programming_studio"
        and n_items >= 2
        and sum(1 for t in item_texts if _CODE_LINE_HINT.search(t)) >= 2
    )
    math_mode = (
        style.id == "math_science_board"
        and n_items >= 2
        and sum(1 for t in item_texts if _MATH_LINE_HINT.search(t)) >= 2
    )

    if is_tall:
        stage_x0, stage_y0, stage_x1, stage_y1 = (
            pad_x,
            y_after_hdr + 10.0 * u,
            w - pad_x,
            bottom_safe,
        )
    else:
        # Left rail: Heading + dynamic motif placed safely BELOW measured heading bottom!
        rail_w = w * 0.28
        rail_y = y_after_hdr + 34.0 * u + (1.0 - ease_out_cubic(motion.entrance)) * 18.0 * u
        head_end = _draw_wrapped(
            draw,
            (pad_x, rail_y),
            heading,
            font=_font(max(28, int(48 * u)), 700),
            fill=style.ink_primary,
            max_width=rail_w,
            line_height=max(34.0, 58.0 * u),
            max_lines=4,
            telemetry=telemetry,
        )
        motif_y = head_end + 26.0 * u
        bar_len = min(rail_w * 0.72, 220.0 * u) * max(0.2, ease_out_cubic(motion.entrance))
        draw.line(
            [(pad_x + 12.0 * u, motif_y), (pad_x + 12.0 * u + bar_len, motif_y)],
            fill=style.accent_primary,
            width=max(4, int(6 * u)),
        )
        r_dot = max(7.0, 10.0 * u)
        draw.ellipse(
            [pad_x + 12.0 * u - r_dot, motif_y - r_dot, pad_x + 12.0 * u + r_dot, motif_y + r_dot],
            fill=style.accent_primary,
        )
        r_ring = max(10.0, 14.0 * u)
        ex = pad_x + 12.0 * u + bar_len
        draw.ellipse(
            [ex - r_ring, motif_y - r_ring, ex + r_ring, motif_y + r_ring],
            outline=style.accent_secondary,
            width=max(4, int(6 * u)),
        )

        # Step tracker badge under motif
        if n_items > 0:
            active_idx = (
                min(n_items, motion.focus_index + 1)
                if motion.focus_index is not None
                else (
                    min(n_items, motion.reveal_count)
                    if motion.reveal_count is not None
                    else n_items
                )
            )
            tracker = f"Point {active_idx} of {n_items}"
            tf = _font(max(15, int(22 * u)), 600)
            draw.text((pad_x, motif_y + 34.0 * u), tracker, font=tf, fill=style.ink_secondary)

        stage_x0 = pad_x + rail_w + 48.0 * u
        stage_y0 = y_after_hdr + 14.0 * u
        stage_x1 = w - pad_x
        stage_y1 = bottom_safe

    if code_mode:
        _render_code_panel(
            draw,
            rect=(stage_x0, stage_y0, stage_x1, stage_y1),
            heading=heading,
            lines_text=item_texts,
            style=style,
            motion=motion,
            telemetry=telemetry,
        )
        return

    if not item_texts:
        return

    reveal_n = n_items if motion.reveal_count is None else max(1, min(n_items, motion.reveal_count))
    focus = motion.focus_index if motion.focus_index is not None else (reveal_n - 1)
    avail_h = max(240.0, stage_y1 - stage_y0)
    gap = max(12.0, (14.0 if n_items >= 5 else 20.0) * u)
    max_card_h = (224.0 if is_tall else 168.0) * u
    card_h = min(max_card_h, max(78.0 * u, (avail_h - gap * max(0, n_items - 1)) / max(1, n_items)))
    # Vertically center when fewer items so there is never an awkward top-crowded void
    total_stack_h = n_items * card_h + max(0, n_items - 1) * gap
    cur_y = stage_y0 + max(0.0, (avail_h - total_stack_h) * 0.35)

    compact = n_items >= 5 or card_h < 96.0 * u
    item_font = _font(
        max(18, int((26 if compact else 31) * u)),
        600,
        mono=math_mode,
    )
    badge_font = _font(max(16, int((22 if compact else 26) * u)), 700)

    for idx, txt in enumerate(item_texts):
        is_revealed = idx < reveal_n
        is_active = idx == focus
        card_fill = style.bg_card_active if is_active else style.bg_card
        if not is_revealed:
            card_fill = _blend_hex(style.bg_canvas, style.bg_card, 0.45)
        border_col = style.accent_primary if is_active else style.border
        border_w = max(2, int((3 if is_active else 2) * u))
        _draw_shadow_card(
            draw,
            (stage_x0, cur_y, stage_x1, cur_y + card_h),
            radius=max(10, int(14 * u)),
            fill=card_fill,
            outline=border_col,
            width=border_w,
            style=style,
            shadow_offset=max(3, int((6 if is_active else 3) * u)),
        )
        if is_active:
            draw.rounded_rectangle(
                [stage_x0, cur_y, stage_x0 + max(6.0, 9.0 * u), cur_y + card_h],
                radius=4,
                fill=style.accent_primary,
            )

        # Number / Step badge
        badge_lbl = f"S{idx + 1}" if math_mode else f"{idx + 1:02d}"
        badge_r = max(18.0, (22.0 if compact else 26.0) * u)
        bcx = stage_x0 + 46.0 * u
        bcy = cur_y + card_h / 2.0
        b_bg = (
            style.accent_primary
            if is_active
            else (style.tint_primary if is_revealed else style.grid)
        )
        b_fg = (
            style.ink_on_accent
            if is_active
            else (style.accent_primary if is_revealed else style.ink_secondary)
        )
        draw.ellipse([bcx - badge_r, bcy - badge_r, bcx + badge_r, bcy + badge_r], fill=b_bg)
        bw, bh = _text_size(draw, badge_lbl, badge_font)
        draw.text((bcx - bw / 2.0, bcy - bh / 2.0 - 2.0 * u), badge_lbl, font=badge_font, fill=b_fg)

        txt_col = (
            style.ink_primary
            if is_revealed
            else _blend_hex(style.bg_canvas, style.ink_secondary, 0.55)
        )
        text_x = stage_x0 + 88.0 * u
        text_w = (stage_x1 - text_x) - 24.0 * u
        lh = max(24.0, (32.0 if compact else 38.0) * u)
        max_card_lines = max(2, min(4, int((card_h - 22.0 * u) // lh)))
        lines = _wrap_lines(
            draw, txt, item_font, text_w, max_lines=max_card_lines, telemetry=telemetry
        )
        block_h = len(lines) * lh
        ty = cur_y + max(10.0 * u, (card_h - block_h) / 2.0 - 2.0 * u)
        for ln in lines:
            draw.text((text_x, ty), ln, font=item_font, fill=txt_col)
            ty += lh

        cur_y += card_h + gap
        if telemetry is not None:
            telemetry.element_count += 1


def _render_tactical_map(
    draw: ImageDraw.ImageDraw,
    visual: Mapping[str, Any],
    *,
    kicker: str,
    scene_index: int,
    total_scenes: int,
    w: int,
    h: int,
    style: VisualStyleSpec,
    motion: MotionState,
    telemetry: LayoutTelemetry | None = None,
) -> None:
    """Collision-free, animated tactical / spatial schematic renderer."""
    u = min(w, h) / 1080.0
    pad_x = max(36.0, w * 0.05)
    is_tall = h >= w - 60
    title = str(visual.get("title") or "Spatial schematic")

    _draw_styled_background(draw, w, h, style)
    y_top = _draw_header(
        draw,
        w=w,
        h=h,
        kicker=kicker,
        title=title,
        scene_index=scene_index,
        total_scenes=total_scenes,
        style=style,
        motion=motion,
        telemetry=telemetry,
    )
    bottom_safe = h - max(156.0, 174.0 * u)

    if is_tall:
        bx, by = pad_x, y_top + 6.0 * u
        bw = w - 2.0 * pad_x
        bh = max(340.0, (bottom_safe - by) * 0.72)
        legend_rect = (pad_x, by + bh + 16.0 * u, w - pad_x, bottom_safe)
    else:
        legend_w = max(260.0, w * 0.21)
        bx, by = pad_x, y_top + 6.0 * u
        bw = w - 2.0 * pad_x - legend_w - 28.0 * u
        bh = max(420.0, bottom_safe - by)
        legend_rect = (bx + bw + 28.0 * u, by, w - pad_x, by + bh)

    _draw_shadow_card(
        draw,
        (bx, by, bx + bw, by + bh),
        radius=max(14, int(18 * u)),
        fill=style.bg_panel,
        outline=style.border,
        width=max(2, int(3 * u)),
        style=style,
    )

    # Sector grid + subtle coordinates (A-H, 1-5)
    coord_font = _font(max(11, int(14 * u)), 600, mono=True)
    for i in range(1, 8):
        gx = bx + bw * i / 8.0
        draw.line([(gx, by + 6), (gx, by + bh - 6)], fill=style.grid, width=1)
        draw.text(
            (gx - 18.0 * u, by + 8.0 * u), chr(64 + i), font=coord_font, fill=style.ink_secondary
        )
    for j in range(1, 5):
        gy = by + bh * j / 5.0
        draw.line([(bx + 6, gy), (bx + bw - 6, gy)], fill=style.grid, width=1)
        draw.text((bx + 10.0 * u, gy - 18.0 * u), str(j), font=coord_font, fill=style.ink_secondary)

    zone_colors = {
        "ground": (style.bg_card, style.border),
        "building": (style.bg_card_active, style.ink_secondary),
        "cover": (style.tint_primary, style.accent_primary),
        "objective": (style.tint_warning, style.accent_secondary),
        "danger": (style.tint_danger, style.accent_danger),
        "safe": (style.tint_primary, style.accent_primary),
        "water": (style.tint_secondary, style.accent_info),
    }
    path_colors = {
        "movement": style.accent_primary,
        "rotation": style.accent_primary,
        "line_of_sight": style.ink_secondary,
        "throwable": style.accent_secondary,
        "retreat": style.accent_danger,
    }
    marker_colors = {
        "ally": style.accent_primary,
        "enemy": style.accent_danger,
        "objective": style.accent_secondary,
        "item": style.accent_warning,
        "point_of_interest": style.accent_info,
    }

    def pt_xy(pt: Sequence[Any]) -> tuple[float, float]:
        px = min(1.0, max(0.0, float(pt[0])))
        py = min(1.0, max(0.0, float(pt[1])))
        margin = max(24.0, 38.0 * u)
        return bx + margin + px * (bw - 2.0 * margin), by + margin + py * (bh - 2.0 * margin)

    board_bounds = (bx + 8.0, by + 28.0 * u, bx + bw - 8.0, by + bh - 8.0)
    occupied: list[tuple[float, float, float, float]] = []
    pill_font = _font(max(14, int(20 * u)), 600)

    # 1. Draw polygons first, reserving marker dots so labels never collide with dots!
    marker_dots: list[tuple[float, float, float, float]] = []
    for marker in visual.get("markers", []):
        mx, my = pt_xy(marker.get("at") or [0.5, 0.5])
        mr = max(14.0, 22.0 * u)
        marker_dots.append((mx - mr, my - mr, mx + mr, my + mr))
    occupied.extend(marker_dots)

    zone_label_jobs: list[tuple[str, tuple[float, float, float, float], str]] = []
    for zone in visual.get("zones", []):
        fill, stroke = zone_colors.get(
            str(zone.get("style", "ground")), (style.bg_card, style.border)
        )
        pts = [pt_xy(p) for p in zone.get("polygon", []) if len(p) >= 2]
        if len(pts) >= 3:
            draw.polygon(pts, fill=fill, outline=stroke, width=max(2, int(4 * u)))
            lbl = str(zone.get("label") or "").strip()
            if lbl:
                zx0 = min(p[0] for p in pts)
                zy0 = min(p[1] for p in pts)
                zx1 = max(p[0] for p in pts)
                zy1 = max(p[1] for p in pts)
                zone_label_jobs.append((lbl, (zx0, zy0, zx1, zy1), stroke))
            if telemetry is not None:
                telemetry.element_count += 1

    # 2. Draw animated routes with leading arrows
    path_label_jobs: list[tuple[str, tuple[float, float], str]] = []
    paths = list(visual.get("paths") or [])
    for idx, path in enumerate(paths):
        stroke = path_colors.get(str(path.get("style", "movement")), style.accent_primary)
        pts = [pt_xy(p) for p in path.get("points", []) if len(p) >= 2]
        if len(pts) >= 2:
            dashed = path.get("style") in {"line_of_sight", "throwable", "retreat"}
            # Stagger secondary routes cleanly along route_progress
            local_prog = max(
                0.08,
                min(1.0, (motion.route_progress - idx * 0.22) / max(0.35, 1.0 - idx * 0.22)),
            )
            _draw_partial_polyline(
                draw,
                pts,
                progress=local_prog,
                fill=stroke,
                width=max(4, int(7 * u)),
                dashed=dashed,
                arrow_at_end=True,
            )
            lbl = str(path.get("label") or "").strip()
            if lbl and local_prog > 0.35:
                mid_idx = len(pts) // 2
                mx, my = pts[mid_idx]
                path_label_jobs.append((lbl, (mx, my), stroke))
            if telemetry is not None:
                telemetry.element_count += 1

    # 3. Draw markers with pulsing beacons
    marker_label_jobs: list[tuple[str, tuple[float, float], str]] = []
    for marker in visual.get("markers", []):
        cx, cy = pt_xy(marker.get("at") or [0.5, 0.5])
        role = str(marker.get("role", "ally"))
        fill = marker_colors.get(role, style.accent_primary)
        r = max(11.0, 16.0 * u)
        if role == "enemy":
            tri = [(cx, cy - r), (cx + r, cy + r), (cx - r, cy + r)]
            draw.polygon(tri, fill=fill, outline=style.bg_panel, width=max(2, int(3 * u)))
        elif role == "objective":
            pulse_r = r * (1.45 + 0.30 * math.sin(motion.pulse_phase * math.tau))
            draw.ellipse(
                [cx - pulse_r, cy - pulse_r, cx + pulse_r, cy + pulse_r],
                outline=style.accent_secondary,
                width=max(2, int(3 * u)),
            )
            draw.ellipse(
                [cx - r - 3, cy - r - 3, cx + r + 3, cy + r + 3], fill=style.accent_secondary
            )
            draw.ellipse(
                [cx - 5.0 * u, cy - 5.0 * u, cx + 5.0 * u, cy + 5.0 * u], fill=style.bg_canvas
            )
        else:
            draw.ellipse(
                [cx - r, cy - r, cx + r, cy + r],
                fill=fill,
                outline=style.bg_panel,
                width=max(2, int(3 * u)),
            )
        lbl = str(marker.get("label") or "").strip()
        if lbl:
            marker_label_jobs.append((lbl, (cx, cy), fill))
        if telemetry is not None:
            telemetry.element_count += 1

    def _draw_pill_badge(
        lbl: str,
        candidates: list[tuple[float, float, float, float]],
        accent: str,
        tag: str,
    ) -> None:
        tw, th = _text_size(draw, lbl, pill_font)
        box = _place_non_overlapping_box(
            candidates, board_bounds, occupied, telemetry=telemetry, label_name=f"{tag}:{lbl}"
        )
        draw.rounded_rectangle(
            list(box),
            radius=max(6, int(8 * u)),
            fill=style.caption_bg,
            outline=accent,
            width=max(1, int(2 * u)),
        )
        draw.text(
            (
                box[0] + (box[2] - box[0] - tw) / 2.0,
                box[1] + (box[3] - box[1] - th) / 2.0 - 2.0 * u,
            ),
            lbl,
            font=pill_font,
            fill=style.caption_ink,
        )
        if telemetry is not None:
            telemetry.record_text(lbl)

    # 4. Place zone labels cleanly at polygon corners (never colliding with center markers)
    for lbl, (zx0, zy0, zx1, zy1), stroke in zone_label_jobs:
        tw, th = _text_size(draw, lbl, pill_font)
        pw_p, ph_p = tw + 20.0 * u, th + 12.0 * u
        cands = [
            (zx0 + 8.0 * u, zy0 - ph_p - 6.0 * u, zx0 + 8.0 * u + pw_p, zy0 - 6.0 * u),
            (zx0 + 8.0 * u, zy0 + 8.0 * u, zx0 + 8.0 * u + pw_p, zy0 + 8.0 * u + ph_p),
            (zx0 + 8.0 * u, zy1 + 6.0 * u, zx0 + 8.0 * u + pw_p, zy1 + 6.0 * u + ph_p),
            (zx1 - pw_p - 8.0 * u, zy0 + 8.0 * u, zx1 - 8.0 * u, zy0 + 8.0 * u + ph_p),
        ]
        _draw_pill_badge(lbl, cands, stroke, "zone")

    # 5. Place marker labels cleanly offset around markers
    for lbl, (mx, my), accent in marker_label_jobs:
        tw, th = _text_size(draw, lbl, pill_font)
        pw_p, ph_p = tw + 20.0 * u, th + 12.0 * u
        off = max(20.0, 26.0 * u)
        cands = [
            (mx + off, my - ph_p / 2.0, mx + off + pw_p, my + ph_p / 2.0),
            (mx - off - pw_p, my - ph_p / 2.0, mx - off, my + ph_p / 2.0),
            (mx - pw_p / 2.0, my + off, mx + pw_p / 2.0, my + off + ph_p),
            (mx - pw_p / 2.0, my - off - ph_p, mx + pw_p / 2.0, my - off),
        ]
        _draw_pill_badge(lbl, cands, accent, "marker")

    # 6. Place path labels cleanly offset above/below midpoint
    for lbl, (mx, my), stroke in path_label_jobs:
        tw, th = _text_size(draw, lbl, pill_font)
        pw_p, ph_p = tw + 20.0 * u, th + 12.0 * u
        off = max(14.0, 18.0 * u)
        cands = [
            (mx - pw_p / 2.0, my - off - ph_p, mx + pw_p / 2.0, my - off),
            (mx - pw_p / 2.0, my + off, mx + pw_p / 2.0, my + off + ph_p),
            (mx + off, my - ph_p / 2.0, mx + off + pw_p, my + ph_p / 2.0),
        ]
        _draw_pill_badge(lbl, cands, stroke, "path")

    # 7. Styled Legend Card
    lx0, ly0, lx1, ly1 = legend_rect
    _draw_shadow_card(
        draw,
        legend_rect,
        radius=max(12, int(16 * u)),
        fill=style.bg_card,
        outline=style.border,
        width=max(1, int(2 * u)),
        style=style,
    )
    draw.text(
        (lx0 + 22.0 * u, ly0 + 18.0 * u),
        "Tactical Key",
        font=_font(max(18, int(26 * u)), 700),
        fill=style.ink_primary,
    )
    key_items = (
        (style.accent_primary, "Primary route / squad"),
        (style.accent_danger, "Contested / fallback"),
        (style.accent_secondary, "Target / objective"),
        (style.ink_secondary, "Line of sight / throw"),
    )
    if is_tall:
        col_w = (lx1 - lx0 - 40.0 * u) / 2.0
        for idx, (col, text) in enumerate(key_items):
            kx = lx0 + 22.0 * u + (idx % 2) * col_w
            ky = ly0 + 58.0 * u + (idx // 2) * 38.0 * u
            draw.ellipse([kx, ky + 4.0 * u, kx + 16.0 * u, ky + 20.0 * u], fill=col)
            draw.text(
                (kx + 24.0 * u, ky),
                text,
                font=_font(max(14, int(19 * u)), 500),
                fill=style.ink_primary,
            )
    else:
        ky = ly0 + 68.0 * u
        for col, text in key_items:
            draw.ellipse([lx0 + 22.0 * u, ky + 6.0 * u, lx0 + 40.0 * u, ky + 24.0 * u], fill=col)
            _draw_wrapped(
                draw,
                (lx0 + 52.0 * u, ky + 2.0 * u),
                text,
                font=_font(max(15, int(22 * u)), 500),
                fill=style.ink_primary,
                max_width=(lx1 - lx0) - 70.0 * u,
                line_height=max(20.0, 28.0 * u),
                max_lines=2,
            )
            ky += max(42.0, 56.0 * u)
        _draw_wrapped(
            draw,
            (lx0 + 22.0 * u, ly1 - 76.0 * u),
            "Original schematic — not an in-game map screenshot.",
            font=_font(max(13, int(18 * u)), 500),
            fill=style.ink_secondary,
            max_width=(lx1 - lx0) - 44.0 * u,
            line_height=max(18.0, 24.0 * u),
            max_lines=2,
        )


def _render_diagram(
    draw: ImageDraw.ImageDraw,
    visual: Mapping[str, Any],
    *,
    kicker: str,
    scene_index: int,
    total_scenes: int,
    w: int,
    h: int,
    style: VisualStyleSpec,
    motion: MotionState,
    telemetry: LayoutTelemetry | None = None,
) -> None:
    """Full-width adaptive step/process diagram with border-clipped animated arrows."""
    u = min(w, h) / 1080.0
    pad_x = max(36.0, w * 0.05)
    is_tall = h >= w - 60
    title = str(visual.get("title") or "Process workflow")

    _draw_styled_background(draw, w, h, style)
    y_top = _draw_header(
        draw,
        w=w,
        h=h,
        kicker=kicker,
        title=title,
        scene_index=scene_index,
        total_scenes=total_scenes,
        style=style,
        motion=motion,
        telemetry=telemetry,
    )
    bottom_safe = h - max(156.0, 174.0 * u)
    bx, by, bw, bh = (
        pad_x,
        y_top + 8.0 * u,
        w - 2.0 * pad_x,
        max(360.0, bottom_safe - (y_top + 8.0 * u)),
    )

    _draw_shadow_card(
        draw,
        (bx, by, bx + bw, by + bh),
        radius=max(14, int(18 * u)),
        fill=style.bg_panel,
        outline=style.border,
        width=max(2, int(2 * u)),
        style=style,
    )

    nodes = list(visual.get("nodes") or [])[:12]
    if not nodes:
        return
    layout = "flow_tb" if is_tall else str(visual.get("layout") or "flow_lr")
    n = len(nodes)
    centers: dict[str, tuple[float, float]] = {}

    if layout in {"cycle", "radial"} and n > 1 and not is_tall:
        cx, cy = bx + bw / 2.0, by + bh / 2.0
        rx, ry = bw * 0.34, bh * 0.31
        for i, node in enumerate(nodes):
            if layout == "radial" and i == 0:
                centers[str(node["id"])] = (cx, cy)
            else:
                denom = (n - 1) if layout == "radial" else n
                idx = (i - 1) if layout == "radial" else i
                ang = -math.pi / 2.0 + 2.0 * math.pi * idx / max(1, denom)
                centers[str(node["id"])] = (cx + rx * math.cos(ang), cy + ry * math.sin(ang))
        box_w = min(360.0 * u, max(220.0 * u, bw / max(3, min(n, 4)) - 48.0 * u))
        box_h = min(148.0 * u, max(92.0 * u, bh * 0.25))
    elif layout == "flow_tb":
        cols_tb = 1 if (n <= 4 or is_tall) else 2
        rows_tb = math.ceil(n / cols_tb)
        gap_tb = max(48.0, 72.0 * u)
        side_pad_tb = max(36.0, 56.0 * u)
        box_w = (
            min(bw * 0.82, 780.0 * u)
            if cols_tb == 1
            else min(
                720.0 * u,
                max(220.0 * u, (bw - 2.0 * side_pad_tb - gap_tb * (cols_tb - 1)) / cols_tb),
            )
        )
        box_h = min(150.0 * u, max(82.0 * u, (bh - 48.0 * u) / max(1, rows_tb) - 36.0 * u))
        for i, node in enumerate(nodes):
            col = i // rows_tb
            row = i % rows_tb
            col_rows = min(rows_tb, n - col * rows_tb)
            x = (
                bx + bw / 2.0
                if cols_tb == 1
                else bx + side_pad_tb + box_w / 2.0 + col * (box_w + gap_tb)
            )
            y = by + bh * (row + 1) / (col_rows + 1)
            centers[str(node["id"])] = (x, y)
    else:  # flow_lr / tree — guaranteed wide arrow channel between every card!
        cols = min(n, 4)
        rows = math.ceil(n / cols)
        gap_x = max(78.0, 96.0 * u)
        side_pad = max(36.0, 56.0 * u)
        box_w = min(
            540.0 * u,
            max(220.0 * u, (bw - 2.0 * side_pad - gap_x * max(0, cols - 1)) / max(1, cols)),
        )
        box_h = min(228.0 * u, max(124.0 * u, (bh - 80.0 * u) / max(1, rows) - 40.0 * u))
        for i, node in enumerate(nodes):
            row = i // cols
            col = i % cols
            row_count = min(cols, n - row * cols)
            row_w = row_count * box_w + max(0, row_count - 1) * gap_x
            start_cx = bx + (bw - row_w) / 2.0 + box_w / 2.0
            x = start_cx + col * (box_w + gap_x)
            y = by + bh * (row + 1) / (rows + 1)
            centers[str(node["id"])] = (x, y)

    reveal_n = n if motion.reveal_count is None else max(1, min(n, motion.reveal_count))
    focus = motion.focus_index if motion.focus_index is not None else (reveal_n - 1)
    node_index = {str(nd["id"]): i for i, nd in enumerate(nodes)}

    # Draw border-clipped edges with animated progress + offset pills
    edge_font = _font(max(14, int(19 * u)), 600)
    for e_idx, edge in enumerate(visual.get("edges") or []):
        f_id, t_id = str(edge.get("from")), str(edge.get("to"))
        c_from = centers.get(f_id)
        c_to = centers.get(t_id)
        if not c_from or not c_to:
            continue
        dx, dy = c_to[0] - c_from[0], c_to[1] - c_from[1]
        dist = math.hypot(dx, dy)
        if dist <= 1e-6:
            continue
        # Clip start/end cleanly to rectangle borders
        ux, uy = dx / dist, dy / dist
        tx = (box_w / 2.0 + 4.0) / abs(ux) if abs(ux) > 1e-6 else float("inf")
        ty = (box_h / 2.0 + 4.0) / abs(uy) if abs(uy) > 1e-6 else float("inf")
        clip = min(tx, ty, dist * 0.45)
        p_start = (c_from[0] + ux * clip, c_from[1] + uy * clip)
        p_end = (c_to[0] - ux * clip, c_to[1] - uy * clip)

        edge_active = node_index.get(t_id, 0) < reveal_n
        e_col = style.accent_primary if edge_active else style.border
        prog = motion.route_progress if edge_active else 0.15
        _draw_partial_polyline(
            draw,
            [p_start, p_end],
            progress=max(0.25, prog),
            fill=e_col,
            width=max(4, int(6 * u)),
            arrow_at_end=True,
        )
        lbl = str(edge.get("label") or "").strip()
        if lbl and edge_active:
            mid = ((p_start[0] + p_end[0]) / 2.0, (p_start[1] + p_end[1]) / 2.0)
            tw, th = _text_size(draw, lbl, edge_font)
            offset_y = -th - 20.0 * u if abs(dx) >= abs(dy) else -th / 2.0
            offset_x = -tw / 2.0 if abs(dx) >= abs(dy) else 18.0 * u
            px0 = mid[0] + offset_x - 10.0 * u
            py0 = mid[1] + offset_y - 6.0 * u
            draw.rounded_rectangle(
                [px0, py0, px0 + tw + 20.0 * u, py0 + th + 12.0 * u],
                radius=max(6, int(8 * u)),
                fill=style.tint_primary,
                outline=style.accent_primary,
                width=max(1, int(2 * u)),
            )
            draw.text(
                (px0 + 10.0 * u, py0 + 4.0 * u), lbl, font=edge_font, fill=style.accent_primary
            )
            if telemetry is not None:
                telemetry.record_text(lbl)
        del e_idx

    # Draw elevated node cards with STEP badges
    step_font = _font(max(13, int(17 * u)), 700)
    lbl_font = _font(max(18, int((28 if n <= 3 else 24) * u)), 700)
    for idx, node in enumerate(nodes):
        cx, cy = centers[str(node["id"])]
        x0, y0 = cx - box_w / 2.0, cy - box_h / 2.0
        is_revealed = idx < reveal_n
        is_active = idx == focus
        if is_active:
            fill = style.bg_card_active
            border = style.accent_primary
            bw_line = max(3, int(4 * u))
        elif is_revealed:
            fill = style.tint_secondary if (idx == n - 1 and n > 1) else style.bg_card
            border = style.accent_secondary if (idx == n - 1 and n > 1) else style.border
            bw_line = max(2, int(3 * u))
        else:
            fill = _blend_hex(style.bg_canvas, style.bg_card, 0.45)
            border = style.grid
            bw_line = max(1, int(2 * u))

        _draw_shadow_card(
            draw,
            (x0, y0, x0 + box_w, y0 + box_h),
            radius=max(12, int(16 * u)),
            fill=fill,
            outline=border,
            width=bw_line,
            style=style,
            shadow_offset=max(4, int((8 if is_active else 4) * u)),
        )
        # Step pill centered near top
        step_lbl = f"STEP {idx + 1:02d}"
        sw, sh = _text_size(draw, step_lbl, step_font)
        sp_w = sw + 22.0 * u
        sp_h = sh + 10.0 * u
        sp_bg = style.accent_primary if is_active else style.tint_primary
        sp_fg = style.ink_on_accent if is_active else style.accent_primary
        draw.rounded_rectangle(
            [cx - sp_w / 2.0, y0 + 16.0 * u, cx + sp_w / 2.0, y0 + 16.0 * u + sp_h],
            radius=max(6, int(8 * u)),
            fill=sp_bg,
        )
        draw.text((cx - sw / 2.0, y0 + 20.0 * u), step_lbl, font=step_font, fill=sp_fg)

        label_text = str(node.get("label") or node.get("id"))
        lh = max(24.0, (34.0 if n <= 3 else 30.0) * u)
        lines = _wrap_lines(
            draw, label_text, lbl_font, box_w - 36.0 * u, max_lines=3, telemetry=telemetry
        )
        text_top = y0 + 24.0 * u + sp_h
        avail_text_h = (y0 + box_h - 14.0 * u) - text_top
        ty = text_top + max(0.0, (avail_text_h - len(lines) * lh) / 2.0)
        txt_col = style.ink_primary if is_revealed else style.ink_secondary
        for ln in lines:
            lw, _ = _text_size(draw, ln, lbl_font)
            draw.text((cx - lw / 2.0, ty), ln, font=lbl_font, fill=txt_col)
            ty += lh
        if telemetry is not None:
            telemetry.element_count += 1


def _render_chart(
    draw: ImageDraw.ImageDraw,
    visual: Mapping[str, Any],
    *,
    kicker: str,
    scene_index: int,
    total_scenes: int,
    w: int,
    h: int,
    style: VisualStyleSpec,
    motion: MotionState,
    telemetry: LayoutTelemetry | None = None,
) -> None:
    """Animated dynamic chart renderer (bar, stacked_bar, line) with value badges & ticks."""
    u = min(w, h) / 1080.0
    pad_x = max(36.0, w * 0.05)
    title = str(visual.get("title") or "Metrics breakdown")

    _draw_styled_background(draw, w, h, style)
    y_top = _draw_header(
        draw,
        w=w,
        h=h,
        kicker=kicker,
        title=title,
        scene_index=scene_index,
        total_scenes=total_scenes,
        style=style,
        motion=motion,
        telemetry=telemetry,
    )
    bottom_safe = h - max(156.0, 174.0 * u)
    card_rect = (pad_x, y_top + 8.0 * u, w - pad_x, bottom_safe)
    _draw_shadow_card(
        draw,
        card_rect,
        radius=max(14, int(18 * u)),
        fill=style.bg_panel,
        outline=style.border,
        width=max(2, int(2 * u)),
        style=style,
    )

    series_list = list(visual.get("series") or [])
    if not series_list:
        return
    categories = list(visual.get("categories") or [])
    num_pts = max(len(categories), max(len(s.get("values") or []) for s in series_list), 1)
    if not categories:
        categories = [f"#{i + 1}" for i in range(num_pts)]

    chart_type = str(visual.get("chart_type") or "bar")
    if chart_type == "stacked_bar":
        max_val = max(
            (
                sum(
                    max(0.0, float((s.get("values") or [])[i]))
                    for s in series_list
                    if i < len(s.get("values") or [])
                )
                for i in range(num_pts)
            ),
            default=0.0,
        )
    else:
        max_val = max(
            (float(v) for s in series_list for v in (s.get("values") or [])),
            default=0.0,
        )
    max_val = max(max_val, 1.0)

    bx = card_rect[0] + max(68.0, 96.0 * u)
    by = card_rect[1] + max(56.0, 74.0 * u)
    bw = (card_rect[2] - bx) - max(32.0, 48.0 * u)
    bh = max(200.0, (card_rect[3] - by) - max(64.0, 82.0 * u))

    palette = [
        style.accent_primary,
        style.accent_secondary,
        style.accent_info,
        style.accent_warning,
        style.accent_danger,
        style.ink_secondary,
    ]
    y_label = str(visual.get("y_label") or "").strip()
    if y_label:
        draw.text(
            (bx, card_rect[1] + 20.0 * u),
            y_label,
            font=_font(max(15, int(20 * u)), 600),
            fill=style.ink_secondary,
        )

    # Legend right-aligned inside card header
    legend_x = card_rect[2] - 28.0 * u
    leg_font = _font(max(14, int(20 * u)), 600)
    for s_idx in range(len(series_list) - 1, -1, -1):
        s_name = str(series_list[s_idx].get("name") or f"Series {s_idx + 1}")
        sw, _ = _text_size(draw, s_name, leg_font)
        lx0 = legend_x - sw - 26.0 * u
        if lx0 < bx + 180.0 * u:
            break
        draw.rounded_rectangle(
            [lx0, card_rect[1] + 22.0 * u, lx0 + 16.0 * u, card_rect[1] + 38.0 * u],
            radius=4,
            fill=palette[s_idx % len(palette)],
        )
        draw.text(
            (lx0 + 22.0 * u, card_rect[1] + 19.0 * u), s_name, font=leg_font, fill=style.ink_primary
        )
        legend_x = lx0 - 18.0 * u

    # Horizontal gridlines + Y-axis numeric ticks
    tick_font = _font(max(12, int(17 * u)), 600, mono=True)
    for g in range(5):
        gy = by + bh * g / 4.0
        draw.line([(bx, gy), (bx + bw, gy)], fill=style.grid, width=max(1, int(2 * u)))
        val = max_val * (1.0 - g / 4.0)
        tick_str = f"{val:.0f}" if max_val >= 10 else f"{val:.1f}"
        tw, th = _text_size(draw, tick_str, tick_font)
        draw.text(
            (bx - tw - 12.0 * u, gy - th / 2.0), tick_str, font=tick_font, fill=style.ink_secondary
        )
    draw.line([(bx, by), (bx, by + bh)], fill=style.ink_secondary, width=max(2, int(3 * u)))
    draw.line(
        [(bx, by + bh), (bx + bw, by + bh)], fill=style.ink_secondary, width=max(2, int(3 * u))
    )

    grow = max(0.18, ease_out_cubic(motion.route_progress))
    group_w = bw / num_pts
    val_font = _font(max(13, int(18 * u)), 700, mono=True)

    if chart_type == "line":
        for s_idx, s in enumerate(series_list):
            color = palette[s_idx % len(palette)]
            vals = s.get("values") or []
            pts = [
                (
                    bx + group_w * (i + 0.5),
                    by + bh - (max(0.0, float(vals[i])) / max_val) * (bh - 28.0 * u) * grow,
                )
                for i in range(min(num_pts, len(vals)))
            ]
            if len(pts) >= 2:
                _draw_partial_polyline(
                    draw, pts, progress=grow, fill=color, width=max(4, int(6 * u))
                )
            for i, (px, py) in enumerate(pts):
                if len(pts) > 1 and (i / float(len(pts) - 1)) > grow + 0.02:
                    continue
                r = max(7.0, 10.0 * u)
                draw.ellipse(
                    [px - r, py - r, px + r, py + r],
                    fill=color,
                    outline=style.bg_panel,
                    width=max(2, int(3 * u)),
                )
                v_str = f"{float(vals[i]):g}"
                vw, vh = _text_size(draw, v_str, val_font)
                draw.text(
                    (px - vw / 2.0, py - vh - 14.0 * u),
                    v_str,
                    font=val_font,
                    fill=style.ink_primary,
                )
    elif chart_type == "stacked_bar":
        bar_w = min(116.0 * u, group_w * 0.54)
        for i in range(num_pts):
            x0 = bx + group_w * (i + 0.5) - bar_w / 2.0
            cur_bottom = by + bh
            total_i = 0.0
            for s_idx, s in enumerate(series_list):
                vals = s.get("values") or []
                if i >= len(vals):
                    continue
                v = max(0.0, float(vals[i]))
                total_i += v
                h_bar = (v / max_val) * (bh - 30.0 * u) * grow
                draw.rectangle(
                    [x0, cur_bottom - h_bar, x0 + bar_w, cur_bottom],
                    fill=palette[s_idx % len(palette)],
                )
                cur_bottom -= h_bar
            v_str = f"{total_i:g}"
            vw, vh = _text_size(draw, v_str, val_font)
            draw.text(
                (x0 + (bar_w - vw) / 2.0, cur_bottom - vh - 8.0 * u),
                v_str,
                font=val_font,
                fill=style.ink_primary,
            )
    else:
        n_s = max(1, len(series_list))
        bar_w = min(92.0 * u, (group_w * 0.68) / n_s)
        for i in range(num_pts):
            g_start = bx + group_w * (i + 0.5) - (n_s * bar_w) / 2.0
            is_focus = motion.focus_index is not None and i == (motion.focus_index % num_pts)
            for s_idx, s in enumerate(series_list):
                vals = s.get("values") or []
                if i >= len(vals):
                    continue
                v = max(0.0, float(vals[i]))
                h_bar = (v / max_val) * (bh - 32.0 * u) * grow
                x0 = g_start + s_idx * bar_w
                col = (
                    style.accent_secondary
                    if (is_focus and n_s == 1)
                    else palette[s_idx % len(palette)]
                )
                inset = min(3.0, max(0.0, (bar_w - 2.0) / 2.0))
                bx0 = x0 + inset
                bx1 = max(bx0 + 1.0, x0 + bar_w - inset)
                by0 = min(by + bh, by + bh - h_bar)
                if (bx1 - bx0) < 6.0 or h_bar < 2.0:
                    draw.rectangle([bx0, by0, bx1, by + bh], fill=col)
                else:
                    draw.rounded_rectangle(
                        [bx0, by0, bx1, by + bh],
                        radius=min(max(4, int(8 * u)), int((bx1 - bx0) / 2.0)),
                        fill=col,
                    )
                if n_s <= 2 or num_pts <= 6:
                    v_str = f"{v:g}"
                    vw, vh = _text_size(draw, v_str, val_font)
                    draw.text(
                        (x0 + (bar_w - vw) / 2.0, by + bh - h_bar - vh - 8.0 * u),
                        v_str,
                        font=val_font,
                        fill=style.ink_primary,
                    )

    cat_font = _font(max(14, int((18 if num_pts > 7 else 22) * u)), 600)
    for i, cat in enumerate(categories[:num_pts]):
        cx = bx + group_w * (i + 0.5)
        cat_label = _wrap_lines(
            draw, str(cat), cat_font, max(44.0, group_w - 10.0), max_lines=1, telemetry=telemetry
        )
        label_str = cat_label[0] if cat_label else ""
        cw, _ = _text_size(draw, label_str, cat_font)
        draw.text(
            (cx - cw / 2.0, by + bh + 14.0 * u), label_str, font=cat_font, fill=style.ink_primary
        )
    x_label = str(visual.get("x_label") or "").strip()
    if x_label:
        xl_font = _font(max(13, int(19 * u)), 600)
        xw, _ = _text_size(draw, x_label, xl_font)
        draw.text(
            (bx + bw - xw, by + bh + 42.0 * u), x_label, font=xl_font, fill=style.ink_secondary
        )
    if telemetry is not None:
        telemetry.element_count += num_pts + len(series_list)


def _render_comparison(
    draw: ImageDraw.ImageDraw,
    visual: Mapping[str, Any],
    *,
    kicker: str,
    scene_index: int,
    total_scenes: int,
    w: int,
    h: int,
    style: VisualStyleSpec,
    motion: MotionState,
    telemetry: LayoutTelemetry | None = None,
) -> None:
    """Responsive side-by-side (16:9) or stacked (9:16) comparison cards with vector badges."""
    u = min(w, h) / 1080.0
    pad_x = max(36.0, w * 0.05)
    is_tall = h >= w - 60
    title = str(visual.get("title") or "Comparison")

    _draw_styled_background(draw, w, h, style)
    y_top = _draw_header(
        draw,
        w=w,
        h=h,
        kicker=kicker,
        title=title,
        scene_index=scene_index,
        total_scenes=total_scenes,
        style=style,
        motion=motion,
        telemetry=telemetry,
    )
    bottom_safe = h - max(156.0, 174.0 * u)
    gap = max(20.0, 32.0 * u)

    if is_tall:
        col_w = w - 2.0 * pad_x
        col_h = max(200.0, (bottom_safe - (y_top + 8.0 * u) - gap) / 2.0)
        rects = [
            (pad_x, y_top + 8.0 * u, pad_x + col_w, y_top + 8.0 * u + col_h),
            (
                pad_x,
                y_top + 8.0 * u + col_h + gap,
                pad_x + col_w,
                y_top + 8.0 * u + 2.0 * col_h + gap,
            ),
        ]
    else:
        col_w = (w - 2.0 * pad_x - gap) / 2.0
        col_h = max(360.0, bottom_safe - (y_top + 8.0 * u))
        rects = [
            (pad_x, y_top + 8.0 * u, pad_x + col_w, y_top + 8.0 * u + col_h),
            (pad_x + col_w + gap, y_top + 8.0 * u, w - pad_x, y_top + 8.0 * u + col_h),
        ]

    for idx, side_key in enumerate(("left", "right")):
        col = visual.get(side_key) or {}
        tone = str(col.get("tone") or "neutral")
        x0, y0, x1, y1 = rects[idx]
        is_focused_col = motion.focus_index is not None and (motion.focus_index % 2 == idx)
        border = (
            style.accent_primary
            if tone == "do"
            else (style.accent_danger if tone == "dont" else style.accent_info)
        )
        badge_bg = (
            style.tint_primary
            if tone == "do"
            else (style.tint_danger if tone == "dont" else style.tint_secondary)
        )
        _draw_shadow_card(
            draw,
            (x0, y0, x1, y1),
            radius=max(14, int(18 * u)),
            fill=style.bg_card_active if is_focused_col else style.bg_card,
            outline=border,
            width=max(2, int((4 if is_focused_col else 3) * u)),
            style=style,
        )
        hdr_h = max(58.0, 78.0 * u)
        draw.rounded_rectangle([x0, y0, x1, y0 + hdr_h], radius=max(14, int(18 * u)), fill=badge_bg)
        draw.rectangle([x0, y0 + hdr_h - 18.0 * u, x1, y0 + hdr_h], fill=badge_bg)

        # Vector icon inside header medallion (never font-dependent tofu glyphs)
        icon_r = max(14.0, 18.0 * u)
        icx, icy = x0 + 36.0 * u, y0 + hdr_h / 2.0
        draw.ellipse([icx - icon_r, icy - icon_r, icx + icon_r, icy + icon_r], fill=border)
        icon_kind = "check" if tone == "do" else ("cross" if tone == "dont" else "dot")
        _draw_vector_icon(draw, icx, icy, icon_r * 0.56, icon_kind, fill=style.ink_on_accent)

        heading = str(col.get("heading") or ("Recommended" if tone == "do" else "Avoid"))
        head_font = _font(max(22, int(34 * u)), 700)
        head_lines = _wrap_lines(
            draw, heading, head_font, (x1 - x0) - 96.0 * u, max_lines=1, telemetry=telemetry
        )
        if head_lines:
            draw.text(
                (x0 + 68.0 * u, y0 + (hdr_h - 36.0 * u) / 2.0),
                head_lines[0],
                font=head_font,
                fill=border,
            )

        pts = [str(p).strip() for p in (col.get("points") or []) if str(p).strip()][:5]
        compact_pts = len(pts) >= 4 or is_tall
        pt_font = _font(max(17, int((25 if compact_pts else 29) * u)), 500)
        pt_line_h = max(23.0, (32.0 if compact_pts else 38.0) * u)
        pt_gap = max(10.0, (12.0 if compact_pts else 18.0) * u)
        py = y0 + hdr_h + max(16.0, 24.0 * u)
        for p_idx, pt in enumerate(pts):
            if py + pt_line_h > y1 - 14.0 * u:
                break
            draw.ellipse([x0 + 28.0 * u, py + 9.0 * u, x0 + 40.0 * u, py + 21.0 * u], fill=border)
            py = _draw_wrapped(
                draw,
                (x0 + 56.0 * u, py),
                pt,
                font=pt_font,
                fill=style.ink_primary,
                max_width=(x1 - x0) - 82.0 * u,
                line_height=pt_line_h,
                max_lines=2,
                telemetry=telemetry,
            )
            py += pt_gap
            if telemetry is not None:
                telemetry.element_count += 1
            del p_idx


def _render_callout(
    draw: ImageDraw.ImageDraw,
    visual: Mapping[str, Any],
    *,
    kicker: str,
    scene_index: int,
    total_scenes: int,
    w: int,
    h: int,
    style: VisualStyleSpec,
    motion: MotionState,
    telemetry: LayoutTelemetry | None = None,
) -> None:
    """Proportionally centered, subject-aware takeaway hero card (zero oversized empty void)."""
    u = min(w, h) / 1080.0
    pad_x = max(44.0, w * 0.06)
    tone = str(visual.get("tone") or "key_point")
    palette = {
        "key_point": (style.callout_key_label, style.accent_primary, style.tint_primary, "★"),
        "tip": (style.callout_tip_label, style.accent_info, style.tint_secondary, "◆"),
        "warning": (style.callout_warning_label, style.accent_danger, style.tint_danger, "!"),
    }
    badge_label, accent, card_bg, glyph = palette.get(tone, palette["key_point"])

    _draw_styled_background(draw, w, h, style)
    y_top = _draw_header(
        draw,
        w=w,
        h=h,
        kicker=kicker,
        title=badge_label,
        scene_index=scene_index,
        total_scenes=total_scenes,
        style=style,
        motion=motion,
        telemetry=telemetry,
    )
    bottom_safe = h - max(164.0, 184.0 * u)
    text = str(visual.get("text") or "").strip()
    card_w = min(w - 2.0 * pad_x, 1560.0 * u)
    cx0 = (w - card_w) / 2.0
    cx1 = cx0 + card_w

    body_font = _font(max(26, int((44 if h > w else 48) * u)), 700)
    line_h = max(34.0, (56.0 if h > w else 62.0) * u)
    inner_left = cx0 + max(96.0, 136.0 * u)
    text_max_w = (cx1 - inner_left) - 48.0 * u
    lines = _wrap_lines(draw, text, body_font, text_max_w, max_lines=6, telemetry=telemetry)

    # Fit card height cleanly to wrapped text (eliminating the massive empty box!)
    text_block_h = max(1, len(lines)) * line_h
    card_h = min(bottom_safe - y_top - 24.0 * u, max(260.0 * u, text_block_h + 152.0 * u))
    stage_mid = (y_top + bottom_safe) / 2.0
    slide_y = (1.0 - ease_out_cubic(motion.entrance)) * 22.0 * u
    cy0 = max(y_top + 16.0 * u, stage_mid - card_h / 2.0) + slide_y
    cy1 = cy0 + card_h

    _draw_shadow_card(
        draw,
        (cx0, cy0, cx1, cy1),
        radius=max(18, int(24 * u)),
        fill=card_bg,
        outline=accent,
        width=max(3, int(4 * u)),
        style=style,
        shadow_offset=max(6, int(10 * u)),
    )
    # Animated left accent rail
    rail_h = (card_h - 64.0 * u) * max(0.25, ease_out_cubic(motion.entrance))
    draw.rounded_rectangle(
        [cx0 + 28.0 * u, cy0 + 32.0 * u, cx0 + 40.0 * u, cy0 + 32.0 * u + rail_h],
        radius=6,
        fill=accent,
    )
    # Vector emblem medallion (pure geometric Pillow vector — zero missing-glyph boxes)
    med_r = max(24.0, 32.0 * u)
    mcx, mcy = cx0 + 84.0 * u, cy0 + card_h / 2.0
    draw.ellipse([mcx - med_r, mcy - med_r, mcx + med_r, mcy + med_r], fill=accent)
    icon_map = {"key_point": "star", "tip": "diamond", "warning": "bang"}
    _draw_vector_icon(
        draw,
        mcx,
        mcy,
        med_r * 0.54,
        icon_map.get(tone, "star"),
        fill=style.ink_on_accent,
    )
    del glyph

    ty = cy0 + (card_h - text_block_h) / 2.0 - 4.0 * u
    for ln in lines:
        draw.text((inner_left, ty), ln, font=body_font, fill=style.ink_primary)
        ty += line_h
    if telemetry is not None:
        telemetry.element_count += 2


def _draw_caption_overlay(
    draw: ImageDraw.ImageDraw,
    caption_text: str | None,
    *,
    progress: float,
    w: int = WIDTH,
    h: int = HEIGHT,
    style: VisualStyleSpec | None = None,
) -> None:
    st = style or VISUAL_STYLE_MAP[DEFAULT_VISUAL_STYLE_ID]
    u = min(w, h) / 1080.0
    if caption_text and caption_text.strip():
        font_sz = max(20, int((30 if h > w else 34) * u))
        font = _font(font_sz, 600)
        max_cap_w = w - max(80.0, 180.0 * u)
        lines = _wrap_lines(draw, caption_text.strip(), font, max_cap_w, max_lines=2)
        if lines:
            max_w = max(_text_size(draw, ln, font)[0] for ln in lines)
            lh = font_sz * 1.28
            pill_w = min(w - 48.0 * u, max(380.0 * u, max_w + 76.0 * u))
            pill_h = 28.0 * u + len(lines) * lh
            px0 = (w - pill_w) / 2.0
            py1 = h - max(24.0, 32.0 * u)
            py0 = py1 - pill_h
            draw.rounded_rectangle(
                [px0, py0, px0 + pill_w, py1],
                radius=max(10, int(14 * u)),
                fill=st.caption_bg,
                outline=st.caption_border,
                width=max(1, int(2 * u)),
            )
            ty = py0 + 14.0 * u
            for ln in lines:
                lw, _ = _text_size(draw, ln, font)
                draw.text(((w - lw) / 2.0, ty), ln, font=font, fill=st.caption_ink)
                ty += lh

    # Crisp progress rail along bottom edge
    bar_h = max(6, int(8 * u))
    clamped = max(0.0, min(1.0, progress))
    draw.rectangle([0, h - bar_h, w, h], fill=st.grid)
    if clamped > 0.0:
        draw.rectangle([0, h - bar_h, int(w * clamped), h], fill=st.accent_primary)


def render_scene_base(
    scene_doc: Mapping[str, Any],
    *,
    lesson_title: str,
    course_title: str = "",
    scene_index: int = 1,
    total_scenes: int = 1,
    style: VisualStyleSpec | None = None,
    profile: ExportProfile | None = None,
    motion: MotionState | None = None,
    telemetry: LayoutTelemetry | None = None,
) -> Image.Image:
    """Render one subject-aware, responsive scene canvas at a given motion state."""
    st = style or VISUAL_STYLE_MAP[DEFAULT_VISUAL_STYLE_ID]
    prof = profile or EXPORT_PROFILE_MAP[DEFAULT_EXPORT_PROFILE_ID]
    mot = motion or MotionState()
    w, h = prof.width, prof.height

    image = Image.new("RGB", (w, h), st.bg_canvas)
    draw = ImageDraw.Draw(image)

    visual = scene_doc.get("visual") or {}
    kind = str(visual.get("kind") or "title_card")
    kicker = f"{course_title} · {lesson_title}" if course_title else lesson_title

    if telemetry is not None:
        telemetry.scene_kind = kind
        telemetry.visual_style = st.id
        telemetry.width = w
        telemetry.height = h

    if kind == "title_card":
        _render_title_card(
            draw, visual, kicker=kicker, w=w, h=h, style=st, motion=mot, telemetry=telemetry
        )
    elif kind == "bullet_points":
        _render_bullet_points(
            draw,
            visual,
            kicker=kicker,
            scene_index=scene_index,
            total_scenes=total_scenes,
            w=w,
            h=h,
            style=st,
            motion=mot,
            telemetry=telemetry,
        )
    elif kind == "tactical_map":
        _render_tactical_map(
            draw,
            visual,
            kicker=kicker,
            scene_index=scene_index,
            total_scenes=total_scenes,
            w=w,
            h=h,
            style=st,
            motion=mot,
            telemetry=telemetry,
        )
    elif kind == "diagram":
        _render_diagram(
            draw,
            visual,
            kicker=kicker,
            scene_index=scene_index,
            total_scenes=total_scenes,
            w=w,
            h=h,
            style=st,
            motion=mot,
            telemetry=telemetry,
        )
    elif kind == "chart":
        _render_chart(
            draw,
            visual,
            kicker=kicker,
            scene_index=scene_index,
            total_scenes=total_scenes,
            w=w,
            h=h,
            style=st,
            motion=mot,
            telemetry=telemetry,
        )
    elif kind == "comparison":
        _render_comparison(
            draw,
            visual,
            kicker=kicker,
            scene_index=scene_index,
            total_scenes=total_scenes,
            w=w,
            h=h,
            style=st,
            motion=mot,
            telemetry=telemetry,
        )
    elif kind == "callout":
        _render_callout(
            draw,
            visual,
            kicker=kicker,
            scene_index=scene_index,
            total_scenes=total_scenes,
            w=w,
            h=h,
            style=st,
            motion=mot,
            telemetry=telemetry,
        )
    else:
        _render_title_card(
            draw,
            {"title": lesson_title},
            kicker=kicker,
            w=w,
            h=h,
            style=st,
            motion=mot,
            telemetry=telemetry,
        )
    return image


def compose_scene_image(
    base_image: Image.Image,
    *,
    caption_text: str | None = None,
    progress: float = 0.0,
    style: VisualStyleSpec | None = None,
) -> Image.Image:
    """Overlay caption + progress rail onto a rendered scene image and return the PIL image."""
    frame = base_image.copy()
    draw = ImageDraw.Draw(frame)
    _draw_caption_overlay(
        draw, caption_text, progress=progress, w=frame.width, h=frame.height, style=style
    )
    return frame


def compose_scene_frame(
    base_image: Image.Image,
    *,
    caption_text: str | None = None,
    progress: float = 0.0,
    style: VisualStyleSpec | None = None,
) -> bytes:
    """Overlay caption + progress rail onto a rendered scene image and encode fast PNG."""
    frame = compose_scene_image(
        base_image, caption_text=caption_text, progress=progress, style=style
    )
    buf = io.BytesIO()
    frame.save(buf, format="PNG", compress_level=1)
    return buf.getvalue()


def render_scene_frame(
    scene_doc: Mapping[str, Any],
    *,
    lesson_title: str,
    course_title: str = "",
    caption_text: str | None = None,
    progress: float = 0.0,
    scene_index: int = 1,
    total_scenes: int = 1,
    style: VisualStyleSpec | None = None,
    profile: ExportProfile | None = None,
    motion: MotionState | None = None,
    telemetry: LayoutTelemetry | None = None,
) -> bytes:
    """Render one PNG frame from a validated StoryboardScene document."""
    base = render_scene_base(
        scene_doc,
        lesson_title=lesson_title,
        course_title=course_title,
        scene_index=scene_index,
        total_scenes=total_scenes,
        style=style,
        profile=profile,
        motion=motion,
        telemetry=telemetry,
    )
    return compose_scene_frame(base, caption_text=caption_text, progress=progress, style=style)


def render_branded_thumbnail(
    title: str,
    *,
    subtitle: str | None = None,
    kicker: str = "ONEBE",
    width: int = 1280,
    height: int = 720,
    style: VisualStyleSpec | None = None,
) -> bytes:
    """Render a crisp PNG thumbnail styled with the resolved subject visual treatment."""
    st = style or VISUAL_STYLE_MAP[DEFAULT_VISUAL_STYLE_ID]
    image = Image.new("RGB", (width, height), st.bg_canvas)
    draw = ImageDraw.Draw(image)
    _render_title_card(
        draw,
        {"kind": "title_card", "title": title, "subtitle": subtitle},
        kicker=kicker,
        w=width,
        h=height,
        style=st,
        motion=MotionState(entrance=1.0, pulse_phase=0.25),
    )
    buf = io.BytesIO()
    image.save(buf, format="PNG", optimize=True)
    return buf.getvalue()
