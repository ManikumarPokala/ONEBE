# ADR 0012: Design token format, token build and the brand font package

- Status: Accepted
- Date: 2026-12-11
- Workstream: ws:experience. Affects ws:media (templates read the tokens) and ws:quality (CI checks).

## Context
Phase 2, deliverable 4 needs colour, type, spacing, radius, shadow and motion tokens in `design/` that the web app uses (E15-S02), and the video and slide templates must use the same brand values (E15-S04). The brand palette already exists in `design/brand/palette.json`, with a WCAG contrast check (#33). Three choices were open:
1. the token file format and how it becomes CSS and TypeScript;
2. how the web app gets the Archivo typeface;
3. whether the licence gate accepts the SIL Open Font Licence (OFL).

## Options

### 1. Token format and build

| | **A. W3C Design Tokens (DTCG) JSON, built by a small stdlib Python script** | B. DTCG JSON built by Style Dictionary | C. Tokens written directly as CSS custom properties |
| --- | --- | --- | --- |
| Quality / fit | One file read by the web build and by Python media code. The script also enforces our own rules: base colours match the palette, 26 contrast rules pass, the theme colour matches, and generated files are fresh | Mature, with many output formats, but our custom checks would be plugins, and it adds a Node dependency tree to the design folder | Nothing for Python to read; no contrast or palette checks |
| Licence | Our code | Apache-2.0 | n/a |
| Cost | Free | Free | Free |
| Maintainability | About 200 lines, stdlib only, with a `--check` mode in CI | A version to track; configuration plus plugins | Values drift between web and media |

### 2. Archivo for the web app

| | **A. `@fontsource-variable/archivo` from npm** | B. Copy the font files from `design/brand/fonts/` into the web app | C. Google Fonts CDN |
| --- | --- | --- | --- |
| Quality / fit | Variable weight and width axes, subset files, CSS included; pinned by the lockfile and audited with every other package | Works, but the CSS and subsetting are hand-made | A third-party request on every page load, which is a privacy concern, and it breaks offline development |
| Licence | OFL-1.1 for the package and the font (no Reserved Font Name) | OFL-1.1 | OFL-1.1 |
| Cost | Free | Free | Free |

### 3. OFL in the licence gate

| | **A. Allow OFL-1.1** | B. Allow it only per package, by name |
| --- | --- | --- |
| Fit | OFL permits commercial use, bundling and embedding in software. Its conditions are: the fonts are not sold on their own; modified fonts may not use a Reserved Font Name; the licence travels with the fonts. ONEBE meets all three: it ships fonts only inside the product and does not modify them, and Archivo has no Reserved Font Name | Stricter, but every new font package would need a code change to a security script |

## Decision
- **1A:** `design/tokens/tokens.json` in the DTCG format is the source of truth for every design value, and `design/tokens/build.py` generates the CSS and TypeScript.
  - Two deliberate extensions to the format, both recorded in the file's `$description`: typography values carry `fontStretch` (Archivo's width axis), and `layout.measure` and `layout.measure-display` are in `ch`.
  - The build fails if a base colour is missing from or differs from `palette.json`, a contrast rule fails, `apps/web/index.html`'s theme colour differs from `color.action.primary`, or a committed output is stale.
- **2A:** the web app depends on `@fontsource-variable/archivo` (pinned in `pnpm-lock.yaml`).
- **3A:** the licence gate accepts OFL. The review checklist's licence item still applies: any new font must show that it is not sold on its own, and that a modified font does not use a Reserved Font Name.

## Consequences
- Media templates (deliverable 6) read the same `tokens.json`, so a brand change is one edit, followed by `build.py`.
- CSS rules: every colour, size, weight, radius, shadow and duration in `apps/web` comes from a token. The only allowed literals are 0, 1px hairlines, percentages, `fr` and angle units in grid and gradient syntax, unitless SVG dash values, viewport units and media-query breakpoints (CSS custom properties cannot be used in media queries, so these mirror `layout.breakpoint.*`).
- Tokens that tools outside this repo would read strictly as DTCG must account for the two extensions.
