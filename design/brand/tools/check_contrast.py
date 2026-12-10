#!/usr/bin/env python3
"""Checks every colour pair in design/brand/palette.json against its WCAG 2.2 minimum.

    python3 design/brand/tools/check_contrast.py          # prints a table, fails below minimum
    python3 design/brand/tools/check_contrast.py --markdown
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

PALETTE = Path(__file__).resolve().parents[1] / "palette.json"


def luminance(hex_colour: str) -> float:
    channels = [int(hex_colour.lstrip("#")[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(a: str, b: str) -> float:
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def main() -> int:
    data = json.loads(PALETTE.read_text(encoding="utf-8"))
    colours = {name: spec["hex"] for name, spec in data["colours"].items()}
    markdown = "--markdown" in sys.argv
    failures = 0
    if markdown:
        print("| Foreground | Background | Ratio | Minimum | Use |\n| --- | --- | --- | --- | --- |")
    for pair in data["pairs"]:
        ratio = contrast(colours[pair["fg"]], colours[pair["bg"]])
        ok = ratio >= pair["min"]
        failures += not ok
        if markdown:
            print(f"| {pair['fg']} | {pair['bg']} | {ratio:.2f}:1 | {pair['min']}:1 | {pair['use']} |")
        else:
            mark = "ok  " if ok else "FAIL"
            print(f"{mark} {pair['fg']:>12} on {pair['bg']:<11} {ratio:5.2f}:1 (min {pair['min']}) {pair['use']}")
    if failures:
        print(f"{failures} pair(s) below their minimum", file=sys.stderr)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
