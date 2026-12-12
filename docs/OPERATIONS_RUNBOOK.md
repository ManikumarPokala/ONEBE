# ONEBE Operations Runbook (`E19-S07`)

Operational procedures for health verification, structured logging, database & object storage backup/restore, rollback, and budget alerting.

---

## 1. Health Checks & Monitoring

| Signal | Source / Endpoint | Normal Condition | Escalation / Alert |
| :--- | :--- | :--- | :--- |
| API liveness | `GET /health` | `200 {"status":"ok","version":...}` | Cloud Monitoring uptime check (`onebe-{env}-api-health`, 5m) |
| API DB readiness | `GET /ready` | `200 {"status":"ok","version":...}` (`SELECT 1` succeeds) | `503 Service Unavailable` alerts on Cloud SQL unreachable |
| Web SPA liveness | `GET /health` (Nginx port `8080`) | `200 {"status":"ok"}` | Cloud Monitoring uptime check (`onebe-{env}-web-health`, 5m) |
| API 5xx rate | Cloud Run metric `response_code_class = "5xx"` | `<= 5` errors / 60 s | Alert policy `onebe-{env} API HTTP 5xx Error Rate` (`ALIGN_SUM` 60s > 5) |
| GPU runtime tail | `vllm` `billable_instance_time` | Scales to zero (`0` idle instances) | Alert policy `onebe-{env} vLLM GPU Sustained Active Alert` (`> 2400s` in 3600s) |
| Monthly GCP spend | `google_billing_budget` (`$250` ceiling) | Alert-only notifications at `50%`, `90%`, `100%` actual & `100%` forecast | Notify `budget_alert_email` (`ADR 0009`) |

### Structured Logging (`apps/api/src/onebe_api/logging_config.py`)
In `staging` and `production` (`ONEBE_LOG_FORMAT=auto` or `json`), both `onebe_api.main` and `onebe_api.worker` emit single-line Cloud Logging JSON to `stdout`:
- Core keys: `timestamp` (UTC `Z`), `severity`, `logger`, `message`, optional `exception`.
- Safe telemetry fields (`run_id`, `course_id`, `storage_key`, etc.) pass through; keys containing `secret`, `token`, `password`, `authorization`, `cookie`, `api_key`, `private_key`, or `access_key` are redacted automatically.

Useful Cloud Logging filters:
```text
resource.type="cloud_run_revision" AND resource.labels.service_name="onebe-production-api" AND severity>=ERROR
resource.type="cloud_run_job" AND jsonPayload.logger="onebe_api.engine"
resource.type="cloud_run_job" AND resource.labels.job_name="onebe-production-worker"
```

- **Worker dispatch errors (`WorkerDispatchError` HTTP `503`):** If the Cloud Run Jobs API cannot start `onebe-{env}-worker`, `courses.py::_schedule_or_recover` marks the queued `RunRow` `failed` (recording `telemetry["dispatch_error"]`), restores `CourseRow.status` to its pre-dispatch state, and returns HTTP `503` (`application/problem+json`). Designers can retry directly without orphan `planning`/`generating` locks.

---

## 2. Backup & Restore Procedures (`E19-S03`)

### 2.1 Cloud SQL PostgreSQL 16 Backup & Restore
Automated daily backups run at `02:00 UTC` with `7` retained backups and `7` days of Point-in-Time Recovery (PITR) logs (`infra/terraform/modules/onebe_env/database.tf`).

1. **Create an on-demand backup before risky changes:**
   ```sh
   gcloud sql backups create --instance="onebe-${ENV}-pg16" --project="${PROJECT_ID}" --description="Manual pre-change backup"
   ```
2. **List available backups:**
   ```sh
   gcloud sql backups list --instance="onebe-${ENV}-pg16" --project="${PROJECT_ID}"
   ```
3. **Restore a backup (or PITR timestamp) to a verification / clone instance first:**
   ```sh
   gcloud sql instances clone "onebe-${ENV}-pg16" "onebe-${ENV}-pg16-restore" \
     --point-in-time="YYYY-MM-DDTHH:MM:SSZ" \
     --project="${PROJECT_ID}"
   ```
   Or restore in place from a backup ID after stopping writers:
   ```sh
   gcloud sql backups restore "<BACKUP_ID>" \
     --restore-instance="onebe-${ENV}-pg16" \
     --project="${PROJECT_ID}"
   ```
4. **Verify data integrity:** Run `onebe-api migrate` (confirms head revision) and spot-check `SELECT count(*) FROM courses;` and `GET /ready`.

*(Local/CI verification of SQLite online backup/restore round-trip & schema preservation is automated in `apps/api/tests/test_phase7_ops_readiness.py::test_database_backup_restore_and_alembic_rollback_roundtrip`.)*

### 2.2 Cloud Storage Object Version Restore
All GCS buckets enable object versioning (`storage.tf`). To restore a deleted or overwritten object (`exports/` retains noncurrent versions for 30 days; other prefixes for 14 days):
```sh
gcloud storage ls --all-versions "gs://${MEDIA_BUCKET}/exports/${COURSE_ID}/"
gcloud storage cp "gs://${MEDIA_BUCKET}/exports/${COURSE_ID}/${EXPORT_ID}.zip#<GENERATION>" \
  "gs://${MEDIA_BUCKET}/exports/${COURSE_ID}/${EXPORT_ID}.zip"
```

---

## 3. Rollback Procedures (`E19-S04`)

### 3.1 Instant Application Traffic Rollback
1. Identify the last healthy Cloud Run API revision:
   ```sh
   gcloud run revisions list --service="onebe-${ENV}-api" --region="${REGION}" --project="${PROJECT_ID}"
   ```
2. For production, dispatch `.github/workflows/deploy-production.yml` with:
   - `action`: `rollback`
   - `rollback_revision`: `onebe-production-api-<revision-suffix>`
3. Verify `/health` and `/ready` return `200`, and inspect Cloud Monitoring 5xx metrics for 5 minutes.

### 3.2 Schema Migration Rollback
Schema changes are backward-compatible where possible; if an emergency Alembic rollback is needed, either override the Cloud Run `onebe-${ENV}-migrate` job command or connect from a workstation via `cloud-sql-proxy` (since `onebe-${ENV}-database-url` targets `/cloudsql/<sql_connection_name>` inside Cloud Run):
```sh
cloud-sql-proxy --port=5432 "<sql_connection_name>" &
# Password from: gcloud secrets versions access latest --secret=onebe-${ENV}-db-password
ONEBE_DATABASE_URL="postgresql+psycopg://onebe_app:<DB_PASS>@127.0.0.1:5432/onebe" \
  uv run --directory apps/api python -m onebe_api.cli downgrade --target -1
```
*(Every revision `0001`–`0005` is verified round-trip in CI via `apps/api/tests/test_db_integration.py` on PostgreSQL 16 and `apps/api/tests/test_phase7_ops_readiness.py`.)*

---

## 4. Incident & Security Response

- **Suspected compromised session / unauthorized login:**
  1. Deactivate the user via Admin Settings UI (`S16`) or `PUT /api/v1/users/{id}` (`active: false`), which immediately revokes all server-side `SessionRow` records (`users.py`).
  2. Rotate `onebe-{env}-session-secret` in Secret Manager and trigger a new API revision to reload secrets cleanly.
  3. Inspect `GET /api/v1/audit-logs` (Admin Settings -> Users & Audit log) for correlated actions.
- **Runaway GPU cost alert (`onebe-{env} vLLM GPU Sustained Active Alert`):**
  1. Check active `runs` in `History` (`S15`) or PostgreSQL `runs` table for stuck jobs.
  2. Confirm `onebe-{env}-vllm` has `min_instance_count = 0` and `max_instance_count = 1`.
  3. If an unexpected caller is flooding generation, temporarily scale API concurrency or inspect Cloud Logging request logs.
- **Staging Out-of-Hours Database Recovery:**
  If testing staging outside `08:00–22:00 IST`, manually start Cloud SQL via Cloud Scheduler:
  ```sh
  gcloud scheduler jobs run onebe-staging-start-db --location="${REGION}" --project="${PROJECT_ID}"
  ```
