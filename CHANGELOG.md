# Changelog

All notable changes to ONEBE are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Releases follow [Semantic Versioning](https://semver.org/).

Every scope change needs PO approval, recorded under the release where it lands (PRD header).

## [Unreleased]

### Added
- User research summary and provisional personas (`docs/research/USER_RESEARCH.md`, E15-S07), based on the PRD and public research only; PO questions Q-6 (Viewer export access), Q-7 (self-approval) and Q-8 (access to users for research).
- Research: `docs/research/GG_LIFE.md` (public pages only, robots.txt respected) and `docs/research/GAME_IP_POLICY.md` (KRAFTON, Garena, Riot) with ONEBE guardrails; blocker B-006 (commercial use of game IP) and PO question Q-5 (VALORANT). The guardrail 3 map-layout checks were added to the acceptance criteria of E04-S01, E10-S01, E10-S02 and E11-S01.
- Architecture ADRs 0001–0009 (frameworks, data, workflow engine, model serving, model candidates, renderer and subtitles, auth, cost model), `docs/ARCHITECTURE.md`, `docs/MODEL_EVALUATION.md`, `docs/THIRD_PARTY_LICENSES.md`; blockers B-007 to B-010.
- Contracts v0.1.0: JSON Schemas (2020-12) for the seven inputs, course plan, course, lesson, assessment item, storyboard scene and QA report; OpenAPI 3.1 draft; valid/invalid examples and validation tests; ADR 0010 (contract conventions).
- Requirements traceability (`docs/delivery/TRACEABILITY.md`): PRD sections → 20 epics → 102 stories with acceptance criteria; epic issues #2–#21 and `scripts/sync_epic_issues.py`.
- PO baseline: PRD v1.0 (2026-12-10), CLAUDE.md operating rules, master prompt and phase prompts.
- Repository foundation: README, `.gitignore`, `.editorconfig`, `.env.example`, PR and issue templates, review checklist, blockers log, this changelog.
