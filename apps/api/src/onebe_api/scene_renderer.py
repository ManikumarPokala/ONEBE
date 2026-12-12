"""Native 1920x1080 ONEBE branded storyboard scene and thumbnail renderer (Pillow + Archivo).

Renders every schema-valid ``storyboard-scene.schema.json`` visual kind (``title_card``,
``bullet_points``, ``tactical_map``, ``diagram``, ``chart``, ``comparison``, ``callout``) at
1920x1080 with ONEBE palette tokens, synchronized caption overlays, subtle progress indicator, and
branded 1280x720 thumbnails for the live API/worker runtime.
"""

from __future__ import annotations

import contextlib
import io
import itertools
import math
import threading
from collections.abc import Mapping, Sequence
from functools import cache
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

WIDTH = 1920
HEIGHT = 1080

# ONEBE design tokens (design/tokens/tokens.json)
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


def _font(size: int, weight: int = 500) -> FreeFont:
    cache_map: dict[tuple[int, int], FreeFont] | None = getattr(_FONT_CACHE, "fonts", None)
    if cache_map is None:
        cache_map = {}
        _FONT_CACHE.fonts = cache_map
    key = (size, weight)
    cached = cache_map.get(key)
    if cached is not None:
        return cached
    loaded: FreeFont | None = None
    font_path = _resolve_archivo_path()
    if font_path is not None:
        ttf = ImageFont.truetype(str(font_path), size=size)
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
                    loaded = ImageFont.truetype(fallback, size=size)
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
    draw: ImageDraw.ImageDraw, text: str, font: FreeFont, max_width: float, *, max_lines: int = 12
) -> list[str]:
    clean = " ".join(text.split()).strip()
    if not clean:
        return []
    lines: list[str] = []
    current = ""
    for word in clean.split(" "):
        candidate = word if not current else f"{current} {word}"
        w, _ = _text_size(draw, candidate, font)
        if w <= max_width or not current:
            current = candidate
        else:
            lines.append(current)
            current = word
            if len(lines) >= max_lines:
                break
    if current and len(lines) < max_lines:
        lines.append(current)
    elif current and len(lines) == max_lines:
        tail = lines[-1]
        while tail and _text_size(draw, f"{tail}...", font)[0] > max_width:
            tail = tail[:-1].rstrip()
        lines[-1] = f"{tail}..." if tail else "..."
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
) -> float:
    x, y = pos
    lines = _wrap_lines(draw, text, font, max_width, max_lines=max_lines)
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


def _draw_logo_mark(draw: ImageDraw.ImageDraw, x: float, y: float, size: float) -> None:
    """Geometric ONEBE route emblem (code-generated, matching brand/mark.svg)."""
    r = size * 0.16
    start = (x + size * 0.18, y + size * 0.80)
    corner = (x + size * 0.18, y + size * 0.28)
    end = (x + size * 0.78, y + size * 0.28)
    draw.line([start, corner, end], fill=ROUTE, width=max(4, int(size * 0.14)), joint="curve")
    draw.ellipse([start[0] - r, start[1] - r, start[0] + r, start[1] + r], fill=ROUTE)
    outer_r = size * 0.22
    inner_r = size * 0.08
    draw.ellipse(
        [end[0] - outer_r, end[1] - outer_r, end[0] + outer_r, end[1] + outer_r],
        fill=AMBER,
    )
    draw.ellipse(
        [end[0] - inner_r, end[1] - inner_r, end[0] + inner_r, end[1] + inner_r],
        fill=INK,
    )


def _draw_header(
    draw: ImageDraw.ImageDraw,
    *,
    kicker: str,
    title: str,
    scene_index: int,
    total_scenes: int,
) -> float:
    draw.rectangle([0, 0, WIDTH, HEIGHT], fill=BG_BOARD)
    _draw_logo_mark(draw, 96, 62, 42)
    kicker_font = _font(28, 600)
    kicker_lines = _wrap_lines(draw, kicker, kicker_font, 1340.0, max_lines=1)
    if kicker_lines:
        draw.text((152, 66), kicker_lines[0], font=kicker_font, fill=MUTED)
    if total_scenes > 0:
        badge = f"Scene {scene_index} of {total_scenes}"
        bw, _ = _text_size(draw, badge, _font(24, 600))
        draw.rounded_rectangle(
            [WIDTH - 96 - bw - 36, 60, WIDTH - 96, 108],
            radius=12,
            fill=SAFE_TINT,
            outline=ROUTE,
            width=2,
        )
        draw.text((WIDTH - 96 - bw - 18, 70), badge, font=_font(24, 600), fill=ROUTE)
    y_after = _draw_wrapped(
        draw,
        (96, 126),
        title,
        font=_font(56, 700),
        fill=INK,
        max_width=1728,
        line_height=66,
        max_lines=2,
    )
    return max(206.0, y_after + 14.0)


def _render_title_card(
    draw: ImageDraw.ImageDraw,
    visual: Mapping[str, Any],
    *,
    kicker: str,
    width: int = WIDTH,
    height: int = HEIGHT,
) -> None:
    scale = width / float(WIDTH)
    split_x = int(width * 0.625)
    draw.rectangle([0, 0, split_x, height], fill=BG_BOARD)
    draw.rectangle([split_x, 0, width, height], fill=ROUTE)

    # Subtle grid on the green panel (matches design/templates/samples/video-01-title.png)
    step = max(32, int(96 * scale))
    for gx in range(split_x, width, step):
        draw.line([(gx, 0), (gx, height)], fill="#157A66", width=max(1, int(2 * scale)))
    for gy in range(0, height, step):
        draw.line([(split_x, gy), (width, gy)], fill="#157A66", width=max(1, int(2 * scale)))

    # Hero white route motif on the right panel
    stroke = max(14, int(52 * scale))
    p1 = (int(split_x + (width - split_x) * 0.25), int(height * 0.65))
    p2 = (int(split_x + (width - split_x) * 0.25), int(height * 0.39))
    p3 = (int(split_x + (width - split_x) * 0.69), int(height * 0.39))
    draw.line([p1, p2, p3], fill=BG_SURFACE, width=stroke, joint="curve")
    dot_r = int(42 * scale)
    draw.ellipse([p1[0] - dot_r, p1[1] - dot_r, p1[0] + dot_r, p1[1] + dot_r], fill=BG_SURFACE)
    outer_r = int(96 * scale)
    inner_r = int(28 * scale)
    draw.ellipse(
        [p3[0] - outer_r, p3[1] - outer_r, p3[0] + outer_r, p3[1] + outer_r],
        fill=AMBER,
    )
    draw.ellipse(
        [p3[0] - inner_r, p3[1] - inner_r, p3[0] + inner_r, p3[1] + inner_r],
        fill=ROUTE,
    )

    # Left-side brand wordmark + kicker + title + subtitle
    margin_x = int(128 * scale)
    _draw_logo_mark(draw, margin_x, int(86 * scale), int(56 * scale))
    draw.text(
        (margin_x + int(74 * scale), int(94 * scale)),
        "ONEBE",
        font=_font(max(18, int(40 * scale)), 800),
        fill=INK,
    )

    text_max_w = split_x - margin_x - int(90 * scale)
    kicker_y = int(height * 0.31)
    kicker_lines = _wrap_lines(
        draw, kicker, _font(max(16, int(36 * scale)), 600), float(text_max_w), max_lines=1
    )
    if kicker_lines:
        draw.text(
            (margin_x, kicker_y),
            kicker_lines[0],
            font=_font(max(16, int(36 * scale)), 600),
            fill=ROUTE,
        )
    title = str(visual.get("title") or kicker)
    title_y = kicker_y + int(62 * scale)
    next_y = _draw_wrapped(
        draw,
        (margin_x, title_y),
        title,
        font=_font(max(24, int(76 * scale)), 800),
        fill=INK,
        max_width=text_max_w,
        line_height=int(90 * scale),
        max_lines=3,
    )
    subtitle = str(visual.get("subtitle") or "").strip()
    if subtitle:
        _draw_wrapped(
            draw,
            (margin_x, next_y + int(24 * scale)),
            subtitle,
            font=_font(max(16, int(36 * scale)), 400),
            fill=MUTED,
            max_width=text_max_w,
            line_height=int(48 * scale),
            max_lines=3,
        )


def _render_bullet_points(
    draw: ImageDraw.ImageDraw,
    visual: Mapping[str, Any],
    *,
    kicker: str,
    scene_index: int,
    total_scenes: int,
) -> None:
    heading = str(visual.get("heading") or "Key points")
    draw.rectangle([0, 0, WIDTH, HEIGHT], fill=BG_BOARD)
    _draw_logo_mark(draw, 96, 62, 42)
    draw.text((152, 66), kicker, font=_font(28, 600), fill=MUTED)
    if total_scenes > 0:
        badge = f"Scene {scene_index} of {total_scenes}"
        bw, _ = _text_size(draw, badge, _font(24, 600))
        draw.rounded_rectangle(
            [WIDTH - 96 - bw - 36, 60, WIDTH - 96, 108],
            radius=12,
            fill=SAFE_TINT,
            outline=ROUTE,
            width=2,
        )
        draw.text((WIDTH - 96 - bw - 18, 70), badge, font=_font(24, 600), fill=ROUTE)

    # Left rail: Heading + geometric route motif
    _draw_wrapped(
        draw,
        (96, 220),
        heading,
        font=_font(64, 700),
        fill=INK,
        max_width=540,
        line_height=74,
        max_lines=3,
    )
    draw.line([(120, 440), (310, 440)], fill=ROUTE, width=8)
    draw.ellipse([104, 424, 136, 456], fill=ROUTE)
    draw.ellipse([288, 418, 332, 462], outline=AMBER, width=8)

    # Right column: Numbered list matching design/templates/samples/video-04-key_points.png
    items = list(visual.get("items") or [])[:6]
    n_items = len(items)
    compact = n_items >= 5
    y = 188.0 if compact else 210.0
    max_bottom = 868.0
    row_gap = min(160.0, (max_bottom - y) / max(1, n_items))
    item_font = _font(32 if compact else 36, 500)
    num_font = _font(38 if compact else 44, 700)
    line_h = 39 if compact else 46
    for idx, item in enumerate(items, start=1):
        draw.text((700, y), str(idx), font=num_font, fill=ROUTE)
        item_text = str(item.get("text") or "")
        end_y = _draw_wrapped(
            draw,
            (780, y + 4),
            item_text,
            font=item_font,
            fill=INK,
            max_width=1020,
            line_height=line_h,
            max_lines=2,
        )
        line_y = max(end_y + (10 if compact else 18), y + row_gap - (16 if compact else 24))
        if idx < n_items:
            draw.line([(700, line_y), (1800, line_y)], fill=GRID, width=2)
        y = line_y + (12 if compact else 22)


def _render_tactical_map(
    draw: ImageDraw.ImageDraw,
    visual: Mapping[str, Any],
    *,
    kicker: str,
    scene_index: int,
    total_scenes: int,
) -> None:
    title = str(visual.get("title") or "Tactical schematic")
    y_top = _draw_header(
        draw, kicker=kicker, title=title, scene_index=scene_index, total_scenes=total_scenes
    )

    bx, by, bw, bh = 96.0, y_top + 10.0, 1280.0, max(540.0, 888.0 - (y_top + 10.0))
    draw.rounded_rectangle(
        [bx, by, bx + bw, by + bh], radius=16, fill=BG_SURFACE, outline=GRID, width=3
    )

    # Subtle 8x5 tactical grid
    for i in range(1, 8):
        gx = bx + bw * i / 8.0
        draw.line([(gx, by + 4), (gx, by + bh - 4)], fill=GRID, width=1)
    for j in range(1, 5):
        gy = by + bh * j / 5.0
        draw.line([(bx + 4, gy), (bx + bw - 4, gy)], fill=GRID, width=1)

    zone_colors = {
        "ground": (BG_BOARD, GRID),
        "building": (BG_SURFACE, MUTED),
        "cover": (GRID, MUTED),
        "objective": (BG_SURFACE, EMBER),
        "danger": (DANGER_TINT, DANGER),
        "safe": (SAFE_TINT, ROUTE),
        "water": (INFO_TINT, INFO),
    }
    path_colors = {
        "movement": TEAL,
        "rotation": ROUTE,
        "line_of_sight": MUTED,
        "throwable": AMBER,
        "retreat": EMBER,
    }
    marker_colors = {
        "ally": TEAL,
        "enemy": EMBER,
        "objective": ROUTE,
        "item": AMBER,
        "point_of_interest": INFO,
    }

    def pt_xy(pt: Sequence[Any]) -> tuple[float, float]:
        px = min(1.0, max(0.0, float(pt[0])))
        py = min(1.0, max(0.0, float(pt[1])))
        return bx + 36 + px * (bw - 72), by + 36 + py * (bh - 72)

    for zone in visual.get("zones", []):
        fill, stroke = zone_colors.get(str(zone.get("style", "ground")), (BG_BOARD, GRID))
        pts = [pt_xy(p) for p in zone.get("polygon", []) if len(p) >= 2]
        if len(pts) >= 3:
            draw.polygon(pts, fill=fill, outline=stroke, width=4)
            lbl = str(zone.get("label") or "").strip()
            if lbl:
                cx = sum(p[0] for p in pts) / len(pts)
                cy = sum(p[1] for p in pts) / len(pts)
                tw, th = _text_size(draw, lbl, _font(26, 600))
                draw.text((cx - tw / 2, cy - th / 2), lbl, font=_font(26, 600), fill=INK)

    for path in visual.get("paths", []):
        stroke = path_colors.get(str(path.get("style", "movement")), ROUTE)
        pts = [pt_xy(p) for p in path.get("points", []) if len(p) >= 2]
        if len(pts) >= 2:
            dashed = path.get("style") in {"line_of_sight", "throwable", "retreat"}
            if dashed:
                for p_a, p_b in itertools.pairwise(pts):
                    dist = math.hypot(p_b[0] - p_a[0], p_b[1] - p_a[1])
                    steps = max(1, int(dist / 26))
                    for k in range(0, steps, 2):
                        t0 = k / steps
                        t1 = min(1.0, (k + 1) / steps)
                        draw.line(
                            [
                                (p_a[0] + (p_b[0] - p_a[0]) * t0, p_a[1] + (p_b[1] - p_a[1]) * t0),
                                (p_a[0] + (p_b[0] - p_a[0]) * t1, p_a[1] + (p_b[1] - p_a[1]) * t1),
                            ],
                            fill=stroke,
                            width=7,
                        )
            else:
                draw.line(pts, fill=stroke, width=8, joint="curve")
            lbl = str(path.get("label") or "").strip()
            if lbl:
                mx, my = pts[len(pts) // 2]
                draw.text((mx + 12, my - 30), lbl, font=_font(24, 600), fill=INK)

    for marker in visual.get("markers", []):
        at = marker.get("at") or [0.5, 0.5]
        cx, cy = pt_xy(at)
        role = str(marker.get("role", "ally"))
        fill = marker_colors.get(role, TEAL)
        r = 18.0
        if role == "enemy":
            tri = [(cx, cy - r), (cx + r, cy + r), (cx - r, cy + r)]
            draw.polygon(tri, fill=fill, outline=BG_SURFACE, width=3)
        elif role == "objective":
            draw.ellipse([cx - r - 6, cy - r - 6, cx + r + 6, cy + r + 6], fill=AMBER)
            draw.ellipse([cx - 8, cy - 8, cx + 8, cy + 8], fill=INK)
        else:
            draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=fill, outline=BG_SURFACE, width=4)
        lbl = str(marker.get("label") or "").strip()
        if lbl:
            draw.text((cx + 26, cy - 14), lbl, font=_font(24, 600), fill=INK)

    # Legend card on right side
    lx = bx + bw + 40
    ly = by + 12
    draw.text((lx, ly), "Key", font=_font(32, 700), fill=INK)
    ly += 54
    for color, text in (
        (TEAL, "Squad / primary route"),
        (EMBER, "Contested / avoid"),
        (AMBER, "Target / objective"),
        (MUTED, "Line of sight / throw"),
    ):
        draw.ellipse([lx, ly + 8, lx + 24, ly + 32], fill=color)
        draw.text((lx + 40, ly + 2), text, font=_font(26, 500), fill=INK)
        ly += 52
    _draw_wrapped(
        draw,
        (lx, by + bh - 84),
        "Original schematic, not a real map layout.",
        font=_font(24, 500),
        fill=MUTED,
        max_width=400,
        line_height=32,
        max_lines=2,
    )


def _render_diagram(
    draw: ImageDraw.ImageDraw,
    visual: Mapping[str, Any],
    *,
    kicker: str,
    scene_index: int,
    total_scenes: int,
) -> None:
    title = str(visual.get("title") or "Execution sequence")
    y_top = _draw_header(
        draw, kicker=kicker, title=title, scene_index=scene_index, total_scenes=total_scenes
    )

    bx, by, bw, bh = 96.0, y_top + 14.0, 1728.0, max(540.0, 888.0 - (y_top + 14.0))
    draw.rounded_rectangle(
        [bx, by, bx + bw, by + bh], radius=18, fill=BG_SURFACE, outline=GRID, width=3
    )

    nodes = list(visual.get("nodes") or [])[:12]
    if not nodes:
        return
    layout = str(visual.get("layout") or "flow_lr")
    n = len(nodes)
    centers: dict[str, tuple[float, float]] = {}

    if layout in {"cycle", "radial"} and n > 1:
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
    elif layout == "flow_tb":
        if n <= 4:
            step_y = bh / (n + 1)
            for i, node in enumerate(nodes):
                centers[str(node["id"])] = (bx + bw / 2.0, by + step_y * (i + 1))
        else:
            cols_tb = 2
            rows_tb = math.ceil(n / cols_tb)
            for i, node in enumerate(nodes):
                col = i // rows_tb
                row = i % rows_tb
                col_rows = min(rows_tb, n - col * rows_tb)
                x = bx + bw * (col + 1) / (cols_tb + 1)
                y = by + bh * (row + 1) / (col_rows + 1)
                centers[str(node["id"])] = (x, y)
    else:  # flow_lr / tree
        cols = min(n, 4)
        rows = math.ceil(n / cols)
        for i, node in enumerate(nodes):
            row = i // cols
            col = i % cols
            row_count = min(cols, n - row * cols)
            x = bx + bw * (col + 1) / (row_count + 1)
            y = by + bh * (row + 1) / (rows + 1)
            centers[str(node["id"])] = (x, y)

    grid_rows = (
        min(n, 4)
        if layout == "flow_tb" and n <= 4
        else (math.ceil(n / 2) if layout == "flow_tb" else math.ceil(n / min(n, 4)))
    )
    box_w = min(340.0, max(230.0, (bw - 120.0) / max(2, min(n, 4)) - 56.0))
    box_h = min(136.0, max(78.0, bh / max(1, grid_rows + 1) - 20.0))

    # Edges behind boxes
    for edge in visual.get("edges") or []:
        c_from = centers.get(str(edge.get("from")))
        c_to = centers.get(str(edge.get("to")))
        if not c_from or not c_to:
            continue
        draw.line([c_from, c_to], fill=ROUTE, width=6)
        ang = math.atan2(c_to[1] - c_from[1], c_to[0] - c_from[0])
        mid = ((c_from[0] + c_to[0]) / 2.0, (c_from[1] + c_to[1]) / 2.0)
        head = [
            (mid[0] + 14 * math.cos(ang), mid[1] + 14 * math.sin(ang)),
            (mid[0] - 12 * math.cos(ang - 0.55), mid[1] - 12 * math.sin(ang - 0.55)),
            (mid[0] - 12 * math.cos(ang + 0.55), mid[1] - 12 * math.sin(ang + 0.55)),
        ]
        draw.polygon(head, fill=ROUTE)
        lbl = str(edge.get("label") or "").strip()
        if lbl:
            tw, _ = _text_size(draw, lbl, _font(22, 600))
            draw.rounded_rectangle(
                [mid[0] - tw / 2 - 10, mid[1] - 36, mid[0] + tw / 2 + 10, mid[1] - 4],
                radius=6,
                fill=BG_BOARD,
            )
            draw.text((mid[0] - tw / 2, mid[1] - 33), lbl, font=_font(22, 600), fill=MUTED)

    # Node cards
    for idx, node in enumerate(nodes, start=1):
        cx, cy = centers[str(node["id"])]
        x0, y0 = cx - box_w / 2.0, cy - box_h / 2.0
        fill = SAFE_TINT if idx == 1 else (GOLD_TINT if idx == n and n > 1 else BG_BOARD)
        border = ROUTE if idx == 1 else (AMBER if idx == n and n > 1 else TEAL)
        draw.rounded_rectangle(
            [x0, y0, x0 + box_w, y0 + box_h], radius=16, fill=fill, outline=border, width=4
        )
        _draw_wrapped(
            draw,
            (cx, y0 + 26),
            str(node.get("label") or node.get("id")),
            font=_font(28, 700),
            fill=INK,
            max_width=box_w - 32,
            line_height=34,
            max_lines=3,
            anchor_x="center",
        )


def _render_chart(
    draw: ImageDraw.ImageDraw,
    visual: Mapping[str, Any],
    *,
    kicker: str,
    scene_index: int,
    total_scenes: int,
) -> None:
    title = str(visual.get("title") or "Metrics breakdown")
    y_top = _draw_header(
        draw, kicker=kicker, title=title, scene_index=scene_index, total_scenes=total_scenes
    )

    bx, by, bw, bh = 160.0, y_top + 40.0, 1600.0, max(440.0, 820.0 - (y_top + 40.0))
    draw.rounded_rectangle(
        [96, y_top + 10, 1824, 890], radius=18, fill=BG_SURFACE, outline=GRID, width=3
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

    palette = [ROUTE, AMBER, TEAL, EMBER, INFO, MUTED]
    y_label = str(visual.get("y_label") or "").strip()
    if y_label:
        draw.text((bx, y_top + 18), y_label, font=_font(22, 600), fill=MUTED)
    legend_x = 1790.0
    for s_idx in range(len(series_list) - 1, -1, -1):
        s_name = str(series_list[s_idx].get("name") or f"Series {s_idx + 1}")
        sw, _ = _text_size(draw, s_name, _font(22, 600))
        lx0 = legend_x - sw - 28
        if lx0 < bx + 260:
            break
        draw.rounded_rectangle(
            [lx0, y_top + 20, lx0 + 18, y_top + 38],
            radius=4,
            fill=palette[s_idx % len(palette)],
        )
        draw.text((lx0 + 24, y_top + 17), s_name, font=_font(22, 600), fill=INK)
        legend_x = lx0 - 20

    for g in range(5):
        gy = by + bh * g / 4.0
        draw.line([(bx, gy), (bx + bw, gy)], fill=GRID, width=2)
    draw.line([(bx, by), (bx, by + bh)], fill=MUTED, width=3)
    draw.line([(bx, by + bh), (bx + bw, by + bh)], fill=MUTED, width=3)

    group_w = bw / num_pts

    if chart_type == "line":
        for s_idx, s in enumerate(series_list):
            color = palette[s_idx % len(palette)]
            vals = s.get("values") or []
            pts = [
                (
                    bx + group_w * (i + 0.5),
                    by + bh - (max(0.0, float(vals[i])) / max_val) * (bh - 20),
                )
                for i in range(min(num_pts, len(vals)))
            ]
            if len(pts) >= 2:
                draw.line(pts, fill=color, width=6)
            for px, py in pts:
                draw.ellipse(
                    [px - 10, py - 10, px + 10, py + 10], fill=color, outline=BG_SURFACE, width=3
                )
    elif chart_type == "stacked_bar":
        bar_w = min(120.0, group_w * 0.56)
        for i in range(num_pts):
            x0 = bx + group_w * (i + 0.5) - bar_w / 2.0
            cur_bottom = by + bh
            for s_idx, s in enumerate(series_list):
                vals = s.get("values") or []
                if i >= len(vals):
                    continue
                h_bar = (max(0.0, float(vals[i])) / max_val) * (bh - 20)
                draw.rectangle(
                    [x0, cur_bottom - h_bar, x0 + bar_w, cur_bottom],
                    fill=palette[s_idx % len(palette)],
                )
                cur_bottom -= h_bar
    else:
        n_s = max(1, len(series_list))
        bar_w = min(90.0, (group_w * 0.7) / n_s)
        for i in range(num_pts):
            g_start = bx + group_w * (i + 0.5) - (n_s * bar_w) / 2.0
            for s_idx, s in enumerate(series_list):
                vals = s.get("values") or []
                if i >= len(vals):
                    continue
                h_bar = (max(0.0, float(vals[i])) / max_val) * (bh - 20)
                x0 = g_start + s_idx * bar_w
                draw.rounded_rectangle(
                    [x0 + 2, by + bh - h_bar, x0 + bar_w - 2, by + bh],
                    radius=6,
                    fill=palette[s_idx % len(palette)],
                )

    cat_font = _font(18 if num_pts > 8 else 24, 600)
    for i, cat in enumerate(categories[:num_pts]):
        cx = bx + group_w * (i + 0.5)
        cat_label = _wrap_lines(draw, str(cat), cat_font, max(44.0, group_w - 8.0), max_lines=1)
        label_str = cat_label[0] if cat_label else ""
        cw, _ = _text_size(draw, label_str, cat_font)
        draw.text((cx - cw / 2.0, by + bh + 16), label_str, font=cat_font, fill=INK)
    x_label = str(visual.get("x_label") or "").strip()
    if x_label:
        xl_font = _font(20, 600)
        xw, _ = _text_size(draw, x_label, xl_font)
        draw.text((bx + bw - xw, by + bh + 44), x_label, font=xl_font, fill=MUTED)


def _render_comparison(
    draw: ImageDraw.ImageDraw,
    visual: Mapping[str, Any],
    *,
    kicker: str,
    scene_index: int,
    total_scenes: int,
) -> None:
    title = str(visual.get("title") or "Do vs avoid")
    y_top = _draw_header(
        draw, kicker=kicker, title=title, scene_index=scene_index, total_scenes=total_scenes
    )

    col_w = 840.0
    col_h = max(500.0, 880.0 - (y_top + 12.0))
    for idx, side_key in enumerate(("left", "right")):
        col = visual.get(side_key) or {}
        tone = str(col.get("tone") or "neutral")
        x0 = 96.0 + idx * (col_w + 48.0)
        y0 = y_top + 12.0
        border = ROUTE if tone == "do" else (EMBER if tone == "dont" else MUTED)
        badge_bg = SAFE_TINT if tone == "do" else (DANGER_TINT if tone == "dont" else BG_BOARD)
        draw.rounded_rectangle(
            [x0, y0, x0 + col_w, y0 + col_h], radius=18, fill=BG_SURFACE, outline=border, width=4
        )
        draw.rounded_rectangle([x0, y0, x0 + col_w, y0 + 94], radius=18, fill=badge_bg)
        draw.rectangle([x0, y0 + 70, x0 + col_w, y0 + 94], fill=badge_bg)
        heading = str(col.get("heading") or ("Do" if tone == "do" else "Avoid"))
        head_lines = _wrap_lines(draw, heading, _font(40, 700), col_w - 72.0, max_lines=1)
        if head_lines:
            draw.text((x0 + 36, y0 + 26), head_lines[0], font=_font(40, 700), fill=border)
        pts = list(col.get("points") or [])[:5]
        compact_pts = len(pts) >= 4
        pt_font = _font(28 if compact_pts else 32, 500)
        pt_line_h = 34 if compact_pts else 42
        pt_gap = 10 if compact_pts else 18
        py = y0 + (114.0 if compact_pts else 132.0)
        for pt in pts:
            if py + pt_line_h > y0 + col_h - 14.0:
                break
            draw.ellipse([x0 + 38, py + 10, x0 + 54, py + 26], fill=border)
            py = _draw_wrapped(
                draw,
                (x0 + 76, py),
                str(pt),
                font=pt_font,
                fill=INK,
                max_width=col_w - 112,
                line_height=pt_line_h,
                max_lines=2,
            )
            py += pt_gap


def _render_callout(
    draw: ImageDraw.ImageDraw,
    visual: Mapping[str, Any],
    *,
    kicker: str,
    scene_index: int,
    total_scenes: int,
) -> None:
    tone = str(visual.get("tone") or "key_point")
    palette = {
        "key_point": ("KEY TAKEAWAY", ROUTE, SAFE_TINT),
        "tip": ("COACHING TIP", INFO, INFO_TINT),
        "warning": ("WATCH OUT", EMBER, DANGER_TINT),
    }
    badge_label, accent, card_bg = palette.get(tone, palette["key_point"])
    y_top = _draw_header(
        draw, kicker=kicker, title=badge_label, scene_index=scene_index, total_scenes=total_scenes
    )

    cx0, cy0, cx1, cy1 = 140.0, y_top + 48.0, 1780.0, 840.0
    draw.rounded_rectangle([cx0, cy0, cx1, cy1], radius=24, fill=card_bg, outline=accent, width=5)
    draw.rectangle([cx0 + 48, cy0 + 48, cx0 + 62, cy1 - 48], fill=accent)
    _draw_wrapped(
        draw,
        (cx0 + 110, cy0 + 96),
        str(visual.get("text") or ""),
        font=_font(58, 700),
        fill=INK,
        max_width=(cx1 - cx0) - 180,
        line_height=74,
        max_lines=5,
    )


def _draw_caption_overlay(
    draw: ImageDraw.ImageDraw, caption_text: str | None, *, progress: float
) -> None:
    if caption_text and caption_text.strip():
        font = _font(36, 600)
        lines = _wrap_lines(draw, caption_text.strip(), font, 1460.0, max_lines=2)
        if lines:
            max_w = max(_text_size(draw, ln, font)[0] for ln in lines)
            pill_w = min(WIDTH - 64.0, max(560.0, max_w + 88.0))
            pill_h = 34.0 + len(lines) * 46.0
            px0 = (WIDTH - pill_w) / 2.0
            py1 = HEIGHT - 34.0
            py0 = py1 - pill_h
            draw.rounded_rectangle(
                [px0, py0, px0 + pill_w, py1], radius=16, fill=INK, outline=ROUTE, width=2
            )
            ty = py0 + 18.0
            for ln in lines:
                lw, _ = _text_size(draw, ln, font)
                draw.text(((WIDTH - lw) / 2.0, ty), ln, font=font, fill=BG_SURFACE)
                ty += 46.0

    # Progress bar along the very bottom
    clamped = max(0.0, min(1.0, progress))
    draw.rectangle([0, HEIGHT - 8, WIDTH, HEIGHT], fill=GRID)
    if clamped > 0.0:
        draw.rectangle([0, HEIGHT - 8, int(WIDTH * clamped), HEIGHT], fill=ROUTE)


def render_scene_base(
    scene_doc: Mapping[str, Any],
    *,
    lesson_title: str,
    course_title: str = "",
    scene_index: int = 1,
    total_scenes: int = 1,
) -> Image.Image:
    """Render the static 1920x1080 base image for a scene (reusable across caption slides)."""
    image = Image.new("RGB", (WIDTH, HEIGHT), BG_BOARD)
    draw = ImageDraw.Draw(image)

    visual = scene_doc.get("visual") or {}
    kind = str(visual.get("kind") or "title_card")
    kicker = f"{course_title} · {lesson_title}" if course_title else lesson_title

    if kind == "title_card":
        _render_title_card(draw, visual, kicker=kicker)
    elif kind == "bullet_points":
        _render_bullet_points(
            draw, visual, kicker=kicker, scene_index=scene_index, total_scenes=total_scenes
        )
    elif kind == "tactical_map":
        _render_tactical_map(
            draw, visual, kicker=kicker, scene_index=scene_index, total_scenes=total_scenes
        )
    elif kind == "diagram":
        _render_diagram(
            draw, visual, kicker=kicker, scene_index=scene_index, total_scenes=total_scenes
        )
    elif kind == "chart":
        _render_chart(
            draw, visual, kicker=kicker, scene_index=scene_index, total_scenes=total_scenes
        )
    elif kind == "comparison":
        _render_comparison(
            draw, visual, kicker=kicker, scene_index=scene_index, total_scenes=total_scenes
        )
    elif kind == "callout":
        _render_callout(
            draw, visual, kicker=kicker, scene_index=scene_index, total_scenes=total_scenes
        )
    else:
        _render_title_card(draw, {"title": lesson_title}, kicker=kicker)
    return image


def compose_scene_frame(
    base_image: Image.Image,
    *,
    caption_text: str | None = None,
    progress: float = 0.0,
) -> bytes:
    """Overlay caption + progress bar onto a cached scene base image and encode fast PNG."""
    frame = base_image.copy()
    draw = ImageDraw.Draw(frame)
    _draw_caption_overlay(draw, caption_text, progress=progress)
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
) -> bytes:
    """Render one 1920x1080 PNG frame from a validated StoryboardScene document."""
    base = render_scene_base(
        scene_doc,
        lesson_title=lesson_title,
        course_title=course_title,
        scene_index=scene_index,
        total_scenes=total_scenes,
    )
    return compose_scene_frame(base, caption_text=caption_text, progress=progress)


def render_branded_thumbnail(
    title: str,
    *,
    subtitle: str | None = None,
    kicker: str = "ONEBE",
    width: int = 1280,
    height: int = 720,
) -> bytes:
    """Render a crisp 16:9 PNG thumbnail matching the ONEBE title card template."""
    image = Image.new("RGB", (width, height), BG_BOARD)
    draw = ImageDraw.Draw(image)
    _render_title_card(
        draw,
        {"kind": "title_card", "title": title, "subtitle": subtitle},
        kicker=kicker,
        width=width,
        height=height,
    )
    buf = io.BytesIO()
    image.save(buf, format="PNG", optimize=True)
    return buf.getvalue()
