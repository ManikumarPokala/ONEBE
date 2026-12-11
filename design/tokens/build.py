#!/usr/bin/env python3
"""Builds ONEBE design tokens into CSS custom properties and a TypeScript module.

    python3 design/tokens/build.py            # writes design/tokens/dist/ and the web app copies
    python3 design/tokens/build.py --check    # fails if a committed output is stale or a rule fails

dist/ is a git-ignored build output for other consumers, so --check covers only the committed
web copies and assets.

Source: design/tokens/tokens.json (W3C Design Tokens format). Base colours must match
design/brand/palette.json, and every semantic text colour must meet WCAG 2.2 AA on the
backgrounds it is meant for (CONTRAST_RULES). Every base colour must exist in the palette, and the
web app's theme-color meta tag must equal color.action.primary. Standard library only.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "tokens.json"
PALETTE = HERE.parent / "brand" / "palette.json"
DIST = HERE / "dist"
ROOT = HERE.parents[1]
BRAND = HERE.parent / "brand"
# Generated or copied into the web app, so it builds from apps/web alone (its Docker context).
WEB_OUTPUTS = {"tokens.css": ROOT / "apps/web/src/styles/tokens.css",
               "tokens.ts": ROOT / "apps/web/src/design/tokens.ts"}
WEB_ASSETS = {
    BRAND / "favicon/favicon.svg": ROOT / "apps/web/public/favicon.svg",
    BRAND / "favicon/favicon.ico": ROOT / "apps/web/public/favicon.ico",
    BRAND / "app-icon/png/apple-touch-icon-180.png": ROOT / "apps/web/public/apple-touch-icon.png",
    BRAND / "logo/onebe-lockup-horizontal-full.svg": ROOT / "apps/web/src/assets/onebe-lockup.svg",
    BRAND / "logo/onebe-mark-full.svg": ROOT / "apps/web/src/assets/onebe-mark.svg",
}
REF = re.compile(r"^\{([^}]+)\}$")
INDEX_HTML = ROOT / "apps/web/index.html"
THEME_COLOR = re.compile(r'<meta name="theme-color" content="(#[0-9A-Fa-f]{6})"')

# (text token, background token, minimum ratio). Text needs 4.5:1, non-text marks 3:1.
CONTRAST_RULES: list[tuple[str, str, float]] = [
    *[("color.text.default", bg, 4.5) for bg in ("color.bg.app", "color.bg.surface", "color.bg.selected")],
    *[("color.text.muted", bg, 4.5) for bg in ("color.bg.app", "color.bg.surface")],
    *[("color.text.link", bg, 4.5) for bg in ("color.bg.app", "color.bg.surface", "color.bg.selected")],
    ("color.text.inverse", "color.bg.inverse", 4.5),
    ("color.action.on-primary", "color.action.primary", 4.5),
    ("color.action.on-primary", "color.action.primary-hover", 4.5),
    ("color.action.on-primary", "color.action.danger", 4.5),
    *[(f"color.text.{s}", f"color.bg.{s}", 4.5) for s in ("danger", "success", "info", "warning")],
    *[(f"color.text.{s}", "color.bg.surface", 4.5) for s in ("danger", "success", "info", "warning")],
    ("color.text.default", "color.bg.warning", 4.5),
    ("color.border.default", "color.bg.surface", 3.0),
    ("color.border.focus", "color.bg.app", 3.0),
    ("color.border.focus", "color.bg.surface", 3.0),
    ("color.diagram.side-a", "color.diagram.board", 3.0),
    ("color.diagram.side-b", "color.diagram.board", 3.0),
]


def flatten(node: dict[str, Any], prefix: str = "") -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for key, value in node.items():
        if key.startswith("$"):
            continue
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict) and "$value" in value:
            out[path] = value
        elif isinstance(value, dict):
            out.update(flatten(value, path))
    return out


def resolve(tokens: dict[str, dict[str, Any]], value: Any, seen: tuple[str, ...] = ()) -> Any:
    if isinstance(value, str) and (match := REF.match(value)):
        name = match.group(1)
        if name in seen:
            sys.exit(f"Circular token reference: {' -> '.join((*seen, name))}")
        if name not in tokens:
            sys.exit(f"Unknown token reference {{{name}}}")
        return resolve(tokens, tokens[name]["$value"], (*seen, name))
    if isinstance(value, dict):
        return {k: resolve(tokens, v, seen) for k, v in value.items()}
    if isinstance(value, list):
        return [resolve(tokens, v, seen) for v in value]
    return value


def luminance(hex_colour: str) -> float:
    channels = [int(hex_colour.lstrip("#")[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(a: str, b: str) -> float:
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def css_value(token_type: str, value: Any) -> str:
    if token_type == "fontFamily":
        return ", ".join(f'"{f}"' if " " in f else f for f in value)
    if token_type == "cubicBezier":
        return f"cubic-bezier({', '.join(str(v) for v in value)})"
    if token_type == "shadow":
        return ", ".join(
            f"{s['offsetX']} {s['offsetY']} {s['blur']} {s['spread']} {s['color']}" for s in value
        )
    return str(value)


def build() -> tuple[dict[str, str], list[str]]:
    raw = json.loads(SOURCE.read_text(encoding="utf-8"))
    tokens = flatten(raw)
    resolved = {name: resolve(tokens, spec["$value"]) for name, spec in tokens.items()}
    problems: list[str] = []

    palette = json.loads(PALETTE.read_text(encoding="utf-8"))["colours"]
    for name, spec in palette.items():
        if resolved.get(f"base.{name}", "").upper() != spec["hex"].upper():
            problems.append(f"base.{name} differs from palette.json ({spec['hex']})")
    for name in tokens:
        if name.startswith("base.") and name.removeprefix("base.") not in palette:
            problems.append(f"{name} is not a brand colour in palette.json")

    # The browser theme colour in index.html cannot read CSS variables, so check it here.
    theme = THEME_COLOR.search(INDEX_HTML.read_text(encoding="utf-8"))
    if not theme or theme.group(1).upper() != resolved["color.action.primary"].upper():
        problems.append("apps/web/index.html theme-color must equal color.action.primary")

    for fg, bg, minimum in CONTRAST_RULES:
        ratio = contrast(resolved[fg], resolved[bg])
        if ratio < minimum:
            problems.append(f"{fg} on {bg}: {ratio:.2f}:1, needs {minimum}:1")

    css = ["/* Generated by design/tokens/build.py from tokens.json. Do not edit. */", ":root {"]
    styles: list[str] = []
    for name, spec in tokens.items():
        value, kind = resolved[name], spec["$type"]
        var = "--onebe-" + name.replace(".", "-")
        if kind == "typography":
            style = name.removeprefix("font.style.")
            for prop, key in (("font-size", "fontSize"), ("line-height", "lineHeight"),
                              ("font-weight", "fontWeight"), ("font-stretch", "fontStretch")):
                css.append(f"  {var}-{prop}: {value[key]};")
            styles.append(
                f".onebe-text-{style} {{ font-family: var(--onebe-font-family-brand);"
                f" font-size: var({var}-font-size); line-height: var({var}-line-height);"
                f" font-weight: var({var}-font-weight); font-stretch: var({var}-font-stretch); }}"
            )
        else:
            css.append(f"  {var}: {css_value(kind, value)};")
    css.append("}")
    css += ["", *styles, ""]

    nested: dict[str, Any] = {}
    for name, value in resolved.items():
        cursor = nested
        *parents, leaf = name.split(".")
        for part in parents:
            cursor = cursor.setdefault(part, {})
        cursor[leaf] = value
    ts = (
        "// Generated by design/tokens/build.py from tokens.json. Do not edit.\n"
        f"export const tokens = {json.dumps(nested, indent=2)} as const;\n\n"
        "export type Tokens = typeof tokens;\n"
    )
    return {"tokens.css": "\n".join(css), "tokens.ts": ts}, problems


def main() -> int:
    outputs, problems = build()
    files = {WEB_OUTPUTS[name]: text.encode() for name, text in outputs.items()}
    files |= {target: source.read_bytes() for source, target in WEB_ASSETS.items()}
    if "--check" not in sys.argv:
        files |= {DIST / name: text.encode() for name, text in outputs.items()}
    if "--check" in sys.argv:
        for path, data in files.items():
            if not path.exists() or path.read_bytes() != data:
                problems.append(f"{path.relative_to(ROOT)} is stale: run python3 design/tokens/build.py")
    else:
        for path, data in files.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
    if problems:
        print("Design tokens FAILED:\n" + "\n".join(f"  {p}" for p in problems))
        return 1
    print(f"Design tokens OK: {len(CONTRAST_RULES)} contrast rules pass, {len(files)} outputs up to date.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
