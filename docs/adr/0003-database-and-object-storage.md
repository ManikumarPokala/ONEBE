# ADR 0003: Database and object storage

- Status: Accepted
- Date: 2026-12-10
- Workstream: ws:platform

## Context
ONEBE stores users, the allow-list and roles, courses with full version history, generated documents (course, lesson, assessment item, storyboard scene, QA report: all JSON validated against `contracts/`), workflow runs and steps, audit records and cost telemetry. Regeneration needs transactional updates that leave untouched parts byte-identical (PRD §9). Media (MP4, VTT, PNG/SVG, PPTX, PDF, ZIP) is large binary data. Backups must run daily, storage must be versioned, and restore must be tested (PRD §12). Local development must work without GCP (PRD §2).

## Database options

| | **A. PostgreSQL 16 (Cloud SQL)** | B. Firestore | C. AlloyDB / AlloyDB Express | D. SQLite |
| --- | --- | --- | --- | --- |
| Quality / fit | Relational integrity for users, versions and runs, plus JSONB for contract documents. Transactions. `SELECT … FOR UPDATE SKIP LOCKED` provides the job queue (ADR 0004). | No multi-document relational queries. Weaker fit for version history, joins and audit queries. No local parity without an emulator. | Postgres-compatible. Express scales to zero, but its regional availability and launch stage were contradictory on the pricing page (2026-12-10). | No concurrent writers across Cloud Run instances. Not viable for API plus workers. |
| Licence | PostgreSQL licence (permissive) | Proprietary managed service | Proprietary managed service | Public domain |
| Cost (2026-12-10, us-central1) | db-g1-small $25.55/mo, db-f1-micro $7.67/mo, SSD $0.17/GiB-mo. Can be stopped when idle. Shared-core has no SLA. | Free tier, then per operation | Standard from $0.141/vCPU-h, far above Cloud SQL shared-core | Free |
| Maintainability | Standard skills, Alembic migrations, same engine locally | Vendor-specific | Vendor-specific | Simple |

## Object storage options

| | **A. Google Cloud Storage** (local: filesystem adapter; integration tests: fake-gcs-server) | B. MinIO (S3-compatible, self-hosted) | C. Store blobs in Postgres |
| --- | --- | --- | --- |
| Quality / fit | Durable, versioning, lifecycle rules, signed URLs for downloads | Good S3 API, but self-hosted durability is our problem | Bloats the DB and backups. Poor for multi-GB video |
| Licence | Managed service. fake-gcs-server BSD-2-Clause | AGPL-3.0. Community repo **archived**, source-only (checked 2026-12-10) | n/a |
| Cost | $0.02/GiB-mo Standard. 5 GB free in US regions only | Compute plus disk | DB storage at $0.17/GiB-mo |
| Maintainability | Managed | Unmaintained community edition | Simple but does not scale |

## Decision
- **PostgreSQL 16** on Cloud SQL in GCP, and in Docker Compose (or a native install) locally.
  - Relational tables for identity, courses, versions, runs and steps, audit and telemetry.
  - Contract documents are stored as JSONB, always validated before write.
  - Migrations with Alembic.
- **Google Cloud Storage** for media and exports, behind a small `Storage` interface:
  - `local` backend: filesystem, the default for development.
  - `gcs` backend: used in GCP.
  - fake-gcs-server: used in CI integration tests for the GCS backend.
  - Downloads use short-lived signed URLs.
- Backups:
  - Cloud SQL automated daily backups with point-in-time recovery.
  - GCS object versioning on the exports bucket, with lifecycle rules that expire noncurrent versions (versioned copies are billed).
  - Intermediate render files are deleted after 30 days.
- Sizing (production db-g1-small vs SLA-covered db-custom-1-3840) is in ADR 0009 and needs PO approval with GCP access (hard stop 2).

## Consequences
- Large binaries never go in the database. The DB stores object keys and checksums.
- The restore test (Phase 7) covers both a Cloud SQL backup restore and a GCS version restore.
