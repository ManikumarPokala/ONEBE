# Phase 2 report: Experience and design

- Period: 2026-12-10 to 2026-12-11
- Prompt: [docs/prompts/PHASE_2_DESIGN.md](../../prompts/PHASE_2_DESIGN.md)
- Goal: the complete product design before major UI is built.
- Result: **all seven deliverables done and merged, with evidence below.** Every PR passed independent review on its final commit before merge, and all eight CI checks are required and green on `main`. Cost to date: **$0**.

Per CLAUDE.md Rule 6, Phase 2 ends at **hard stop 1**: development stops here until the PO reviews and approves the brand and design pack below (tracked as B-012 in [BLOCKERS.md](../BLOCKERS.md), story E15-S06).

## Deliverables

| # | Deliverable | PR | Independent review | Evidence |
| --- | --- | --- | --- | --- |
| 1 | User research summary and provisional personas for Admin, Course Designer, Domain Reviewer and Viewer (E15-S07) | [#29](https://github.com/ManikumarPokala/ONEBE/pull/29), merged `3dbbfbe` | 3 rounds; round 3 [approve with nits](https://github.com/ManikumarPokala/ONEBE/pull/29#issuecomment-7597366661) on `be05316` | [USER_RESEARCH.md](../../research/USER_RESEARCH.md); PO questions Q-6, Q-7, Q-8 in [BLOCKERS.md](../BLOCKERS.md) |
| 2 | Full user journey map from sign-in to export, information architecture and navigation map (E16-S01, Rule 2) | [#31](https://github.com/ManikumarPokala/ONEBE/pull/31), merged `e790f1f` | 3 rounds; round 3 [approve with nits](https://github.com/ManikumarPokala/ONEBE/pull/31#issuecomment-7597627924) on `56592e2` | [UI_UX_GUIDELINES.md](../../UI_UX_GUIDELINES.md) (screens S01–S23, journeys J1–J6, gaps G1–G12, states, wording); Q-9 |
| 3 | Brand identity: logo and variations, app icon, favicon, colour palette, Archivo typography, visual language (E15-S01) | [#33](https://github.com/ManikumarPokala/ONEBE/pull/33), merged `9fb74cd` | 2 rounds + 2 merge-commit checks; final merge `dabebb7` [approved](https://github.com/ManikumarPokala/ONEBE/pull/33#issuecomment-7597854215) | [`design/brand/`](../../../design/brand/README.md), generator `build_logo.py`, `check_contrast.py` (25 pairs), `preview/brand-board.png`, Archivo OFL-1.1 |
| 4 | Design system: W3C tokens, component specs, Lucide icon guide, WCAG 2.2 AA rules, token-styled web shell (E15-S02) | [#34](https://github.com/ManikumarPokala/ONEBE/pull/34), merged `63b881b` | 3 rounds; round 3 [approve](https://github.com/ManikumarPokala/ONEBE/pull/34#issuecomment-7605897094) on `1644ef5` | [`design/tokens/tokens.json`](../../../design/tokens/tokens.json), `build.py --check` (26 contrast rules, 7 outputs), [DESIGN_SYSTEM.md](../../DESIGN_SYSTEM.md), ADR 0012 |
| 5 | Wireframes then high-fidelity designs for all v1 screens S01–S23, including loading, empty, error and success states (E15-S08) | [#37](https://github.com/ManikumarPokala/ONEBE/pull/37), merged `6e5bacd` | 2 rounds; round 1 caught a blocking tablet top-bar truncation with active `RunIndicator`; fixed and round 2 [approved](https://github.com/ManikumarPokala/ONEBE/pull/37#issuecomment-7615675803) on `3866f9c` | [WIREFRAMES.md](../../design/WIREFRAMES.md), [SCREENS.md](../../design/SCREENS.md), `apps/web/src/screens/` (160 stories, 8 new components, 312 Linux baselines); CI run [48751313806](https://github.com/ManikumarPokala/ONEBE/actions/runs/48751313806) (all 8 jobs green) |
| 6 | Video, slide and handout brand templates built from licence-checked open-source assets (E15-S04, Rule 4) | [#36](https://github.com/ManikumarPokala/ONEBE/pull/36), merged `03ce7d4` | 3 rounds; round 1 caught video text clipping and missing ADR; fixed and round 3 [approve with nits](https://github.com/ManikumarPokala/ONEBE/pull/36#issuecomment-7614311899) on `9c637ba` | `services/media/` (Manim CE + FFmpeg + python-pptx + ReportLab, 119 tests), 14 stills in [`design/templates/samples/`](../../../design/templates/README.md), Archivo TTF, ADR 0014, Q-10; CI run [48730763669](https://github.com/ManikumarPokala/ONEBE/actions/runs/48730763669) and `main` run [48743087375](https://github.com/ManikumarPokala/ONEBE/actions/runs/48743087375) |
| 7 | Component library in code with Storybook catalogue, accessibility, behaviour and visual regression tests (E15-S03, E15-S05) | [#35](https://github.com/ManikumarPokala/ONEBE/pull/35), merged `2491a73` | 3 rounds + 2 post-merge checks; round 3 [approve with nits](https://github.com/ManikumarPokala/ONEBE/pull/35#issuecomment-7614375470) on `f2d4862`, round 5 [approve](https://github.com/ManikumarPokala/ONEBE/pull/35#issuecomment-7614575151) on `7158d53` | `apps/web/src/components/`, `icons.ts` (61 Lucide icons), 5 schematic illustrations, Storybook 11 (313 stories after #37), Playwright axe (313 stories, 0 violations) + 19 behaviour tests + 312 Linux baselines, ADR 0013; `main` run [48744950359](https://github.com/ManikumarPokala/ONEBE/actions/runs/48744950359) |

## Phase 2 approval pack (Hard Stop 1)

Everything the PO needs to inspect for **brand and design approval (E15-S06)** is committed on `main`:

1. **Brand identity:** [design/brand/README.md](../../../design/brand/README.md), brand board [design/brand/preview/brand-board.png](../../../design/brand/preview/brand-board.png), palette [design/brand/palette.json](../../../design/brand/palette.json), logo SVGs, app icon and favicon under `design/brand/`.
2. **Design system and tokens:** [docs/DESIGN_SYSTEM.md](../../DESIGN_SYSTEM.md) and [design/tokens/tokens.json](../../../design/tokens/tokens.json) (`python3 design/tokens/build.py --check` enforces 26 WCAG 2.2 AA contrast rules).
3. **User research and journeys:** [docs/research/USER_RESEARCH.md](../../research/USER_RESEARCH.md) and [docs/UI_UX_GUIDELINES.md](../../UI_UX_GUIDELINES.md).
4. **Wireframes, component library and high-fidelity screens:**
   - [docs/design/WIREFRAMES.md](../../design/WIREFRAMES.md) and [docs/design/SCREENS.md](../../design/SCREENS.md) (index of all 23 v1 screens, deliberate wireframe departures, contract-gap list and open questions).
   - Interactive catalogue: run `pnpm --filter @onebe/web storybook` to inspect all **313 stories** (component library + all 160 `Screens/*` stories across roles, states and tablet widths).
   - Static screenshots: **312 Linux PNG baselines** in `apps/web/catalogue/__screenshots__/linux/`.
5. **Video, slide and handout brand templates:**
   - [design/templates/README.md](../../../design/templates/README.md) and **14 review stills** in `design/templates/samples/` (5 video frames from the real 1080p30 H.264 BT.709 MP4, 8 slides rasterised from the real 16:9 deck PDF, and page 1 of the A4 handout PDF).
   - Re-render locally with `cd services/media && uv run python -m onebe_media.samples --out /tmp/onebe-samples`.

## Architecture decisions added in Phase 2

| ADR | Decision | Status |
| --- | --- | --- |
| [0012](../../adr/0012-design-tokens-and-brand-font.md) | W3C Design Tokens (`tokens.json`) with automated AA contrast check and CSS/TS generation; self-hosted `@fontsource-variable/archivo` (OFL-1.1) | Accepted |
| [0013](../../adr/0013-component-catalogue-and-visual-regression.md) | Storybook 11 (React + Vite, MIT, telemetry off) + Playwright axe, behaviour and Linux screenshot baselines (no paid visual SaaS, no headless UI library) | Accepted |
| [0014](../../adr/0014-document-and-slide-toolchain.md) | `python-pptx` for 16:9 PPTX, ReportLab for A4 handout and 16:9 deck PDF, `fontTools` for build-time Archivo static instances, `pypdfium2` (dev only) for preview stills; copyleft deployment assumption | Accepted |

ADR 0011 was updated in this PR to document all eight required CI jobs on `main`.

## Quality gate

| Gate item | Status |
| --- | --- |
| CI green | **Yes.** All 8 CI jobs (API, Contracts, Web, End-to-end, Visual regression, Media templates, Docker Compose, Security and policy) passed on PR #37 (`3866f9c`, run [48751313806](https://github.com/ManikumarPokala/ONEBE/actions/runs/48751313806)) and on `main` after #35 (run [48744950359](https://github.com/ManikumarPokala/ONEBE/actions/runs/48744950359)). |
| Branch protection | **All 8 CI checks are now required on `main`** (strict up-to-date, PR required, enforce-admins, linear history, no force pushes), closing B-011. Verified via `gh api repos/ManikumarPokala/ONEBE/branches/main/protection/required_status_checks`. |
| Every PR independently reviewed, findings fixed and re-reviewed | **Yes, with zero process gaps.** Every Phase 2 PR (#29, #31, #33, #34, #35, #36, #37) received an explicit independent approval on its final commit prior to merge. |
| Deliverables evidenced | **Yes** (table above, plus [TRACEABILITY.md](../TRACEABILITY.md) updated for E15-S01–E15-S05, E15-S07, E15-S08 and E16-S01; E15-S06 awaits PO sign-off). |
| No open critical or high defects | **Yes.** Zero open critical or high defects. Two low defects from Phase 1 (#26, #30) remain open for Phase 3. |

## Defects

| ID / source | Severity | Summary | Status |
| --- | --- | --- | --- |
| [#26](https://github.com/ManikumarPokala/ONEBE/issues/26) | Low | Blank-string test does not cover union-typed string fields in contracts | Open, Phase 3 |
| [#30](https://github.com/ManikumarPokala/ONEBE/issues/30) | Low | Licence gate judges full-text licences by title line; comma split fails closed on some legitimate names | Open, Phase 3 |
| PR #29 round 1 | Blocking (caught before merge) | Two inaccurate statements in `USER_RESEARCH.md` | Fixed and verified before merge |
| PR #31 round 1 | Blocking (caught before merge) | Journeys relied on API operations missing from contract 0.1.1 without flagging gaps | Fixed (gaps G1–G12 documented) and verified before merge |
| PR #35 round 1 | Blocking (caught before merge) | Tooltip was not hoverable (WCAG 1.4.13) | Fixed with hover bridge + delay + behaviour test and verified before merge |
| PR #36 round 1 | Blocking (caught before merge) | Video scenes silently clipped long contract-valid text; document toolchain lacked an ADR | Fixed (`LayoutError` + safe-area check + ADR 0014) and verified before merge |
| PR #37 round 1 | Blocking (caught before merge) | Tablet top bar crushed signed-in account name when `RunIndicator` was active | Fixed (`AppShell.status`, compact tablet bar, 820 px and 768 px Playwright tests, refreshed baselines) and verified before merge |

## Risks

| Risk | Impact | Mitigation |
| --- | --- | --- |
| Brand / design rework at Hard Stop 1 (B-012) | Visual changes may require regenerating Linux baselines and template stills | Work stops at Hard Stop 1 before Phase 3/4 UI wiring begins; baselines and stills regenerate deterministically |
| Contract gaps discovered in Phase 2 (`UI_UX_GUIDELINES.md` G1–G12, `SCREENS.md` §4) | Phase 3–5 screens display fields (patch version on `CourseSummary`, step elapsed times, source titles, review rounds, cost rows) not yet in `contracts/` 0.1.1 | Documented explicitly in `UI_UX_GUIDELINES.md` and `docs/design/SCREENS.md` §4 for `contract-change` PRs in Phases 3–5 |
| Container image legal ownership (Q-10) | Media worker bundles GPL/LGPL components (FFmpeg/libx264, PyAV, Pango, Cairo, GLib); handing images to another legal entity triggers GPL/LGPL distribution obligations | Documented in `THIRD_PARTY_LICENSES.md`, ADR 0007, ADR 0014 and Q-10; default assumes single legal entity, private Artifact Registry, no distribution |
| Provisional personas (Q-8) | Personas and journeys are based on PRD + public research only | Labelled provisional in `USER_RESEARCH.md`; ready for 30-minute validation interviews once PO grants user access |
| No GCP access (B-003), Game IP commercial use (B-006), Kokoro provenance (B-007), public repo (B-002) | Carried forward from Phase 1 | Guardrails and local-first defaults continue; no GCP spend or commercial distribution |

## Cost to date

**$0.** No GCP resources exist (B-003). GitHub Actions minutes are free on this public repository. Every tool, library, font (`Archivo` OFL-1.1) and icon (`lucide-react` ISC/MIT) is free and open source, recorded in [THIRD_PARTY_LICENSES.md](../../THIRD_PARTY_LICENSES.md) and enforced by the CI licence gate and no-paid-AI check.

## Hard Stop 1 — PO approval and decisions needed

Phase 3 does **not** begin until the PO records approval for Hard Stop 1:

1. **Hard Stop 1 — Brand and design approval (B-012, E15-S06):** approve (or request changes to) the brand identity (`design/brand/`), design system and tokens (`docs/DESIGN_SYSTEM.md`), wireframes and high-fidelity screens (`docs/design/WIREFRAMES.md`, `docs/design/SCREENS.md`, Storybook), and video/slide/handout brand templates (`design/templates/samples/`).
2. **New Phase 2 PO questions** (added to [BLOCKERS.md](../BLOCKERS.md)):
   - **Q-10:** Which legal entity builds, owns and runs the GCP project and media container images (GPL/LGPL distribution assumption)?
   - **Q-11:** Keep the neutral ONEBE "Sign in with Google" button or adopt Google's branded sign-in button and mark?
3. **Existing open PO decisions** (still open in [BLOCKERS.md](../BLOCKERS.md), each with a documented default): B-001 (repo licence), B-002 (repo visibility), B-003 / Q-4 (GCP project & GPU quota), B-006 (commercial use of game IP & guardrail 3 scope), B-007 (Kokoro-82M vs Piper before Phase 5), B-008 (H.264 patent awareness), B-009 (GCP region), and Q-1–Q-3, Q-5–Q-9.

## Next

**STOP (Hard Stop 1, CLAUDE.md Rule 6).** Wait for PO approval of the Phase 2 brand and design pack (E15-S06, B-012). Once approved (and any requested design edits are merged), proceed to Phase 3 ([PHASE_3_GENERATION_CORE.md](../../prompts/PHASE_3_GENERATION_CORE.md)).
