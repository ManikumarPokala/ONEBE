# Phase 4 report: Editing, targeted regeneration, QA and domain review

- Period: 2026-12-11
- Prompt: [docs/prompts/PHASE_4_EDITING_AND_REVIEW.md](../../prompts/PHASE_4_EDITING_AND_REVIEW.md)
- Goal: designers can edit, regenerate and approve every part of a course.
- Result: **all seven deliverables implemented and merged on `main` (`076712f`) across PRs #47–#50, with full verification evidence below** (GCP staging measurements remain deferred to Phase 7 per `B-003` and `B-010`, media/video QA & scene-level regeneration follow in Phase 5 per PRD, and `E09-S02` inline forms for secondary arrays `examples`, `training_routines`, `scenarios`, `tactical_breakdowns[1..]`, and list add/remove/reorder are marked Partial while preserving those fields intact on save). All 8 required GitHub CI checks passed on every Phase 4 PR (#47–#50) and on `main`. Cost to date: **$0.00** (no GCP resources created or changed; Hard Stops 2 and 3 remain intact).

Per [docs/prompts/PHASE_4_EDITING_AND_REVIEW.md](../../prompts/PHASE_4_EDITING_AND_REVIEW.md), execution stops after this report merges for Product Owner review. Hard Stops 2 (no GCP spend or resource creation) and 3 (no production deployment or launch) remain unchanged.

## Deliverables

| # | Deliverable | PR | Independent review | Evidence |
| --- | --- | --- | --- | --- |
| 1 | Curriculum editor, module and lesson editor, lesson content editor, and assessment builder following approved Phase 2 designs and journey map (`E08-S03`, `E09-S01`, `E09-S02` Partial) | [#47](https://github.com/ManikumarPokala/ONEBE/pull/47) (`2071a94`), [#49](https://github.com/ManikumarPokala/ONEBE/pull/49) (`cbab1f3`) | #47 [approve with nits](https://github.com/ManikumarPokala/ONEBE/pull/47#issuecomment-7624924290) (2 rounds); #49 [approve with nits](https://github.com/ManikumarPokala/ONEBE/pull/49#issuecomment-7627192635) (2 rounds) | `PUT /courses/{id}`, `PUT /courses/{id}/lessons/{lid}` (`lesson.schema.json`), assessment create/update/delete/reorder (`contracts/openapi.yaml` `0.5.0-draft`), optimistic concurrency `409` (`Keep mine` / `Discard` / `Review`), `CurriculumEditorPage.tsx` (S07), `LessonEditorPage.tsx` (S08 with 1.0s debounced single-flight autosave & Game Pack claim verification; secondary `examples`/`training_routines`/`scenarios`/`tactical_breakdowns[1..]` preserved intact on save), `AssessmentsEditorPage.tsx` (S09), `apps/web/src/test/Phase4Editors.test.tsx`; Storybook 312 Linux baselines 100% green |
| 2 | Targeted regeneration at course, module, lesson, and assessment-item levels without touching the rest, plus immutable version history & compare diff (`E09-S03`, `E09-S04`) | [#47](https://github.com/ManikumarPokala/ONEBE/pull/47) (`2071a94`), [#48](https://github.com/ManikumarPokala/ONEBE/pull/48) (`d630ec7`), [#50](https://github.com/ManikumarPokala/ONEBE/pull/50) (`076712f`) | #48 [approve](https://github.com/ManikumarPokala/ONEBE/pull/48#issuecomment-7626272085) (2 rounds); #50 [approve with nits](https://github.com/ManikumarPokala/ONEBE/pull/50#issuecomment-7629203425) (2 rounds) | `POST /api/v1/courses/{id}/regenerations`, `PreserveStepAgent` (zero LLM calls on non-targeted steps), `apps/api/src/onebe_api/versioning.py`, `GET /courses/{id}/versions`, `GET /courses/{id}/versions/compare`, `HistoryPages.tsx` (`S15History` version history & diff viewer); PostgreSQL 16 integration assertions confirming untouched JSONB rows stay byte-identical |
| 3 | Content Refinement agent wired to regeneration requests with designer instructions (`E09-S05`, `E06-S03`) | [#48](https://github.com/ManikumarPokala/ONEBE/pull/48) (`d630ec7`) | [approve](https://github.com/ManikumarPokala/ONEBE/pull/48#issuecomment-7626272085) (2 rounds) | `RefinementAgent` registered under `AgentRole.REFINEMENT` sharing the single `ModelClient`, deterministic `*_refine` `FakeModelClient` responders preserving manual edits while applying instructions, `tests/test_phase4_regeneration.py` + `tests/test_agents_and_courses.py` |
| 4 | QA dashboard: live automated QA report per course (structure, objective coverage, unverified-claim flags, clickable issue links) (`E10-S01`, `E10-S04`) | [#47](https://github.com/ManikumarPokala/ONEBE/pull/47) (`2071a94`), [#50](https://github.com/ManikumarPokala/ONEBE/pull/50) (`076712f`) | See #47 & #50 above | Deterministic `evaluate_qa_report` (`agents/runtime.py`, invoked in `courses.py`), `contracts/schemas/qa-report.schema.json`, `ReviewPage.tsx` & `S12QaReview.tsx` surfacing unverified claims first, objective coverage summary, and direct issue navigation |
| 5 | Human domain review workflow & approval gate before final export (`E03-S03`, `E10-S02`, `E10-S03`, Q-7, Q-9) | [#47](https://github.com/ManikumarPokala/ONEBE/pull/47) (`2071a94`), [#50](https://github.com/ManikumarPokala/ONEBE/pull/50) (`076712f`) | See #47 & #50 above | `POST /api/v1/courses/{course_id}/reviews` (`approved` / `changes_requested` / `rejected`, required comments on `changes_requested`/`rejected`, per-lesson comments, `self_approval` disclosure, `round` counter), `POST /api/v1/courses/{course_id}/submit-review`, migration `0003_export_jobs.py`, `POST /api/v1/courses/{course_id}/exports` (`409` gate before approval, `202` queued after), `ReviewListPage.tsx` (S19 with `S22AccessDenied` guard), `ReviewPage.tsx` (Guardrail 3 spatial/map confirmation checkbox), `ExportPage.tsx` (zero out-of-scope SCORM copy), atomic audit entries |
| 6 | Course preview screen, lesson picker, generation & version history screens (`E16-S02`, `E16-S06`) | [#49](https://github.com/ManikumarPokala/ONEBE/pull/49) (`cbab1f3`), [#50](https://github.com/ManikumarPokala/ONEBE/pull/50) (`076712f`) | See #49 & #50 above | `PreviewPage` (`S13CoursePreview`), `LessonPickerPage` (`/courses/:courseId/lessons`), `HistoryPage` (`/courses/:courseId/history`), `GlobalHistoryPage` (`/history`), `ShellLayout.tsx` global navigation (`/`, `/review` for Reviewers, `/history`), `courseHelpers.ts` course navigation including `Export` |
| 7 | End-to-end journey tests (`create -> edit -> regenerate -> compare -> review -> approve -> export`) for each game + Vitest + API/PG tests (`E16-S08`) | [#47](https://github.com/ManikumarPokala/ONEBE/pull/47)–[#50](https://github.com/ManikumarPokala/ONEBE/pull/50) | See #47–#50 above | `apps/web/e2e/phase4-editing-review.spec.ts` + `course-generation.spec.ts` (**10/10** Playwright + `@axe-core/playwright` WCAG 2.2 AA tests across `BGMI 4.7.0`, `Free Fire India 1.134.1`, `VALORANT 13.11`), `apps/web/src/test/Phase4{Editors,ReviewHistory}.test.tsx` (**11 files, 46 Vitest tests**), **107** contract tests, **222** API unit/SQLite tests (93% coverage) + PostgreSQL 16 integration suite |

## Local Phase 4 measurements (`FakeModelClient`, `B-010` staging caveat)

Per [BLOCKERS.md](../BLOCKERS.md) (`B-003`, `B-010`), no GCP project, Cloud SQL instance, or Cloud Run L4 GPU service exists yet (Hard Stop 2). The measurements below were directly observed on `main` (`076712f`, `2026-12-11`) running `pnpm --filter @onebe/web e2e` against the local FastAPI + Uvicorn backend (`ONEBE_ENV=test`, `ONEBE_AUTH_MODE=dev`, SQLite + `FakeModelClient`):

> [!IMPORTANT]
> Local `FakeModelClient` measurements carry **$0.00 actual spend (`gpu_seconds = 0.0`)** and do **not** satisfy formal GCP L4 staging acceptance (`B-003`, `B-010`, Phase 7).

| Game | Pack ID & Patch | `plan` run (`stage=plan`) | `full` run (`stage=full`) | Lesson `regeneration` run | Playwright full Phase 4 flow (`create -> edit -> regen -> compare -> 409 -> changes_requested -> resubmit -> approve -> 202`) | Local GPU-s / Cost | WCAG 2.2 AA (`@axe-core/playwright`) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **BGMI** | `bgmi` (`4.7.0`) | `220` in / `129` out (`0.0174 s`) | `4,455` in / `4,621` out (`0.1474 s`) | `1,548` in / `693` out (`0.0522 s`) | `8.2 s` (Chromium) | `0.0 s` / **`$0.00`** | `0` violations |
| **Free Fire India** | `free-fire` (`1.134.1`) | `226` in / `133` out (`0.0103 s`) | `4,849` in / `4,775` out (`0.1063 s`) | `1,638` in / `713` out (`0.0312 s`) | `7.5 s` (Chromium) | `0.0 s` / **`$0.00`** | `0` violations |
| **VALORANT** | `valorant` (`13.11`) | `223` in / `130` out (`0.0074 s`) | `4,238` in / `4,682` out (`0.0848 s`) | `1,511` in / `703` out (`0.0255 s`) | `7.0 s` (Chromium) | `0.0 s` / **`$0.00`** | `0` violations |

All **10** Playwright E2E tests (including Phase 3 generation specs, Viewer RBAC, auth flows, and the 3 Phase 4 editing/review journeys above) passed together in **25.8 s**.

## Quality gate & verification

Observed directly on `main` (`076712f`) on `2026-12-11`:

| Check | Result | Scope & observed output |
| --- | --- | --- |
| Contracts (`contracts/`) | **Passed** | `cd contracts && uv run pytest -ra`: **107 passed in 7.87s** (`0.5.0-draft` OpenAPI, `course.schema.json` `rejected` status, `qa-report.schema.json` `round`/`self_approval`/`lesson_comments`). |
| API (`apps/api/`) | **Passed** | `uv run ruff format --check .` (78 files formatted), `uv run ruff check .` (0 errors), `uv run mypy src tests` (74 source files, 0 issues), `uv run pytest -ra -m "not integration and not local_model" --cov=onebe_api`: **222 passed, 14 deselected in 71.24s, 93% total coverage** (the 14 deselected tests comprise 13 `@pytest.mark.integration` PostgreSQL 16 tests that run in CI and 1 `@pytest.mark.local_model` Ollama test). |
| Web (`apps/web/`) | **Passed** | `pnpm --filter @onebe/web typecheck` (`tsc -b --noEmit`, 0 errors), `lint` (`eslint .`, 0 errors/warnings), `test` (`vitest run`: **11 test files, 46 passed in 4.21s**), `build` (`tsc -b && vite build`, 2,459 modules in 284ms). |
| Playwright E2E (`apps/web/`) | **Passed** | `pnpm --filter @onebe/web e2e`: **10 passed in 25.8s** with **0 WCAG 2.2 AA axe violations**. |
| Policy, licence & governance gates | **Passed** | `python3 scripts/check_no_paid_ai.py` (`0` vendor AI SDKs or paid AI hosts); `python3 scripts/check_licences.py` (`504 packages; 8 recorded exceptions`, passed); `python3 scripts/sync_epic_issues.py --dry-run` (all 20 epics `E01`–`E20` in sync); `python3 -m unittest discover -s scripts -p "test_*.py"` (**10 tests OK**). |
| GitHub CI (`main` + PRs #47–#50) | **Passed** | All **8 required CI checks** (API, Contracts, Web, End-to-end journey, Visual regression across 312 Linux baselines, Media templates, Docker Compose stack, Security & policy) passed on PRs [#47](https://github.com/ManikumarPokala/ONEBE/pull/47), [#48](https://github.com/ManikumarPokala/ONEBE/pull/48), [#49](https://github.com/ManikumarPokala/ONEBE/pull/49), and [#50](https://github.com/ManikumarPokala/ONEBE/pull/50). |
| Independent reviews | **Passed** | All 4 code PRs (#47–#50) completed 2-round independent subagent reviews against `docs/delivery/REVIEW_CHECKLIST.md` before merge (#47 `approve with nits`, #48 `approve`, #49 `approve with nits`, #50 `approve with nits`; 0 open blocking or should-fix items). |

## Defects, nits & carried-forward risks

| ID / source | Severity | Summary | Status |
| --- | --- | --- | --- |
| [#30](https://github.com/ManikumarPokala/ONEBE/issues/30) | Low | Licence gate splits comma-separated compound names conservatively | Open (carried forward; `check_licences.py` and CI `Security and policy` remain green) |
| PR #40 follow-up | Low | `UserService` commits `AuditService.record()` outside primary transaction | Open for Phase 6 security hardening (`E03-S06`) |
| `E09-S02` Partial & PR #47/#49/#50 deferred nits | Low / Nit | `E09-S02` (`LessonEditorPage.tsx`): primary fields/breakdowns/drills/claims edit inline and remaining arrays (`examples`, `training_routines`, `scenarios`, `tactical_breakdowns[1..]`, list item add/remove/reorder) are preserved intact on save; plus minor UI nits (`ExportPage.tsx` retry pending state, `ReviewPage.tsx` Round 2 `diffQuery` loading state) | Partial scope recorded in `TRACEABILITY.md`; UI nits non-blocking |
| PR #47–#50 pre-merge catches | Blocking / Should-fix caught before merge | Caught and fixed across Round 1 -> Round 2 before merge: course PATCH/PUT contract completeness & atomic audit (#47); zero-LLM `PreserveStepAgent` + `<=100`-char `pathway[].stage` (#48); autosave single-flight serialization, route-change key reset, dialog inline errors (#49); `<Dialog>` empty body guard for Visual regression baselines, `ShellLayout` sign-out `location.state=null` race, Round 2 prior-review diff base, `/review` `S22AccessDenied` guard (#50) | All resolved, re-verified, reviewed, and green on 8/8 CI prior to merge |

**Unresolved blockers and open PO decisions carried forward ([BLOCKERS.md](../BLOCKERS.md)):**
- `B-001` (repository licence), `B-002` (repository visibility), `B-003` / `Q-4` (GCP project, billing, L4 quota), `B-004` (local Docker workaround), `B-006` (commercial use of game IP & guardrail 3 scope), `B-007` (Kokoro-82M vs Piper before Phase 5), `B-008` (H.264 patent awareness), `B-009` (GCP region `us-central1` vs Mumbai), `B-010` (staging performance acceptance), and `Q-1`–`Q-3`, `Q-5`–`Q-9`, `Q-12`.

## Cost to date & Hard Stop confirmation

- **Cost to date:** **$0.00.**
- **Explicit confirmation (Hard Stops 2 & 3):** **Zero GCP resources were created or changed, zero paid AI APIs were configured or called, and no production deployment was performed during Phase 4.** Hard Stops 2 and 3 remain active and intact.

## Next

Per [docs/prompts/PHASE_4_EDITING_AND_REVIEW.md](../../prompts/PHASE_4_EDITING_AND_REVIEW.md), this Phase 4 report stops for **Product Owner review** before Phase 5 (media pipeline: storyboards, deterministic Manim diagrams, Kokoro/Piper narration TTS, subtitles, slide decks, PDF handouts, and thumbnails — note PO decision `B-007` on Kokoro-82M vs Piper applies before TTS adoption in Phase 5).
