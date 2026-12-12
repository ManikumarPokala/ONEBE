# ONEBE Post-Phase-7 Independent Audit (`0781b93`)

- **Audited Baseline Commit (`main`):** `0781b93` (`PR #63` merged) · **Audit Remediation Branch:** `fix/post-phase7-audit-ui-alignment`
- **Roles Executed:** Principal Software Architect, Senior Full-Stack Engineer, DevOps Engineer, Security Auditor, Independent QA Lead
- **GCP Spend / Cloud Resources Created:** **`$0.00` USD** (**0** GCP resources created/modified; **0** `terraform apply` runs; **0** TTS weights downloaded; **Hard Stop 2 & Hard Stop 3 active**)

---

## 1. Executive Summary & Readiness Distinction

ONEBE's application core (authentication, RBAC, 7-input wizard, Procrastinate workflow engine, 9 logical agents, 3 game packs, editors, targeted regeneration, Domain Reviewer approval, ZIP export, admin settings) and offline GCP/CI/CD architecture are built and passing CI (`8/8` on `0781b93`). However, **"implemented/tested offline"** is **not** equivalent to **"integrated"** or **"staging/production verified"**:

1. **Why the running local app displayed stale Phase 3/5 messages:** All three strings (`"Video storyboarding and rendering arrive in Phase 5."`, `"Phase 3 generates text courses first"`, and `"Media storyboards, voiceover synthesis, slides, and Manim video renders are scheduled for Phase 5."`) had already been removed from `main` in PR #54 (`3bc70fa`), **but** the running local containers (`onebe-web-1`, `onebe-api-1`) were built `2026-12-11T18:07:45Z` (pre-PR #54, Alembic `0003_export_jobs`), continuing to serve old files over a preserved PostgreSQL volume (`2` courses, `3` users).
2. **Real UI / API copy misalignments found on `main` (`0781b93`) & fixed here:**
   - `VideoWorkspacePage.tsx:696` claimed `"Deterministic local Manim + FFmpeg 1080p MP4 assembly..."` even though `apps/api/src/onebe_api/media_service.py` runs FFmpeg poster-PNG/loudnorm assembly + cadence WAV while Manim/Kokoro/Piper live standalone in `services/media`.
   - `admin_settings.py:261-273` (`models_in_use`) reported `"Manim Community + FFmpeg"` and `"Kokoro-82M / Piper adapter (FakeTtsProvider active)"` without distinguishing active API runtime from standalone `services/media`.
   - `SettingsPage.tsx:955-988` saved `ONEBE_MODEL_*` settings to `platform_settings` without informing Admins that live `ModelClient` processes read startup environment variables and require restart to re-route.
   - `PreviewPage` (`CourseSubPages.tsx`) / `S13CoursePreview.tsx` always displayed static `<MediaPlaceholder>` boxes even when lesson MP4/VTT/SVG assets already existed.
   - `docs/DEPLOYMENT.md:58` & `docs/OPERATIONS_RUNBOOK.md:89` showed username `onebe` instead of `onebe_app` (`infra/terraform/modules/onebe_env/database.tf`).

### Phase 1–7 Status Matrix (Strict Verification Distinction)

| Phase | Implemented | Tested (Local & CI) | Integrated End-to-End | Staging Verified | Production Verified | Evidence & Honest Gaps |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **1 Foundation** | Yes | Yes (`contracts` 113, Compose CI) | Yes | No (`B-003`) | No (Hard Stop 3) | ADRs `0001`–`0011`, schemas `0.8.0-draft`, CI `8/8` (`48935762280`). |
| **2 Design & Brand** | Yes | Yes (`26` token + `25/25` contrast, `313` Storybook axe, `312` Linux baselines) | Yes | N/A | No | Hard Stop 1 approved (`B-012`); manual screen-reader pass open (`E16-S04`). |
| **3 Generation Core** | Yes | Yes (`FakeModelClient` + CI PG16 SIGKILL resume) | Yes (text pipeline; Ollama optional) | No (`B-003`) | No | Staging L4 `vllm` & `< 20 min` benchmark pending (`B-010`). |
| **4 Editing & Review** | Yes | Yes (`Phase4Editors`, `Phase4ReviewHistory`, 3-game Playwright) | Yes | No (`B-003`) | No | `LessonEditorPage` preserves secondary arrays on save (`E09-S02` partial inline fields). |
| **5 Media Production** | Partial runtime split | Yes (`services/media` 141 + `apps/api` media/export + 3-game E2E) | **Partial** (`apps/api` ≠ `services/media`) | No (`B-003`, `B-007`) | No | API executes FFmpeg poster MP4 + cadence WAV; `services/media` Manim/Kokoro/Piper is standalone & `B-007` blocks weights. |
| **6 Export & Hardening** | Yes | Yes (`test_phase6_*`, crawler/axe 0 violations, Gitleaks/OSV) | Yes (export ZIP, RBAC, Admin DB) | No (`B-003`) | No | Admin `ModelConfigForm` persists DB config; does not hot-reload startup `ModelClient`. |
| **7 Deployment & Ops** | Offline IaC & code only | Yes (GCS/log/CloudRunJob units, policy gate `15/15`, `zizmor` 0) | Partial (`terraform` CLI / GCP not run) | No (Hard Stop 2) | No (Hard Stop 3) | `docker-compose.yml` `worker` still points at `./apps/api` (`§5`); live GCP apply/PITR/rollback wait on PO (`B-003`). |

---

## 2. Frontend Stale-Message & UI Alignment Audit

### 2.1 Audit Search Findings (`apps/web/src`, `apps/api/src`)
- **Pre-PR #54 running container (`onebe-web-1`):** Confirmed via `docker inspect` (`Created: 2026-12-11T18:07:45Z`) and `docker exec` that `./apps/web/src/pages/CourseSubPages.tsx:38,42,53` inside the stale container still contained all 3 reported Phase 3/5 strings. Current git HEAD already removed them in `3bc70fa` (#54).
- **Comments/fixtures/test descriptions (`apps/web/src/screens/*`, `test/*`, `e2e/*`):** Remaining `"Phase 3"`/`"Phase 5"`/`"Placeholder"` hits in source are internal TypeScript JSDoc comments, CSS/test names, input `placeholder=` attributes, or Storybook design stories (`S10VideoWorkspace.stories.tsx`, `S11AssetLibrary.stories.tsx`, `S13CoursePreview.stories.tsx` — left intact to preserve the 312 Linux visual regression baselines).
- **Live UI/API misalignments fixed in this audit PR:**
  1. `apps/web/src/pages/VideoWorkspacePage.tsx:696`: updated `Rendered video and subtitles` description to accurately report FFmpeg 1080p H.264/AAC assembly, WebVTT captions, placeholder cadence audio, and standalone `services/media` Manim/TTS status.
  2. `apps/api/src/onebe_api/admin_settings.py:261-276`: updated `models_in_use` strings to accurately distinguish API runtime (`ffmpeg-poster-v1`, `cadence-placeholder-v1`) from standalone `services/media` (`manim-ce`, `Kokoro`/`Piper` adapters pending `B-007`).
  3. `apps/web/src/pages/SettingsPage.tsx:958-962`: added an explicit `<Alert tone="info" title="Runtime model routing">` clarifying immediate cost-rate application vs `ONEBE_MODEL_*` env var + restart requirement for live LLM routing.
  4. `apps/web/src/screens/S13CoursePreview/S13CoursePreview.tsx`, `S13CoursePreview.css`, & `apps/web/src/pages/CourseSubPages.tsx` (`PreviewPage`): wired `api.listCourseAssets(courseId)` so live `PreviewPage` renders real `<video controls>` + `<track kind="captions">` + SVG diagram previews when generated and directs designers to Video workspace / Export ZIP when not generated yet (while keeping `mediaPreview === undefined` in Storybook pixel-identical).
  5. Intentionally preserved `ExportPage.tsx` `Start export` clickable state when unapproved so the live UI & Playwright E2E continue proving the server `409` approval gate alongside the `"Export unlocks after approval"` banner.

---

## 3. Full Application Module Classification

| Module | Classification | Backend & DB Persistence | Honest Status Notes |
| :--- | :--- | :--- | :--- |
| **1. Authentication & Authorization** | **Implemented, tested & locally integrated** | `oidc.py`, `users.py`, `security.py`, `sessions` | Dev login + 4-role RBAC + CSRF + allow-list verified; Google OIDC `SignIn.tsx` built in `#62`; live Google IdP login waits on staging secrets (`B-003`). |
| **2. Dashboard (`S02`)** | **Fully implemented and verified** | `GET /api/v1/courses`, `GET /api/v1/game-packs` | Live filters, infinite pagination, status polling (`1s` during active runs). |
| **3. Course Creation (`S03`)** | **Fully implemented and verified** | `POST /api/v1/courses`, `POST /runs` (`plan`) | Strict `course-input.schema.json` validation; idempotent draft creation. |
| **4. Course Planning (`S04`)** | **Fully implemented and verified** | `GET/PUT /courses/{id}/plan`, `POST /runs` (`full`) | Plan autosave + flush before generation verified end-to-end. |
| **5. Curriculum (`S07`)** | **Fully implemented and verified** | `PUT /courses/{id}`, `versioning.py` | Module/lesson add/rename/reorder/delete, `409` conflict recovery, `POST /regenerations`. |
| **6. Lessons (`S08` read)** | **Fully implemented and verified** | `GET /courses/{id}/lessons/{lid}`, PG `lessons` | Verified in 3-game E2E and learner preview. |
| **7. Lesson Editor (`S08` edit)** | **Partially implemented** | `PUT /courses/{id}/lessons/{lid}` | Preserves all schema arrays on save (`toLessonEdit`), 1.0 s single-flight autosave + claim flows; inline edit UI covers primary fields (`tactical_breakdowns[0].title/steps`, `drills[0].title`, explanation, claims) while `examples`/`training_routines`/`scenarios`/`[1..]` stay read-only (`E09-S02`). |
| **8. Assessments (`S09`)** | **Fully implemented and verified** | `POST/PUT/DELETE/order` `/assessment-items` | Single-item regeneration + rubric support verified. |
| **9. QA & Review (`S12`/`S19`)** | **Fully implemented and verified** | `get_qa_report`, `submitReview`, `submit-review` | Unverified claim priority, Guardrail 3 checkbox, per-lesson comments, `self_approval`, `409` export gate. |
| **10. Preview (`S13`)** | **Implemented and verified** | `getCourse`, `getLesson`, `listAssessmentItems`, `listCourseAssets` | Updated in this PR to render live lesson MP4/VTT/SVG when available cleanly alongside text/assessments. |
| **11. Export (`S14`)** | **Fully implemented and verified** | `ExportService`, `export_jobs`, ZIP stream | `manifest.json`, `NOTICE.txt`, SHA-256, `ffprobe`-verified MP4, `410` expiry, download history; uses API-generated PDF/PPTX (`§4`). |
| **12. Run History (`S15`)** | **Implemented and verified (G1 interim)** | `listRuns`, `listVersions`, `compareVersions` | Global `/history` links to per-course histories (`G1` documented cleanly in `UI_UX_GUIDELINES.md`). |
| **13. Workflow Orchestration** | **Implemented; worker CI PG tested** | Procrastinate (`engine/`), `CloudRunJobRunner`, `_schedule_or_recover` | SIGKILL resume verified on CI PG16; live Cloud Run Job dispatch tested via `MockTransport` + unit tests (`B-003`). |
| **14. AI Agents** | **Implemented; fake/local verified** | 9 roles sharing `ModelClient` (`agents/`) | `FakeModelClient` verified in CI (`257` API tests); optional Ollama support; staging `vllm` L4 unmeasured (`B-003`, `B-010`). |
| **15. Model Configuration (`S18`)** | **Partially implemented (no hot reload)** | `platform_settings` JSONB, `AdminSettingsService` | Saves & audits config + enforces no-paid-AI rules, recalculates budget/cost (`1.05/h`), **does not** re-bind live process `ModelClient` without env update + restart. |
| **16. Media Production (backend)** | **Partially implemented / decoupled from `services/media`** | `MediaProductionAgent` + `media_service.py` vs `services/media` | See `§4` below: API builds poster-PNG MP4 + cadence WAV + stdlib PDF/PPTX; full Manim/ReportLab/`python-pptx`/Kokoro/Piper package sits standalone in `services/media`. |
| **17. Video Workspace (`S10`)** | **Implemented and verified** | `/scenes`, `POST /courses/{id}/media`, `target_kind="scene"` | HTML5 player + WebVTT, narration editor, `409` handling, telemetry; copy aligned to real FFmpeg output. |
| **18. Asset Library (`S11`)** | **Implemented and verified** | `GET /api/v1/assets`, `/assets/{id}/content` | Filters (game/course/type/search), preview modal (PNG/SVG/MP4/VTT/WAV), downloads. |
| **19. Storage (`storage.py`)** | **Implemented (local verified; GCS unit mocked)** | `LocalFilesystemStorage`, `GcsHttpObjectStorage` | Path traversal tested; live GCS JSON API + Cloud Run IAM awaits `terraform apply` (`B-003`). |
| **20. Admin & Platform Settings (`S16`/`S17`)** | **Fully implemented and verified** | `users`, `audit_logs`, `game_pack_overrides` | User invite/role/deactivate + immediate session revocation, cursor audit log, persistent pack toggles. |

---

## 4. Backend, AI, Orchestration & Media Pipeline Integration Audit

1. **Agent Runtime (`apps/api/src/onebe_api/agents/`):** All **9** PRD §9 logical roles (`Orchestrator`, `Research`, `InstructionalDesign`, `Curriculum`, `Content`, `Assessment`, `Qa`, `Refinement`, `MediaProduction`) register cleanly in `build_phase3_registry`, share one `ModelClient`, and enforce JSON Schema 2020-12 repair/retry before persistence (`engine/executor.py`).
2. **Orchestration, Recovery & Worker Execution:** Procrastinate (`engine/dispatch.py`, `migrations 0002`) handles leases, heartbeats, backoff retries, `sweep()`, `--drain`, and `resume_run`. `courses.py::_schedule_or_recover` catches `CloudRunJobRunner` failures cleanly (`WorkerDispatchError` → `503`, marks queued `RunRow` `failed`, restores `CourseRow.status`).
3. **LLM Provider Abstraction & Ollama/vLLM (`apps/api/src/onebe_api/llm/`):** `FakeModelClient` (CI/default local) and `OpenAICompatibleClient` (Ollama chat/JSON & vLLM `response_format` + GCE metadata OIDC ID token caching for internal Cloud Run) are implemented and unit-tested (`test_phase7_ops_readiness.py`). Live vLLM schema keyword behavior (`README.md` note) and `ONEBE_MODEL_BASE_URL` Ollama smoke (`test_llm_local_model.py`, skipped when unset) were not exercised here.
4. **Media Pipeline Disconnection (`MediaProductionAgent` / `media_service.py` vs `services/media`):**
   - `apps/api/pyproject.toml` **does not depend on `onebe-media`**, and `apps/api/src/` has **0 imports** of `onebe_media`.
   - `MediaProductionAgent` (`agents/media_agent.py`) generates schema-valid `storyboard-scene` specs via the shared `ModelClient` with Guardrail 3 checks.
   - `apps/api/src/onebe_api/media_service.py` renders SVG tactical diagrams (`152–175`), 320×180 PNG thumbnails (`227+`), **deterministic multi-tone cadence WAVs** (`render_placeholder_narration_wav` — *not* Kokoro/Piper neural speech), 2×42 WebVTT, and **FFmpeg-scaled `poster_png` 1080p H.264/AAC MP4 with `-af loudnorm=I=-16:TP=-1:LRA=11`** (`render_lesson_mp4`).
   - `apps/api/src/onebe_api/export_service.py` generates pure-stdlib Type1 Helvetica PDFs and raw OOXML PPTX ZIPs.
   - Meanwhile `services/media` (`onebe_media` — Manim CE animated scenes, Cairo/Pillow graphics, ReportLab + Archivo TTF PDFs, `python-pptx`, `KokoroTtsProvider`/`PiperTtsProvider` + ebur128 QA) and Terraform's `google_cloud_run_v2_job.media_job` (`CMD: python -c "import onebe_media.theme"`) exist independently and are **not invoked** by the API/worker yet.

---

## 5. Infrastructure & Docker Audit

- **Local CLIs verified:** `/usr/local/bin/docker` **is installed** (`B-004` moved to Resolved in `docs/delivery/BLOCKERS.md`); `terraform` and `gcloud` binaries are **not installed** locally (`terraform validate` / `plan` / `apply` unrun locally).
- **Local Docker health & preservation:**
  - `docker-compose.yml` line 14 preserves the user's intentional `"127.0.0.1:5433:5432"` port mapping cleanly.
  - Running containers `onebe-postgres-1`, `onebe-api-1`, and `onebe-web-1` are healthy (`200 OK` on `/health`, `/ready`, `/` with `2` courses and `3` users preserved cleanly across non-destructive API/Web refresh).
- **Proposed `worker` build-context fix (awaiting PO approval before editing `docker-compose.yml`):**
  - `docker-compose.yml:59-61` currently specifies `build: ./apps/api`, whereas `apps/api/Dockerfile:2,21-24` expects repo-root context `.` (`COPY game_packs`, `COPY contracts/schemas`, `COPY apps/api/...`), causing `docker compose --profile worker up --build` to fail.
  - Because `docker-compose.yml` holds uncommitted user port edits (`5433:5432`), it was left **untouched**. Recommended 3-line patch (for PO/user application or separate approved commit preserving line 14):
    ```yaml
    worker:
      build:
        context: .
        dockerfile: apps/api/Dockerfile
    ```
- **Terraform & CI/CD Workflows (`infra/terraform/`, `.github/workflows/`):**
  - Modular `staging` and `production` environments implement scale-to-zero Cloud Run, Direct VPC Egress, internal L4 `vllm`, Spot Cloud Batch, Cloud SQL PG16 (backups + PITR + staging off-hours schedule), GCS versioning, WIF OIDC, `$250` alerts-only budget, and pinned-SHA deploy/rollback workflows (`zizmor` 0 findings), validated by `scripts/check_infra_policies.py`. Live `terraform fmt`/`validate`/`plan` requires installing `terraform >= 1.8`.

---

## 6. Security, Quality & Reliability Audit

- **Verified:** Route-level RBAC guards (`tests/test_route_guards.py`), atomic `AuditLogRow` commits (`users.py`, `admin_settings.py`, `courses.py`, `export_service.py`, `media_service.py`), pure-ASGI `SecurityHeadersMiddleware`, path-traversal guards (`storage.py`, `export-manifest.schema.json`), rule-based paid-AI endpoint blocker (`validate_model_base_url` + `check_no_paid_ai.py`), licence gate (`504` packages checked), WCAG 2.2 AA axe checks (`0` violations across `313` stories & `17` Playwright E2E scenarios), and Gitleaks + OSV-Scanner green in CI.
- **No security regressions introduced;** zero critical/high vulnerabilities open (`docs/SECURITY.md`).

---

## 7. Verification Evidence & Test Results Executed in This Audit

| Suite | Exact Command Run | Outcome & Exact Counts |
| :--- | :--- | :--- |
| **Contracts** | `cd contracts && uv run pytest -ra` | **113 passed** (`12.41 s`) |
| **Media Engine** | `cd services/media && uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest -q` | **Passed:** `41` files formatted, ruff clean, mypy `0` issues (`40` files), **141 passed** (`34.52 s`, 1 `pydub`/`audioop` deprecation warning) |
| **API** | `cd apps/api && uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest -q` | **Passed:** `93` files formatted, ruff clean, mypy `0` issues (`87` files), **257 passed, 13 skipped** (`12` skipped without `ONEBE_TEST_DATABASE_URL`, `1` skipped without `ONEBE_MODEL_BASE_URL`/`ONEBE_MODEL_ID`; `248.48 s`) |
| **Web (Unit & Build)** | `pnpm --filter @onebe/web lint && pnpm --filter @onebe/web typecheck && pnpm --filter @onebe/web test -- --run && pnpm --filter @onebe/web build` | **Passed:** ESLint clean, `tsc -b --noEmit` clean, Vitest **13 files / 56 tests passed** (`7.35 s`), Vite build clean (`325 ms`) |
| **Web E2E & axe** | `ONEBE_E2E_API_PORT=18000 ONEBE_E2E_WEB_PORT=15173 pnpm --filter @onebe/web e2e` | **Passed:** **17 passed** (`4.2 m`), desktop (`1280x800`) + tablet (`768x1024`) crawler, `0` axe errors |
| **Policy, Licence & Design** | `check_no_paid_ai.py`, `check_licences.py`, `check_infra_policies.py`, `unittest discover -s scripts`, `tokens/build.py --check`, `check_contrast.py` | **Passed:** 0 paid-AI violations, **504 packages** (`8` recorded exceptions), IaC policy gate green, **15 script unit tests OK**, **26** token rules + **25/25** brand contrast pairs OK |
| **Docker Compose** | `docker compose config --quiet` + live container checks | **Passed:** Config valid; `onebe-postgres-1`, `onebe-api-1`, `onebe-web-1` `Up (healthy)` |
| **Terraform CLI** | `which terraform` | **Not run locally** (`terraform` & `gcloud` CLIs not installed; offline `check_infra_policies.py` passed) |
| **Baseline `main` CI** | Commit `0781b93` ([Run 48935762280](https://github.com/ManikumarPokala/ONEBE/actions/runs/48935762280)) | **8/8 checks passed** (`Contracts`, `Docker Compose stack`, `Security and policy`, `API` 11m31s, `Visual regression` 5m31s, `Web` 1m15s, `E2E` 4m46s, `Media templates` 1m44s) |

---

## 8. Remaining Technical Blockers, PO Decisions & Work Estimate

1. **PO Decisions Required (`docs/delivery/BLOCKERS.md`):**
   - **Hard Stop 2 / Infra (`B-003`, `Q-4`, `B-009`):** Approve GCP project ID, billing account, L4 GPU quota, region (`us-central1` vs `asia-south1`), and install `gcloud` + `terraform`.
   - **TTS Model Provenance (`B-007`):** Choose Kokoro-82M vs Piper before downloading/uploading TTS weights.
   - **Runtime Architecture Scope Question:** Approve `docker-compose.yml` `worker` context fix (`§5`); decide whether staging UAT starts with current API FFmpeg poster MP4 + cadence WAV while `services/media` Manim/TTS worker integration completes, or require `onebe-{env}-media-job` wiring pre-staging.
   - **Governance (`B-001`, `B-002`, `B-006`, `B-008`, `Q-1`–`Q-9`, `Q-12`):** Repo licence & visibility, commercial game IP scope, H.264 awareness, Viewer exports (`Q-6`), self-approval (`Q-7`), reject state (`Q-9`), Free Fire edition (`Q-12`).
2. **Estimated Remaining Engineering Effort:**
   - **Before Staging Bootstrap (`~0.5–1 day`):** Apply approved 3-line `docker-compose.yml` `worker` fix; run `terraform fmt -check` & `terraform validate` once `terraform` CLI is installed.
   - **Staging Integration & Benchmarks (post Hard Stop 2, `~2–4 days`):** Provision Terraform staging stack, upload open-weight LLM + chosen TTS weights (`B-007`), run real vLLM L4 `<20m`/`<15m` benchmarks (`B-010`), run Cloud SQL PITR + GCS restore & Cloud Run rollback drills (`E19-S03`, `E19-S04`), wire `onebe-{env}-media-job` if required for v1 launch (`~2–3 days` additional if animated Manim + real TTS must run inside API workflow), manual screen-reader pass (`E16-S04`).
   - **Production Cutover (post Hard Stop 3, `~0.5 day`):** Apply production Terraform, configure OAuth secrets, run `deploy-production.yml`.

---

## 9. Hard Stop Compliance Statement

Confirmed: **`$0.00` GCP spend**, **zero** GCP projects, Cloud Run services/jobs, Cloud SQL instances, GCS buckets, or GPUs were created or changed, **zero** `terraform apply` commands ran, and **no production deployment or release occurred**. Both **Hard Stop 2** and **Hard Stop 3** remain strictly active.
