# Phase 3 report: Generation core

- Period: 2026-12-11
- Prompt: [docs/prompts/PHASE_3_GENERATION_CORE.md](../../prompts/PHASE_3_GENERATION_CORE.md)
- Goal: a working text course generated end to end for all three games.
- Result: **all seven deliverables implemented and merged on `main` for local execution, with evidence below** (live Cloud Run L4 / vLLM bake-off and `< 20 min` GCP staging performance acceptance remain deferred to Phase 7 per `B-003` and `B-010`). All 8 required CI checks passed on every Phase 3 PR (#40–#45) and on `main`. Cost to date: **$0** (no GCP resources created or changed; Hard Stops 2 and 3 remain intact).

Per `CLAUDE.md` Rule 6, this report records Phase 3 evidence before continuing to Phase 4 ([docs/prompts/PHASE_4_EDITING_AND_REVIEW.md](../../prompts/PHASE_4_EDITING_AND_REVIEW.md)); Phase 3 is not a Hard Stop. Hard Stops 2 (no GCP spend/resources) and 3 (no production deployment) remain intact.

## Deliverables

| # | Deliverable | PR | Independent review | Evidence |
| --- | --- | --- | --- | --- |
| 1 | Database schema and Alembic migrations, Google OIDC auth with allow-list and `google_sub` binding, role checks on every endpoint, append-only audit log (`E03-S01`, `E03-S02`, `E03-S03`, `E03-S05`) | [#40](https://github.com/ManikumarPokala/ONEBE/pull/40), merged `eb9e12a` | Reviewed retroactively ([approve with nits](https://github.com/ManikumarPokala/ONEBE/pull/40#issuecomment-7623551335)) | `apps/api/alembic/versions/0001_initial_schema.py`, `models.py`, `oidc.py`, `users.py`, `audit.py`, `routes/admin.py`, [DATABASE_SCHEMA.md](../../DATABASE_SCHEMA.md), `contracts/` `0.2.0-draft`; PostgreSQL 16 integration + Docker Compose CI green |
| 2 | Game packs for BGMI (`4.7.0`), Free Fire India (`1.134.1`), and VALORANT (`13.11`): config, source-tagged knowledge base, patch version, IPA lexicon, real map and location lists (`E04-S01`–`E04-S04`) | [#41](https://github.com/ManikumarPokala/ONEBE/pull/41), merged `2cadf84` | [Approved](https://github.com/ManikumarPokala/ONEBE/pull/41#issuecomment-7620534973) | `game_packs/{bgmi,free-fire,valorant}.json`, `contracts/schemas/game-pack.schema.json` (`0.3.0-draft`), `GamePackRegistry` (`game_packs.py`), `routes/game_packs.py`, ADR 0016, PO question `Q-12` in [BLOCKERS.md](../BLOCKERS.md) |
| 3 | Seven-input course wizard and inference review step connected to real APIs (`E05-S01`–`E05-S03`) | [#44](https://github.com/ManikumarPokala/ONEBE/pull/44), merged `3c517be`; [#45](https://github.com/ManikumarPokala/ONEBE/pull/45), merged `73cfb80` | #44 [approved](https://github.com/ManikumarPokala/ONEBE/pull/44#issuecomment-7622013444) (3 rounds); #45 [approved](https://github.com/ManikumarPokala/ONEBE/pull/45#issuecomment-7623007037) (2 rounds) | `POST /api/v1/courses`, `GET/PUT /api/v1/courses/{id}/plan` (`contracts/` `0.4.0`), `CourseWizardPage.tsx` (S03), `PlanReviewPage.tsx` (S04 with debounced autosave and pre-start flush), role guards (`S22AccessDenied`) |
| 4 | Durable workflow engine with persisted PostgreSQL step state, retries, leases, resume and targeted regeneration, plus Phase 3 runtime agents (`Orchestrator`, `Research`, `Instructional Design`, `Curriculum`, `Content`, `Assessment`, `QA`) (`E06-S01`–`E06-S05`, `E07-S01`–`E07-S05`, `E08-S01`–`E08-S02`, `E10-S01`) | [#43](https://github.com/ManikumarPokala/ONEBE/pull/43), merged `4e174d9`; [#44](https://github.com/ManikumarPokala/ONEBE/pull/44), merged `3c517be` | #43 [approved](https://github.com/ManikumarPokala/ONEBE/pull/43#issuecomment-7620884991) (2 rounds); #44 [approved](https://github.com/ManikumarPokala/ONEBE/pull/44#issuecomment-7622013444) (3 rounds) | `apps/api/src/onebe_api/engine/`, migration `0002_workflow_engine`, `agents/{schemas,fake_responses,runtime}.py`, `courses.py`, `routes/{courses,runs}.py`, `POST /api/v1/runs/{run_id}/resume`; SIGKILL mid-step and lease-reclaim PG integration tests |
| 5 | Shared self-hosted model client (`ModelClient`: `openai` for vLLM, `ollama` for local Qwen3-8B dev, `fake` for CI/tests), single configured endpoint shared across all agent roles, schema-validated outputs with repair retries, and unverified claim flagging (`E02-S02`, `E02-S05`, `E06-S03`, `E06-S04`, `E07-S04`, `E18-S05`) | [#42](https://github.com/ManikumarPokala/ONEBE/pull/42), merged `755ddaa`; [#44](https://github.com/ManikumarPokala/ONEBE/pull/44), merged `3c517be` | #42 [approved](https://github.com/ManikumarPokala/ONEBE/pull/42#issuecomment-7619057539); #44 [approved](https://github.com/ManikumarPokala/ONEBE/pull/44#issuecomment-7622013444) | `apps/api/src/onebe_api/llm/`, ADR 0015 (`Qwen3-8B` Apache-2.0 local only), [MODEL_EVALUATION.md](../../MODEL_EVALUATION.md), `verify_claims` against game-pack sources, QA report check `unverified_claims.review_needed` |
| 6 | Generation monitor screen showing live step progress, failure recovery/resume and run telemetry (`E06-S02`, `E06-S06`, `E16-S02`–`E16-S07` in part, `E18-S02`), plus wired overview/curriculum/lesson/assessment/QA/preview/history pages | [#45](https://github.com/ManikumarPokala/ONEBE/pull/45), merged `73cfb80` | [Approved](https://github.com/ManikumarPokala/ONEBE/pull/45#issuecomment-7623007037) (2 rounds) | `apps/web/src/App.tsx`, `GenerationMonitorPage.tsx` (S05), `Home.tsx` (S02), `CourseOverviewPage.tsx` (S06), `CourseSubPages.tsx` (S07–S09, S12–S13, S15); Storybook 312 Linux baselines untouched and green in CI |
| 7 | Unit, PostgreSQL 16 integration, contract, API, Web, and 3-game Playwright + axe WCAG 2.2 AA end-to-end tests | [#40](https://github.com/ManikumarPokala/ONEBE/pull/40)–[#45](https://github.com/ManikumarPokala/ONEBE/pull/45) | See #40–#45 above | Observed on `main` (`73cfb80`): 211 API unit tests locally (+ 13 PG integration tests and 1 local-model test deselected locally; 224 passed, 1 skipped in CI), 106 contract tests, 37 Web Vitest tests, 7 Playwright + axe E2E tests (BGMI, Free Fire India, VALORANT, Viewer RBAC, 0 WCAG 2.2 AA violations) |

## Cost and performance per generated course

Per [BLOCKERS.md](../BLOCKERS.md) (`B-003`, `B-010`), no GCP project, Cloud SQL instance, or Cloud Run L4 GPU service exists yet (Hard Stop 2). The measurements below are therefore divided into **(1) observed local `FakeModelClient` measurements** recorded on `main` (`73cfb80`) for progress tracking, **(2) observed local single-call `Ollama` smoke measurements** from PR #42, and **(3) the unresolved [ADR 0009](../../adr/0009-cost-model.md) Cloud Run L4 projection** pending GCP staging in Phase 7.

> [!IMPORTANT]
> Local `FakeModelClient` and Apple M4 `Ollama` timings carry **$0.00 actual spend (`gpu_seconds = 0.0`)** and do **not** satisfy formal `< 20 min` GCP L4 staging acceptance (`E07-S05` / `B-010`).

### 1. Local end-to-end text course generation (`main` at `73cfb80`, `FakeModelClient`)

Measured directly via `TestClient` against the FastAPI application (`Environment.TEST`, `AuthMode.DEV`, SQLite + `FakeModelClient`) using the default 4-module × 3-lesson plan shape per game pack:

| Game | Pack ID & Patch | End-to-end API flow wall | Plan run (`stage=plan`) | Full run (`stage=full`) | Combined tokens (in / out) | Generated structure | QA summary & unverified claims | Local GPU-s / Cost | Playwright E2E wall (`2×2` edited plan) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **BGMI** | `bgmi` (`4.7.0`) | `246.4 ms` | `succeeded`, `3` steps (`230` in / `131` out, `0.0110 s`) | `succeeded`, `29` steps (`11,648` in / `12,637` out, `0.1621 s`) | `11,878` / `12,768` (`24,646` total) | `4` modules, `12` lessons, `13` assessments | `warn` (`4` pass, `1` warn, `0` fail; `12` unverified claims flagged) | `0.0 s` / **`$0.00`** | `4.6 s` (Chromium + axe) |
| **Free Fire India** | `free-fire` (`1.134.1`) | `184.2 ms` | `succeeded`, `3` steps (`236` in / `135` out, `0.0060 s`) | `succeeded`, `29` steps (`12,684` in / `13,081` out, `0.1629 s`) | `12,920` / `13,216` (`26,136` total) | `4` modules, `12` lessons, `13` assessments | `warn` (`4` pass, `1` warn, `0` fail; `12` unverified claims flagged) | `0.0 s` / **`$0.00`** | `3.4 s` (Chromium + axe) |
| **VALORANT** | `valorant` (`13.11`) | `185.4 ms` | `succeeded`, `3` steps (`234` in / `133` out, `0.0057 s`) | `succeeded`, `29` steps (`11,143` in / `12,869` out, `0.1623 s`) | `11,377` / `13,002` (`24,379` total) | `4` modules, `12` lessons, `13` assessments | `warn` (`4` pass, `1` warn, `0` fail; `12` unverified claims flagged) | `0.0 s` / **`$0.00`** | `3.5 s` (Chromium + axe) |

Note on unverified claims: all three game packs intentionally retain `unverified` entries for meta, economy, rotation, and strategy claims where no primary publisher specification exists and no named GG Life expert has yet signed off ([PR #41](https://github.com/ManikumarPokala/ONEBE/pull/41)), so the QA agent surfaces 12 `unverified_claims` warnings per generated course for Domain Reviewer inspection rather than failing silently.

### 2. Local development model server smoke evidence (`Ollama` + `Qwen3-8B` Q4_K_M, ADR 0015)

Recorded in PR [#42](https://github.com/ManikumarPokala/ONEBE/pull/42) on an Apple M4 (16 GB unified memory) running `Ollama` 0.13.5 with `qwen3:8b` (local stand-in only, `$0.00` cost):

- Four author runs + one independent reviewer run each generated a schema-valid quiz item on the first attempt (`66` tokens in):
  - `123` tokens out in `14.53 s` (cold load), `128` out in `7.49 s`, `128` out in `8.00 s`, `127` out in `8.14 s`, and `132` out in `7.28 s` wall.

### 3. Projected Cloud Run L4 cost per course (ADR 0009 estimate, not measured on GCP)

Until Hard Stop 2 is lifted (`B-003`), GCP hosting cost remains projected from [ADR 0009](../../adr/0009-cost-model.md) (`us-central1`, 2026-12-10 list prices, 40 courses/month assumption):

- **Server unit rate:** Cloud Run L4 GPU (`zonal redundancy off`, 4 vCPU / 16 GiB) at `≈ $1.05/h` (`$0.0001867/s` GPU + vCPU/memory).
- **Projected monthly production LLM line:** `$49.54/month` across `47` billed GPU-hours (`≈ $1.24/course` for text generation + planning/regeneration sessions, assuming concurrent vLLM batching and up to 10-minute idle tails across 2 GPU sessions/course).
- **Projected all-in production cost per full course (text + video render + TTS + workers + DB + storage):** `$147.28 / 40 ≈ $3.68/course` (within the `< $500/month` budget at `≈ $175/month` across production + staging + shared).
- Live L4 cold-start, vLLM concurrency throughput, Gemma 4 12B vs Qwen3-14B bake-off (`ADR 0006`), and `< 20 min` formal staging acceptance (`E07-S05`) move to Phase 7 (`B-003`, `B-010`).

## Architecture decisions added in Phase 3

| ADR | Decision | Status |
| --- | --- | --- |
| [0015](../../adr/0015-local-development-model-server.md) | `ModelClient` protocol (`openai` for vLLM, `ollama` + `Qwen3-8B` Q4_K_M for local developer use, `fake` for tests/CI); `https`-only staging/production guard forcing `gpu_seconds` tracking; amends ADR 0005 client naming | Accepted |
| [0016](../../adr/0016-game-pack-registry.md) | `GamePackRegistry` fail-fast startup validation, game packs baked into API container image from repository-root Docker context | Accepted |

## Product Owner decisions recorded for Phase 3

Per the PO's Hard Stop 1 authorization (`2026-12-11`), the recommended answers to **Q-10** and **Q-11** were adopted cleanly (no cost, scope, or brand-identity impact) and persisted in [BLOCKERS.md](../BLOCKERS.md):

| ID | Question | Chosen answer (PO-authorized 2026-12-11) | Impact |
| --- | --- | --- | --- |
| **Q-10** | Which legal entity builds, owns and runs the GCP project and media container images (GPL/LGPL distribution assumption)? | **Recommended answer adopted:** A single legal entity (**GG Life**) builds, owns, and runs the container images in its own GCP project and private Artifact Registry; images and binaries are never distributed to another legal entity. If external distribution ever arises later, GPL/LGPL source obligations or an OpenH264 swap must be triggered first ([THIRD_PARTY_LICENSES.md](../../THIRD_PARTY_LICENSES.md), ADR 0007, ADR 0014). | Zero cost or scope impact; satisfies internal GPL/LGPL operational boundary. |
| **Q-11** | Keep the neutral ONEBE "Sign in with Google" button or adopt Google's branded sign-in button and mark? | **Recommended answer adopted:** Keep the neutral ONEBE primary `Sign in with Google` button (with Lucide `log-in` icon) on S01, avoiding third-party brand marks and Google Identity branding-guideline constraints. | Preserves the approved Phase 2 brand identity with zero cost or scope impact. |

### Remaining open PO decisions and Phase 3 questions

- **New Phase 3 question — Q-12 ([BLOCKERS.md](../BLOCKERS.md)):** Confirm that pack `free-fire` teaches **Free Fire India** (`id6449933265`, India App Store `1.134.1`, Garena India ToS) only, or request a second pack for Free Fire MAX outside India. Default active in Phase 3: Free Fire India only.
- **Carried open blockers / PO questions:** `B-001` (repo licence), `B-002` (repo visibility), `B-003` / `Q-4` (GCP project, billing, L4 quota), `B-006` (commercial use of game IP & guardrail 3 scope), `B-007` (Kokoro-82M vs Piper before Phase 5), `B-008` (H.264 patent awareness), `B-009` (GCP region `us-central1` vs Mumbai), `B-010` (staging performance acceptance), and `Q-1`–`Q-3`, `Q-5`–`Q-9`.

## Quality gate & verification

Verified on `main` (`73cfb80`) on `2026-12-11`:

| Check | Result | Scope & evidence |
| --- | --- | --- |
| API (`apps/api`) | **Passed** | `ruff check .` (0 errors), `ruff format --check .` (73 files), `mypy src tests` (70 source files, 0 issues), `pytest -ra -m "not integration and not local_model" --cov=onebe_api --cov-fail-under=85`: **211 passed, 14 deselected, 93.44% coverage** locally (the 211 unit/API/SQLite tests include `test_oidc_and_sessions.py`). Of the 14 deselected tests, all **13** `@pytest.mark.integration` tests (`0001`/`0002` Alembic migrations, ready probe, engine SIGKILL/lease reclaim, full Postgres Phase 3 pipeline) pass against PostgreSQL 16 in CI (**224 passed, 1 skipped**), where the 1 `@pytest.mark.local_model` Ollama test is skipped without a local daemon. |
| Contracts (`contracts/`) | **Passed** | `uv run --offline pytest -ra`: **106 passed in 6.12s** (valid/invalid examples, `$ref` integrity, OpenAPI `0.4.0` role declarations and route conventions). |
| Web (`apps/web`) | **Passed** | `pnpm --filter @onebe/web lint` (0 errors, 0 warnings), `typecheck` (`tsc -b --noEmit`, 0 errors), `test` (Vitest: **9 files, 37 passed**), `build` (`tsc -b && vite build` in `277 ms`). |
| End-to-end Playwright + axe | **Passed** | `pnpm --filter @onebe/web e2e` against live FastAPI + Uvicorn backend (`http://localhost:8000` API, `http://localhost:5173` web): **7 passed in 15.4s** (auth lifecycle, 401 session check, 404 recovery, BGMI `4.7.0`, Free Fire India `1.134.1`, VALORANT `13.11`, Viewer RBAC) with **0 WCAG 2.2 AA violations**. |
| Policy & No-Paid-AI gates | **Passed** | `python3 scripts/check_no_paid_ai.py` passed (`0` vendor AI SDKs or paid API hosts); `python3 scripts/test_policy_checks.py` passed (**10 tests OK**). |
| GitHub CI (`main` + PRs #40–#45) | **Passed** | All **8 required CI checks** (API, Contracts, Web, End-to-end journey, Visual regression, Media templates, Docker Compose stack, Security & policy) passed on every Phase 3 PR (#40–#45) and on `main` (`73cfb80`, run [48798929411](https://github.com/ManikumarPokala/ONEBE/actions/runs/48798929411)). |
| Independent reviews | **Passed (retroactive artifact on #40)** | PRs #41–#45 all received explicit independent-reviewer approval comments on GitHub prior to merge (`#41`, `#42`, `#43`, `#44`, `#45`). For PR #40 (`eb9e12a`), no comment had been posted on GitHub at merge time; a retroactive independent review was completed and posted ([approve with nits](https://github.com/ManikumarPokala/ONEBE/pull/40#issuecomment-7623551335)). |

## Defects & risks

| ID / source | Severity | Summary | Status |
| --- | --- | --- | --- |
| [#26](https://github.com/ManikumarPokala/ONEBE/issues/26) | Low | Extend blank-string contract test to union-typed strings | Implemented in PR #40 (`eb9e12a`, 106 contract tests passing); GitHub issue #26 can be closed during backlog grooming |
| [#30](https://github.com/ManikumarPokala/ONEBE/issues/30) | Low | Licence gate judges full-text licences by title line; comma split fails closed on some names | Open (carried forward; CI `Security and policy` remains green) |
| PR #40 retroactive review | Low (should-fix follow-up) | `UserService` still commits `AuditService.record()` in a separate session after the primary mutation commits (`audit.build_entry()` landed in #44 for courses/engine) | Open for Phase 6 security hardening (`E03-S06`) |
| PR #41, #42, #43, #44, #45 review rounds | Blocking/Should-fix caught before merge | Caught before merge across rounds: API Docker build context + pack error handling (ADR 0016 in #41); `ONEBE_MODEL_*` deadline/URL guards (#42); SQLAlchemy pool serialization & `drain()` backoff re-enqueue (#43/#44); React StrictMode double-create guard & plan autosave flush race (#45) | All fixed, re-tested, CI green, and re-reviewed to `approve` before merge |

**Key risks carried forward:**
1. **No GCP staging / L4 benchmark (`B-003`, `B-010`):** Local fake runs validate contracts, DAG durability, RBAC, and UI flow end to end, while live vLLM throughput, cold starts, and ADR 0006 model quality (`Gemma 4 12B` vs `Qwen3-14B-AWQ`) remain unmeasured until Hard Stop 2 is lifted.
2. **Unverified game-pack entries (`E04-S03`):** Tactical/meta knowledge entries remain tagged `unverified` awaiting named GG Life Domain Reviewer validation; the QA system intentionally highlights these rather than hiding them.
3. **Commercial game IP exposure (`B-006`) & Free Fire edition (`Q-12`):** Mitigated cleanly by ONEBE guardrails (names only, no extracted assets, non-affiliation notice, schematic diagrams) until PO/legal decision.

## Cost to date & Hard Stop confirmation

- **Cost to date:** **$0.00.**
- **Explicit confirmation (Hard Stops 2 & 3):** **Zero GCP resources were created or changed, zero paid AI APIs were configured or called, and no production deployment was performed during Phase 3.** Every tool, library, icon, font, and local model (`Qwen3-8B` Apache-2.0) is open source at zero licence cost.

## Next

Per `CLAUDE.md` Rule 6, this report captures Phase 3 completion and evidence before moving to **Phase 4** ([docs/prompts/PHASE_4_EDITING_AND_REVIEW.md](../../prompts/PHASE_4_EDITING_AND_REVIEW.md)) — inline editing, targeted course/module/lesson/assessment regeneration UI, version diff history, and Domain Reviewer approval workflow (`E08-S03`, `E09`, `E10`). Hard Stops 2 (no GCP spend/resources) and 3 (no production deployment) remain unchanged until explicit PO approval.
