# Phase 1 report: Foundation

- Period: 2026-12-10 to 2026-12-11
- Prompt: [docs/prompts/PHASE_1_FOUNDATION.md](../../prompts/PHASE_1_FOUNDATION.md)
- Goal: a decided architecture and a working, empty skeleton. No product features.
- Result: **all six deliverables done, with evidence below.** Each merged through a PR after at least one independent review. CI is green on the skeleton. Cost to date: **$0**.

Per CLAUDE.md Rule 6, Phase 2 starts without waiting for the PO. The PO decisions listed at the end are still needed, and none of them blocks Phase 2.

## Deliverables

| # | Deliverable | PR | Independent review | Evidence |
| --- | --- | --- | --- | --- |
| 1 | Repo foundation: README, .gitignore, .env.example, PR and issue templates, review checklist, blockers log, CHANGELOG. Licence decision raised with the PO | [#1](https://github.com/ManikumarPokala/ONEBE/pull/1), merged 6c69cff | 3 rounds. The final fix commit (ca34db9) was merged **before** its re-review, so it was reviewed retroactively: [approve with nits](https://github.com/ManikumarPokala/ONEBE/pull/1#issuecomment-7590251038) | Files on `main`. Licence question in B-001 and issue [#23](https://github.com/ManikumarPokala/ONEBE/issues/23) |
| 2 | Requirements traceability: every PRD section mapped to 20 epics and 102 stories with acceptance criteria. One GitHub issue per epic with `ws:*` and `phase:*` labels | [#22](https://github.com/ManikumarPokala/ONEBE/pull/22), merged b6af09b | 4 rounds. The final fix commit (b53512a) was merged **before** its re-review, so it was reviewed retroactively: [approve with nits](https://github.com/ManikumarPokala/ONEBE/pull/22#issuecomment-7590251868) | [TRACEABILITY.md](../TRACEABILITY.md); epic issues #2–#21. `scripts/sync_epic_issues.py --dry-run` reports all 20 epics in sync |
| 3 | Architecture ADRs, each comparing at least two options on quality, licence, cost and maintainability. Model licences verified from official sources | [#25](https://github.com/ManikumarPokala/ONEBE/pull/25), merged b89ecbb | 3 rounds, approve with nits. The one-line nit fix (04fbcab) was merged before its re-review; reviewed retroactively (see quality gate) | ADRs 0001–0009, [ARCHITECTURE.md](../../ARCHITECTURE.md), [MODEL_EVALUATION.md](../../MODEL_EVALUATION.md), [THIRD_PARTY_LICENSES.md](../../THIRD_PARTY_LICENSES.md) |
| 4 | Contracts: JSON Schemas for the 7 inputs, course plan, course, lesson, assessment item, storyboard scene and QA report, plus an OpenAPI 3.1 draft | [#24](https://github.com/ManikumarPokala/ONEBE/pull/24), merged e768286 | 5 rounds, approved. The final commit (dc15d98, merging main with a CHANGELOG conflict fix) was merged before its re-review; reviewed retroactively | `contracts/` 0.1.0 with ADR 0010; 88 tests (valid and invalid examples, `$ref` resolution, OpenAPI conventions) |
| 5 | Skeleton: monorepo, health check, one authenticated blank page, Docker Compose, CI with lint, type-check, tests, secret scan and dependency scan | [#28](https://github.com/ManikumarPokala/ONEBE/pull/28), merged 784edd3 | 3 rounds; round 3 approved the merged commit 11dcf8e. Round 1 found that dev sign-in was on by default (blocking); fixed and verified | CI run [48623496098](https://github.com/ManikumarPokala/ONEBE/actions/runs/48623496098): API, Contracts, Web, End-to-end (Playwright + axe), Docker Compose, Security. All green. ADR 0011 |
| 6 | Research: GG Life (public pages only, facts vs assumptions) and game IP policies for KRAFTON, Garena and Riot | [#27](https://github.com/ManikumarPokala/ONEBE/pull/27), merged d29ad2d | 3 rounds, approve with nits. The one-line nit fix (842b0ef) was merged before its re-review; reviewed retroactively | [GG_LIFE.md](../../research/GG_LIFE.md), [GAME_IP_POLICY.md](../../research/GAME_IP_POLICY.md); B-006, Q-5 |

### What the skeleton proves (PR #28)

- `GET /health` returns 200, and `GET /ready` checks PostgreSQL (CI integration test against a Postgres service, required, not skippable).
- Sign-in → authenticated home → reload → sign-out → redirect to sign-in works end to end in Chromium, with axe reporting 0 WCAG 2.2 AA violations on sign-in, home and not-found.
- Dev sign-in exists only when `ONEBE_ENV` is local or test **and** dev mode is set on purpose. An unconfigured process is production with Google sign-in.
- Every route is guarded or explicitly public. A test walks all route types and checks each guard's roles against the contract's `x-onebe-roles`.
- The policy gates run in CI: secrets (gitleaks, full history), vulnerabilities (OSV-Scanner, pip-audit with hashes, pnpm audit), the licence gate, the no-paid-AI check and workflow lint (zizmor).
- The Compose stack (API, web, PostgreSQL 16) is built and health-checked on every PR (workaround for B-004: no Docker on the dev machine).

## Architecture decisions

| ADR | Decision | Status |
| --- | --- | --- |
| 0001 | Record decisions as ADRs | Accepted |
| 0002 | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2, uv; React 19, TypeScript, Vite, React Router, TanStack Query, pnpm; Lucide icons | Accepted |
| 0003 | PostgreSQL 16 (Cloud SQL in GCP), JSONB contract documents, Alembic; Cloud Storage for media | Accepted |
| 0004 | A small durable step engine on PostgreSQL with Procrastinate: runs as a DAG of steps, resumable, with targeted regeneration | Accepted |
| 0005 | vLLM on Cloud Run GPU (1× L4, scale to zero, max one instance, zonal redundancy off) | Accepted as a design. Creating it is hard stop 2 |
| 0006 | LLM: Gemma 4 12B (QAT w4a16) primary, Qwen3-14B-AWQ fallback, both Apache-2.0; TTS: Kokoro-82M with a Piper fallback | **Proposed**: needs the Phase 3 L4 bake-off (B-003) and the PO's Kokoro acknowledgement (B-007) |
| 0007 | Manim CE renders scenes deterministically; FFmpeg CLI assembles and encodes; subtitles from narration timings | Accepted |
| 0008 | Google OIDC (PKCE) with an admin allow-list bound to Google `sub`, server-side sessions, CSRF, role guards | Accepted |
| 0009 | Region us-central1; production ≈ $147/month, about $175/month across all environments at 40 courses/month; billing budget alerts | **Proposed**: needs the PO's review of assumptions (Q-2) and region (B-009) |
| 0010 | Contract conventions: JSON Schema 2020-12, OpenAPI 3.1, versioning, `x-onebe-roles` | Accepted |
| 0011 | Monorepo tooling and CI gates | Accepted (in #28) |

Rule 1 (code first, models last) is applied in ADR 0006. Models are used only for lesson text, quizzes and narration. Diagrams, video, subtitles, slides and validation are ordinary code.

## Quality gate

| Gate item | Status |
| --- | --- |
| CI green | Yes on #28 (run 48623496098) and on `main` after it. CI arrived with #28, so PRs #1, #22, #24, #25 and #27 were verified by local runs recorded in each PR (for example, the 88 contract tests). From #28 onwards every PR runs the six required checks. They cover the code, contracts and policies on `main`; documentation links and `scripts/sync_epic_issues.py` are not checked by CI. |
| Every PR independently reviewed, findings fixed and re-reviewed | Yes, after closing a process gap. In **five** PRs the last commit was merged before it had its own review: #1 (ca34db9), #22 (b53512a), #24 (dc15d98, merge of main), #25 (04fbcab, nit fix) and #27 (842b0ef, nit fix). The independent review of this report found the last three. All five now have a retroactive review comment on their PR (links in the PR for this report). The nits from the #1 and #22 retroactive reviews are handled here: TRACEABILITY cites B-010, the sync script's label comment is clarified, and the `.gitignore` key pattern is kept broad (`*sa-key*.json`) on purpose, because ignoring a harmless file is safer than committing a key. The `.env.example` nit was fixed in #28. Since #28, no PR merges until its latest commit has a review verdict. |
| Deliverables evidenced | Yes (table above). |
| No open critical or high defects | Yes. Two low defects are open: [#26](https://github.com/ManikumarPokala/ONEBE/issues/26) and [#30](https://github.com/ManikumarPokala/ONEBE/issues/30). |

Branch protection on `main` requires the six CI checks (strict, admins included, linear history, no force pushes). This resolves B-005.

## Defects

| ID | Severity | Summary | Status |
| --- | --- | --- | --- |
| #26 | Low | Blank-string test does not cover union-typed string fields in contracts | Open, Phase 3 |
| #30 | Low | Licence gate judges full-text licences by their title line; its comma split fails closed on some legitimate names (from #28 round 3) | Open, Phase 3 |
| Review finding, #32 round 1 | Low | `contracts/pyproject.toml` said 0.1.0 while the contract is 0.1.1 (present since #28) | Fixed in #32 |
| Review finding, #28 round 1 | High (caught before merge) | Dev sign-in was enabled by default when no environment was configured | Fixed in 6588a47, with a regression test |

## Risks

| Risk | Impact | Mitigation |
| --- | --- | --- |
| No GCP access (B-003) | Model choice, performance targets and real cost cannot be measured | Everything runs locally. GCP designs are written but not applied. Formal performance measurement moves to Phase 7 (B-010) |
| Commercial use of game IP (B-006) | Selling game courses needs publisher permission. Garena has no permission route | Guardrails by default (names only, schematic diagrams, non-affiliation notice). Building continues; selling waits for the PO and counsel |
| Public repository (B-002) | Internal notes and cost models are visible | Nothing confidential or secret is committed. The PO decides visibility |
| TTS provenance (B-007) | Kokoro's training data includes synthetic audio from commercial TTS | The PO chooses Kokoro or Piper before Phase 5 |
| Supply-chain residual risk | Scanner binaries are checksum-verified against their own release | Recorded in ADR 0011. pnpm and all GitHub Actions are pinned by hash |

## Cost to date

**$0.** No GCP resources exist (B-003). GitHub Actions minutes are free for this public repository. All tools, libraries and fonts are free and open source, with licences recorded in THIRD_PARTY_LICENSES.md and enforced by the CI licence gate.

## PO decisions needed

None of these blocks Phase 2. Each has a documented default in [BLOCKERS.md](../BLOCKERS.md).

| ID | Decision | Default until decided |
| --- | --- | --- |
| B-001 | Repository licence (recommended: proprietary, all rights reserved) | No licence granted |
| B-002 | Repository visibility (public today) | Stay public, nothing confidential committed |
| B-003 / Q-4 | GCP project, billing and GPU quota | Local only |
| B-006 | Will game courses be sold? Seek publisher permission; scope of guardrail 3 | Guardrails on; no selling |
| B-007 | Kokoro-82M (better quality, provenance note) or Piper (public-domain voice) | Decide before Phase 5 |
| B-008 | Awareness: H.264 patents for wide external distribution | H.264 as the PRD requires |
| B-009 | GCP region (us-central1 proposed) and data residency | us-central1 in designs |
| Q-1 | Languages after English | English only |
| Q-2 | Courses per month | 40 (cost model) |
| Q-3 | Named Domain Reviewers | Test accounts |
| Q-5 | VALORANT stays in v1? | All three games |
| Q-6 to Q-8 | Viewer downloads, self-approval, access to users for research (raised with #29, now merged) | See BLOCKERS.md |

## Blockers with a workaround

Progress continues and quality is not reduced:
- **B-003:** no GCP access, so everything runs locally (its PO decision is listed above).
- **B-004:** no Docker on the dev machine, so CI builds and health-checks the Compose stack.
- **B-010:** performance targets need staging, so formal measurement moves to Phase 7.

## Next

Phase 2, Experience and design: personas, the end-to-end journey map, brand identity, the design system, screen designs, video and slide templates, and Storybook. Phase 2 ends at **hard stop 1**: PO approval of the brand and design.
