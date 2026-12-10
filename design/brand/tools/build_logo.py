#!/usr/bin/env python3
"""Generates every ONEBE logo, icon and favicon SVG from one set of geometry.

Run: python3 design/brand/tools/build_logo.py   (writes into design/brand/)
The wordmark letters are drawn on the same grid as the mark, not set from a font, so the
logo has no font licence dependency and renders identically everywhere.
"""

from __future__ import annotations

from pathlib import Path

BRAND = Path(__file__).resolve().parents[1]

INK = "#17212B"
ROUTE = "#0D6A57"
MARKER = "#F0B23A"
WHITE = "#FFFFFF"
GRID_ON_ROUTE = "#2A8370"

# --- Wordmark: cap height 40, stem 8, on an integer grid --------------------------------
LETTERS = {
    "O": (34, "M14 0H20C27.7 0 34 6.3 34 14V26C34 33.7 27.7 40 20 40H14C6.3 40 0 33.7 0 26V14"
              "C0 6.3 6.3 0 14 0ZM14 8C10.7 8 8 10.7 8 14V26C8 29.3 10.7 32 14 32H20"
              "C23.3 32 26 29.3 26 26V14C26 10.7 23.3 8 20 8Z"),
    "N": (32, "M0 0H8.6L24 25.2V0H32V40H23.4L8 14.8V40H0Z"),
    "E": (27, "M0 0H27V8H8V16H23V24H8V32H27V40H0Z"),
    "B": (30, "M0 0H17C23.6 0 28 3.9 28 10C28 13.6 26.5 16.4 23.8 18.2C27.7 19.9 30 23.3 30 28"
              "C30 35.2 25.2 40 17.6 40H0ZM8 8V16.4H16.4C18.8 16.4 20 15 20 12.2C20 9.4 18.8 8 16.4 8Z"
              "M8 23.6V32H17.2C20.2 32 22 30.4 22 27.8C22 25.2 20.2 23.6 17.2 23.6Z"),
}
TRACK = 6  # space between letters


def wordmark_paths(fill: str, x0: float = 0, y0: float = 0) -> tuple[str, float]:
    parts, x = [], x0
    for ch in "ONEBE":
        width, d = LETTERS[ch]
        parts.append(f'<path transform="translate({x:g} {y0:g})" fill="{fill}" fill-rule="evenodd" d="{d}"/>')
        x += width + TRACK
    return "\n  ".join(parts), x - TRACK - x0


# --- Mark: a single route from an origin node to a target, on a 48-unit board ------------
def mark(route: str, target: str, origin: str, x: float = 0, y: float = 0, s: float = 1) -> str:
    g = f'<g transform="translate({x:g} {y:g}) scale({s:g})">'
    g += f'<path d="M12 37V23C12 18.6 15.6 15 20 15H28" fill="none" stroke="{route}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>'
    g += f'<circle cx="12" cy="37" r="4.5" fill="{origin}"/>'
    g += f'<circle cx="36" cy="15" r="6.5" fill="none" stroke="{target}" stroke-width="4"/>'
    g += f'<circle cx="36" cy="15" r="2" fill="{target}"/>'
    return g + "</g>"


# Drawn bounds of the mark inside its 48-unit board: x, y, width, height.
MARK_BOX = (7.5, 6.5, 37.0, 35.0)


def cropped_mark(route: str, target: str, origin: str, x: float, y: float, s: float) -> str:
    """The mark scaled by its drawn bounds, so lockups align to what the eye sees."""
    bx, by, _, _ = MARK_BOX
    return mark(route, target, origin, x - bx * s, y - by * s, s)


def svg(width: float, height: float, body: str, title: str) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:g} {height:g}" '
            f'width="{width:g}" height="{height:g}" role="img" aria-labelledby="t">\n'
            f'  <title id="t">{title}</title>\n  {body}\n</svg>\n')


def write(rel: str, content: str) -> None:
    path = BRAND / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def main() -> None:
    # Wordmark alone
    for name, fill in {"ink": INK, "white": WHITE}.items():
        paths, w = wordmark_paths(fill)
        write(f"logo/onebe-wordmark-{name}.svg", svg(w, 40, paths, "ONEBE"))

    # Mark alone (48x48 board, no background)
    for name, (r, t, o) in {
        "full": (ROUTE, MARKER, ROUTE),
        "ink": (INK, INK, INK),
        "white": (WHITE, MARKER, WHITE),
        "white-mono": (WHITE, WHITE, WHITE),
    }.items():
        write(f"logo/onebe-mark-{name}.svg", svg(48, 48, mark(r, t, o), "ONEBE mark"))

    # Horizontal lockup: mark scaled to cap height x 1.4, gap 14
    variants = {
        "full": (ROUTE, MARKER, ROUTE, INK),
        "ink": (INK, INK, INK, INK),
        "white": (WHITE, MARKER, WHITE, WHITE),
        "white-mono": (WHITE, WHITE, WHITE, WHITE),
    }
    for name, (r, t, o, word) in variants.items():
        # Mark height 48: origin node sits on the baseline, target rises 8 above cap height.
        s = 48 / MARK_BOX[3]
        mark_w = MARK_BOX[2] * s
        paths, w = wordmark_paths(word, x0=mark_w + 16, y0=8)
        body = cropped_mark(r, t, o, 0, 0, s) + "\n  " + paths
        write(f"logo/onebe-lockup-horizontal-{name}.svg", svg(mark_w + 16 + w, 48, body, "ONEBE"))

    # Stacked lockup
    for name, (r, t, o, word) in variants.items():
        s = 64 / MARK_BOX[3]
        paths, w = wordmark_paths(word, x0=0, y0=64 + 18)
        body = cropped_mark(r, t, o, (w - MARK_BOX[2] * s) / 2, 0, s) + "\n  " + paths
        write(f"logo/onebe-lockup-stacked-{name}.svg", svg(w, 64 + 18 + 40, body, "ONEBE"))

    # App icon: route-green board with a faint 4x4 grid, white route, amber target
    grid = "".join(
        f'<path d="M{p} 160V864M160 {p}H864" stroke="{GRID_ON_ROUTE}" stroke-width="6"/>'
        for p in (336, 512, 688)
    )
    # Centre the mark's drawn bounds (not its 48-unit board) on the icon.
    s = 16
    cx, cy = MARK_BOX[0] + MARK_BOX[2] / 2, MARK_BOX[1] + MARK_BOX[3] / 2
    glyph = mark(WHITE, MARKER, WHITE, 512 - cx * s, 512 - cy * s, s)
    icon = f'<rect width="1024" height="1024" rx="224" fill="{ROUTE}"/>{grid}{glyph}'
    write("app-icon/onebe-app-icon.svg", svg(1024, 1024, icon, "ONEBE"))
    # Full-bleed square for platforms that mask the corners themselves (iOS fills transparency
    # with black, so the Apple touch icon must not have transparent corners).
    square = f'<rect width="1024" height="1024" fill="{ROUTE}"/>{grid}{glyph}'
    write("app-icon/onebe-app-icon-square.svg", svg(1024, 1024, square, "ONEBE"))

    # Favicon: the reduced mark on a 16-unit pixel grid. The 2-unit route stroke is centred on
    # whole-pixel lines (x=5, y=5), so its straight runs cover exactly two pixel columns or rows
    # at 16 px. At this size the target ring's hole fills with blended colour, so the target is a
    # solid disc; its left and right edges fall on pixel boundaries.
    fav = (f'<rect width="16" height="16" rx="3.5" fill="{ROUTE}"/>'
           f'<path d="M5 12V7.5C5 6.1 6.1 5 7.5 5H9.5" fill="none" stroke="{WHITE}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
           f'<circle cx="5" cy="12" r="2" fill="{WHITE}"/>'
           f'<circle cx="11.5" cy="5" r="2.5" fill="{MARKER}"/>')
    write("favicon/favicon.svg", svg(16, 16, fav, "ONEBE"))


if __name__ == "__main__":
    main()
