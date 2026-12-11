"""The ONEBE logo, read from the SVGs that design/brand/tools/build_logo.py generates.

The logo is never redrawn or retyped here: the lockup SVG is parsed into primitives (stroked
route, filled circles, the drawn wordmark letters) with transforms applied, and each
renderer (Manim, ReportLab) draws those primitives. Colours come from the SVG file itself.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from functools import cache
from typing import Literal

from svgelements import Close, CubicBezier, Line, Move
from svgelements import Path as SvgPath

from onebe_media.paths import design_dir

Pt = tuple[float, float]
Segment = (
    tuple[Literal["M"], Pt]
    | tuple[Literal["L"], Pt]
    | tuple[Literal["C"], Pt, Pt, Pt]
    | tuple[Literal["Z"]]
)

_NS = "{http://www.w3.org/2000/svg}"
_TRANSLATE = re.compile(r"translate\(\s*([-\d.]+)[ ,]+([-\d.]+)\s*\)")
_SCALE = re.compile(r"scale\(\s*([-\d.]+)\s*\)")


@dataclass(frozen=True, slots=True)
class Shape:
    """One drawable primitive in lockup coordinates (y down, like SVG)."""

    kind: Literal["path", "circle"]
    segments: tuple[Segment, ...] = ()
    center: Pt = (0.0, 0.0)
    radius: float = 0.0
    fill: str | None = None
    stroke: str | None = None
    stroke_width: float = 0.0
    role: str = ""  # "route", "origin", "target_ring", "target_dot", "letter"


@dataclass(frozen=True, slots=True)
class Lockup:
    width: float
    height: float
    shapes: tuple[Shape, ...] = field(default_factory=tuple)


def _transform(attr: str | None) -> tuple[float, float, float]:
    tx = ty = 0.0
    scale = 1.0
    if attr:
        if m := _TRANSLATE.search(attr):
            tx, ty = float(m.group(1)), float(m.group(2))
        if m := _SCALE.search(attr):
            scale = float(m.group(1))
    return tx, ty, scale


def _segments(d: str, tx: float, ty: float, s: float) -> tuple[Segment, ...]:
    def p(point: object) -> Pt:
        return (tx + s * float(point.x), ty + s * float(point.y))  # type: ignore[attr-defined]

    out: list[Segment] = []
    for seg in SvgPath(d):
        if isinstance(seg, Move):
            out.append(("M", p(seg.end)))
        elif isinstance(seg, Close):
            out.append(("Z",))
        elif isinstance(seg, Line):
            out.append(("L", p(seg.end)))
        elif isinstance(seg, CubicBezier):
            out.append(("C", p(seg.control1), p(seg.control2), p(seg.end)))
        else:  # the generator only emits M, H, V, L, C and Z
            raise ValueError(f"Unsupported logo path segment {type(seg).__name__}")
    return tuple(out)


@cache
def lockup(
    layout: Literal["stacked", "horizontal"] = "horizontal",
    variant: Literal["full", "white", "ink"] = "full",
) -> Lockup:
    path = design_dir() / "brand" / "logo" / f"onebe-lockup-{layout}-{variant}.svg"
    root = ET.parse(path).getroot()  # noqa: S314 - our own generated file, not untrusted input
    _, _, width, height = (float(v) for v in root.attrib["viewBox"].split())
    shapes: list[Shape] = []
    for element in root:
        tag = element.tag.removeprefix(_NS)
        if tag == "g":
            tx, ty, s = _transform(element.get("transform"))
            circles = 0
            for child in element:
                ctag = child.tag.removeprefix(_NS)
                if ctag == "path":
                    shapes.append(
                        Shape(
                            kind="path",
                            segments=_segments(child.attrib["d"], tx, ty, s),
                            stroke=child.get("stroke"),
                            stroke_width=float(child.get("stroke-width", 0)) * s,
                            role="route",
                        )
                    )
                elif ctag == "circle":
                    role = ("origin", "target_ring", "target_dot")[min(circles, 2)]
                    circles += 1
                    stroke = child.get("stroke")
                    fill = child.get("fill")
                    shapes.append(
                        Shape(
                            kind="circle",
                            center=(
                                tx + s * float(child.attrib["cx"]),
                                ty + s * float(child.attrib["cy"]),
                            ),
                            radius=s * float(child.attrib["r"]),
                            fill=None if fill == "none" else fill,
                            stroke=stroke,
                            stroke_width=float(child.get("stroke-width", 0)) * s,
                            role=role,
                        )
                    )
        elif tag == "path":
            tx, ty, s = _transform(element.get("transform"))
            shapes.append(
                Shape(
                    kind="path",
                    segments=_segments(element.attrib["d"], tx, ty, s),
                    fill=element.get("fill"),
                    role="letter",
                )
            )
    return Lockup(width=width, height=height, shapes=tuple(shapes))
