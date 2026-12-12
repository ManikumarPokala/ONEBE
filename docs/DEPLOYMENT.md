# ONEBE Deployment Guide (`E19-S07`)

This document describes how ONEBE builds, configures, and deploys to Google Cloud Platform across isolated `staging` and `production` environments per ADR 0003, ADR 0005, ADR 0008, and ADR 0009.

> **Hard Stop 2 & 3 Notice:** As of Phase 7 preparation, **no Terraform stacks have been applied and zero GCP resources exist (`$0.00` spent)**. Execute the bootstrap steps below only after Product Owner approval of Hard Stop 2 (`B-003` / `Q-4`, `B-009`), and authorize production launches only after Hard Stop 3 sign-off.

---

## 1. Architecture Topology

Each environment (`staging` or `production`) provisioned by `infra/terraform/modules/onebe_env/` runs:

- **Web (`onebe-{env}-web`):** Cloud Run v2 service (`apps/web/Dockerfile.prod` built with `ARG VITE_AUTH_MODE=google`, non-root Nginx unprivileged listening on port `8080`, `min_instance_count = 0`). Serves the Vite React SPA (showing `Sign in with Google` and hiding dev role login) and reverse-proxies `/api/` and `/ready` to `onebe-{env}-api` via `API_UPSTREAM_SCHEME=https`, `API_UPSTREAM_HOST`, and `X-Forwarded-Host`, preserving a single origin for session cookies and CSRF tokens (`apps/web/nginx.conf.template`).
- **API (`onebe-{env}-api`):** Cloud Run v2 service (`apps/api/Dockerfile`, port `8000`, `min_instance_count = 0`, `ffmpeg` installed in runtime stage). Connects to Cloud SQL PostgreSQL 16 via Cloud SQL Auth Proxy mount (`/cloudsql`), GCS media/exports storage (`GcsHttpObjectStorage`), Secret Manager secrets, internal `vllm` over Direct VPC Egress (`network.tf` + GCE OIDC identity tokens in `OpenAICompatibleClient`), and dispatches `onebe-{env}-worker` via `CloudRunJobRunner` (`ONEBE_WORKER_JOB_NAME`, `roles/run.invoker`) when `ONEBE_ENGINE_INLINE_EXECUTION=false`.
- **vLLM GPU Server (`onebe-{env}-vllm`):** Cloud Run v2 (`google-beta`) service with `1× nvidia-l4`, `4 vCPU / 16 GiB`, `min_instance_count = 0`, `max_instance_count = 1`, `gpu_zonal_redundancy_disabled = true`, `ingress = INGRESS_TRAFFIC_INTERNAL_ONLY`, reading open-weight models read-only from `gs://<project>-onebe-{env}-weights/` (`HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`).
- **Cloud Run Jobs:**
  - `onebe-{env}-migrate`: runs `python -m onebe_api.cli migrate` before traffic cutover.
  - `onebe-{env}-worker`: runs `python -m onebe_api.cli worker --drain`.
  - `onebe-{env}-media-job`: `services/media/Dockerfile` (`4 vCPU / 8 GiB`) for batch media templates (`batch_spot.tf` provides an optional `c2d-highcpu-8` Cloud Batch `SPOT` job spec).
- **Database & Storage:** Cloud SQL `POSTGRES_16` (`db-f1-micro` in staging with Cloud Scheduler stop/start `22:00`/`08:00`; `db-g1-small` with `deletion_protection = true` in production), daily automated backups + 7-day PITR; GCS `media` bucket (versioned, `public_access_prevention = "enforced"`, 30-day `tmp/`/`intermediate/` cleanup, 30-day noncurrent `exports/` expiry) and `weights` bucket.

---

## 2. One-Time Bootstrap After Hard Stop 2 Approval

### 2.1 Verify Local Prerequisites
Install `gcloud` CLI, `terraform >= 1.8`, and `docker`. Run offline validation first:
```sh
python3 scripts/check_infra_policies.py
```

### 2.2 Provision Environment with Terraform
1. Create a remote Terraform state GCS bucket per environment (`backend.tf.example` -> `backend.tf`).
2. Copy `terraform.tfvars.example` -> `terraform.tfvars` in `infra/terraform/environments/staging/` (or `production/`) and set `project_id`, `billing_account_id`, `budget_alert_email`, `web_origin`, and initial image URIs.
3. Validate and apply:
   ```sh
   cd infra/terraform/environments/staging
   terraform init
   terraform plan -out=tfplan
   terraform apply tfplan
   ```
   Record the environment Terraform outputs (`api_url`, `web_url`, `media_bucket`, `sql_connection_name`, `wif_provider_name`, `deployer_service_account`) along with the deterministic weights bucket (`<project_id>-onebe-<env>-weights`) and Artifact Registry path (`<region>-docker.pkg.dev/<project_id>/onebe-<env>`).

### 2.3 Populate External Secrets & Model Weights
1. **Google OAuth Credentials:** Create a Web Application OAuth client in Google Cloud Console with authorized redirect URI:
   ```text
   https://<web_url_or_custom_domain>/api/v1/auth/google/callback
   ```
   Store the real client ID and secret (replacing the Terraform bootstrap placeholders without causing Terraform drift):
   ```sh
   printf '%s' "$CLIENT_ID" | gcloud secrets versions add onebe-staging-google-client-id --data-file=-
   printf '%s' "$CLIENT_SECRET" | gcloud secrets versions add onebe-staging-google-client-secret --data-file=-
   ```
2. **Open-Weight LLM Weights:** Upload the approved open-weight checkpoint (default `google/gemma-4-12B-it-qat-w4a16-ct`, Apache-2.0) into `gs://<weights_bucket>/<model_id>/`. Do not upload Kokoro TTS weights until `B-007` is resolved by the PO.
3. **Seed Initial Admin User:** `onebe-${ENV}-database-url` uses Cloud SQL's Unix socket (`?host=/cloudsql/<sql_connection_name>`), which resolves inside Cloud Run containers (`cloud_run.tf`). From a workstation, start `cloud-sql-proxy` on TCP `127.0.0.1:5432` (or mount `/cloudsql`) and pass a TCP proxy DSN, or run via Cloud Run Job override:
   ```sh
   cloud-sql-proxy --port=5432 "<sql_connection_name>" &
   # Password from: gcloud secrets versions access latest --secret=onebe-${ENV}-db-password
   ONEBE_DATABASE_URL="postgresql+psycopg://onebe_app:<DB_PASS>@127.0.0.1:5432/onebe" \
     uv run --directory apps/api python -m onebe_api.cli seed-admin \
       --email "<admin-email>" --name "<Admin Name>"
   ```

### 2.4 Configure GitHub Actions Repository Variables & Environment Gates
Configure the following non-secret repository **Variables** in GitHub Settings (`Settings -> Secrets and variables -> Actions -> Variables`):
- Staging: `GCP_PROJECT_ID_STAGING`, `GCP_REGION_STAGING` (`us-central1`), `GCP_WIF_PROVIDER_STAGING`, `GCP_DEPLOYER_SA_STAGING`
- Production: `GCP_PROJECT_ID_PRODUCTION`, `GCP_REGION_PRODUCTION` (`us-central1`), `GCP_WIF_PROVIDER_PRODUCTION`, `GCP_DEPLOYER_SA_PRODUCTION`

Create two GitHub Environments (`staging` and `production`), requiring manual Product Owner approval on `production` (**Hard Stop 3**).

**Cross-Project Artifact Promotion IAM:** When staging and production use separate GCP projects, grant the production deployer service account read access to the staging Artifact Registry repository so `.github/workflows/deploy-production.yml` can promote verified staging images by SHA digest:
```sh
gcloud artifacts repositories add-iam-policy-binding onebe-staging \
  --project="${GCP_PROJECT_ID_STAGING}" \
  --location="${GCP_REGION_STAGING}" \
  --member="serviceAccount:${GCP_DEPLOYER_SA_PRODUCTION}" \
  --role="roles/artifactregistry.reader"
```

---

## 3. Continuous Deployment Workflows

- **Staging (`.github/workflows/deploy-staging.yml`):** Triggers on push to `main` or manual dispatch, skipped automatically while `vars.GCP_PROJECT_ID_STAGING == ''`. Authenticates via WIF OIDC, builds & pushes `api`, `web` (`apps/web/Dockerfile.prod`), and `media` (`services/media/Dockerfile`) images tagged by `github.sha`, executes `onebe-staging-migrate`, updates Cloud Run services/jobs, and checks `/health` and `/ready`.
- **Production (`.github/workflows/deploy-production.yml`):** Manual `workflow_dispatch` only, gated by the `production` GitHub Environment reviewer:
  - `action: deploy` with `image_tag` (40-char staging-verified commit SHA): promotes images to `onebe-production` AR, resolves `@sha256:...` digests, triggers an on-demand Cloud SQL backup, runs `onebe-production-migrate`, deploys the API revision with `--no-traffic --tag=smoke`, checks `${smoke_url}/health` and `${smoke_url}/ready`, and routes `100%` traffic to `smoke`.
  - `action: rollback` with `rollback_revision`: shifts `100%` traffic back immediately and verifies `/health` and `/ready`.
