# ONEBE Final Organisation-Wide Review (`E19-S08`)

- **Baseline Commit (`main`):** `5dc3a71` (covering Phase 7 PRs [#60](https://github.com/ManikumarPokala/ONEBE/pull/60) `619370d`, [#61](https://github.com/ManikumarPokala/ONEBE/pull/61) `1e51641`, [#62](https://github.com/ManikumarPokala/ONEBE/pull/62) `5dc3a71`)
- **Review Method:** Independent 6-workstream audit conducted on `1e51641` across detached review worktrees, remediation of all blocking defects in PR #62 (`5dc3a71`), and independent re-audit on `5dc3a71` against `docs/PRD.md`, `CLAUDE.md`, `contracts/`, ADRs `0001`–`0017`, and `docs/delivery/REVIEW_CHECKLIST.md`.
- **GCP Cost Incurred:** **`$0.00` USD** (Hard Stop 2 & Hard Stop 3 strictly enforced; zero GCP resources provisioned, zero `terraform apply` runs).

---

## 1. Executive Verdict

**Pre-Deployment Code & Offline Readiness: APPROVED WITH REMAINING PRE-CUTOVER ITEMS.**

All **3 blocking release defects** identified during the initial 6-workstream audit on `1e51641` were fixed, independently re-reviewed (`approve with nits`), CI-verified (`8/8`), and merged to `main` in PR #62 (`5dc3a71`). Remaining items fall into two explicit categories documented honestly below:
1. **Should-fix / Partial Runtime Alignment** items (notably `docker-compose.yml` worker build context, live API-to-`services/media` engine integration if animated Manim/Kokoro/Piper assets are required at v1 launch, and `ModelClient` env-reload vs `platform_settings`).
2. **Hard Stop 2 & 3 / External Environment Gates** requiring Product Owner authorization and a GCP staging project (`B-003` / `Q-4`, `B-007`, `B-009`, `B-010`, and PRD §14 `Q-1`–`Q-9`, `Q-12`).

---

## 2. Blocking Defects Found on `1e51641` & Resolved in PR #62 (`5dc3a71`)

| ID | Workstream | Blocking Defect on `1e51641` | Resolution & Verification on `5dc3a71` | Status |
| :--- | :--- | :--- | :--- | :--- |
| **FR-B1** | `ws:platform` | `ONEBE_ENGINE_INLINE_EXECUTION=false` in deployed Cloud Run left queued runs undispatched with no Cloud Run Jobs trigger or API→Worker IAM permission. | Added `CloudRunJobRunner` (`apps/api/src/onebe_api/cloud_run_jobs.py`), `RunScheduler` Protocol, `WorkerDispatchError` (HTTP `503`), `_schedule_or_recover` status rollback (`courses.py`), `ONEBE_WORKER_JOB_NAME` (`config.py`, `main.py`, `cloud_run.tf`), `api_runs_worker` IAM (`iam.tf`), policy checks (`scripts/check_infra_policies.py`), and unit tests (`test_phase7_ops_readiness.py`). | **Fixed & re-tested** |
| **FR-B2** | `ws:experience` | `apps/web/src/pages/SignIn.tsx` only rendered the local dev role `<Select>`, locking out deployed Google OIDC users. | Updated `SignIn.tsx` to render primary `Sign in with Google` (`/api/v1/auth/google/start`), surface `?error=` OAuth refusal `<Alert>`, and hide dev login when `VITE_AUTH_MODE=google` (set in `apps/web/Dockerfile.prod`), verified in `apps/web/src/App.test.tsx`. | **Fixed & re-tested** |
| **FR-B3** | `ws:media` / `ws:platform` | `apps/api/Dockerfile` omitted `ffmpeg`, `render_lesson_mp4` did not composite lesson thumbnails/EBU R128 loudness reliably, and `test_phase6_export.py` skipped assertions if `ffprobe` errored. | Installed `ffmpeg` in `apps/api/Dockerfile` & CI `API` job, updated `render_lesson_mp4` (`media_service.py`) to composite `poster_png` (`1920x1080` `yuv420p`) + `-af loudnorm=I=-16:TP=-1:LRA=11`, and enforced strict `ffprobe` H.264/AAC assertions in `test_phase6_export.py`. | **Fixed & re-tested** |

---

## 3. Workstream Review Summary (`5dc3a71`)

### 3.1 Platform, Security & Infrastructure (`ws:platform`)
- **Verified controls:** `GcsHttpObjectStorage` (`apps/api/src/onebe_api/storage.py`), `CloudJsonFormatter` (`logging_config.py`), `CloudRunJobRunner` (`cloud_run_jobs.py`), modular Terraform (`infra/terraform/modules/onebe_env/` + `staging`/`production`), Direct VPC Egress (`ALL_TRAFFIC`), GCE OIDC identity tokens (`llm/openai_compatible.py`), Secret Manager references, Workload Identity Federation (`iam.tf`, zero static SA keys), Cloud SQL PG16 daily backups + 7-day PITR + staging off-hours stop/start, `$250` alerts-only budget, `.github/workflows/deploy-{staging,production}.yml` (`zizmor` 0 findings), and offline policy checks (`scripts/check_infra_policies.py`).
- **Remaining findings:**
  - `should-fix`: `docker-compose.yml` (`worker` service) still uses `build: ./apps/api` while `apps/api/Dockerfile` uses repo-root `COPY` paths (updated on `api`, missed on `worker`). Fix before running `docker compose --profile worker up --build` locally.
  - `nit`: `apps/web/nginx.conf.template` passes `$http_x_forwarded_proto` (populated by Cloud Run's GFE; empty on direct bypass) and `resume_run` relies on subsequent read `_sync_finished_runs` if `prior_status` was stale before dispatch failure.
  - `nit`: `contracts/openapi.yaml` does not yet document `503` on `/runs`, `/regenerations`, or `/resume` (deferred to a `contract-change` follow-up).

### 3.2 AI, Workflow Engine & Game Packs (`ws:ai`)
- **Verified controls:** All 9 logical agent roles share one `ModelClient` endpoint (`FakeModelClient` / Ollama / OpenAI-compatible vLLM with GCE OIDC tokens), JSON Schema 2020-12 strict output repair/retry, durable Procrastinate + PostgreSQL step graph with lease/heartbeat/resume and targeted byte-identical regeneration (`tests/test_engine.py`, `test_agents_and_courses.py`, `test_phase4_regeneration.py`), and source-tagged game packs (`bgmi` `4.7.0`, `free-fire` `1.134.1`, `valorant` `13.11`).
- **Remaining findings:**
  - `should-fix`: `admin_settings.py` now uses `gpu_rate_usd_per_hour = 1.05` everywhere (matching ADR 0009), and `PUT /api/v1/settings/models` persists `platform_settings`, **but** process-level `ModelClient` in `main.py` and `worker.py` reads startup `Settings` env vars and does not hot-reload on Admin UI updates (changing live model endpoints requires updating env vars/Terraform and rolling a new Cloud Run revision).
  - `blocked`: Live vLLM L4 GPU `nvidia-l4` deployment, JSON Schema enforcement validation on vLLM (`README.md` note), and `< 20 min` full text course benchmark (`B-003`, `B-010`).

### 3.3 Media Pipeline & Assets (`ws:media`)
- **Verified controls:** `services/media` (`onebe_media`, `141 passed` locally) implements all 7 storyboard Manim/Cairo scenes (`video/scenes.py`), BT.709 1080p30 H.264/AAC assembly (`video/assemble.py`), SHA-256 clip reuse, `KokoroTtsProvider`/`PiperTtsProvider`/`FakeTtsProvider` + 3-game IPA lexicons (`tts.py`), 2×42 WebVTT, ReportLab+Archivo PDF handouts/decks, `python-pptx` decks, thumbnails, and `ebur128` QA (`qa.py`), with zero downloaded TTS weights (`B-007`) and zero avatars/extracted game assets.
- **Remaining findings:**
  - `should-fix` / **Partial Runtime Integration**: `apps/api/pyproject.toml` does not depend on `onebe-media`, and `apps/api/src/onebe_api/media_service.py` / `export_service.py` currently execute lightweight stdlib/FFmpeg generators (poster PNG + `loudnorm` H.264/AAC MP4, deterministic sine-cadence WAV, pure-stdlib Type1 PDF/XML PPTX) rather than dispatching `onebe-{env}-media-job` (`services/media/Dockerfile`) or synthesizing real TTS audio (`B-007`). Connecting `onebe-{env}-media-job` and selecting `Kokoro-82M` vs `Piper` (`B-007`) are pre-launch integration items if full animated Manim/synthesized speech are required for initial deployment.
  - `blocked`: `< 15 min` L4/Cloud Run video render benchmark (`B-010`) and human pronunciation listening check (`E12-S02`, `B-007`).

### 3.4 Brand, Design System & Frontend Experience (`ws:experience`)
- **Verified controls:** `design/tokens/build.py --check` (`26` contrast rules), `design/brand/tools/check_contrast.py` (`25/25`), Storybook `313` axe & `312` Linux visual baselines, Playwright desktop (`1280×800`) + tablet (`768×1024`) route crawler (`0` axe violations, `0` orphan pages, `0` overflow), deployed Google OIDC Sign-in (`SignIn.tsx`), Export history/download (`S14`), and Admin Settings (`S16`–`S18`).
- **Remaining findings:**
  - `partial` (`E09-S02`): `LessonEditorPage.tsx` (`toLessonEdit`) preserves all secondary lesson arrays (`examples`, `training_routines`, `scenarios`, `tactical_breakdowns[1..]`, `drills[1..]`, `objective_ids`) across `PUT /lessons/{lid}`, while inline edit inputs target primary fields cleanly (`TRACEABILITY.md`).
  - `info`: Contract gaps `G1` (`/history` per-course navigation), `G2` (client-side `in_review` filter on `ReviewListPage`), `G6` (read-only draft inputs), `G9` (terminal `rejected` status), and `G12` (module/lesson-scoped deck/handout regen) remain documented accurately in `docs/UI_UX_GUIDELINES.md`.

### 3.5 Quality Assurance & Automated Verification (`ws:quality`)
- **Checks executed & observed directly on `main` (`5dc3a71`):**
  - PR #62 CI run on GitHub: **8/8 checks passing** (`API`, `Contracts`, `Docker Compose stack`, `End-to-end journey`, `Media templates`, `Security and policy`, `Visual regression`, `Web`).
  - `contracts`: **113 passed** (`uv run pytest -q`).
  - `services/media`: **141 passed** (`uv run pytest -q`).
  - `apps/api`: `ruff check .` passed, `ruff format --check .` (`93` files clean), `mypy src tests` (`0` issues across `87` files), `pytest -q` **257 passed, 13 skipped** (`12` PG16 integration tests skipped without `ONEBE_TEST_DATABASE_URL`, `1` live LLM test skipped without `ONEBE_MODEL_BASE_URL` / `ONEBE_MODEL_ID`), and `test_phase6_export.py` + `test_phase7_ops_readiness.py` **14 passed** with `ffmpeg`/`ffprobe`.
  - `apps/web` (verified against identical code on `beaaaf3`): `vitest` **13 test files / 55 tests passed**, `tsc -b --noEmit`, `eslint .`, `vite build` passed.
  - `scripts/`: `check_no_paid_ai.py` passed, `check_infra_policies.py` passed, `test_infra_policies.py` **5 passed** (`15` total `scripts/test_*.py` OK).
  - `design/`: `tokens/build.py --check` passed, `brand/tools/check_contrast.py` **25/25 ok**.
- **Blocked:** Live `terraform plan/apply`, Cloud SQL PITR + GCS version restore drill (`E19-S03`), Cloud Run revision rollback drill (`E19-S04`), staging E2E & performance suite (`B-010`), and manual screen-reader pass (`E16-S04`).

### 3.6 Product, Licensing & Governance (`ws:product`)
- **Verified controls:** Scope matches `docs/PRD.md` (`BGMI 4.7.0`, `Free Fire India 1.134.1`, `VALORANT 13.11`), zero extracted game assets, non-affiliation `NOTICE.txt` inside every exported ZIP, zero paid AI SDKs or hosts, zero avatars/lip-sync.
- **Open PO decisions & blockers (`docs/delivery/BLOCKERS.md`):** `B-001` (licence), `B-002` (repo visibility), `B-003` / `Q-4` (GCP access & Hard Stop 2), `B-006` (commercial game IP), `B-007` (Kokoro vs Piper), `B-008` (H.264 awareness), `B-009` (region `us-central1` vs `asia-south1`), and PRD §14 `Q-1`–`Q-9`, `Q-12`.
