# ONEBE design system

- Owner: ws:experience. Story: E15-S02 (tokens, component specs, Lucide usage guide and WCAG 2.2 AA rules). The component library in code is E15-S03, and icon and illustration usage in the product is E15-S05. Decisions: [ADR 0012](adr/0012-design-tokens-and-brand-font.md).
- Status: **approved by PO on 2026-12-11** (Phase 2, hard stop 1, `B-012` / `E15-S06`).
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
| `motion.*` | fast 120 ms, base 200 ms, route 400 ms, spinner 800 ms (one turn of the pending spinner); one standard easing | fast is also the tooltip's close delay |
| `icon.*` | sm 16, md 20, lg 24; stroke 2 | |
| `layout.*` | breakpoints (compact 480, tablet 768, desktop 1024, wide 1440), nav width 240, content max 1280, measure 72ch, display measure 30ch, control height 40, minimum target 24, top bar height 64, form width 360, panel width 440, illustration max 560 (empty-state and not-found illustrations fill their panel up to this), text-area minimum height 96, catalogue tile minimum 240 (Storybook icon tiles only), board grid 40, logo heights (lockup 28, large lockup 40, mark 33) | |
| `z.*` | nav 10, overlay 100, toast 200 | |

## 2. Layout

- **App shell:**
  - a 64-pixel top bar that never grows or scrolls sideways: the horizontal lockup (home link; the mark replaces it below 480 px), **New course** for designers, the account (name and roles, each on one line and cut with an ellipsis when long), and **Sign out**. Below 768 px New course and Sign out become icon buttons whose tooltip and accessible name keep the same words; below 480 px the roles give way and Menu shows only its icon (the word stays its accessible name and its tooltip), so the name stays visible. The Menu drawer ends with the full name, every role and Sign out, so nothing is lost on a phone;
  - a left global nav, 240 px wide from desktop up, collapsing to a menu button below 1024 px;
  - content up to 1280 px wide.
  - See UI_UX_GUIDELINES §2.
- **Responsive targets:** desktop first, fully usable on tablet (768 px and up), as PRD §10 requires. Phone is not a v1 target, but the screens built so far reflow without horizontal scrolling down to 320 px (checked at 1440, 768, 375 and 320 px), and later screens keep sign-in, review comments and downloads usable on a phone.
- **Alignment:** content is left-aligned. Only empty states and the not-found panel are centred.
- **Reading width:** lesson text, comments and source excerpts stop at 72 characters (`layout.measure`).
- **Density:** tables and lists use 12 px vertical cell padding, and controls are 40 px tall. Wizard steps and review pages get more space (24–32 px between groups).

## 3. Components

Each component lists its anatomy, variants and states. Every interactive component has hover, focus-visible, active, disabled and (where relevant) loading and error states.

**In code:** `apps/web/src/components/` (React and TypeScript, plain CSS on the `--onebe-*` tokens; import from `components/index.ts`). **Catalogue:** Storybook 11 (`pnpm --filter @onebe/web storybook`, then http://localhost:6006) shows every component with its variants and states: default, hover and focus-visible (forced in the screenshot tests), disabled, pending or loading, error and empty. CI runs axe on every story (zero violations) and compares one screenshot per story with the committed Linux baselines ([ADR 0013](adr/0013-component-catalogue-and-visual-regression.md)). The last column links each component to its source and its catalogue entry (story ids are `<group>-<name>--<story>`, for example `actions-button--primary`).

| Component | Anatomy and variants | States and rules | Code; catalogue |
| --- | --- | --- | --- |
| **Button** | Primary (route), secondary (outlined), danger (for destructive confirms only), quiet (text). Optional leading icon at 20 px. Height 40, radius md, label weight 600 | Disabled at 70% opacity. While pending it shows a spinner and `cursor: progress`, ignores clicks and does not resubmit, but stays focusable (`aria-disabled` and `aria-busy`, not `disabled`), so keyboard users keep their place. The label says what happens ("Start generation", not "Submit") and keeps the same verb in the toast that follows. At most one primary button per view | [Button.tsx](../apps/web/src/components/Button/Button.tsx), [LinkButton.tsx](../apps/web/src/components/Button/LinkButton.tsx); Actions/Button |
| **Icon button** | 40 × 40 target, 20 px icon. Quiet, secondary (outlined) and primary (route; only where a primary button collapses to an icon, such as New course in a narrow top bar) | Pending follows the Button rule: a spinner replaces the icon, clicks are ignored, and it stays focusable (`aria-disabled` and `aria-busy`, not `disabled`). Always has an `aria-label` and a tooltip with the same words. The tooltip shows on hover and keyboard focus. WCAG 1.4.13: it stays while the pointer moves from the control onto it (a hover bridge covers the gap and hiding waits 120 ms), stays until pointer or focus leaves, and Esc dismisses it. Near a viewport edge it flips to the other side, or moves sideways to keep 8 px (space.8) from the edge, so it is never clipped. It repeats the accessible name, so it is hidden from assistive tech. Covered in a real browser by `catalogue/behaviour.spec.ts` | [IconButton.tsx](../apps/web/src/components/IconButton/IconButton.tsx), [Tooltip.tsx](../apps/web/src/components/IconButton/Tooltip.tsx); Actions/Icon button |
| **Text field, select, text area** | Label above (weight 600), optional hint below in muted, error text below in danger with an icon | Border muted (3:1 and up). Focus: 3 px focus ring. Error: danger border plus message, linked by `aria-describedby`. Required fields are marked "(required)" in the label, never by colour or an asterisk alone | [TextField.tsx](../apps/web/src/components/Field/TextField.tsx), [Select.tsx](../apps/web/src/components/Field/Select.tsx), [TextArea.tsx](../apps/web/src/components/Field/TextArea.tsx); Forms/Text field, select, text area |
| **Checkbox, radio, switch** | 20 px control inside a 24 px target, label to the right | Switches only for settings that apply immediately | [Checkbox.tsx](../apps/web/src/components/Choice/Checkbox.tsx), [RadioGroup.tsx](../apps/web/src/components/Choice/RadioGroup.tsx), [Switch.tsx](../apps/web/src/components/Choice/Switch.tsx); Forms/Checkbox, radio, switch |
| **Status badge** | Pill, small text weight 600, tinted background | One colour per course status, always with its text (for example "In review"). Never colour alone. Draft: neutral board; Planning: info; Generating: route tint; In review: outlined; Changes requested: warning; Approved: success; Exported: ink; Failed: danger. A small ring marks open work and a dot settled states. Every pair is a contrast-checked token pair | [StatusBadge.tsx](../apps/web/src/components/StatusBadge/StatusBadge.tsx), statuses in [courseStatus.ts](../apps/web/src/components/StatusBadge/courseStatus.ts); Feedback/Status badge |
| **Alert** (inline) | Icon, message, optional action. Info, success, warning, danger | Errors explain what happened and how to fix it, with no apology. `role="alert"` only for errors that appear after an action | [Alert.tsx](../apps/web/src/components/Alert/Alert.tsx); Feedback/Alert |
| **Toast** | Overlay shadow, bottom right, auto-dismiss after 6 s unless it has an action | Confirms an action with the action's verb ("Course approved"). Pauses on hover and focus | [ToastProvider.tsx](../apps/web/src/components/Toast/ToastProvider.tsx), [useToast.ts](../apps/web/src/components/Toast/useToast.ts); Feedback/Toast |
| **Dialog** | Title, body, actions (primary on the right) | Focus trapped, Esc closes, focus returns to the trigger. Destructive dialogs name the thing being destroyed | [Dialog.tsx](../apps/web/src/components/Dialog/Dialog.tsx); Feedback/Dialog |
| **Table** | Header row on subtle background, 12 px cell padding, tabular numbers | Sortable columns use `aria-sort`. Empty, loading (skeleton rows) and error states | [Table.tsx](../apps/web/src/components/Table/Table.tsx); Data/Table |
| **Tabs** | Underline style, route colour for the active tab | Arrow-key navigation (WAI-ARIA tabs pattern) | [Tabs.tsx](../apps/web/src/components/Tabs/Tabs.tsx); Navigation/Tabs |
| **Breadcrumb** | Course › section › item, muted separators | The last item is the current page (`aria-current="page"`) | [Breadcrumb.tsx](../apps/web/src/components/Breadcrumb/Breadcrumb.tsx); Navigation/Breadcrumb |
| **Global and course nav** | Icon 20 px plus label. Active item: route tint background and route text | A disabled section stays visible with its reason as helper text under the label (UI_UX_GUIDELINES §2.2). The reason is always visible rather than in a tooltip, so keyboard and touch users see it too. A disabled item is `role="link"` with `aria-disabled="true"`, out of the Tab order, with the reason linked by `aria-describedby`; ids come from `useId`, so the side nav and the drawer never share one. Below 1024 px the same navigation opens in a **Menu** drawer (a modal `<dialog>`; Esc closes it) | [AppShell.tsx](../apps/web/src/components/AppShell/AppShell.tsx), [NavList.tsx](../apps/web/src/components/AppShell/NavList.tsx); Layout/App shell and navigation |
| **Empty state** | Short headline, one sentence on what to do, one primary action | Says what to do next ("Create your first course"), not just that the list is empty | [EmptyState.tsx](../apps/web/src/components/EmptyState/EmptyState.tsx), [illustrations.tsx](../apps/web/src/components/EmptyState/illustrations.tsx); Feedback/Empty state |
| **Skeleton** | Grid-coloured blocks in the shape of the coming content | Used after 300 ms of waiting. A spinner only inside buttons | [Skeleton.tsx](../apps/web/src/components/Skeleton/Skeleton.tsx), [useDelayedFlag.ts](../apps/web/src/components/Skeleton/useDelayedFlag.ts); Feedback/Skeleton |
| **Progress (generation run)** | Steps with status icons and elapsed time. The route motif links completed steps | Live region announces step changes politely. Failure shows **Resume** (retry failed steps only). `failureNote` replaces the default failure text while Resume does not exist (gap G3) | [RunProgress.tsx](../apps/web/src/components/Progress/RunProgress.tsx); Feedback/Progress (generation run) |
| **Diagram canvas** | Board background, grid, zones, routes, markers (design/brand visual language) | Text alternative for every diagram (`role="img"` plus a description). Sides differ by shape | Editing canvas not built yet (diagram work, Phase 5). The read-only preview is **Board schematic** below |
| **Page header** | Breadcrumb, the page's only h1 with an optional status badge, one meta line, quiet aside (save state) and actions on the right, hairline below | Secondary actions first, the one primary last. Wraps under the title on narrow screens | [PageHeader.tsx](../apps/web/src/components/PageHeader/PageHeader.tsx); Layout/Page header |
| **Panel** | Surface with a hairline border, h2 or h3 title, optional description and actions. Tones: default, next (route rule on the left, for the next step), flush (no body padding, for row lists) | A `section` labelled by its title | [Panel.tsx](../apps/web/src/components/Panel/Panel.tsx); Layout/Panel |
| **Save status** | Icon and short text: saving, saved, couldn't save | `role="status"`; the error state has **Retry** and keeps the edit | [SaveStatus.tsx](../apps/web/src/components/SaveStatus/SaveStatus.tsx); Feedback/Save status |
| **Run indicator** | Top-bar link (via `AppShell.status`) with the running icon, what is running and where it is | Shown only while a run is active; opens its monitor (S05). Below 1024 px the status word is visually hidden (kept in the accessible name) and Sign out collapses to its labelled icon button so the account name stays legible down to 768 px; below 480 px only the icon shows visually | [RunIndicator.tsx](../apps/web/src/components/RunIndicator/RunIndicator.tsx); Navigation/Run indicator |
| **Meter** | Label, the numbers as text, percentage, a thin bar | The bar is decorative: the text carries the value (never colour alone) | [Meter.tsx](../apps/web/src/components/Meter/Meter.tsx); Data/Meter |
| **Step indicator** | Numbered steps on the route line; done, current (outlined marker) and to come | An ordered list in a `nav`; done steps are buttons, the current step has `aria-current="step"` | [StepIndicator.tsx](../apps/web/src/components/StepIndicator/StepIndicator.tsx); Navigation/Step indicator |
| **Key value list** | Term and value in rows (telemetry) or stacked (answers, inputs); optional tabular numbers | A `dl` | [KeyValueList.tsx](../apps/web/src/components/KeyValueList/KeyValueList.tsx); Data/Key value list |
| **Board schematic** | A `tactical_map` scene spec drawn on the 16:9 board: grid, zones by style (hatch for danger), ally circle, enemy triangle, objective ring, item square, routes by style, labels | `role="img"` with the map's title and a description. Original schematic only, never a game map | [BoardSchematic.tsx](../apps/web/src/components/BoardSchematic/BoardSchematic.tsx); Data/Board schematic |

## 4. Icons

**In code:** screens import icons from [`apps/web/src/components/icons.ts`](../apps/web/src/components/icons.ts), a typed map from meaning to Lucide icon (`icons.review`, `icons.delete`), never from `lucide-react` directly. The `Icon` component draws them at the token sizes with a 2 px stroke and `aria-hidden="true"`. The catalogue shows the whole map (Foundations/Icons).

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
| Plan (course outline, inferences) | `list-tree` |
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
| Course overview | `panels-top-left` |
| Curriculum | `layout-list` |
| Preview | `eye` |
| Add (objective, lesson, item) | `plus` |
| Slide deck | `presentation` |
| Handout (PDF) | `printer` |
| Subtitles | `captions` |
| Export manifest | `file-braces` |
| Users / invite user | `users` / `user-plus` |
| Audit log | `scroll-text` |
| Game pack | `package` |
| Models | `cpu` |
| Cost | `coins` |
| Read-only | `lock` |
| External link (licence, docs) | `external-link` |

Interface controls (also in the icon map):

| Meaning | Lucide icon |
| --- | --- |
| Open the navigation menu / close | `menu` / `x` |
| Expand (select) | `chevron-down` |
| Checked (checkbox) | `check` |
| Sortable / ascending / descending | `arrow-up-down` / `arrow-up` / `arrow-down` |
| Run step waiting / running / skipped | `circle-dashed` / `circle-dot` / `circle-minus` (done and failed use Success and Error) |
| Elapsed time | `timer` |
| Resume a failed run | `rotate-cw` |
| Search | `search` |
| Move up / move down (reorder without dragging, SC 2.5.7) | `move-up` / `move-down` |
| More actions | `ellipsis` |
| Previous / next (lesson, step) | `chevron-left` / `chevron-right` |
| Back to a previous screen | `arrow-left` |

### Empty-state illustrations (E15-S05)

Five original illustrations in [`illustrations.tsx`](../apps/web/src/components/EmptyState/illustrations.tsx), drawn in the brand's visual language: the gridded board, a route from an origin node to the target ring, dotted lines for routes not yet taken, dashed zones and a cover block. They use only tokens (route, marker, ink, muted, grid, board), contain no game imagery, and are decorative (`aria-hidden`): the empty state's words carry the meaning.

| Name | Shows | Used for |
| --- | --- | --- |
| `courses` | A planned route, dotted, towards an empty target | No courses yet (S02) |
| `review` | A finished route with every waypoint checked | Nothing to review (S19) |
| `assets` | Two empty zones, a cover block and a planned route | No assets yet (S11) |
| `history` | An empty timeline of waypoints | No runs yet (S15) |
| `results` | Two routes that stop short of the target | No matches for a search or filter |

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
