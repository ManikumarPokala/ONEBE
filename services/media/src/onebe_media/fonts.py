"""Archivo, the brand typeface (OFL-1.1), for Pango (video) and ReportLab (PDF).

The repository holds the official variable TTF, unmodified (design/brand/fonts/archivo/).

* Pango reads the variable font directly; styles select the ``wght`` and ``wdth`` axes.
* ReportLab cannot use variable fonts, so each style used in print gets a static instance,
  generated with fontTools into the git-ignored build cache. The instances are derivatives
  under OFL-1.1, which allows modification; they are never committed or distributed apart
  from being subset-embedded in a generated PDF. No Reserved Font Name is declared, so they
  keep the family name "Archivo".
* Text wrapping (video and print) measures with the same static instances.
"""

from __future__ import annotations

import hashlib
import logging
from functools import cache
from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont as RLTTFont

from onebe_media.paths import archivo_variable_ttf, cache_dir

FAMILY = "Archivo"

# fontTools logs every instancing step at INFO, and Manim raises the root level to INFO.
logging.getLogger("fontTools").setLevel(logging.WARNING)


def variable_font() -> Path:
    path = archivo_variable_ttf()
    if not path.is_file():
        raise FileNotFoundError(f"Brand font missing: {path}")
    return path


@cache
def register_for_pango() -> str:
    """Make Archivo available to Pango (Manim text) for this process. Returns the family."""
    import manimpango  # imported lazily: slides and PDF do not need Pango

    if not manimpango.register_font(str(variable_font())):
        raise RuntimeError(f"Pango could not register {variable_font()}")
    if FAMILY not in manimpango.list_fonts():
        raise RuntimeError("Archivo is not visible to Pango after registration")
    return FAMILY


def _postscript_name(weight: int, width: float) -> str:
    return f"{FAMILY}-Wght{weight}Wdth{width:g}".replace(".", "p")


@cache
def static_instance(weight: int, width: float) -> Path:
    """A static TTF of Archivo at one weight and width, cached by source hash and axes."""
    source = variable_font()
    digest = hashlib.sha256(source.read_bytes()).hexdigest()[:12]
    name = _postscript_name(weight, width)
    target = cache_dir() / "fonts" / f"{name}-{digest}.ttf"
    if target.is_file():
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    font = TTFont(source)
    instantiateVariableFont(font, {"wght": weight, "wdth": width}, inplace=True)
    names = font["name"]
    full = f"{FAMILY} Wght{weight} Wdth{width:g}"
    for record_id, value in {
        1: FAMILY,
        2: "Regular",
        3: f"2.001;OMNI;{name}",
        4: full,
        6: name,
        16: FAMILY,
        17: f"Wght{weight} Wdth{width:g}",
    }.items():
        names.setName(value, record_id, 3, 1, 0x409)
        names.setName(value, record_id, 1, 0, 0)
    font["OS/2"].usWeightClass = weight
    tmp = target.with_suffix(".tmp")
    font.save(tmp)
    tmp.replace(target)
    return target


@cache
def reportlab_font(weight: int, width: float) -> str:
    """Register a static instance with ReportLab and return its font name."""
    name = _postscript_name(weight, width)
    pdfmetrics.registerFont(RLTTFont(name, str(static_instance(weight, width))))
    return name


def text_width(text: str, size: float, weight: int, width: float) -> float:
    """Advance width of ``text`` at ``size`` (same unit as size), without kerning."""
    return float(pdfmetrics.stringWidth(text, reportlab_font(weight, width), size))


def fits_width(lines: list[str], size: float, weight: int, width: float, max_width: float) -> bool:
    """Whether every line is at most ``max_width`` wide (a word longer than a line is not)."""
    return all(text_width(line, size, weight, width) <= max_width for line in lines)


def wrap(text: str, size: float, weight: int, width: float, max_width: float) -> list[str]:
    """Greedy word wrap. A single word longer than the line stays on its own line."""
    lines: list[str] = []
    current = ""
    for word in text.split():
        candidate = f"{current} {word}" if current else word
        if current and text_width(candidate, size, weight, width) > max_width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def wrap_balanced(text: str, size: float, weight: int, width: float, max_width: float) -> list[str]:
    """Wrap, then even out line lengths: same line count, no one-word last line.

    Searches for the narrowest measure that still fits the greedy line count, the way a
    typesetter rags a headline by hand. Used for headings and short items in every medium.
    """
    lines = wrap(text, size, weight, width, max_width)
    if len(lines) < 2:
        return lines
    lo, hi = max_width / len(lines), max_width
    best = lines
    for _ in range(16):
        mid = (lo + hi) / 2
        trial = wrap(text, size, weight, width, mid)
        if len(trial) <= len(lines):
            best, hi = trial, mid
        else:
            lo = mid
    return best


@cache
def vertical_metrics() -> tuple[float, float, float]:
    """(ascent, descent, cap height) of Archivo as fractions of the em (descent positive)."""
    font = TTFont(variable_font())
    upm = font["head"].unitsPerEm
    return (font["hhea"].ascent / upm, -font["hhea"].descent / upm, font["OS/2"].sCapHeight / upm)
