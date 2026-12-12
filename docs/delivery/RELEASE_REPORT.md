# ONEBE Release Report (`E19-S05`)

- **Release Target:** `v1.0.0-rc1` (Pre-Deployment Readiness — `main` commit `5dc3a71` + Phase 7 docs PR #63)
- **Status:** **Pre-Deployment Ready Offline — STOPPED at Hard Stop 2 & Hard Stop 3 awaiting Product Owner Sign-off**
- **GCP Spend to Date:** **`$0.00` USD** (zero GCP resources created or modified; zero `terraform apply` runs; zero paid AI APIs)

---

## 1. Release Readiness Summary

All repository code, contracts, automated test suites, security hardening (`docs/SECURITY.md`), offline GCP Infrastructure-as-Code (`infra/terraform/`), CI/CD pipelines (`.github/workflows/deploy-{staging,production}.yml`), operational runbooks (`docs/DEPLOYMENT.md`, `docs/OPERATIONS_RUNBOOK.md`), and the 6-workstream organization-wide audit (`docs/delivery/FINAL_REVIEW.md`) are complete and verified in CI.

Live cloud provisioning (`terraform apply`, **Hard Stop 2**), staging L4 GPU validation (`B-003`, `B-010`), live Cloud SQL PITR / Cloud Run rollback drills, TTS weight selection (`B-007`), and production cutover (**Hard Stop 3**) require explicit Product Owner authorization before execution.

---

## 2. PRD §13 Release Acceptance Criteria Verification

| # | PRD §13 Release Criterion | Current Verification Evidence | Status |
| :--- | :--- | :--- | :--- |
| **1** | 7-input flow for each of 3 games gives a full course with at least one video per module | `CourseWizardPage.tsx` (`S03`), `PlanReviewPage.tsx` (`S04`), `GenerationMonitorPage.tsx` (`S05`), 9 runtime agents (`agents/runtime.py`), and 3-game (`bgmi`, `free-fire`, `valorant`) API + Playwright E2E suites (`e2e/course-generation.spec.ts`, `e2e/phase5-media-workspace.spec.ts`) pass with `$0.00` fake/local pipeline; live L4 `< 20 min` / `< 15 min` staging benchmarks (`B-010`) and full `services/media` Manim+TTS job integration remain pre-cutover items (`FINAL_REVIEW.md`). | **Met offline / CI; Staging L4 & full media runtime pending (`B-003`, `B-007`, `B-010`)** |
| **2** | Everything editable. Scene, lesson and item regeneration works | Curriculum editor (`S07`), Lesson editor (`S08`, `E09-S02` primary fields + preserved secondary fields), Assessment builder (`S09`), Video workspace (`S10` scene edit + `target_kind="scene"` regen), `PreserveStepAgent` + PG 16 JSONB byte-identity checks (`test_phase4_regeneration.py`), Version Compare (`S15`), Vitest (`Phase4Editors`, `Phase5MediaUi`), and 3-game Playwright (`e2e/phase4-editing-review.spec.ts`) pass in CI. | **Met in code & CI** *(partial inline fields on S08 documented)* |
| **3** | Domain Reviewer approval works. Export ZIP opens and plays | `ReviewListPage.tsx` (`S19`), `ReviewPage.tsx` (`S12` with Guardrail 3 map check & per-lesson comments), `409` export approval gate (`E10-S03`), `ExportService` + `export-manifest.schema.json` ZIP generation (`ExportPage.tsx` `S14`), and `test_phase6_export.py` (with strict `ffprobe` H.264/AAC check) + `e2e/phase6-export-settings-journey.spec.ts` ZIP download verification pass in CI. | **Met in code & CI** |
| **4** | Every model in use has a recorded commercial-use licence check | `docs/MODEL_EVALUATION.md`, `docs/THIRD_PARTY_LICENSES.md`, `scripts/check_licences.py` (504 packages), and `scripts/check_no_paid_ai.py` pass in CI; zero TTS weights in git pending PO `B-007` choice (Kokoro-82M vs Piper). | **Met locally & CI (`B-007` PO ack pending for TTS weights)** |
| **5** | CI green. Scans clean of criticals | PR #62 (`5dc3a71`) passed **8/8** required GitHub CI checks (`API`, `Contracts`, `Docker Compose stack`, `End-to-end journey`, `Media templates`, `Security and policy`, `Visual regression`, `Web`); Gitleaks, OSV-Scanner, `zizmor` (0 findings), `test_route_guards.py`, and Playwright `@axe-core/playwright` (0 WCAG 2.2 AA violations) all green (`docs/SECURITY.md`). | **Met (`8/8` CI green, 0 criticals)** |
| **6** | Staging on GCP. Production config verified. Rollback tested. Cost projection within budget | **Code & IaC Complete:** `infra/terraform/` (`onebe_env` module + `staging`/`production`), `GcsHttpObjectStorage`, `CloudJsonFormatter`, `CloudRunJobRunner`, `deploy-{staging,production}.yml`, `DEPLOYMENT.md`, `OPERATIONS_RUNBOOK.md`, `scripts/check_infra_policies.py`, `test_phase7_ops_readiness.py` (DB backup/restore + Alembic rollback), and `ADR 0009` (`≈ $175/mo` at 40 courses/mo, `$250/mo` budget alert < `$500/mo` PRD cap). **Live GCP execution (`terraform apply`, live PITR restore & Cloud Run rollback drills) gated by Hard Stop 2 (`B-003`).** | **Offline IaC/CI complete; live GCP execution blocked on Hard Stop 2 (`B-003`)** |
| **7** | Docs describe what was actually built | `README.md`, `ARCHITECTURE.md`, `DATABASE_SCHEMA.md`, `DESIGN_SYSTEM.md`, `SECURITY.md`, `UI_UX_GUIDELINES.md`, `DEPLOYMENT.md`, `OPERATIONS_RUNBOOK.md`, `TRACEABILITY.md`, `BLOCKERS.md`, `CHANGELOG.md`, and `FINAL_REVIEW.md` aligned with `5dc3a71` under `REVIEW_CHECKLIST.md` "Scope and truth". | **Met (`#63`)** |
| **8** | PO signs off a written release report with evidence links | This report (`docs/delivery/RELEASE_REPORT.md`) compiled with complete evidence links and audit findings, awaiting PO sign-off. | **Pending PO Sign-off (Hard Stop 2 & 3)** |

---

## 3. Cost Summary & Financial Projection

| Item | Amount | Source / Evidence |
| :--- | :--- | :--- |
| **Actual GCP & AI Spend (Phases 1–7)** | **`$0.00` USD** | Zero GCP projects, buckets, DBs, or GPUs provisioned; zero paid AI SDKs or hosts (`scripts/check_no_paid_ai.py`); zero downloaded TTS weights (`B-007`). |
| **Projected Monthly Steady-State Cost** | **`≈ $175/mo` USD** (40 courses/mo assumption `Q-2`) | [ADR 0009](../adr/0009-cost-model.md), `gpu_rate_usd_per_hour = 1.05` (`admin_settings.py`, `courses.py`), scale-to-zero `vllm` L4 + Cloud Run + staging Cloud SQL scheduled stop/start (`terraform`). |
| **Alert & Budget Ceilings** | **`$250/mo` alert ceiling** (alerts at 50%/90%/100% actual, 100% forecast) vs **`$500/mo` PRD §2 cap** | `infra/terraform/modules/onebe_env/monitoring.tf`, enforced by `scripts/check_infra_policies.py`. |

---

## 4. Required Product Owner Sign-Off Checklists

### Gate A — Hard Stop 2 Authorization (Enable Staging Deployment on GCP)
- [ ] Approve GCP project ID(s), billing account, and `nvidia-l4` Cloud Run GPU quota (`B-003` / `Q-4`).
- [ ] Confirm target GCP region (`B-009`: `us-central1` vs `asia-south1`).
- [ ] Confirm TTS provider choice (`B-007`: Kokoro-82M Apache-2.0 provenance vs Piper public-domain voice) before uploading weights to `gs://<weights_bucket>/`.
- [ ] Review pre-cutover alignment priority (`FINAL_REVIEW.md` §3.3): whether `onebe-{env}-media-job` (`services/media`) must be triggered by `apps/api` before staging UAT vs post-staging cutover.
- [ ] Authorize Terraform bootstrap and first `.github/workflows/deploy-staging.yml` run following `docs/DEPLOYMENT.md`.

### Gate B — Hard Stop 3 Authorization (Production Launch)
- [ ] Staging E2E, live Google OIDC login, L4 performance benchmarks (`< 20 min` text, `< 15 min` video, `B-010`), Kokoro/Piper listening pass (`E12-S02`), manual screen-reader pass (`E16-S04`), Cloud SQL PITR restore (`E19-S03`), and Cloud Run rollback (`E19-S04`) completed with evidence on GCP staging.
- [ ] Resolve/acknowledge remaining governance items (`B-001` repo licence, `B-002` repo visibility, `B-006` game IP legal scope, `B-008` H.264 patents, PRD §14 `Q-1`–`Q-12`).
- [ ] Product Owner approves `production` GitHub Environment deployment in `.github/workflows/deploy-production.yml` and signs off below.

**Product Owner Sign-Off:** *(Pending — do not provision GCP resources or launch production without explicit PO authorization)*
