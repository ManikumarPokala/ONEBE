# ONEBE Release Readiness Checklist (`v1.0.0-rc1`)

Baseline verified at `main` `0781b93` + `fix/post-phase7-audit-ui-alignment`.  
**Current Gate Status:** **Gate A Passed (Offline / CI)** · **Blocked on Hard Stop 2 (GCP Staging)** and **Hard Stop 3 (Production Launch)**.

---

## A. Offline Code, Security & CI Gates (Complete)

- [x] Shared OpenAPI (`0.8.0-draft`) & JSON Schemas (`contracts/`): **113/113** contract tests pass (`POST_PHASE_7_AUDIT.md` §7).
- [x] Backend API (`apps/api`): `ruff format`, `ruff check`, `mypy src tests` (0 issues / 87 files), **257 passed** (13 env-var skips), PG16 migrations `0001`–`0005` + SIGKILL resume green in CI (`Run 48935762280`).
- [x] Web UI (`apps/web`): ESLint, `tsc -b`, Vitest (**13 files / 56 tests**), production build, Storybook `313` axe & `312` Linux baselines, and **17/17** 3-game Playwright + axe E2E tests pass (`0` WCAG 2.2 AA violations).
- [x] Media templates package (`services/media`): `ruff`, `mypy` (0 issues / 40 files), **141/141** render/QA tests pass.
- [x] Live UI / API copy alignment: removed stale Phase 3/5 strings on running stack, clarified FFmpeg vs standalone `services/media` status in `VideoWorkspacePage` & `admin_settings.py`, added `Runtime model routing` notice in `SettingsPage`, wired `PreviewPage` live asset playback (`MP4`/`VTT`/`SVG`), fixed `onebe_app` DSN user in `DEPLOYMENT.md` & `OPERATIONS_RUNBOOK.md`.
- [x] Security & policy scans: Gitleaks, OSV-Scanner, `zizmor` (`0` findings), `check_licences.py` (`504` packages), `check_no_paid_ai.py` (`0` paid AI hosts/SDKs), `check_infra_policies.py`, and route-guard checks all pass.
- [x] Zero GCP resources created (`$0.00` spent); Hard Stop 2 & Hard Stop 3 unbypassed.

---

## B. Pre-Staging Technical Fixes & Product Owner Decisions Required

- [ ] **PO Approval (`docker-compose.yml`):** Approve 3-line `worker` build-context fix (`context: .`, `dockerfile: apps/api/Dockerfile`) preserving line 14 (`127.0.0.1:5433:5432`).
- [ ] **Local IaC CLI validation:** Install `terraform >= 1.8` and run `terraform fmt -check -recursive` + `terraform validate` on `infra/terraform/environments/{staging,production}` (not executed locally; CLI absent).
- [ ] **Hard Stop 2 Authorization (`B-003`, `Q-4`, `B-009`):** PO approves GCP project ID, billing account, `nvidia-l4` Cloud Run GPU quota, and target region (`us-central1` vs `asia-south1`).
- [ ] **TTS Provider Decision (`B-007`):** PO selects Kokoro-82M (Apache-2.0 provenance ack) vs Piper before downloading/uploading TTS weights.
- [ ] **Media Worker Integration Decision (`FINAL_REVIEW.md` §3.3, `POST_PHASE_7_AUDIT.md` §4):** PO confirms whether staging UAT begins with API FFmpeg poster MP4 + cadence WAV (`services/media` standalone) or requires wiring `onebe-{env}-media-job` orchestration before staging UAT.
- [ ] **Governance & PRD §14 Open Items (`B-001`, `B-002`, `B-006`, `B-008`, `Q-1`–`Q-9`, `Q-12`):** Confirm repo licence, repo visibility, commercial game IP constraints, H.264 awareness, and open PRD §14 defaults.

---

## C. Staging Verification Gates (Execute Only After Hard Stop 2 Approval)

- [ ] `terraform init && terraform plan && terraform apply` in `infra/terraform/environments/staging` succeeds cleanly (`docs/DEPLOYMENT.md`).
- [ ] GitHub repository `staging` variables (`GCP_PROJECT_ID_STAGING`, WIF provider, deployer SA) populated and `.github/workflows/deploy-staging.yml` passes `/health` & `/ready` smoke checks.
- [ ] Google OAuth client configured (`https://<staging-web>/api/v1/auth/google/callback`), allow-list admin seeded (`seed-admin`), and real Google OIDC login + session revocation verified.
- [ ] Approved open-weight LLM + chosen TTS weights uploaded to `gs://<weights_bucket>/` (`HF_HUB_OFFLINE=1`); internal `vllm` L4 server passes JSON Schema enforcement & live 3-game generation tests.
- [ ] Staging performance targets measured and signed off (`B-010`): full text course `< 20 min`, lesson video render `< 15 min`, plus human TTS pronunciation listening check (`E12-S02`).
- [ ] Live operational drills executed and recorded (`E19-S03`, `E19-S04`): Cloud SQL PITR clone restore, GCS object version restore, and Cloud Run revision rollback (`OPERATIONS_RUNBOOK.md`).
- [ ] Manual screen-reader accessibility pass recorded (`E16-S04`).

---

## D. Production Launch Gates (Execute Only After Hard Stop 3 Approval)

- [ ] All Section C staging gates signed off in `docs/delivery/RELEASE_REPORT.md` with measured spend within `$500/mo` PRD ceiling (`$250/mo` alert ceiling verified).
- [ ] Admin `ModelConfigForm` runtime env sync process documented/automated or endpoint env vars locked in Terraform (`ONEBE_MODEL_*`).
- [ ] Product Owner grants explicit **Hard Stop 3** sign-off in `docs/delivery/RELEASE_REPORT.md` and approves the `production` GitHub Environment deployment in `.github/workflows/deploy-production.yml`.
- [ ] Production post-deploy `/health`, `/ready`, Google OIDC sign-in, and Monitoring/Budget alerts verified.
