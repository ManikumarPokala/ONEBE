# Requirements Traceability

Baseline: [docs/PRD.md](../PRD.md) v1.0 (2026-12-10). This file is owned by **ws:product**.

Each PRD section maps to one or more epics. Each epic breaks into stories with testable acceptance criteria (AC). The epic's workstream owns its stories unless a story names another owner in brackets. Where a story's phase differs from its epic's, the story says so. Each epic is a GitHub issue labelled `type:epic`, its workstream and its planned phase. The stories appear as a checklist in that issue. A story is done only when its ACs are met with evidence: a test, CI run, screenshot or merged PR. The **Evidence** column is filled in as work lands. Today it is empty for anything not yet built.

Story IDs are stable: `E<epic>-S<story>`. A PRD scope change needs PO approval and a CHANGELOG entry (PRD header). When that happens, update this file in the same PR.

Performance criteria are formally accepted only on the reference environment: GCP staging, configured as the Phase 1 model-serving ADR decides. Staging needs GCP access (BLOCKERS B-003), so formal measurement happens in Phase 7 (B-010). Phases 3 to 6 record clearly labelled local measurements as progress evidence, and these do not count as acceptance.

## 1. PRD section → epics

| PRD section | Requirement summary | Epics |
| --- | --- | --- |
| §1 What ONEBE is | Internal course research/generation/review/export tool. Not an LMS, payments, tournaments or general course generator | E05, E07, E09, E10, E14 (scope guard: every epic) |
| §2 Fixed constraints | Zero spend except GCP under USD 500/month. Under 25 GG Life users. BGMI, Free Fire, Valorant as game packs. Code first, open-weight self-hosted models only. GCP, nothing deployed until access confirmed | E02, E04, E06, E18, E19 |
| §3 Users and roles | Admin, Course Designer, Domain Reviewer, Viewer. Google sign-in with an allow-list | E03, E20 |
| §4 Seven inputs | Exactly 7 mandatory inputs. Inferences shown for editing before full generation | E05 |
| §5 Outputs | Course frame, curriculum, lessons, assessments mapped to objectives, media, QA, export ZIP | E07, E08, E10, E11, E12, E13, E14 |
| §6 Media rules | Deterministic code-rendered pipeline. 1080p30 H.264. Subtitles from timings. Pronunciation lexicon. No avatars | E11, E12, E13 |
| §7 Game IP and content safety | No extracted assets. Schematic diagrams only. Publisher policies documented. Public-pages-only research | E17, E11 |
| §8 Game accuracy | Source-tagged knowledge base per game pack, patch version, unverified claims flagged, reviewer approval before export | E04, E10 |
| §9 Runtime AI agents | 9 logical agents on one model server and one workflow engine. Schema-validated output, persisted step state, resume, targeted regeneration, cost/latency logs | E06, E07, E09, E18 |
| §10 Screens | 15 v1 screens, each with all states, WCAG 2.2 AA, responsive to tablet | E15, E16, E20 (screen stories also sit in feature epics) |
| §11 Brand and design | Logo, icon, favicon, colour, free fonts, Lucide, illustrations, video/slide templates as tokens in design/ | E15 |
| §12 Non-functional | Text course under 20 min. Video under 15 min. Cost per course shown. Retries. Security. Backups | E18, E19, E03, E06, E07 (S05), E11 (S06) |
| §13 Release acceptance | 8 release criteria | See §3 below |
| §14 Open questions | PO questions | [BLOCKERS.md](BLOCKERS.md) Q-1 to Q-4 |

**Out of scope for v1** (PRD §5, §10), so no stories: SCORM export, an infrastructure monitoring UI (the GCP console is used), advanced project management, and languages other than English.

**Interpretations to confirm with the PO.** These criteria add details the PRD does not state:
- E13-S04: PRD §5 lists a single "thumbnail". This reads it as one course thumbnail plus one thumbnail per lesson video.
- E11-S07: loudness target of −16 LUFS integrated and −1 dBTP true peak. These are common targets for online video; the PRD only says "audio levels".
- E12-S03: subtitle cues of at most 2 lines of 42 characters. This is common broadcast subtitle guidance; the PRD only says subtitles are timed from narration.
- E17-S04: a non-affiliation notice in exports. Recommended by the publisher research: guardrail 2 in [GAME_IP_POLICY.md](../research/GAME_IP_POLICY.md).

## 2. Epics and stories

Workstream owner in brackets. Phase = planned phase from `docs/prompts/`.

### E01 Delivery foundation [ws:platform] — Phases 1, 6 — PRD header, §2
| ID | Story | Acceptance criteria | Evidence |
| --- | --- | --- | --- |
| E01-S01 | Repo foundation | README, .gitignore, .env.example, PR and issue templates, review checklist, blockers log and CHANGELOG exist. Licence decision logged for PO | #1 (merged 6c69cff; retroactive review of ca34db9 in a PR comment). Licence decision: B-001, issue #23 |
| E01-S02 | Traceability [ws:product] | Every PRD section maps to epics and stories with AC. An epic issue exists per epic with `ws:*` labels | #22 (merged b6af09b); epic issues #2–#21, kept in sync by `scripts/sync_epic_issues.py` |
| E01-S03 | Phase reports | Each phase ends with a report in `docs/delivery/sprints/` listing verified-done items with evidence links, defects, risks and cost to date | Phase 1: `docs/delivery/sprints/PHASE_1_REPORT.md` (#32); Phase 2: `docs/delivery/sprints/PHASE_2_REPORT.md` (#38); Phase 3: `docs/delivery/sprints/PHASE_3_REPORT.md` (#46); Phase 4: `docs/delivery/sprints/PHASE_4_REPORT.md` (#51); Phase 5: `docs/delivery/sprints/PHASE_5_REPORT.md` (#55); Phase 6: `docs/delivery/sprints/PHASE_6_REPORT.md` (PR #59) |
| E01-S04 | Docs match the build (Phase 6) | Every document in MASTER_PROMPT §21 that applies to v1 exists and describes what was actually built. The review checklist's "Scope and truth" items pass on a final docs audit | Updated & verified in PR #59: `README.md`, `docs/SECURITY.md` (`E03-S06`), `docs/UI_UX_GUIDELINES.md`, `docs/DATABASE_SCHEMA.md` (#56), `docs/ARCHITECTURE.md` (#57), `docs/adr/` (#57), `CHANGELOG.md`, `docs/delivery/TRACEABILITY.md`, `docs/delivery/BLOCKERS.md`, and `PHASE_6_REPORT.md` (`docs/DEPLOYMENT.md` & `docs/OPERATIONS_RUNBOOK.md` remain scoped to Phase 7 `E19-S07`) |

### E02 Architecture and contracts [ws:platform] — Phase 1 — §2, §9, §12
| ID | Story | Acceptance criteria | Evidence |
| --- | --- | --- | --- |
| E02-S01 | Architecture ADRs | ADRs for backend/frontend, database/storage, workflow engine, model serving, model candidates, video renderer and subtitles, auth, and cost model. Each compares at least 2 options on quality, licence, cost and maintainability | #25 (merged b89ecbb): ADRs 0001–0009; ADR 0010 in #24; ADR 0011 in #28 |
| E02-S02 | Model evaluation | `docs/MODEL_EVALUATION.md` records each candidate model's licence from its official source, with commercial use verified, before adoption | #25: `docs/MODEL_EVALUATION.md`. ADR 0006 stays Proposed until the Phase 3 L4 bake-off (B-003) and the PO's answer on B-007. Local-development model Qwen3-8B (Apache-2.0, checked 2026-12-11) added with ADR 0015 (#42, merged `755ddaa`) |
| E02-S03 | Contracts | JSON Schemas for the 7 inputs, course plan (inferences), course, lesson, assessment item, storyboard scene and QA report, plus an OpenAPI draft, in `contracts/`. CI validates the schemas and their examples | #24 (`e768286`), #28, #40, #41, #44, #47, #53 (`0.6.0-draft`), #56 (`fc1231a`, `0.7.0-draft` + `export-manifest.schema.json`), #57 (`db9750c`, `0.8.0-draft` Admin endpoints): **113** contract tests pass in CI |
| E02-S04 | Skeleton and CI | Monorepo runs locally. `GET /health` returns 200. One authenticated blank page. Docker Compose for local services. CI runs lint, type-check, tests, secret scan and dependency scan, and is green | #28: CI run 48623496098 (six jobs green), Compose job, e2e with axe |
| E02-S05 | Local development without GCP | The full stack runs locally with no GCP credentials, using local stand-ins for the model server and object storage (as decided in the Phase 1 ADRs). CI runs with no cloud credentials | #42 (`755ddaa`) + #53 (`471d587`): `FakeModelClient` for tests/CI, optional local Ollama + Qwen3-8B behind the same client (ADR 0015; `test_llm_local_model.py`), and traversal-safe `LocalFilesystemStorage` (`apps/api/src/onebe_api/storage.py`, ADR 0003) for media assets with zero GCP credentials |

### E03 Authentication, roles and audit [ws:platform] — Phases 3, 6 — §3, §12
| ID | Story | Acceptance criteria | Evidence |
| --- | --- | --- | --- |
| E03-S01 | Google sign-in with allow-list | Only allow-listed Google accounts can sign in. Others get a clear refusal screen and the attempt is audit-logged. The session cookie is HttpOnly, Secure and SameSite | #40 (merged `eb9e12a`): Google OIDC PKCE + `google_sub` binding (`oidc.py`, `routes/auth.py`, `users.py`), server-side SHA-256 sessions with HttpOnly/SameSite/Secure flags, refusal logging in `test_oidc_and_sessions.py` and `test_auth.py` |
| E03-S02 | Role checks on every API call | Every endpoint declares its allowed roles (Admin, Designer, Reviewer, Viewer). An automated test lists all routes and fails if any lacks a role guard. A Viewer cannot change anything | #28 + #40 (`eb9e12a`) + #44 (`3c517be`): `routes/{admin,courses,game_packs,runs}.py`, `security.py`, automated route-guard inspection (`tests/test_route_guards.py`), Viewer mutation refusal tested in API and Playwright (`e2e/course-generation.spec.ts`) |
| E03-S03 | Audit log | Sign-in, role changes, generation start, regeneration, approval/rejection and export each write an audit record (actor, action, target, time). Admins can view it | #40 (`eb9e12a`), #43, #44, #47, #56 (`fc1231a`), #57 (`db9750c`), #58 (`f6f1c4b`): `audit_logs` table + atomic `build_entry()` across `UserService`, `AdminSettingsService`, `courses.py`, `media_service.py`, `export_service.py`; cursor-paginated & action-filtered `GET /api/v1/audit-logs` rendered live in `SettingsPage.tsx` (`S16`) and verified on PostgreSQL 16 + E2E |
| E03-S04 | Secrets | No secrets in git (secret scan in CI). Runtime secrets come from env locally and Secret Manager in GCP | Gitleaks full-history scan in CI (#28 onward); Terraform Secret Manager containers + Cloud Run `value_source` IAM/env bindings landed offline in `#61` (`1e51641`) awaiting Hard Stop 2 `terraform apply` |
| E03-S05 | Database schema and migrations (Phase 3) | Migrations build the schema from empty and roll back one step cleanly (tested in CI). `docs/DATABASE_SCHEMA.md` matches the migrations | #40–#56 (`0001` through `0005_phase6_export_and_settings.py`), `docs/DATABASE_SCHEMA.md`, verified `upgrade head -> downgrade base -> upgrade head` on PostgreSQL 16 in CI |
| E03-S06 | Security review (Phase 6) [ws:quality] | `docs/SECURITY.md` has a threat model. A review of auth, role checks, input validation, secrets, scans and the audit log is recorded. All critical and high findings are fixed and re-tested | PR #57 (`db9750c`), #58 (`f6f1c4b`), PR #59: `docs/SECURITY.md` threat model & audit; `SecurityHeadersMiddleware`, atomic user/audit tx, last-admin/session revocation, URL/paid-AI guards (`test_phase6_security_admin.py`, `test_route_guards.py`, Gitleaks, OSV-Scanner, `check_licences.py`, `check_no_paid_ai.py`), 0 critical/high findings |

### E04 Game packs and knowledge base [ws:ai] — Phase 3 — §2, §8
| ID | Story | Acceptance criteria | Evidence |
| --- | --- | --- | --- |
| E04-S01 | Game pack format | A game pack is config plus knowledge base plus patch version plus pronunciation lexicon plus a list of real map and location names (used by the map-layout QA check, GAME_IP_POLICY guardrail 3), validated by a JSON Schema. Adding a game needs no code change | #41 (merged `2cadf84`): `contracts/schemas/game-pack.schema.json` (`0.3.0-draft`), `GamePackRegistry` (`game_packs.py`), `routes/game_packs.py`, ADR 0016 (`test_game_packs.py`, `test_contracts.py`) |
| E04-S02 | BGMI, Free Fire, Valorant packs | All three packs load and validate. Each has a current patch version and source-tagged knowledge entries | #41 (merged `2cadf84`): `game_packs/{bgmi,free-fire,valorant}.json` validated against `game-pack.schema.json` in `contracts/` and loaded on startup in `test_game_packs.py` (BGMI `4.7.0`, Free Fire India `1.134.1`, VALORANT `13.11`) |
| E04-S03 | Source tagging | Every knowledge entry carries a source (URL or named GG Life expert) and a verified date. Entries without a source are marked unverified | #41 (merged `2cadf84`): schema rules require `source` + `verified_at` for verified entries and enforce `unverified` status when unsourced; matcher checks `verify_claims` in #44 (`test_agents_and_courses.py`) |
| E04-S04 | Course records patch | Every course stores the game pack patch version it was generated against, shown in the UI and the export manifest | #44 (`3c517be`), #45 (`73cfb80`), #56 (`fc1231a`), #58 (`f6f1c4b`): `Course`, `CourseSummary`, all live course screens, `ExportPage.tsx`, and exported `manifest.json` (`game_pack.patch_version`) record & display exact pack patch version (`test_phase6_export.py`, Playwright E2E) |

### E05 Course wizard and inference review [ws:experience] — Phase 3 — §4
| ID | Story | Acceptance criteria | Evidence |
| --- | --- | --- | --- |
| E05-S01 | Seven-input wizard | The wizard collects exactly: game (enabled packs only), topic, audience, skill level (Beginner/Intermediate/Advanced/Pro), region, language (English only in v1), 1 to 8 objectives. All mandatory. Validated on client and server against `contracts/course-input` | #44 (`3c517be`) + #45 (`73cfb80`): `CourseWizardPage.tsx` (S03) and `POST /api/v1/courses` (`courses.py`) validate strictly against `course-input.schema.json` (`tests/test_agents_and_courses.py`, `Phase3Pages.test.tsx`, `e2e/course-generation.spec.ts`) |
| E05-S02 | Inference review | Before full generation the system shows its inferred duration, module count, formats, assessment types and media plan, valid against `contracts/course-plan`. The designer can edit them and the edits are saved. Full generation then uses the edited plan: a test edits the module count and asserts the generated curriculum has that many modules | #44 (`3c517be`) + #45 (`73cfb80`): `GET/PUT /api/v1/courses/{id}/plan`, `PlanReviewPage.tsx` (S04 with autosave + flush before generation); API test in `test_agents_and_courses.py` and browser E2E (`2x2` module count edit verified in `e2e/course-generation.spec.ts`) |
| E05-S03 | Wizard states | Loading, empty (no enabled game packs, with a link to settings for Admins), validation error, server error and success states. Fully keyboard operable. WCAG 2.2 AA | #37 (`6e5bacd`), #45 (`73cfb80`), #58 (`f6f1c4b`): `CourseWizardPage.tsx` + S03 states, `/settings/game-packs` live for Admins (`SettingsPage.tsx`), `Phase3Pages.test.tsx`, Storybook axe, and Playwright axe E2E (`0` violations) |

### E06 Workflow engine and runtime agents [ws:ai] — Phase 3 — §9, §12
| ID | Story | Acceptance criteria | Evidence |
| --- | --- | --- | --- |
| E06-S01 | Durable step engine | Each run is a graph of steps with state persisted in Postgres. Killing a worker mid-run and restarting resumes without redoing completed steps (integration test) | Met in code (#43): `apps/api/src/onebe_api/engine/`, migration 0002; `test_killed_worker_resumes_without_redoing_completed_steps` (SIGKILL mid-step on PostgreSQL), `test_expired_lease_is_reclaimed_and_a_late_result_is_discarded`, `test_dag_runs_every_step_after_its_dependencies` |
| E06-S02 | Retries | A failed step retries with backoff up to a configured limit. Completed steps are never lost. A final failure is shown with a recovery action | #43 (`4e174d9`) + #44 (`3c517be`) + #45 (`73cfb80`): backoff retries, exhaustion, drain-across-backoff, `POST /api/v1/runs/{run_id}/resume`, `GenerationMonitorPage.tsx` resume action, verified in `test_engine.py`, `test_engine_integration.py`, `test_agents_and_courses.py`, `Phase3Pages.test.tsx` |
| E06-S03 | Agent roles | Phase 3: Orchestrator, Research, Instructional Design, Curriculum, Content, Assessment and QA are implemented as roles sharing one model server and one workflow engine. Refinement follows in Phase 4 (E09-S05) and Media Production in Phase 5 (E11-S01). All 9 roles share one model server (a configuration test asserts a single endpoint) | #44 (`3c517be`) + #48 (`d630ec7`) + #53 (`471d587`): all 9 runtime roles implemented (`Orchestrator`, `Research`, `InstructionalDesign`, `Curriculum`, `Content`, `Assessment`, `Qa`, `Refinement`, `MediaProduction`) sharing ONE `ModelClient` endpoint (`test_single_model_client_shared_across_llm_agents` & `test_phase5_media_api.py`) |
| E06-S04 | Schema-validated outputs | Every agent output is validated against its contract. Invalid output is repaired or retried, never stored unvalidated | #42 (`755ddaa`) + #43 (`4e174d9`) + #44 (`3c517be`): `onebe_api.llm` validates model replies against JSON Schema 2020-12 and retries with validation errors; engine validates every step output before persisting (`test_schema_invalid_output_is_never_stored_and_fails_the_step`); agents validate outputs against `contracts/schemas` in `test_agents_and_courses.py` |
| E06-S05 | Run telemetry | Each step logs tokens in/out, GPU-seconds, wall time and render time. Totals per run and per course are stored | #42 (`755ddaa`) + #43 (`4e174d9`) + #44 (`3c517be`): `ModelTelemetry.as_step_telemetry()` feeds engine aggregation into `run_steps.telemetry`, `runs.telemetry`, `course_telemetry`, and `run finished` structured log lines (`test_telemetry_is_aggregated_per_step_run_and_course`, `test_agents_and_courses.py`) |
| E06-S06 | Generation monitor | The monitor screen shows live step progress, failures and retry controls | #45 (merged `73cfb80`): `GenerationMonitorPage.tsx` (S05) polls `GET /api/v1/runs/{run_id}`, shows per-step state/durations/errors, and triggers `POST /api/v1/runs/{run_id}/resume` on failure (`Phase3Pages.test.tsx`, `e2e/course-generation.spec.ts`) |

### E07 Text course generation [ws:ai] — Phase 3 — §5
| ID | Story | Acceptance criteria | Evidence |
| --- | --- | --- | --- |
| E07-S01 | Course frame | Generates title, description, audience, prerequisites, objectives, outcomes, duration and learning pathway, valid against `contracts/course` | #44 (`3c517be`) + #45 (`73cfb80`): `InstructionalDesignAgent` + `CourseService.materialize_run_outputs` validated against `course.schema.json` in `test_agents_and_courses.py` and rendered in `CourseOverviewPage.tsx` |
| E07-S02 | Curriculum | Generates modules, then lessons, then topics in sequence. Every objective is covered by at least one lesson | #44 (`3c517be`) + #45 (`73cfb80`): `CurriculumAgent` generates ordered modules/lessons mapped to all objectives (`test_agents_and_courses.py`, `e2e/course-generation.spec.ts`), rendered in `CourseSubPages.tsx` (S07) |
| E07-S03 | Lessons | Each lesson has an explanation, game-specific examples, tactical breakdowns, drills, training routines and scenarios, valid against `contracts/lesson` | #44 (`3c517be`) + #45 (`73cfb80`): `ContentAgent` generates full `lesson.schema.json`-valid lessons per module (`test_agents_and_courses.py`, PG integration, `e2e/course-generation.spec.ts`), viewed in S08/S13 |
| E07-S04 | Unverified claims | Claims not supported by the game pack knowledge base are flagged unverified in the content and the QA report | #44 (`3c517be`) + #45 (`73cfb80`): `verify_claims` + `QaAgent` flag unsourced claims as `unverified` in lessons and `unverified_claims.review_needed` in `qa_reports` (`test_agents_and_courses.py`, surfaced in `CourseSubPages.tsx` S12) |
| E07-S05 | Performance | A full text course for each of the 3 games is generated in under 20 minutes (measured, logged) | Partial (#44 `3c517be`, #45 `73cfb80`, `PHASE_3_REPORT.md`): local `FakeModelClient` full runs completed in `0.162–0.163 s` run wall (`184–246 ms` total API flow; E2E in `3.4–4.6 s`) for BGMI, Free Fire India, and VALORANT; formal `< 20 min` acceptance on GCP staging L4 moves to Phase 7 (`B-003`, `B-010`) |

### E08 Assessments [ws:ai] — Phase 3 — §5
| ID | Story | Acceptance criteria | Evidence |
| --- | --- | --- | --- |
| E08-S01 | Quizzes | Quiz items with answer explanations, each mapped to an objective, valid against `contracts/assessment-item` | #44 (`3c517be`) + #45 (`73cfb80`): `AssessmentAgent` produces schema-valid quizzes with explanations and objective links (`test_agents_and_courses.py`, rendered in S09) |
| E08-S02 | Assignments and rubrics | Assignments with rubrics (criteria × levels), mapped to objectives | #44 (`3c517be`) + #45 (`73cfb80`): `AssessmentAgent` generates rubric assignments mapped to objectives, validated against `assessment-item.schema.json` and rendered in S09 |
| E08-S03 | Assessment builder | Designers can add, edit, reorder and delete items and regenerate a single item | #47 (`2071a94`), #48 (`d630ec7`), #49 (`cbab1f3`): `POST/PUT/DELETE /assessment-items`, `PUT /assessment-items/order`, `POST /regenerations` (`assessment_item`), `AssessmentsEditorPage.tsx` (S09) + `Phase4Editors.test.tsx` |

### E09 Editing and targeted regeneration [ws:experience] — Phase 4 — §5, §9, §10
| ID | Story | Acceptance criteria | Evidence |
| --- | --- | --- | --- |
| E09-S01 | Curriculum editor | Add, rename, reorder and delete modules and lessons. Changes persist and are versioned | #47 (`2071a94`), #49 (`cbab1f3`): `PUT /courses/{id}` with optimistic concurrency & immutable version snapshots, `CurriculumEditorPage.tsx` (S07) + `Phase4Editors.test.tsx` |
| E09-S02 | Lesson editor | Every lesson section in `contracts/lesson` can be edited: Markdown text, and adding, removing and reordering list items. Autosave within 2 s of the last change. Schema validation errors show inline next to the field, and invalid content is never saved | Partial (#47 `2071a94`, #49 `cbab1f3`, #50 `076712f`): `PUT /courses/{id}/lessons/{lid}` validates full `lesson.schema.json`; `LessonEditorPage.tsx` (S08) autosaves within 1.0 s with single-flight queuing, inline block validation (`tactical_breakdowns`, `drills`), Game Pack claim source/opinion flows, and E2E verification (`phase4-editing-review.spec.ts`); secondary `examples`/`training_routines`/`scenarios`/`tactical_breakdowns[1..]` inline array forms deferred (preserved intact on save) |
| E09-S03 | Targeted regeneration | Regenerating one course, module, lesson or assessment item changes only that target (test asserts everything else is byte-identical). Scene-level regeneration is Phase 5 (E11-S04) | #43 (`4e174d9`), #48 (`d630ec7`), #49 (`cbab1f3`), #50 (`076712f`), #53 (`471d587`), #54 (`3bc70fa`): `PreserveStepAgent` + `POST /regenerations` across `course`, `module`, `lesson`, `assessment_item`, and `scene`, PG 16 JSONB byte-identity assertions, and UI regeneration dialogs across S07/S08/S09/S10 verified in 3-game E2E |
| E09-S04 | Version history and compare | Every change and regeneration creates a version. A diff view compares any two | #47 (`2071a94`), #50 (`076712f`): `apps/api/src/onebe_api/versioning.py`, `GET /courses/{id}/versions`, `GET /courses/{id}/versions/compare`, `HistoryPages.tsx` (`S15History` version snapshots + structured diff view), `Phase4ReviewHistory.test.tsx` |
| E09-S05 | Refinement agent | Regeneration requests carry designer instructions to the Content Refinement agent | #48 (`d630ec7`): `RefinementAgent` (`AgentRole.REFINEMENT`, `*_refine` responders) applies designer instructions to target artifacts (`test_phase4_regeneration.py`) |

### E10 QA and domain review [ws:ai] — Phase 4 — §5, §8
| ID | Story | Acceptance criteria | Evidence |
| --- | --- | --- | --- |
| E10-S01 | Automated QA report | Each course gets a report covering structure completeness, objective coverage and unverified-claim flags, valid against `contracts/qa-report`. Media check results are added in Phase 5 (E11-S07), including a map-layout check that flags any `tactical_map` whose title or labels match the game pack's map and location names (GAME_IP_POLICY guardrail 3; a test plants a real map name and expects a flag) | #44 (`3c517be`), #47 (`2071a94`), #50 (`076712f`), #53 (`471d587`): `evaluate_qa_report` (`agents/runtime.py`) produces `qa-report.schema.json`-valid reports covering structure, objective coverage, unverified claims, media assets presence, subtitle 2×42 rules, zero avatars, and `ip_safety.tactical_schematics` real-map leak detection (`test_phase5_media_api.py`, rendered in `ReviewPage.tsx` S12) |
| E10-S02 | Domain review [ws:experience] | A Domain Reviewer can comment on, approve or reject game accuracy per lesson and per course. The review checklist includes "no diagram reproduces a real map layout" (GAME_IP_POLICY guardrail 3), the main control for unlabelled redraws | #47 (`2071a94`), #50 (`076712f`): `POST /reviews` (`approved`/`changes_requested`/`rejected`, `lesson_comments`, `self_approval`), `POST /submit-review`, `ReviewListPage.tsx` (S19), `ReviewPage.tsx` (S12 with Guardrail 3 map/spatial verification checkbox & per-lesson comments), verified in Vitest & 3-game Playwright E2E |
| E10-S03 | Approval gate | Final export is refused until a Domain Reviewer has approved (API test) | #47 (`2071a94`), #50 (`076712f`): migration `0003_export_jobs`, `POST /courses/{id}/exports` returns `409` before approval and `202` after `approved`, tested in `test_phase4_edit_review.py`, `ExportPage.tsx`, `Phase4ReviewHistory.test.tsx`, and 3-game Playwright E2E |
| E10-S04 | QA dashboard [ws:experience] | A screen shows QA results and review status, with links to each issue's location | #47 (`2071a94`), #50 (`076712f`): `evaluate_qa_report` (`agents/runtime.py`, invoked in `courses.py`), `ReviewPage.tsx` & `S12QaReview.tsx` showing unverified claims first, objective coverage, review status, and deep links into lessons/assessments/curriculum |

### E11 Video pipeline: script, storyboard, scenes [ws:media] — Phase 5 — §6, §7
| ID | Story | Acceptance criteria | Evidence |
| --- | --- | --- | --- |
| E11-S01 | Script and storyboard | Each lesson gets a script and storyboard saved as scene specs valid against `contracts/storyboard-scene`. Storyboard rules ask for generic or fictional map layouts (GAME_IP_POLICY guardrail 3). Whether to add a `layout_basis` field to `tactical_map` is decided in the Phase 5 storyboard ADR | #52 (`aeecd53`), #53 (`471d587`): [ADR 0017](../adr/0017-storyboard-and-tts-pipeline.md) keeps `storyboard-scene.schema.json` unchanged without `layout_basis`; `MediaProductionAgent` + `media_service.py` persist schema-valid `StoryboardSceneRow` specs enforcing generic Guardrail 3 tactical layouts (`test_phase5_media_api.py`) |
| E11-S02 | Deterministic renderer | Diagrams, map schematics, text and motion graphics are rendered from code with the brand template. The same spec renders identically twice (hash test) | #52 (`aeecd53`): Manim CE + Cairo/Pillow `video/scenes.py` covers all 7 `SceneVisual` compositions (`title_card`, `bullet_points`, `tactical_map`, `diagram`, `chart`, `comparison`, `callout`) validated via `check_safe_area`; double-render determinism asserted by hash in `services/media/tests/test_phase5_media.py` |
| E11-S03 | Assembly | FFmpeg assembles 1920×1080, 30 fps, H.264 MP4, 2 to 5 minutes per lesson. ffprobe check in tests | Partial (#52 `aeecd53`, #53 `471d587`, #62 `5dc3a71`): `services/media` (`video/assemble.py`, `pipeline.py`, `test_phase5_media.py`) renders animated BT.709 `1920x1080` 30 fps `h264` + 48 kHz `aac` (`ffprobe` checked); `apps/api/src/onebe_api/media_service.py` + `apps/api/Dockerfile` (`ffmpeg` installed) assemble `1920x1080` H.264/AAC MP4s from lesson poster PNG + FFmpeg `loudnorm` (asserted via `ffprobe` in `test_phase6_export.py`), while live API/worker orchestration of `services/media` (`onebe-{env}-media-job`) remains decoupled (`FINAL_REVIEW.md`) |
| E11-S04 | Scene regeneration | One scene re-renders and re-assembles without re-rendering the others | #52 (`aeecd53`), #53 (`471d587`), #54 (`3bc70fa`): SHA-256 `spec_fingerprint` clip reuse (`reuse_clips=True`), `PUT /scenes/{id}`, `POST /regenerations` (`target_kind="scene"`), and S10 `Regenerate scene` dialog verified in `test_phase5_media.py`, `test_phase5_media_api.py`, and `Phase5MediaUi.test.tsx` |
| E11-S05 | Video workspace | Storyboard editor, scene preview and scene regeneration screen | #54 (`3bc70fa`): `VideoWorkspacePage.tsx` (`S10`) wired at `/courses/:courseId/videos` and `/courses/:courseId/lessons/:lessonId/video` with HTML5 `<video>`+`<track>`, scene preview (`BoardSchematic` & SVG), controlled narration/pause editor (`409` recovery), scene regeneration dialog, and `$0.00` telemetry (`Phase5MediaUi.test.tsx` & 3-game Playwright E2E) |
| E11-S06 | Render performance | One lesson video, including narration, renders in under 15 minutes (measured) | Partial (#52 `aeecd53`, `PHASE_5_REPORT.md`): local Manim/FFmpeg benchmark on `main` (`3bc70fa`) rendered 4-scene MP4+WAV+VTT in `4.032 s` full (`2.546 s` incremental 1-scene edit with `reuse_clips=True`) at `0` tokens / `0.0` GPU-s / `$0.00`; formal Cloud Run L4 staging acceptance moves to Phase 7 (`B-003`, `B-010`) |
| E11-S07 | Media QA checks | Automated checks on every video, with results in the QA report: 1920×1080, 30 fps, H.264 (ffprobe). Integrated loudness −16 LUFS ±1 LU and true peak at most −1 dBTP (ffmpeg ebur128). Subtitle cue start within 100 ms of its narration segment start. The file decodes end to end with no errors. Scene count equals storyboard scene count, so no scene is missing | #52 (`aeecd53`), #53 (`471d587`): `check_video_qa` (`services/media/src/onebe_media/qa.py`) verifies `ffprobe` geometry/fps/codecs, `ebur128` loudness (`-15.9 LUFS` / `-10.3 dBTP` observed), `<= 100 ms` VTT sync (`0.0003 s` observed), decode integrity, and scene clip counts; `evaluate_qa_report` checks `media.assets_present` and `accessibility.subtitles_2x42` |
| E11-S08 | No avatars or presenters | The storyboard contract has no human-presenter, avatar or lip-sync visual type. A release check confirms no such asset or model is in use (PRD §6) | #52 (`aeecd53`), #53 (`471d587`): `check_no_avatars` + `evaluate_qa_report` `ip_safety.no_avatars`, `test_phase5_media.py` / `test_phase5_media_api.py`, and repo binary/manifest scan confirming 0 avatar or lip-sync models/assets (`PHASE_5_REPORT.md`) |

### E12 Narration and subtitles [ws:media] — Phase 5 — §6
| ID | Story | Acceptance criteria | Evidence |
| --- | --- | --- | --- |
| E12-S01 | Narration | Narration uses the licence-verified open-weight TTS model from the ADR | Partial (#52 `aeecd53`, #53 `471d587`): pluggable `TtsProvider` interface (`KokoroTtsProvider`, `PiperTtsProvider`, deterministic 48 kHz `FakeTtsProvider` in `tts.py` & `media_service.py`) verified with 0 downloaded weights in git; real model-weight download & execution await PO decision `B-007` (Kokoro-82M vs Piper) |
| E12-S02 | Pronunciation lexicon | For every lexicon term, a unit test asserts that the phoneme string sent to the TTS model equals the lexicon entry. A listening check of each term per game pack is recorded in the Phase 5 report | Partial (#52 `aeecd53`): `apply_lexicon` unit-tested in `test_phase5_media.py` verifying exact Kokoro `[term](/IPA/)` and Piper `[[ IPA ]]` formatting across all entries in `bgmi.json`, `free-fire.json`, and `valorant.json`; human listening check of synthesized audio deferred until PO decides `B-007` |
| E12-S03 | Subtitles | Valid WebVTT, timed from the script and narration segment timings. Each cue starts within 100 ms of its narration segment start (E11-S07). No cue is longer than 2 lines or 42 characters per line | #52 (`aeecd53`), #53 (`471d587`): `split_vtt_chunks`, `wrap_vtt_lines`, `synthesize_storyboard_narration`, and `media_service.py` produce escaped 2×42 WebVTT timed cleanly within 100 ms (`0.0003 s` max delta measured in `PHASE_5_REPORT.md`; verified in `test_phase5_media.py` & `test_phase5_media_api.py`) |

### E13 Learning media [ws:media] — Phase 5 — §5, §6
| ID | Story | Acceptance criteria | Evidence |
| --- | --- | --- | --- |
| E13-S01 | Tactical diagrams and infographics | Code-generated SVG/PNG with the brand style. Original schematics only | #52 (`aeecd53`), #53 (`471d587`): `svg_diagram.py` (`render_tactical_map_svg`) + Cairo/Pillow `render_diagram_png` & `media_service.py` emit schema-validated SVG diagrams with generic Guardrail 3 tactical layouts (`test_phase5_media.py`, `test_phase5_media_api.py`) |
| E13-S02 | Slide deck per module | A PPTX and PDF slide deck per module, generated from code with the brand template | #35 (`2491a73`), #52 (`aeecd53`), #56 (`fc1231a`): `slides.py`, `deck_pdf.py`, and `ExportService` generate valid per-module `.pptx` and `.pdf` slide decks packaged into downloadable Export ZIPs (`test_phase6_export.py`) |
| E13-S03 | PDF handouts | A PDF handout per lesson, generated from code | #35 (`2491a73`), #52 (`aeecd53`), #56 (`fc1231a`): `handout.py` and `ExportService` generate valid per-lesson PDF 1.4 handouts packaged into downloadable Export ZIPs (`test_phase6_export.py`) |
| E13-S04 | Thumbnails | A course thumbnail and a video thumbnail per lesson, from code | #52 (`aeecd53`), #53 (`471d587`): `thumbnails.py` (`render_course_thumbnail`, `render_lesson_thumbnail`) + `media_service.py` emit code-rendered 16:9 / 320×180 PNG thumbnails (`test_phase5_media.py`, `test_phase5_media_api.py`) |
| E13-S05 | Generative images (only if needed) | Used only where code cannot do the job, with an ADR and a licence-verified model | Not needed in v1 (`CLAUDE.md` Rule 1 code-first templates cover all 7 storyboard visuals, diagrams, decks, handouts, and thumbnails without generative image models) |
| E13-S06 | Image and illustration preview [ws:experience] | A screen previews each generated image, diagram and slide at full size, reachable from the asset library and the lesson. Shows loading, empty and error states | #54 (`3bc70fa`): `AssetLibraryPage.tsx` (`/assets`, `S11`) + `VideoWorkspacePage.tsx` (`S10`) render loading, empty, error, and full-size `<Dialog>` previews (`<img>` SVG/PNG/thumbnails, `<video>`+`<track>`, `<audio>`, `<pre>` VTT/JSON, download links) verified in `Phase5MediaUi.test.tsx` & 3-game E2E |

### E14 Export and packaging [ws:platform] — Phase 6 — §5
| ID | Story | Acceptance criteria | Evidence |
| --- | --- | --- | --- |
| E14-S01 | Export ZIP | The ZIP contains a JSON manifest (validated), Markdown/HTML lessons, PDFs, MP4s, VTTs, PPTX/PDF slides and images | #56 (`fc1231a`): `ExportService` (`export_service.py`) packages deterministic ZIP containing `export-manifest.schema.json`-validated `manifest.json`, `NOTICE.txt`, Markdown/HTML lessons, assessments, multi-page PDF handouts, PPTX & PDF slide decks, MP4s, VTTs, SVG diagrams, and PNG thumbnails (`test_phase6_export.py`) |
| E14-S02 | Export screen | Shows package contents, approval status, progress and download | #58 (`f6f1c4b`): `ExportPage.tsx` (`S14` + `G4`) shows approval gate, package breakdown, trigger, size/SHA-256/expiry, live `Download ZIP` link, and export history table (`Phase6ExportSettings.test.tsx`, `phase6-export-settings-journey.spec.ts`) |
| E14-S03 | Package integrity | An automated test opens the ZIP, validates the manifest and plays/probes each MP4 | #56 (`fc1231a`) & #58 (`f6f1c4b`): `apps/api/tests/test_phase6_export.py` opens every ZIP, validates `manifest.json` against `export-manifest.schema.json`, checks every entry's SHA-256/non-traversal path/HTML escaping/PDF header/PPTX XML, probes MP4 streams with `ffprobe`, and verifies `410 Gone` expiry; `phase6-export-settings-journey.spec.ts` verifies end-to-end binary ZIP download (`PK\x03\x04`, `manifest.json`, `NOTICE.txt`) |

### E15 Brand and design system [ws:experience] — Phase 2 — §11
| ID | Story | Acceptance criteria | Evidence |
| --- | --- | --- | --- |
| E15-S01 | Brand identity | Logo and variations, app icon and favicon in `design/brand/`. Free-licensed fonts recorded | #33 (merged 9fb74cd): `design/brand/`, `build_logo.py`, `check_contrast.py`, `preview/brand-board.png`, Archivo OFL-1.1 |
| E15-S02 | Design tokens and design system doc | Colour, type, spacing, radius, shadow and motion tokens live in `design/` and are consumed by the frontend. `docs/DESIGN_SYSTEM.md` documents tokens, component specs, the Lucide usage guide and WCAG 2.2 AA rules. Colour pairs meet AA contrast (automated check) | #34 (merged 63b881b): `design/tokens/tokens.json`, `build.py --check` (26 contrast rules), `docs/DESIGN_SYSTEM.md`, ADR 0012 |
| E15-S03 | Component library | Components in code with a visual catalogue and visual regression tests | #35 (merged 2491a73) and #37 (merged 6e5bacd): `apps/web/src/components/`, Storybook 11 (313 stories), CI Visual regression (313 axe, 19 behaviour, 312 Linux baselines), ADR 0013 |
| E15-S04 | Video and slide templates | A video template renders a sample title, bullet and schematic-map scene. A slide template renders a sample PPTX and PDF. Both use the brand tokens, every asset's licence is recorded in `docs/THIRD_PARTY_LICENSES.md`, and the samples are included in the Phase 2 approval pack | #36 (merged 03ce7d4): `services/media/` (Manim CE, FFmpeg, python-pptx, ReportLab; 119 tests), 14 stills in `design/templates/samples/`, ADR 0014, `THIRD_PARTY_LICENSES.md` |
| E15-S05 | Icon and illustration usage | Lucide usage guide, empty-state illustrations. No emoji or placeholder icons | #35 (merged 2491a73) and #37 (merged 6e5bacd): `apps/web/src/components/icons.ts` (61 Lucide icons), `DESIGN_SYSTEM.md` §4, 5 schematic empty-state illustrations |
| E15-S06 | PO design approval | PO approves brand and designs at the end of Phase 2 (hard stop 1) | Approved by PO on 2026-12-11; all four pre-Phase-3 conditions verified and recorded in `docs/delivery/BLOCKERS.md` (`B-012`, `Q-10`, `Q-11`) |
| E15-S07 | User research and personas [ws:product] | Personas for Admin, Course Designer, Domain Reviewer and Viewer, each marked as based on the PRD and public research only until validated with GG Life users. No invented interviews | #29 (merged 3dbbfbe): `docs/research/USER_RESEARCH.md` |
| E15-S08 | Wireframes and high-fidelity designs | Every v1 screen in PRD §10 has a wireframe and a high-fidelity design, including loading, empty, error and success states. Part of the Phase 2 approval pack | #37 (merged 6e5bacd): `docs/design/WIREFRAMES.md`, `docs/design/SCREENS.md`, `apps/web/src/screens/` (S01–S23, 160 stories, 312 Linux baselines) |

### E16 Application shell and journey [ws:experience] — Phases 2–6 — §10, Rule 2
| ID | Story | Acceptance criteria | Evidence |
| --- | --- | --- | --- |
| E16-S01 | Journey map and IA | `docs/UI_UX_GUIDELINES.md` maps sign-in to export. Every screen has an entry, a next step and an exit | #31 (merged e790f1f): `docs/UI_UX_GUIDELINES.md` (S01–S23, journeys J1–J6, gaps G1–G12) |
| E16-S02 | App shell and navigation | Every v1 screen is reachable from the main navigation or a logical step in the flow. No orphan pages | #45 (`73cfb80`), #50 (`076712f`), #54 (`3bc70fa`), #58 (`f6f1c4b`): `ShellLayout.tsx` + `App.tsx` wire all live global & course sections (including Admin `Settings` `/settings/*` and error/gate routes `/account-not-allowed`, `/access-denied`); verified by crawler in `phase6-export-settings-journey.spec.ts` (`0` orphan pages, `0` dead ends) |
| E16-S03 | Screen states | Every screen has loading, empty, error and success states | #37 (`6e5bacd`), #45–#54, #58 (`f6f1c4b`): all live screens (`S01`–`S23`) and `ExportPage` / `SettingsPage` implement loading, empty, error, and success states (`Phase3Pages`, `Phase4*`, `Phase5MediaUi`, `Phase6ExportSettings`, and 313 Storybook stories) |
| E16-S04 | Accessibility | Meets WCAG 2.2 AA: automated axe checks report no violations on every screen, keyboard-only journeys pass end to end, focus is visible and not obscured, targets are at least 24×24 px, and AA contrast holds. A manual screen-reader pass is recorded per release | Partial (#35–#58): CI axe checks across 313 Storybook stories + Playwright E2E across every live route (`1280×800` & `768×1024`) pass with **0 WCAG 2.2 AA violations** (`17/17` E2E specs green); manual screen-reader pass moves to Phase 7 release gate (`E19-S05`) |
| E16-S05 | Responsive | Every screen works at tablet width (768 px) and above | #37–#58 (`f6f1c4b`): CI tablet baselines + Playwright route crawler verifying `<= 2px` horizontal overflow across desktop (`1280×800`) and tablet (`768×1024`) on all live screens (`phase6-export-settings-journey.spec.ts`) |
| E16-S06 | Dashboard, preview, history, asset library | Dashboard lists the user's courses with status and a start-new-course action. Course preview renders the course as a learner would see it. Generation history lists runs with status, cost and duration and links to each run. Asset library lists media by course and type with filters. Each matches its approved design, has all four states and is linked into the journey map | #45 (`73cfb80`) + #50 (`076712f`) + #54 (`3bc70fa`): Dashboard (`Home.tsx`), Course Preview (`PreviewPage`), History & Diff Compare (`HistoryPage`/`GlobalHistoryPage`), and live Asset Library (`AssetLibraryPage.tsx` at `/assets` with Game/Course/Type/Search filters and preview `<Dialog>`) are all live and tested |
| E16-S07 | Error and recovery | Dedicated error states with recovery actions (retry, resume, back) | #45–#54, #58 (`f6f1c4b`): `LoadError` retry actions, `RouteErrorBoundary` + session failure rendering `S20FullPage`, `/access-denied` (`S22AccessDenied`), `/account-not-allowed` (`S23AccountNotAllowed`), `NotFound` (`S21`), `POST /runs/{id}/resume`, `409` conflict recovery (`Phase6ExportSettings.test.tsx`, E2E) |
| E16-S08 | Journey audit | E2E tests walk full journeys. A link checker finds no dead ends | #45, #50, #54, #58 (`f6f1c4b`): 3-game Playwright suites + full desktop/tablet route & link crawler (`phase6-export-settings-journey.spec.ts`) walk all live routes with `0` dead ends, `0` console errors, `0` overflow, and `0` axe violations |

### E17 Game IP and content safety [ws:product] — Phases 1, 5 — §7
| ID | Story | Acceptance criteria | Evidence |
| --- | --- | --- | --- |
| E17-S01 | Publisher policy summary | `docs/research/GAME_IP_POLICY.md` summarises the Krafton, Garena and Riot policies from official sources | #27 (merged d29ad2d) |
| E17-S02 | GG Life research | `docs/research/GG_LIFE.md` uses public pages only, respects robots.txt and the gglife.app terms, and separates facts from assumptions | #27 (merged d29ad2d) |
| E17-S03 | No extracted assets | A release check confirms no official logos, maps, art, screenshots or audio exist in the repo or outputs | #52 (`aeecd53`), #53 (`471d587`), #56 (`fc1231a`): `check_tactical_map_names` + `evaluate_qa_report` `ip_safety.tactical_schematics`, repo binary scan (`0` `*.pak`/`*.upk`/weight files), and export ZIP manifest/file audit (`test_phase6_export.py`) |
| E17-S04 | Descriptive game names only | UI, generated content and exports use game names descriptively, with no logos or trade dress. Exports carry a non-affiliation notice. Any use beyond descriptive names has recorded PO approval (CLAUDE.md decision rights) | #52–#54, #56 (`fc1231a`), #58 (`f6f1c4b`): non-affiliation `NOTICE.txt` & manifest notice enforced and verified inside every exported ZIP (`test_phase6_export.py`, `phase6-export-settings-journey.spec.ts`) |

### E18 Cost, observability, performance [ws:platform] — Phases 1, 3–7 — §2, §12
| ID | Story | Acceptance criteria | Evidence |
| --- | --- | --- | --- |
| E18-S01 | Cost model | ADR with a monthly estimate for dev, staging and prod under USD 500, with assumptions | #25 (merged `b89ecbb`): [ADR 0009](../adr/0009-cost-model.md) (`≈ $175/month` projected total at 40 courses/month; refreshed projection note in `PHASE_3_REPORT.md`; live revision after GCP benchmark moves to Phase 7) |
| E18-S02 | Cost per course in UI | The UI shows measured cost per course from run telemetry | Partial (#45 `73cfb80`): `GenerationMonitorPage.tsx` (S05) and History (S15) surface `telemetry.estimated_cost_usd` (`$0.00` locally); live GCP GPU cost figures await `B-003` / Phase 7 |
| E18-S03 | Performance tests | Measured against the PRD targets: under 20 min per text course, under 15 min per video | Partial (`PHASE_3_REPORT.md`, `PHASE_4_REPORT.md`, `PHASE_5_REPORT.md`): local `FakeModelClient` course runs (`0.16 s`) and local Manim/FFmpeg 4-scene video render (`4.032 s` full / `2.546 s` incremental 1-scene reuse) recorded; formal GCP L4 staging benchmarks move to Phase 7 (`B-003`, `B-010`) |
| E18-S04 | Licence register | Every dependency, asset, font and model is recorded in `docs/THIRD_PARTY_LICENSES.md` or `docs/MODEL_EVALUATION.md`. A CI licence check fails on licences not on the allow-list | Register: #25, kept current in every PR. CI gate: `scripts/check_licences.py` (#28) |
| E18-S05 | No paid AI APIs | The only model endpoints are the self-hosted server and local fakes. A CI check fails if a hosted commercial model SDK or API host appears in dependencies or config | `scripts/check_no_paid_ai.py` in CI (#28). The shared model client (`onebe_api.llm`, ADR 0015) has no API-key setting and talks only to the configured self-hosted server or the in-process fake |

### E19 Deployment, backup and release [ws:platform] — Phase 7 — §12, §13
| ID | Story | Acceptance criteria | Evidence |
| --- | --- | --- | --- |
| E19-S01 | Staging and production on GCP | Infrastructure as code. GPU scales to zero. Spot GPUs for batch. Budgets and alerts (PO approval required: hard stop 2) | Pre-deploy complete (#60 `619370d`, #61 `1e51641`, #62 `5dc3a71`): `infra/terraform/modules/onebe_env/` + `staging`/`production` stacks (Direct VPC Egress, scale-to-zero Cloud Run + `nvidia-l4` vLLM + GCE OIDC tokens, `CloudRunJobRunner` + `api_runs_worker` IAM, Spot Cloud Batch, Cloud SQL PG16, GCS `GcsHttpObjectStorage`, `$250` alerts-only budget), verified by `scripts/check_infra_policies.py`; live `terraform apply` gated on Hard Stop 2 (`B-003`) |
| E19-S02 | CI/CD | Deploys to staging on merge. Production only after PO approval | Pre-deploy complete (#61 `1e51641`, #62 `5dc3a71`): `.github/workflows/deploy-staging.yml` (variable-gated while `GCP_PROJECT_ID_STAGING` unset, WIF OIDC, `/health` & `/ready` smoke), `.github/workflows/deploy-production.yml` (manual + `production` Environment approval gate, cross-project digest promotion, pre-deploy DB backup, `--no-traffic` smoke), `zizmor` 0 findings |
| E19-S03 | Backup and restore | Daily DB backup, storage versioning, restore tested once with evidence | Partial (#60 `619370d`, #61 `1e51641`, #63): Terraform enables daily Cloud SQL PG16 backups + 7-day PITR (`database.tf`) and GCS object versioning (`storage.tf`); local DB backup/restore round-trip & GCS client tests pass (`test_phase7_ops_readiness.py`); live Cloud SQL PITR + GCS version restore drill awaits Hard Stop 2 (`B-003`) |
| E19-S04 | Rollback | Rollback tested once with evidence | Partial (#60 `619370d`, #61 `1e51641`, #63): `.github/workflows/deploy-production.yml` `action=rollback` shifts traffic cleanly + Alembic `upgrade`/`downgrade` round-trip verified in `test_db_integration.py` (CI PG16) and `test_phase7_ops_readiness.py`; live Cloud Run rollback drill awaits Hard Stop 2 (`B-003`) |
| E19-S05 | Release report | `docs/delivery/RELEASE_REPORT.md` covers every acceptance criterion with evidence. PO sign-off (hard stop 3) | Pre-deploy draft complete (`#63`): `docs/delivery/RELEASE_REPORT.md` documents PRD §13 items 1–8 with CI/local evidence and gaps; awaiting PO sign-off for Hard Stop 2 & Hard Stop 3 |
| E19-S06 | Monitoring and logging | Structured logs, uptime checks and error-rate and GPU-cost alerts in GCP (Cloud Logging and Monitoring free tier where possible) | Pre-deploy complete (#60 `619370d`, #61 `1e51641`): `CloudJsonFormatter` (`logging_config.py`) wired in API & worker (`test_phase7_ops_readiness.py`), Terraform `monitoring.tf` (`api_health`, `web_health`, 5xx rate, GPU active-time alert, `$250` billing budget) |
| E19-S07 | Deployment docs and runbook | `docs/DEPLOYMENT.md` and `docs/OPERATIONS_RUNBOOK.md` describe the real deployment, and a dry run following them succeeds | Pre-deploy docs complete (`#63`): `docs/DEPLOYMENT.md` and `docs/OPERATIONS_RUNBOOK.md` aligned with `5dc3a71` & `infra/terraform/`; live GCP bootstrap dry-run executes upon Hard Stop 2 approval |
| E19-S08 | Final organisation-wide review | `docs/delivery/FINAL_REVIEW.md` holds each workstream's findings with severity. All release blockers are fixed and re-tested | Pre-deploy & Post-Phase-7 audits complete (`#62` `5dc3a71`, `#63` `0781b93`, `#64`): `docs/delivery/FINAL_REVIEW.md`, `docs/delivery/POST_PHASE_7_AUDIT.md`, and `docs/delivery/RELEASE_READINESS_CHECKLIST.md` document verified status, UI/API copy alignment, and remaining staging/runtime gates |

### E20 Settings and administration [ws:experience] — Phase 6 — §3, §10
| ID | Story | Acceptance criteria | Evidence |
| --- | --- | --- | --- |
| E20-S01 | User and access management | Admin adds and removes allow-listed users and assigns roles. Audit-logged | #57 (`db9750c`) & #58 (`f6f1c4b`): `GET/POST /api/v1/users`, `PUT /api/v1/users/{id}`, atomic `AuditLogRow` via `UserService` (`test_phase6_security_admin.py`), live Users & Audit Log tab (`SettingsPage.tsx`, `Phase6ExportSettings.test.tsx`, `phase6-export-settings-journey.spec.ts`) |
| E20-S02 | Game pack settings | Admin enables or disables game packs and sees their patch versions | #57 (`db9750c`) & #58 (`f6f1c4b`): `game_pack_overrides` + `PUT /api/v1/game-packs/{pack_id}`, live Game Packs tab (`SettingsPage.tsx`) verifying reload persistence (`phase6-export-settings-journey.spec.ts`) |
| E20-S03 | Model configuration | Admin views and edits the model server config (endpoint, model ID, limits). Changes are audit-logged | Partial (#57 `db9750c`, #58 `f6f1c4b`, #64): `GET/PUT /api/v1/settings/models` (`AdminSettingsService`, rejecting paid-AI vendor domains + audit-logged `settings.models_updated`), live `SettingsPage.tsx` (`S18`) with `Runtime model routing` notice explaining that budget/GPU rates apply immediately while live `ModelClient` processes read `ONEBE_MODEL_*` env vars on startup |
| E20-S04 | Cost view | Admin sees cost per course and month to date (the GCP console covers infrastructure monitoring in v1) | #57 (`db9750c`) & #58 (`f6f1c4b`): `GET /api/v1/settings/cost` aggregating monthly telemetry + fixed baseline vs budget, rendered with `Meter` and per-course table in `SettingsPage.tsx` (`S18`) |

## 3. Release acceptance (PRD §13) → stories

| # | Release criterion | Verified by |
| --- | --- | --- |
| 1 | 7-input flow for each of 3 games gives a full course with at least one video per module | E05-S01, E07-S01…S05, E11-S03, E16-S08 (E2E per game) |
| 2 | Everything editable. Scene, lesson and item regeneration works | E08-S03, E09-S01…S04, E11-S04, E11-S05 |
| 3 | Domain Reviewer approval works. Export ZIP opens and plays | E10-S02, E10-S03, E14-S01, E14-S03 |
| 4 | Every model in use has a recorded commercial-use licence check | E02-S02, E12-S01, E13-S05, E18-S04 |
| 5 | CI green. Scans clean of criticals | E02-S04, E03-S04, E03-S06 |
| 6 | Staging on GCP. Production config verified. Rollback tested. Cost projection within budget | E19-S01…S04, E18-S01 |
| 7 | Docs describe what was actually built | E01-S04; review checklist "Scope and truth", every PR |
| 8 | PO signs off a written release report with evidence links | E19-S05 |

## 4. Screen coverage (PRD §10) → stories

| Screen | Story |
| --- | --- |
| Sign-in | E03-S01 |
| Dashboard | E16-S06 |
| 7-input course wizard | E05-S01, E05-S02 |
| Generation monitor | E06-S06 |
| Curriculum editor | E09-S01 |
| Lesson editor | E09-S02 |
| Assessment builder | E08-S03 |
| Video workspace (storyboard, scene regeneration) | E11-S05 |
| Asset library | E16-S06, E13-S06 (image preview) |
| QA and review | E10-S04, E10-S02 |
| Course preview | E16-S06 |
| Export | E14-S02 |
| Generation history | E16-S06, E09-S04 |
| Settings (users, game packs, models) | E20-S01…S03 |
| Error and recovery states | E16-S07 |

## 5. GitHub issues

One issue per epic, labelled `type:epic`, its owner `ws:*` and every `phase:*` it spans. The stories appear in each issue as a checklist. After editing this file, run `python3 scripts/sync_epic_issues.py` so the issues match it again.

| Epic | Issue |
| --- | --- |
| E01 Delivery foundation | [#2](https://github.com/ManikumarPokala/ONEBE/issues/2) |
| E02 Architecture and contracts | [#3](https://github.com/ManikumarPokala/ONEBE/issues/3) |
| E03 Authentication, roles and audit | [#4](https://github.com/ManikumarPokala/ONEBE/issues/4) |
| E04 Game packs and knowledge base | [#5](https://github.com/ManikumarPokala/ONEBE/issues/5) |
| E05 Course wizard and inference review | [#6](https://github.com/ManikumarPokala/ONEBE/issues/6) |
| E06 Workflow engine and runtime agents | [#7](https://github.com/ManikumarPokala/ONEBE/issues/7) |
| E07 Text course generation | [#8](https://github.com/ManikumarPokala/ONEBE/issues/8) |
| E08 Assessments | [#9](https://github.com/ManikumarPokala/ONEBE/issues/9) |
| E09 Editing and targeted regeneration | [#10](https://github.com/ManikumarPokala/ONEBE/issues/10) |
| E10 QA and domain review | [#11](https://github.com/ManikumarPokala/ONEBE/issues/11) |
| E11 Video pipeline: script, storyboard, scenes | [#12](https://github.com/ManikumarPokala/ONEBE/issues/12) |
| E12 Narration and subtitles | [#13](https://github.com/ManikumarPokala/ONEBE/issues/13) |
| E13 Learning media | [#14](https://github.com/ManikumarPokala/ONEBE/issues/14) |
| E14 Export and packaging | [#15](https://github.com/ManikumarPokala/ONEBE/issues/15) |
| E15 Brand and design system | [#16](https://github.com/ManikumarPokala/ONEBE/issues/16) |
| E16 Application shell and journey | [#17](https://github.com/ManikumarPokala/ONEBE/issues/17) |
| E17 Game IP and content safety | [#18](https://github.com/ManikumarPokala/ONEBE/issues/18) |
| E18 Cost, observability, performance | [#19](https://github.com/ManikumarPokala/ONEBE/issues/19) |
| E19 Deployment, backup and release | [#20](https://github.com/ManikumarPokala/ONEBE/issues/20) |
| E20 Settings and administration | [#21](https://github.com/ManikumarPokala/ONEBE/issues/21) |
