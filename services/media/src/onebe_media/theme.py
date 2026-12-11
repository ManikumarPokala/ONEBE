"""ONEBE brand theme, read from design/tokens/tokens.json (the single source).

Token references such as ``{base.ink}`` are resolved the same way as design/tokens/build.py.
No other module in this package hard-codes a brand colour, size or duration: they all ask
:func:`theme` for it.

Type sizes in the tokens are CSS pixels for the web app. Each medium scales them by one
factor so that the hierarchy (display > heading > body > caption) stays identical:

* video (1920x1080): ``VIDEO_TYPE_SCALE`` px per CSS px, so body text is 36 px, which reads
  comfortably on a laptop at full screen and survives YouTube-style downscaling to 720p;
* slides (13.333 x 7.5 in): ``SLIDE_TYPE_SCALE`` pt per CSS px, so body text is 20 pt;
* print (A4): ``PRINT_TYPE_SCALE`` pt per CSS px, the CSS definition (1 px = 0.75 pt).
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any

from onebe_media.paths import tokens_path

VIDEO_TYPE_SCALE = 2.25
SLIDE_TYPE_SCALE = 1.25
PRINT_TYPE_SCALE = 0.75

_REF = re.compile(r"^\{([^}]+)\}$")
_PX = re.compile(r"^(-?\d+(?:\.\d+)?)px$")
_MS = re.compile(r"^(\d+(?:\.\d+)?)ms$")
_PCT = re.compile(r"^(\d+(?:\.\d+)?)%$")


def _flatten(node: dict[str, Any], prefix: str = "") -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for key, value in node.items():
        if key.startswith("$"):
            continue
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict) and "$value" in value:
            out[path] = value
        elif isinstance(value, dict):
            out.update(_flatten(value, path))
    return out


def _resolve(tokens: dict[str, dict[str, Any]], value: Any, seen: tuple[str, ...] = ()) -> Any:
    if isinstance(value, str) and (match := _REF.match(value)):
        name = match.group(1)
        if name in seen:
            raise ValueError(f"Circular token reference: {' -> '.join((*seen, name))}")
        if name not in tokens:
            raise KeyError(f"Unknown token reference {{{name}}}")
        return _resolve(tokens, tokens[name]["$value"], (*seen, name))
    if isinstance(value, dict):
        return {k: _resolve(tokens, v, seen) for k, v in value.items()}
    if isinstance(value, list):
        return [_resolve(tokens, v, seen) for v in value]
    return value


def _px(value: str) -> float:
    match = _PX.match(value)
    if not match:
        raise ValueError(f"Expected a px dimension, got {value!r}")
    return float(match.group(1))


@dataclass(frozen=True, slots=True)
class TypeStyle:
    """One typography token. Sizes are CSS px; call :meth:`scaled` for a medium."""

    name: str
    size: float
    line_height: float
    weight: int
    width: float  # Archivo wdth axis value (font-stretch percentage)

    def scaled(self, factor: float) -> TypeStyle:
        return TypeStyle(
            self.name, self.size * factor, self.line_height * factor, self.weight, self.width
        )

    def weighted(self, weight: int) -> TypeStyle:
        """The same size and width at another weight (Archivo's wght axis, 100-900)."""
        return TypeStyle(self.name, self.size, self.line_height, weight, self.width)


@dataclass(frozen=True, slots=True)
class Theme:
    colors: dict[str, str]  # every colour token, resolved, by dotted path ("base.ink", ...)
    type: dict[str, TypeStyle]
    durations: dict[str, float]  # seconds
    easing: tuple[float, float, float, float]
    radius: dict[str, float]  # CSS px
    font_family: str
    icon_stroke: float

    def color(self, path: str) -> str:
        """A colour by token path, with or without the ``base.``/``color.`` prefix."""
        for candidate in (path, f"base.{path}", f"color.{path}"):
            if candidate in self.colors:
                return self.colors[candidate]
        raise KeyError(f"No colour token {path!r}")

    @property
    def base(self) -> dict[str, str]:
        """The base palette (``ink``, ``route``, ...) without the prefix."""
        return {k.removeprefix("base."): v for k, v in self.colors.items() if k.startswith("base.")}

    def video_type(self, name: str) -> TypeStyle:
        return self.type[name].scaled(VIDEO_TYPE_SCALE)

    def slide_type(self, name: str) -> TypeStyle:
        return self.type[name].scaled(SLIDE_TYPE_SCALE)

    def print_type(self, name: str) -> TypeStyle:
        return self.type[name].scaled(PRINT_TYPE_SCALE)


def load_theme(path: Path | None = None) -> Theme:
    raw = json.loads((path or tokens_path()).read_text(encoding="utf-8"))
    flat = _flatten(raw)
    resolved = {name: _resolve(flat, token["$value"]) for name, token in flat.items()}

    colors = {
        name: str(value).upper()
        for name, value in resolved.items()
        if flat[name].get("$type") == "color"
    }

    type_styles: dict[str, TypeStyle] = {}
    for name, value in resolved.items():
        if not name.startswith("font.style."):
            continue
        short = name.removeprefix("font.style.")
        stretch = _PCT.match(str(value.get("fontStretch", "100%")))
        type_styles[short] = TypeStyle(
            name=short,
            size=_px(value["fontSize"]),
            line_height=_px(value["lineHeight"]),
            weight=int(value["fontWeight"]),
            width=float(stretch.group(1)) if stretch else 100.0,
        )

    durations: dict[str, float] = {}
    for name, value in resolved.items():
        if name.startswith("motion.duration."):
            match = _MS.match(str(value))
            if not match:
                raise ValueError(f"{name}: expected ms, got {value!r}")
            durations[name.removeprefix("motion.duration.")] = float(match.group(1)) / 1000

    easing = resolved["motion.easing.standard"]
    families = resolved["font.family.brand"]
    # The first entry is the web's variable-font alias ("Archivo Variable"); desktop apps,
    # Pango and ReportLab know the family by its plain name.
    family = next(
        f
        for f in families
        if f.lower() not in {"system-ui", "sans-serif"} and not f.endswith(" Variable")
    )

    return Theme(
        colors=colors,
        type=type_styles,
        durations=durations,
        easing=(float(easing[0]), float(easing[1]), float(easing[2]), float(easing[3])),
        radius={
            name.removeprefix("radius."): _px(value)
            for name, value in resolved.items()
            if name.startswith("radius.")
        },
        font_family=family,
        icon_stroke=float(resolved["icon.stroke"]),
    )


@cache
def theme() -> Theme:
    return load_theme()


def mix(foreground: str, background: str, amount: float) -> str:
    """``foreground`` laid over ``background`` at ``amount`` opacity, as a flat hex colour.

    For media without transparency (PPTX lines): the result equals what the screen shows
    for a translucent stroke, so it stays flat colour (no gradients).
    """
    fg = [int(foreground[i : i + 2], 16) for i in (1, 3, 5)]
    bg = [int(background[i : i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(b + (f - b) * amount):02X}" for f, b in zip(fg, bg, strict=True))


def cubic_bezier(x1: float, y1: float, x2: float, y2: float) -> Callable[[float], float]:
    """A CSS ``cubic-bezier()`` timing function as ``f(t) -> progress`` (deterministic)."""

    def sample(a: float, b: float, t: float) -> float:
        return 3 * a * (1 - t) ** 2 * t + 3 * b * (1 - t) * t**2 + t**3

    def ease(x: float) -> float:
        if x <= 0:
            return 0.0
        if x >= 1:
            return 1.0
        lo, hi = 0.0, 1.0
        for _ in range(40):  # bisection on x(t); 40 steps is far below one frame of error
            mid = (lo + hi) / 2
            if sample(x1, x2, mid) < x:
                lo = mid
            else:
                hi = mid
        return sample(y1, y2, (lo + hi) / 2)

    return ease
