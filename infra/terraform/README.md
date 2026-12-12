# ONEBE GCP Infrastructure as Code (`infra/terraform/`)

Modular Terraform configuration implementing ADR 0003, ADR 0005, ADR 0008, and ADR 0009 across isolated `staging` and `production` environments.

> **Hard Stop 2 Status:** Nothing in `infra/terraform/` has been applied (`$0.00` spent). Do not run `terraform apply` until the Product Owner explicitly clears Hard Stop 2 (`B-003` / `Q-4`, `B-009`) and Hard Stop 3 (for production).

## Layout
- `modules/onebe_env/`: Reusable environment stack:
  - **Scale-to-zero Cloud Run & Direct VPC Egress**: `network.tf` (`$0/mo` VPC + subnet), `onebe-{env}-api`, `onebe-{env}-web` (proxying `/api/` and `/ready` to `api`), internal `onebe-{env}-vllm` (`1× nvidia-l4`, `min_instance_count = 0`, `max_instance_count = 1`, `gpu_zonal_redundancy_disabled = true`, `INGRESS_TRAFFIC_INTERNAL_ONLY`), plus jobs `migrate`, `worker`, and `media-job`.
  - **Cloud Batch Spot template** (`batch_spot.tf` / `templates/batch-spot-render.json.tftpl`): on-demand `c2d-highcpu-8` `SPOT` render specification.
  - **Cloud SQL PostgreSQL 16**: daily automated backups, 7-day PITR logs, staging off-hours Cloud Scheduler stop/start, production `deletion_protection = true`.
  - **GCS buckets**: `media` (30-day `tmp/`/`intermediate/` cleanup, 30-day `exports/` noncurrent expiry) and `weights` — both with uniform access, `public_access_prevention = "enforced"`, and object versioning.
  - **Security & Cost Guards**: Secret Manager bootstrap placeholders replaced out-of-band without drift, GitHub OIDC Workload Identity Federation scoped by repo & environment, Artifact Registry cleanup policy, uptime checks, 5xx & GPU alerts, and a `$250` alerts-only billing budget (`50%`/`90%`/`100%` actual + `100%` forecast).
- `environments/staging/`: `db-f1-micro` with off-hours stop/start enabled.
- `environments/production/`: `db-g1-small` with `deletion_protection = true`.

## Offline Validation (Zero Cloud Access)
```sh
python3 scripts/check_infra_policies.py
```

When `terraform` is installed (post-PO approval):
```sh
cd infra/terraform/environments/staging
terraform init -backend=false
terraform validate
```
