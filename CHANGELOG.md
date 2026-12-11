# Changelog

All notable changes to ONEBE are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Releases follow [Semantic Versioning](https://semver.org/).

Every scope change needs PO approval, recorded under the release where it lands (PRD header).

## [Unreleased]

### Added
- Phase 2 report (`docs/delivery/sprints/PHASE_2_REPORT.md`) and traceability evidence for Phase 2 stories (E15-S01–E15-S05, E15-S07, E15-S08, E16-S01). Branch protection on `main` now requires all eight CI jobs including Visual regression and Media templates (resolving B-011; ADR 0011 updated). Recorded Hard Stop 1 (B-012, PO brand and design approval) and PO question Q-11 in `docs/delivery/BLOCKERS.md`.
- High-fidelity screen designs and wireframes (Phase 2, deliverable 5; E15-S08): wireframes for every v1 screen and state (`docs/design/WIREFRAMES.md`), plus presentational screens S01–S23 in `apps/web/src/screens/` with contract-shaped types and sample data, 160 catalogue stories under "Screens" covering loading, empty, error and success states, role variants and tablet layouts, each inside the app shell with the right navigation. New components: page header, panel, save status, run indicator, meter, step indicator, key value list and board schematic. Screen stories get full-height visual snapshots (tag `screen`). Index, departures and open questions in `docs/design/SCREENS.md`.
- Component library (Phase 2, deliverable 7; E15-S03, E15-S05): React components in `apps/web/src/components/` for every row of DESIGN_SYSTEM.md section 3 except the diagram canvas, a typed Lucide icon map, five original empty-state illustrations, and a Storybook 11 catalogue (129 stories). CI job "Visual regression" runs axe on every story, a Playwright behaviour suite over the catalogue (dialog and drawer focus, hoverable tooltip, tabs keys, toast pause and focus) and compares one screenshot per story with committed Linux baselines; the manual "Visual baselines" workflow regenerates them (ADR 0013). Sign-in, home and not-found now use the components; home gets the app shell with the top bar and side navigation, and its heading is now "Courses". The top bar keeps 64 px and fits 320 px with long role lists (ellipsis, icon buttons below 768 px, full account in the Menu drawer). Empty-state illustrations fill their panel up to `layout.illustration-max` (about 390 px wide in the 440 px panel), the size DESIGN_SYSTEM.md documents; a 240 px token tried during review was removed because no design or brand rule set that size. New tokens: `motion.duration.spinner` (800 ms), `layout.textarea-min-height` (96 px) and `layout.catalogue-tile-min` (240 px, catalogue only).
- Video and slide brand templates (Phase 2, deliverable 6), awaiting PO approval with the brand.
  - `services/media` (uv, Python 3.12): Manim CE scene templates for the title card, learning objectives, schematic tactics board, key points and end card. Each scene has one animation, the route draw, timed from the motion tokens.
  - FFmpeg CLI assembly to 1920×1080, 30 fps, H.264 (yuv420p, BT.709), AAC, with two-pass EBU R128 loudness normalisation when narration is given, and WebVTT from segment timings.
  - Slide decks with six slide types, produced as a python-pptx 16:9 PPTX and a 16:9 PDF (drawn by ReportLab from the PPTX geometry, Archivo embedded, no speaker notes), and a ReportLab A4 handout with Archivo embedded.
  - Render telemetry per scene and per video (wall and CPU seconds), a determinism test (frame hashes) and a samples CLI.
  - Every template fits its text or raises: type steps down a ladder, video text stays out of the subtitle band, and tests cover each template at its limits. The tested limits, and the gap with the contract's `bullet_points` maximum, are in `services/media/README.md`.
  - Video end card on route green with the reversed lockup; one diagram key for video, slides and handout, which fits boards with all eight entries and draws retreat, throwable and line of sight with distinct patterns and end markers; BT.709 colour tags on the MP4; escaped WebVTT cue text.
  - ADR 0014 (document and slide toolchain). Licence exceptions for free-text metadata are pinned to the reviewed version.
  - The official Archivo variable TTF (OFL-1.1, unmodified), with its source and sha256 recorded.
  - Stills and a description in `design/templates/`.
  - CI job "Media templates". The licence, vulnerability and no-paid-AI scans now cover `services/media/uv.lock`.
- Design tokens (`design/tokens/tokens.json`, W3C format) with a generator that checks 26 contrast rules and publishes CSS and TypeScript into the web app and also checks the palette and the theme colour; ADR 0012 (token format, font package, OFL); `docs/DESIGN_SYSTEM.md` (tokens, layout, component specs, Lucide guide, WCAG 2.2 AA rules). The web app now uses the brand: Archivo, favicon, logo, and token-based sign-in, shell and not-found pages.
- Brand identity proposal (Phase 2, deliverable 3), awaiting PO approval: logo, mark and lockups generated from one geometry script, app icon, a pixel-grid favicon (SVG, PNG, ICO), palette with an automated WCAG contrast check, Archivo (OFL-1.1) typography, visual-language rules for schematic diagrams, and a brand board preview (`design/brand/`).
- Phase 1 report (`docs/delivery/sprints/PHASE_1_REPORT.md`) and the traceability Evidence column for Phase 1 stories. `contracts/pyproject.toml` version aligned with the contract (0.1.1).
- Journey map, information architecture and navigation model (`docs/UI_UX_GUIDELINES.md`, E16-S01): 23 screen IDs with routes, roles and APIs; way in, next step and way back for every screen; journeys J1–J6; screen-state, error-recovery, interaction and wording rules.
- User research summary and provisional personas (`docs/research/USER_RESEARCH.md`, E15-S07), based on the PRD and public research only; PO questions Q-6 (Viewer export access), Q-7 (self-approval) and Q-8 (access to users for research).
- Skeleton (Phase 1, deliverable 5):
  - `apps/api`: FastAPI health and readiness, dev sign-in (local and test only; off unless configured), server-side sessions rotated at sign-in, CSRF, a role guard on every route checked against the contract's roles, problem-details errors for every failure.
  - `apps/web`: React sign-in, one authenticated page, sign-out, not-found page.
  - Docker Compose with PostgreSQL 16.
  - CI gates: lint, types, unit, integration, contract, end-to-end with axe, Compose, gitleaks, OSV-Scanner, pip-audit, pnpm audit, licence gate (compound licence expressions), no-paid-AI check (every text file), tests for both policy scripts, zizmor.
  - ADR 0011.
- Contracts: `/ready` and `/api/v1/auth/dev-login` documented, and logout declares 403 (CSRF). Public operations are marked `x-onebe-public`.
- Research: `docs/research/GG_LIFE.md` (public pages only, robots.txt respected) and `docs/research/GAME_IP_POLICY.md` (KRAFTON, Garena, Riot) with ONEBE guardrails; blocker B-006 (commercial use of game IP) and PO question Q-5 (VALORANT). The guardrail 3 map-layout checks were added to the acceptance criteria of E04-S01, E10-S01, E10-S02 and E11-S01.
- Architecture ADRs 0001–0009 (frameworks, data, workflow engine, model serving, model candidates, renderer and subtitles, auth, cost model), `docs/ARCHITECTURE.md`, `docs/MODEL_EVALUATION.md`, `docs/THIRD_PARTY_LICENSES.md`; blockers B-007 to B-010.
- Contracts v0.1.0: JSON Schemas (2020-12) for the seven inputs, course plan, course, lesson, assessment item, storyboard scene and QA report; OpenAPI 3.1 draft; valid/invalid examples and validation tests; ADR 0010 (contract conventions).
- Requirements traceability (`docs/delivery/TRACEABILITY.md`): PRD sections → 20 epics → 102 stories with acceptance criteria; epic issues #2–#21 and `scripts/sync_epic_issues.py`.
- PO baseline: PRD v1.0 (2026-12-10), CLAUDE.md operating rules, master prompt and phase prompts.
- Repository foundation: README, `.gitignore`, `.editorconfig`, `.env.example`, PR and issue templates, review checklist, blockers log, this changelog.
