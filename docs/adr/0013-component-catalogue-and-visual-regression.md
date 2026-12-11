# ADR 0013: Component catalogue and visual regression

- Status: Accepted
- Date: 2026-12-11
- Workstream: ws:experience. Affects ws:quality (CI gates) and ws:platform (CI).
- Story: E15-S03 (component library with a visual catalogue and visual regression tests), E15-S05 (icon and illustration usage).

## Context
`docs/DESIGN_SYSTEM.md` section 3 specifies the components, with their variants and states. E15-S03 asks for them in code, with a visual catalogue and visual regression tests. The catalogue has to run on the web app's stack (React 19, Vite 8, TypeScript 6; ADR 0002 and 0011), be free for commercial use (CLAUDE.md Rules 4 and 5) and work offline in CI. The screenshots must be stable enough to gate CI: the same pixels on every run of the same platform.

## Options: the catalogue

| | **A. Storybook 11 (React + Vite builder)** | B. Ladle | C. Histoire / home-made gallery page |
| --- | --- | --- | --- |
| Fit with the stack | `@storybook/react-vite` 11.0.4 declares peers `vite ^6.3 \|\| ^7 \|\| ^8`, `react ^18 \|\| ^19` and `typescript ^5.9 \|\| ^6 \|\| ^7` (npm registry, checked 2026-12-11), so it supports Vite 8, React 19 and TypeScript 6 | Vite-based and fast, but its Vite 8 and React 19 support was not checked further once Storybook met every requirement | Histoire targets Vue first. A gallery page would need its own routing, isolation and story index |
| Story format | CSF, the de facto standard; `index.json` lists every story with its tags, which the tests read | CSF subset | Custom |
| Licence | MIT, including the transitive esbuild and oxc packages and the wasm runtime packages; tslib is 0BSD | MIT | MIT / own code |
| Cost | Free. Telemetry is turned off in `.storybook/main.ts` | Free | Free |
| Maintainability | Large community, regular releases. More dependencies than Ladle (80 more lockfile entries, 375 to 455, including platform-specific binaries; all dev-only) | Fewer dependencies, smaller community | Everything is ours to maintain |

## Options: visual regression and accessibility checks

| | **A. Playwright screenshots and axe against the static catalogue build** | B. Storybook test runner or Vitest browser mode with addons | C. Hosted visual testing (Chromatic, Percy) |
| --- | --- | --- | --- |
| Fit | Playwright and `@axe-core/playwright` are already dev dependencies (the e2e suite). The tests read `storybook-static/index.json`, so a new story gets an axe check and a screenshot without new test code | Needs extra packages and addons; overlaps with what Playwright already does | Paid beyond small free tiers; sends screenshots to a third party |
| Licence | Apache-2.0 (Playwright), MPL-2.0 (axe-core, unmodified) | MIT | Proprietary service |
| Cost | Free | Free | Paid tiers: excluded by Rule 5 |

## Decision
**Storybook 11.0.4** with the React + Vite builder (`storybook`, `@storybook/react-vite`, both MIT, pinned exactly), no addons, telemetry off. **Playwright** runs three suites over the static build (`apps/web/playwright.catalogue.config.ts`), in Chromium:
- `catalogue/a11y.spec.ts`: axe with the WCAG 2.0/2.1/2.2 A and AA tags on every story. Zero violations is the gate.
- `catalogue/visual.spec.ts`: one screenshot per story.
- `catalogue/behaviour.spec.ts`: keyboard and pointer behaviour that jsdom cannot show. Dialog and navigation drawer: initial focus, Tab trapped in both directions, Esc closes, focus returns to the trigger. Tooltip: stays while the pointer moves from the control onto it, Esc dismisses it, and it keeps 8 px from the viewport edges. Tabs: arrow keys skip a disabled tab and wrap, Home and End jump. Toast: pauses on hover and focus (with a fake clock); keyboard dismissal moves focus to the next toast and then back to the trigger, while mouse dismissal leaves focus alone so the next toast still closes on its timer. Icon button: a pending Sign out stays focusable. Top bar: 64 px tall, no sideways scrolling and the account name visible at 1440, 768, 375 and 320 px, with and without a primary action.

**Story tags drive the tests.** `hover` hovers the first control, `focus` gives it keyboard focus (a key press, then focus, so `:focus-visible` matches), `overlay` and `tablet` capture the whole viewport (820 px wide for `tablet`), `vw-<width>` (for example `vw-320`) sets that viewport width and captures it whole, and `no-visual` skips the screenshot for live demos with timers. Other stories are cropped to what they drew plus a 16 px margin, measured over the full page (not only the 800 px viewport), so tall stories, tooltips and focus rings are included.

**Stable pixels.** 1280 × 800 viewport at device scale 1, light colour scheme, reduced motion, animations disabled and the caret hidden. Each test waits until Storybook reports the story finished (including play functions), then loads the bundled Archivo font from `@fontsource-variable/archivo` and fails if it is not available, so a system font can never stand in.

**Baselines per platform.** Snapshots go to `apps/web/catalogue/__screenshots__/<platform>/`. Only `linux/` is committed, because CI runs on `ubuntu-24.04` and fonts render differently on macOS. `.gitignore` keeps every other platform folder out of git. Local runs can write elsewhere with `CATALOGUE_SNAPSHOT_DIR`.

**CI.** The job "Visual regression (catalogue screenshots and axe)" in `ci.yml` builds the catalogue, runs axe, then the behaviour suite, then compares screenshots. Playwright writes a missing baseline and passes that test, so a following step fails the job when `git status` shows new files under `__screenshots__/linux/`. On failure the job uploads `catalogue-baselines-linux` (the baseline folder, including any new files) and `catalogue-report` (diffs and traces). The manual workflow `visual-baselines.yml` (`workflow_dispatch`) regenerates every Linux baseline from scratch and uploads it as an artifact. Neither workflow commits: a person reviews the images and commits them, so a baseline change is always a reviewed diff.

**Components need no headless UI library.** Native elements cover the hard parts: `<dialog>` with `showModal()` for the dialog and the navigation drawer (top layer, inert background), with a small hook for initial focus, the Tab trap, Esc and focus return; native `<select>`, radios and checkboxes; a `role="switch"` checkbox. The tooltip is small own code: hover and keyboard focus, Esc dismisses, hoverable (a hover bridge over the gap and a 120 ms close delay), and near the viewport edge it flips side or moves sideways to keep 8 px from the edge. The close delay and the gap come from `tokens.ts` (motion.duration.fast, space.8). This keeps the dependency count at the two Storybook packages.

**Tokens.** Component CSS uses only `--onebe-*` custom properties. The only literals are those ADR 0012 allows (0, 1px hairlines, percentages, `fr`, angles, viewport units and media-query breakpoints).

## Consequences
- Every new story is checked by axe and gets a screenshot. A component change that moves pixels fails CI until the new baseline is reviewed and committed.
- **The first CI run fails by design**: no Linux baselines exist yet, because they cannot be produced on the macOS development machine (no Docker available there either). Run the "Visual baselines" workflow, or take the `catalogue-baselines-linux` artifact from the failed job, review the images, and commit them into `apps/web/catalogue/__screenshots__/linux/`.
- Upgrading Playwright or Chromium can shift anti-aliasing. Regenerate the baselines in the same PR as the upgrade.
- Storybook adds 80 lockfile entries, all dev-only. They are MIT except tslib 2.9.1 (0BSD). The wasm runtime packages that come with oxc (@emnapi/core, @emnapi/runtime, @emnapi/wasi-threads, @napi-rs/wasm-runtime, @tybys/wasm-util, @oxc-resolver/binding-wasm32-wasi) are MIT. The licence gate covers them on every run; none ships in the app bundle.
- The jsdom unit tests use a minimal `showModal` stand-in (jsdom has no modal dialogs). Real browser behaviour of the dialog and drawer is covered by `catalogue/behaviour.spec.ts`.
