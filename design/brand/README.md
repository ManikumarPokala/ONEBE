# ONEBE brand

Status: **proposed, awaiting PO approval** (Phase 2, hard stop 1). Preview: [preview/brand-board.png](preview/brand-board.png).

## Concept: the coaching tactics board

ONEBE turns a coach's knowledge into courses. The identity borrows from the board a coach draws on: a quiet gridded surface, a route from where a player starts to the target they should reach, and plain labels.

- **The mark is that route.** It has an origin node, one turn and a target ring. It stands for the learner's path from the first lesson to mastery.
- **The board is the background.** Screens sit on a pale board colour, and a faint grid appears where structure helps (diagrams, empty canvases, the brand board). It is not wallpaper on every page.
- **Labels are plain.** The product speaks the way a coach annotates a board: short, specific and in sentence case.

ONEBE uses no game logos, characters, maps, art, screenshots or trade dress anywhere in the brand ([GAME_IP_POLICY.md](../../docs/research/GAME_IP_POLICY.md), guardrail 1). Game names may appear only as plain descriptive text.

## Logo

Generated from one set of geometry by [tools/build_logo.py](tools/build_logo.py). Edit the script, never the SVGs by hand.

| File | Use |
| --- | --- |
| `logo/onebe-lockup-horizontal-full.svg` | Default: app header, documents, slides on white or board |
| `logo/onebe-lockup-horizontal-white.svg` | Reversed: white with the amber target, on route green or ink |
| `logo/onebe-lockup-horizontal-white-mono.svg` | Single-colour white on dark (one-colour print, etching) |
| `logo/onebe-lockup-horizontal-ink.svg` | Single-colour ink (one-colour print, embossing) |
| `logo/onebe-lockup-stacked-*.svg` | Square spaces: title slides, video end cards, social avatars |
| `logo/onebe-mark-*.svg` | The mark alone, where the name already appears nearby |
| `logo/onebe-wordmark-ink.svg`, `-white.svg` | The name alone, for very narrow spaces |
| `app-icon/onebe-app-icon.svg`, `app-icon/png/` | Installed app and PWA manifest (512, 192), with rounded corners |
| `app-icon/onebe-app-icon-square.svg`, `app-icon/png/apple-touch-icon-180.png` | Full-bleed square for platforms that round the corners themselves (iOS fills transparent corners with black) |
| `favicon/favicon.svg`, `favicon/favicon.ico`, `favicon/png/` | Browser tab |

**The wordmark is drawn, not typeset.** The letters are built on the mark's grid (stem 8, cap height 40). The logo therefore has no font dependency and renders the same everywhere.

**Clear space.** Keep space equal to the target ring's outer diameter (17 of the mark's 35 drawn units, so about half the mark's height) on every side of a lockup. Nothing else goes inside it.

**Minimum size.** The limit is the target ring: once the mark is shorter than 24 px, the ring's centre fills in. Each minimum below is the total height of the artwork at which its mark is 24 px tall.

| Asset | Mark share of artwork height | On screen | In print |
| --- | --- | --- | --- |
| Horizontal lockup | all of it (48 of 48 units) | 24 px tall | 7 mm tall |
| Stacked lockup | about half (64 of 122 units) | 46 px tall | 14 mm tall |
| Mark alone (`onebe-mark-*.svg`) | 35 of 48 units (the asset is the mark's 48-unit board) | 33 px | 10 mm |

When the drawn mark would be shorter than 24 px, use the favicon instead. It is a reduced mark drawn on a 16-pixel grid with a solid target disc, because the ring's centre fills in with blended colour at that size.

**Do not:**
- recolour the logo outside its four variants (full colour; white, which is reversed with the amber target; white-mono; ink), or put the full-colour version on route green or ink;
- set the name in a typeface instead of using the wordmark files;
- stretch, rotate, outline, add shadows or gradients, or rearrange the mark and wordmark;
- place the logo on game art, screenshots or busy images;
- combine the logo with a game's logo or name in a way that suggests partnership.

## Colour

Source of truth: [palette.json](palette.json). [tools/check_contrast.py](tools/check_contrast.py) checks every listed pair against its WCAG 2.2 minimum and fails below it.

| Name | Hex | Role |
| --- | --- | --- |
| Ink | `#17212B` | Primary text, the wordmark, dark surfaces |
| Muted | `#4D5B66` | Secondary text, captions, input borders |
| Board | `#F2F5F4` | App background |
| Surface | `#FFFFFF` | Panels, sheets, inputs |
| Grid | `#D3DCD9` | Grid lines, decorative dividers (non-essential) |
| Route | `#0D6A57` | Primary colour: primary actions, links, the route in the mark |
| Route dark | `#094F41` | Hover and pressed |
| Route tint | `#E1F0EC` | Selected rows, active navigation |
| Marker | `#F0B23A` | The target, diagram highlights. Graphics only |
| Teal | `#0F7F7A` | Diagram side A |
| Ember | `#B8461B` | Diagram side B |
| Danger | `#B3261E` | Errors, destructive actions |
| Success | `#1E7A3C` | Success, passed checks |
| Info | `#1F5EA8` | Informational notices |
| Warning text | `#875400` | Warning text and icons |
| Message tints | `#FBEFD6` warning, `#FBE9E7` danger, `#E5F2E9` success, `#E6EEF8` info | Backgrounds for messages, each paired only with its own text colour (all 4.5:1 and up, checked) |

Key contrast results (from `check_contrast.py --markdown`):

| Pair | Ratio | Note |
| --- | --- | --- |
| Ink on surface | 16.29:1 | Body text |
| Muted on surface / board | 6.99:1 / 6.37:1 | Secondary text |
| Route on surface / board | 6.53:1 / 5.95:1 | Links |
| White on route / route dark | 6.53:1 / 9.52:1 | Primary button |
| Ink on marker | 8.64:1 | Label on a highlight |
| Marker on route | 3.46:1 | The target on the icon (non-text) |
| Teal / ember on surface | 4.84:1 / 5.34:1 | Diagram marks (non-text) |

Rules:
- **Marker amber is never text on a light background** (1.89:1 on white). In diagrams on light surfaces, it carries an ink centre or label. The logo is exempt: logotypes are excepted in WCAG 1.4.3, and the mark's colours are essential to the brand (the 1.4.11 exception).
- **Teal and ember are 1.1:1 against each other.** Never rely on colour alone to tell the two sides apart: side A uses circles and side B triangles, and every route has a label.
- **Grid is decorative.** Input borders and dividers that carry meaning use muted (6.99:1 on white).
- **No gradients.** Flat colour only. Gradients are reserved for nothing.

## Typography

**Archivo** (Omnibus-Type), SIL Open Font License 1.1, variable with width (62–125) and weight (100–900) axes. One family does everything. Headings use the width axis for a broad, confident shape that echoes the wordmark, and reading text stays at normal width.

| Style | Size / line height | Weight | Width | Use |
| --- | --- | --- | --- | --- |
| Display | 40 / 48 | 700 | 112 | Video title cards, empty-state headlines |
| Heading 1 | 32 / 40 | 700 | 106 | Page titles |
| Heading 2 | 24 / 32 | 650 | 106 | Section titles, lesson titles |
| Heading 3 | 18 / 26 | 650 | 100 | Panel and card titles |
| Body | 16 / 24 | 400 | 100 | Reading text, form fields |
| Small | 14 / 20 | 450 | 100 | Metadata, helper text |
| Caption | 12 / 16 | 500 | 100 | Diagram labels, timestamps |

- Sentence case everywhere. No all-caps labels, no letter-spaced eyebrows.
- Reading line length is 45–75 characters.
- Numbers in tables use `font-variant-numeric: tabular-nums`.
- Fonts: [fonts/archivo/](fonts/archivo/) holds the Latin variable files and the OFL text for design tools. The web app loads the same font from `@fontsource-variable/archivo`. Inter and Orbitron are avoided on purpose, because GG Life's own site uses them and ONEBE should not look like a copy of it.

## Visual language

- **Schematic diagrams, original only.** Zones are plain rounded shapes, cover is a grey block, and routes are rounded strokes that start at a node and end at a target ring. Solid lines show the primary route, dotted lines the alternatives. Layouts are generic or fictional, never traced from a game map ([GAME_IP_POLICY.md](../../docs/research/GAME_IP_POLICY.md), guardrail 3).
- **Sides differ by shape and colour.** Side A uses teal circles and side B ember triangles. Hatching marks contested or target areas.
- **Icons.** [Lucide](https://lucide.dev) at 2 px stroke on a 24 px grid, matched to Archivo's stroke weight. React Icons only where Lucide has nothing suitable, at the same size and stroke. No emoji.
- **Shape.** Radius 4 px on inputs and chips, 6 px on panels and buttons, and the full pill only for status badges. One border colour, and shadows only on overlays (menus, dialogs).
- **Motion.** Short and purposeful: a route draws from origin to target (about 400 ms) when a diagram first appears, and nothing loops. It respects `prefers-reduced-motion`.
- **No avatars, presenters or stock imagery** (CLAUDE.md). Video uses diagrams, text and narration.

## Open points for the PO

These are not defects, and they come up at the brand approval (hard stop 1):
- **No trademark search has been done** on the name ONEBE or the route-and-target mark. Route and waypoint marks are common in navigation icons, so a clearance search is advisable before external use.
- **Amber on near-black** echoes the yellow-on-black look of one battle-royale franchise. The route-green background is proposed as the main dark presentation (app icon, video end cards), with ink as the secondary one.

## Regenerating

```sh
python3 design/brand/tools/build_logo.py          # SVG logos, app icon, favicon
node design/brand/tools/export_png.mjs            # PNGs and preview/brand-board.png (needs pnpm install and Playwright Chromium)
python3 design/brand/tools/make_ico.py            # favicon.ico from the PNGs
python3 design/brand/tools/check_contrast.py      # WCAG check of palette.json
```

CI regenerates the SVGs and fails if they differ from the committed files, so the SVGs are never edited by hand. The visual-language rules for components live in `docs/DESIGN_SYSTEM.md` (Phase 2, deliverable 4).
