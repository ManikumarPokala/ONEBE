# ONEBE design system

- Owner: ws:experience. Story: E15-S02 (tokens, component specs, Lucide usage guide and WCAG 2.2 AA rules). The component library in code is E15-S03, and icon and illustration usage in the product is E15-S05. Decisions: [ADR 0012](adr/0012-design-tokens-and-brand-font.md).
- Status: **proposed with the brand, awaiting PO approval** (Phase 2, hard stop 1).
- Brand and the reasoning behind it: [design/brand/README.md](../design/brand/README.md). Structure, flow and wording: [UI_UX_GUIDELINES.md](UI_UX_GUIDELINES.md).

## 1. Tokens

**Source of truth:** [design/tokens/tokens.json](../design/tokens/tokens.json), in the W3C Design Tokens format, with two recorded extensions: `fontStretch` in typography, and `ch` for `layout.measure` and `layout.measure-display` (ADR 0012). Every colour, size, weight, radius, shadow and duration in the web app's CSS comes from it. The only allowed literals are 0, 1px hairlines, percentages, `fr` and angle units in grid and gradient syntax, unitless SVG dash values (paths use `pathLength="1"`), viewport units and media-query breakpoints. CSS custom properties cannot be used in media queries, so breakpoints mirror `layout.breakpoint.*`. Any other hard-coded value is a review finding.

`python3 design/tokens/build.py` generates:

| Output | Used by |
| --- | --- |
| `design/tokens/dist/tokens.css` and `apps/web/src/styles/tokens.css` | Web app: CSS custom properties `--onebe-*` and `.onebe-text-*` type classes |
| `design/tokens/dist/tokens.ts` and `apps/web/src/design/tokens.ts` | TypeScript (charts, canvas, tests) |
| `apps/web/public/favicon.*`, `apple-touch-icon.png`, `apps/web/src/assets/onebe-*.svg` | Copied from `design/brand/` so the web app builds from `apps/web` alone |

The video, slide and handout templates (`services/media`, deliverable 6) read `tokens.json` directly from Python (`onebe_media/theme.py`); a test fails if a brand hex value is hard-coded anywhere else in that package.

The build fails, and CI runs it with `--check`, when:
- a generated or copied file is stale;
- a base colour differs from `design/brand/palette.json`, or a `base.*` token is not in the palette;
- the theme colour in `apps/web/index.html` differs from `color.action.primary`;
- any of the 26 contrast rules fails: semantic text on its intended backgrounds at 4.5:1, borders, focus ring and diagram marks at 3:1.

### Token groups

| Group | Tokens | Notes |
| --- | --- | --- |
| `base.*` | The 19 brand colours (15 core colours and 4 message tints) | Never used directly in components. Use the semantic tokens |
| `color.text.*` | default, muted, inverse, link, danger, success, info, warning | |
| `color.bg.*` | app, surface, inverse, selected, danger, success, info, warning | Tinted backgrounds pair only with their own text colour |
| `color.border.*` | default (muted, 3:1 and up), subtle (grid, decorative only), focus | Inputs use `default`; dividers use `subtle` |
| `color.action.*` | primary, primary-hover, on-primary, danger | |
| `color.diagram.*` | side-a, side-b, target, grid, board | Always paired with shape or label |
| `font.style.*` | display, heading-1/2/3, body, small, caption | Size, line height, weight and width per style |
| `font.weight.*` | regular 400, semibold 600 | Labels, buttons and table headers use semibold |
| `opacity.disabled` | 0.7 | Disabled and pending controls |
| `space.*` | 0, 2, 4, 8, 12, 16, 20, 24, 32, 40, 48, 64, 80 px | 4-pixel rhythm. 2 is for hairline adjustments only |
| `radius.*` | sm 4 (inputs, chips), md 6 (panels, buttons), pill (status badges only) | |
| `shadow.overlay` | Menus, dialogs, toasts | Nothing else has a shadow |
| `motion.*` | fast 120 ms, base 200 ms, route 400 ms; one standard easing | |
| `icon.*` | sm 16, md 20, lg 24; stroke 2 | |
| `layout.*` | breakpoints (compact 480, tablet 768, desktop 1024, wide 1440), nav width 240, content max 1280, measure 72ch, display measure 30ch, control height 40, minimum target 24, top bar height 64, form width 360, panel width 440, illustration max 560, board grid 40, logo heights (lockup 28, large lockup 40, mark 33) | |
| `z.*` | nav 10, overlay 100, toast 200 | |

## 2. Layout

- **App shell:**
  - a 64-pixel top bar: the horizontal lockup (home link; the mark replaces it below 480 px), **New course** for designers, and the account menu. Its content shares the page's width and padding, so the logo lines up with the page;
  - a left global nav, 240 px wide from desktop up, collapsing to a menu button below 1024 px;
  - content up to 1280 px wide.
  - See UI_UX_GUIDELINES §2.
- **Responsive targets:** desktop first, fully usable on tablet (768 px and up), as PRD §10 requires. Phone is not a v1 target, but the screens built so far reflow without horizontal scrolling down to 320 px (checked at 1440, 768, 375 and 320 px), and later screens keep sign-in, review comments and downloads usable on a phone.
- **Alignment:** content is left-aligned. Only empty states and the not-found panel are centred.
- **Reading width:** lesson text, comments and source excerpts stop at 72 characters (`layout.measure`).
- **Density:** tables and lists use 12 px vertical cell padding, and controls are 40 px tall. Wizard steps and review pages get more space (24–32 px between groups).

## 3. Components

Each component lists its anatomy, variants and states. Every interactive component has hover, focus-visible, active, disabled and (where relevant) loading and error states. The component library (Phase 2, deliverable 7, E15-S03) is to document each one with these states in a visual catalogue, with visual regression tests.

| Component | Anatomy and variants | States and rules |
| --- | --- | --- |
| **Button** | Primary (route), secondary (outlined), danger (for destructive confirms only), quiet (text). Optional leading icon at 20 px. Height 40, radius md, label weight 600 | Disabled at 70% opacity (`opacity.disabled`) with `cursor: not-allowed`. While pending it is also disabled, sets `aria-busy="true"` and shows `cursor: progress`, and its label says what is happening ("Signing in…"). The label says what happens ("Start generation", not "Submit") and keeps the same verb in the toast that follows. At most one primary button per view |
| **Icon button** | 40 × 40 target, 20 px icon | Always has an `aria-label` and a tooltip with the same words |
| **Text field, select, text area** | Label above (weight 600), optional hint below in muted, error text below in danger with an icon | Border muted (3:1 and up). Focus: 3 px focus ring. Error: danger border plus message, linked by `aria-describedby`. Required fields are marked "(required)" in the label, never by colour or an asterisk alone |
| **Checkbox, radio, switch** | 20 px control inside a 24 px target, label to the right | Switches only for settings that apply immediately |
| **Status badge** | Pill, small text weight 600, tinted background | One colour per course status, always with its text (for example "In review"). Never colour alone |
| **Alert** (inline) | Icon, message, optional action. Info, success, warning, danger | Errors explain what happened and how to fix it, with no apology. `role="alert"` only for errors that appear after an action |
| **Toast** | Overlay shadow, bottom right, auto-dismiss after 6 s unless it has an action | Confirms an action with the action's verb ("Course approved"). Pauses on hover and focus |
| **Dialog** | Title, body, actions (primary on the right) | Focus trapped, Esc closes, focus returns to the trigger. Destructive dialogs name the thing being destroyed |
| **Table** | Header row on subtle background, 12 px cell padding, tabular numbers | Sortable columns use `aria-sort`. Empty, loading (skeleton rows) and error states |
| **Tabs** | Underline style, route colour for the active tab | Arrow-key navigation (WAI-ARIA tabs pattern) |
| **Breadcrumb** | Course › section › item, muted separators | The last item is the current page (`aria-current="page"`) |
| **Global and course nav** | Icon 20 px plus label. Active item: route tint background and route text | A disabled section stays visible with a reason in a tooltip and helper text (UI_UX_GUIDELINES §2.2) |
| **Empty state** | Short headline, one sentence on what to do, one primary action | Says what to do next ("Create your first course"), not just that the list is empty |
| **Skeleton** | Grid-coloured blocks in the shape of the coming content | Used after 300 ms of waiting. A spinner only inside buttons |
| **Progress (generation run)** | Steps with status icons and elapsed time. The route motif links completed steps | Live region announces step changes politely. Failure shows **Resume** (retry failed steps only) |
| **Diagram canvas** | Board background, grid, zones, routes, markers (design/brand visual language) | Text alternative for every diagram (`role="img"` plus a description). Sides differ by shape |

## 4. Icons

- **Library:** [Lucide](https://lucide.dev) (`lucide-react`, ISC). [React Icons](https://react-icons.github.io/react-icons/) only where Lucide has nothing suitable, from an MIT or Apache set, drawn at the same 24 grid and 2 px stroke.
- **Sizes:** 16 inline with small text, 20 in buttons and navigation (the default), 24 in empty states. Stroke width is 2 at every size.
- **Colour:** icons inherit `currentColor`. They are never the only carrier of meaning: an icon next to text is `aria-hidden="true"`, and an icon alone has an accessible name.
- **No emoji, no placeholder icons,** and no game icons or symbols (GAME_IP_POLICY guardrail 1).

One icon per meaning across the product:

| Meaning | Lucide icon |
| --- | --- |
| Courses | `book-open` |
| New course | `plus` |
| Review | `clipboard-check` |
| Assets | `image` |
| History | `history` |
| Settings | `settings` |
| Sign in / sign out | `log-in` / `log-out` |
| Home (not-found page) | `house` |
| Generate, regenerate | `sparkles` is **not** used (generic AI look). Use `play` / `refresh-cw` |
| Lesson | `file-text` |
| Assessment | `list-checks` |
| Video | `clapperboard` |
| Narration | `audio-lines` |
| Diagram | `route` |
| Source, citation | `link` |
| Unverified claim | `circle-help` |
| Error | `circle-alert` |
| Success | `circle-check` |
| Warning | `triangle-alert` |
| Info | `info` |
| Export, download | `download` |
| Edit | `pencil` |
| Delete | `trash-2` |
| Version history | `git-compare` |

## 5. Accessibility rules (WCAG 2.2 AA)

These rules apply to every screen and are checked in review and by automated tests.

1. **Contrast:** text 4.5:1, large text and non-text marks 3:1. Enforced for the token pairs by `design/tokens/build.py`, and on rendered pages by axe in the end-to-end tests.
2. **Never colour alone** (1.4.1): status badges carry text, diagram sides differ by shape, and errors have an icon and words.
3. **Keyboard:** everything works with a keyboard alone, in a logical order. No keyboard traps except in open dialogs, where Esc closes.
4. **Focus visible and not obscured** (2.4.7, 2.4.11): a 3-pixel focus ring in route dark, offset 2 px. The sticky top bar never covers the focused element: `scroll-padding-top` on the root is the top bar height plus 16 px (`styles.css`).
5. **Target size** (2.5.8): 24 × 24 px minimum; controls are 40 px.
6. **Names, roles, values:** native elements first. Every input has a visible label, every icon-only control an accessible name, and custom widgets follow the WAI-ARIA Authoring Practices.
7. **Errors** (3.3.1, 3.3.3): messages say what is wrong and how to fix it, are linked to the field, and are announced. Inputs are not cleared on error.
8. **Redundant entry and authentication** (3.3.7, 3.3.8): inputs a person already gave are not asked for again in the same flow (the wizard keeps them when going back), and sign-in is Google's, with no cognitive test.
9. **Dragging** (2.5.7): any drag interaction (reordering lessons, editing diagrams) has a button alternative.
10. **Motion:** only the route draw on first view and state transitions. All of it is turned off under `prefers-reduced-motion`.
11. **Content:** the page language is `en-IN`, headings form an outline, and video has subtitles from narration timings (PRD §6) plus a transcript.
12. **Reflow and zoom:** usable at 200% zoom and at 320 CSS px width for reading screens.

**Testing:**
- axe-core in every end-to-end journey;
- keyboard-only walkthroughs of journeys J1–J6 in the phase QA reports;
- screen-reader spot checks (VoiceOver on macOS, NVDA on Windows) before release.

## 6. Writing in the interface

See UI_UX_GUIDELINES.md for the full wording rules.
- Sentence case everywhere, with no all-caps labels.
- Name things the way users do: "Course Designer", not `designer`.
- A button says exactly what it does, and the confirmation uses the same verb.
- Errors are specific, never apologetic.
