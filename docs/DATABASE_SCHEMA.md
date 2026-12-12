# Database Schema

ONEBE uses PostgreSQL 16 as its single operational data store (ADR 0003), managed through SQLAlchemy 2.0 ORM models (`apps/api/src/onebe_api/models.py`) and versioned Alembic migrations (`apps/api/alembic/versions/`).

When `ONEBE_DATABASE_URL` is unset (unit tests and zero-setup local runs), the API starts against an ephemeral in-memory SQLite database created from the same SQLAlchemy metadata. Every JSON document column uses `JSON().with_variant(JSONB(), "postgresql")`.

## Migration commands

```bash
# Apply migrations to head
uv run --directory apps/api python -m onebe_api.cli migrate

# Roll back one revision (or pass --target base)
uv run --directory apps/api python -m onebe_api.cli downgrade --target -1

# Seed or promote the first Admin account (idempotent, ADR 0008)
uv run --directory apps/api python -m onebe_api.cli seed-admin --email admin@example.com --name "GG Life Admin"
```

Every migration is verified in CI (`apps/api/tests/test_db_integration.py`) against a real PostgreSQL 16 database by running `upgrade head` -> `downgrade base` -> `upgrade head`, and `alembic.autogenerate.compare_metadata` is tested to confirm zero schema drift between the migrations and `models.py`.

| Revision | Adds |
| --- | --- |
| `0001_initial_schema` | The nine domain tables below |
| `0002_workflow_engine` | Step-engine columns on `runs` and `run_steps` (ADR 0004 implementation notes) and the Procrastinate 3.12.0 job-queue schema (section 10) |
| `0003_export_jobs` | `export_jobs` table for domain-review approval gating and export tracking (`E10-S03`, `E14-S01`) |
| `0004_media_assets` | `storyboard_scenes` and `media_assets` catalog tables (`E11`, `E12`, `E13`) |
| `0005_phase6_export_and_settings` | Export artifact metadata columns (`storage_key`, `size_bytes`, `sha256`, `manifest_summary`, `error`) on `export_jobs`, plus `game_pack_overrides` and `platform_settings` (`E14`, `E20`) |

## Tables (`0001_initial_schema`)

### 1. `users`
Allow-listed internal users, their roles, and their bound Google OIDC subject (`ADR 0008`, `E03-S01`, `E03-S02`).

| Column | Type | Constraints | Notes |
| --- | --- | --- | --- |
| `id` | `varchar(72)` | PK | Prefixed ULID (`usr_...`) |
| `email` | `varchar(320)` | NOT NULL, unique index `ix_users_email` | Stored lowercase |
| `google_sub` | `varchar(255)` | NULLABLE, unique constraint `uq_users_google_sub` | Bound on first verified Google sign-in; stable identifier |
| `display_name` | `varchar(120)` | NOT NULL | User-facing name |
| `roles` | `jsonb` | NOT NULL | Non-empty list of roles (`admin`, `designer`, `reviewer`, `viewer`) |
| `active` | `boolean` | NOT NULL, default `true` | Deactivating revokes all active sessions |
| `created_at` | `timestamptz` | NOT NULL | UTC creation timestamp |
| `updated_at` | `timestamptz` | NOT NULL | UTC last update timestamp |
| `last_login_at` | `timestamptz` | NULLABLE | Updated on sign-in |

Indexes & constraints: unique index `ix_users_email (email)`, unique constraint `uq_users_google_sub (google_sub)`.

### 2. `sessions`
Server-side opaque sessions (`ADR 0008`).

| Column | Type | Constraints | Notes |
| --- | --- | --- | --- |
| `token_hash` | `varchar(64)` | PK | SHA-256 hex digest of the opaque `onebe_session` cookie token |
| `user_id` | `varchar(72)` | FK -> `users.id` (`ON DELETE CASCADE`), NOT NULL | Owner account |
| `created_at` | `timestamptz` | NOT NULL | Session creation time |
| `last_seen_at` | `timestamptz` | NOT NULL | Idle expiry reference |
| `expires_at` | `timestamptz` | NOT NULL | Absolute expiry deadline |

Indexes: `ix_sessions_user_id (user_id)`, `ix_sessions_expires_at (expires_at)`.

### 3. `audit_logs`
Append-only security and workflow audit trail (`PRD §12`, `E03-S03`).

| Column | Type | Constraints | Notes |
| --- | --- | --- | --- |
| `id` | `varchar(72)` | PK | Prefixed ULID (`aud_...`) |
| `actor_id` | `varchar(72)` | FK -> `users.id` (`ON DELETE SET NULL`), NULLABLE | Acting user (null for CLI or unauthenticated refusals) |
| `actor_email` | `varchar(320)` | NULLABLE | Preserved snapshot even if actor is later edited |
| `action` | `varchar(80)` | NOT NULL | E.g. `auth.sign_in`, `auth.sign_in_refused`, `auth.sign_out`, `auth.email_changed`, `auth.email_change_skipped`, `user.invited`, `user.updated`, `user.admin_seeded` |
| `target_kind` | `varchar(48)` | NOT NULL | E.g. `user`, `course`, `run`, `game_pack` |
| `target_id` | `varchar(120)` | NULLABLE | Affected entity id |
| `details` | `jsonb` | NOT NULL | Structured non-secret context |
| `created_at` | `timestamptz` | NOT NULL | UTC event timestamp |

Indexes: `ix_audit_logs_actor_id (actor_id)`, `ix_audit_logs_action (action)`, `ix_audit_logs_created_at (created_at)`.

### 4. `courses`
Course records, validated seven inputs, editable plan, generated course document, QA report, and optimistic concurrency version (`E03-S05`, `E05`).

| Column | Type | Constraints | Notes |
| --- | --- | --- | --- |
| `id` | `varchar(72)` | PK | Prefixed ULID (`crs_...`) |
| `game` | `varchar(64)` | NOT NULL | Game pack slug (e.g. `bgmi`, `free-fire`, `valorant`) |
| `game_patch_version` | `varchar(64)` | NOT NULL | Captured from the Game Pack at creation |
| `topic` | `varchar(240)` | NOT NULL | Course topic from wizard |
| `title` | `varchar(240)` | NULLABLE | Generated title once framed |
| `status` | `varchar(32)` | NOT NULL | Contract lifecycle status (`draft`, `planning`, `generating`, `in_review`, `changes_requested`, `approved`, `rejected`, `exported`, `failed`) |
| `version` | `integer` | NOT NULL, default `1` | Monotonic optimistic-concurrency version |
| `input_doc` | `jsonb` | NOT NULL | Validated 7-input contract (`course-input.schema.json`) |
| `plan_doc` | `jsonb` | NULLABLE | Validated editable `CoursePlan` (`course-plan.schema.json`) |
| `course_doc` | `jsonb` | NULLABLE | Full validated `course.schema.json` document (frame, modules, meta) |
| `qa_report_doc` | `jsonb` | NULLABLE | Latest deterministic QA report (`qa-report.schema.json`) |
| `created_by` | `varchar(72)` | FK -> `users.id` (`ON DELETE SET NULL`), NULLABLE | Creator user id |
| `created_at` | `timestamptz` | NOT NULL | UTC creation timestamp |
| `updated_at` | `timestamptz` | NOT NULL | UTC last update timestamp |

Indexes: `ix_courses_game (game)`, `ix_courses_status (status)`, `ix_courses_updated_at (updated_at)`.

### 5. `course_versions`
Immutable snapshots taken on plan edits, generation runs, manual edits, and review transitions (`E03-S05`, `E09-S04`).

| Column | Type | Constraints | Notes |
| --- | --- | --- | --- |
| `id` | `integer` | PK, autoincrement | Surrogate version row id |
| `course_id` | `varchar(72)` | FK -> `courses.id` (`ON DELETE CASCADE`), NOT NULL | Parent course |
| `version` | `integer` | NOT NULL | Course version number |
| `snapshot` | `jsonb` | NOT NULL | Full serialized course state |
| `actor_id` | `varchar(72)` | FK -> `users.id` (`ON DELETE SET NULL`), NULLABLE | Author or null for system |
| `reason` | `varchar(120)` | NOT NULL | Why this snapshot was taken |
| `created_at` | `timestamptz` | NOT NULL | UTC timestamp |

Indexes & constraints: `ix_course_versions_course_id (course_id)`, unique constraint `uq_course_versions_num (course_id, version)`.

### 6. `lessons`
Generated and edited lessons belonging to a course (`lesson.schema.json`).

| Column | Type | Constraints | Notes |
| --- | --- | --- | --- |
| `id` | `varchar(72)` | PK | Prefixed ULID (`les_...`) |
| `course_id` | `varchar(72)` | FK -> `courses.id` (`ON DELETE CASCADE`), NOT NULL | Parent course |
| `module_id` | `varchar(72)` | NOT NULL | Owning module id |
| `order_index` | `integer` | NOT NULL, default `0` | Display ordering within module |
| `version` | `integer` | NOT NULL, default `1` | Optimistic-concurrency version |
| `doc` | `jsonb` | NOT NULL | Full validated `lesson.schema.json` document |
| `updated_at` | `timestamptz` | NOT NULL | UTC timestamp |

Indexes: `ix_lessons_course_id (course_id)`, `ix_lessons_course_order (course_id, module_id, order_index)`.

### 7. `assessment_items`
Quizzes and assignments linked to modules, lessons, and learning objectives (`assessment-item.schema.json`).

| Column | Type | Constraints | Notes |
| --- | --- | --- | --- |
| `id` | `varchar(72)` | PK | Prefixed ULID (`itm_...`) |
| `course_id` | `varchar(72)` | FK -> `courses.id` (`ON DELETE CASCADE`), NOT NULL | Parent course |
| `module_id` | `varchar(72)` | NOT NULL | Owning module id |
| `lesson_id` | `varchar(72)` | NULLABLE | Optional owning lesson id |
| `order_index` | `integer` | NOT NULL, default `0` | Display ordering within module |
| `version` | `integer` | NOT NULL, default `1` | Optimistic-concurrency version |
| `doc` | `jsonb` | NOT NULL | Full validated `assessment-item.schema.json` document |
| `updated_at` | `timestamptz` | NOT NULL | UTC timestamp |

Indexes: `ix_assessment_items_course_id (course_id)`, `ix_assessment_course_order (course_id, module_id, order_index)`.

### 8. `runs`
Durable generation, planning, and regeneration workflow runs (`ADR 0004`, `E06-S01`).

| Column | Type | Constraints | Notes |
| --- | --- | --- | --- |
| `id` | `varchar(72)` | PK | Prefixed ULID (`run_...`) |
| `course_id` | `varchar(72)` | FK -> `courses.id` (`ON DELETE CASCADE`), NOT NULL | Target course |
| `kind` | `varchar(32)` | NOT NULL | `plan`, `full`, `regeneration` |
| `status` | `varchar(32)` | NOT NULL | `queued`, `running`, `succeeded`, `failed`, `cancelled` |
| `started_by` | `varchar(72)` | FK -> `users.id` (`ON DELETE SET NULL`), NULLABLE | Initiating user |
| `target_kind` | `varchar(32)` | NULLABLE | Regeneration target kind (e.g. `lesson`, `module`, `assessment_item`) |
| `target_id` | `varchar(72)` | NULLABLE | Regeneration target id |
| `instructions` | `text` | NULLABLE | Optional regeneration instructions, given to the target steps only |
| `parent_run_id` | `varchar(72)` | FK -> `runs.id` (`ON DELETE SET NULL`), NULLABLE | Regeneration: the run whose step graph was copied (0002) |
| `target_step_keys` | `jsonb` | NULLABLE | Regeneration: the step keys regenerated (0002) |
| `telemetry` | `jsonb` | NOT NULL | Aggregated `tokens_in`, `tokens_out`, `gpu_seconds`, `render_seconds` (sums over the run's steps) and `wall_seconds` (elapsed active time). `estimated_cost_usd` is added by the cost model work (E18-S02) |
| `created_at` | `timestamptz` | NOT NULL | UTC creation timestamp |
| `started_at` | `timestamptz` | NULLABLE | UTC execution start timestamp |
| `finished_at` | `timestamptz` | NULLABLE | UTC completion timestamp |

Indexes: `ix_runs_course_id (course_id)`, `ix_runs_status (status)`, `ix_runs_created_at (created_at)`, `ix_runs_parent_run_id (parent_run_id)`.

### 9. `run_steps`
Persisted DAG steps inside a run, enabling retries, lease recovery, and crash resume without repeating succeeded work (`ADR 0004`, `E06-S01`, `E06-S04`, `E06-S05`).

| Column | Type | Constraints | Notes |
| --- | --- | --- | --- |
| `id` | `integer` | PK, autoincrement | Surrogate step row id |
| `run_id` | `varchar(72)` | FK -> `runs.id` (`ON DELETE CASCADE`), NOT NULL | Parent run |
| `step_key` | `varchar(120)` | NOT NULL | Unique step key within `run_id` |
| `agent` | `varchar(48)` | NOT NULL | PRD §9 agent role (contract `Run.steps[].agent`) |
| `agent_name` | `varchar(80)` | NOT NULL, default `''` | Registered agent implementation that runs the step (0002) |
| `params` | `jsonb` | NOT NULL, default `{}` | Static step inputs, e.g. a lesson id (0002) |
| `output_schema` | `varchar(120)` | NULLABLE | JSON Schema id the output is validated against, e.g. `lesson.schema.json` (0002) |
| `order_index` | `integer` | NOT NULL, default `0` | Execution order |
| `depends_on` | `jsonb` | NOT NULL | List of upstream `step_key` values |
| `status` | `varchar(32)` | NOT NULL | `pending`, `running`, `succeeded`, `failed`, `skipped` |
| `attempts` | `integer` | NOT NULL, default `0` | Attempt counter |
| `max_attempts` | `integer` | NOT NULL, default `3` | Retry limit |
| `input_hash` | `varchar(64)` | NULLABLE | SHA-256 of the agent, schema, params and upstream outputs |
| `output_doc` | `jsonb` | NULLABLE | Schema-validated step output |
| `error` | `text` | NULLABLE | Last failure message |
| `telemetry` | `jsonb` | NOT NULL | Step-level token, latency, and cost metrics |
| `lease_expires_at` | `timestamptz` | NULLABLE | Lease expiry, renewed by the worker's heartbeat; an expired lease is reclaimed |
| `lease_owner` | `varchar(64)` | NULLABLE | Token of the attempt holding the lease (0002) |
| `available_at` | `timestamptz` | NULLABLE | Earliest start of the next attempt (retry backoff) (0002) |
| `source_step_id` | `integer` | FK -> `run_steps.id` (`ON DELETE SET NULL`), NULLABLE | Regeneration: the source step this row copies or replaces (0002) |
| `started_at` | `timestamptz` | NULLABLE | UTC start time |
| `finished_at` | `timestamptz` | NULLABLE | UTC finish time |

Indexes & constraints: `ix_run_steps_run_id (run_id)`, `ix_run_steps_status (status)`, unique constraint `uq_run_steps_key (run_id, step_key)`.

### 10. Procrastinate job queue (`procrastinate_*`)
Migration 0002 installs the Procrastinate 3.12.0 schema unmodified (`apps/api/alembic/versions/sql/procrastinate_3.12.0_schema.sql`): tables `procrastinate_jobs`, `procrastinate_events`, `procrastinate_periodic_defers` and `procrastinate_workers`, with their types, functions and triggers. ONEBE code never queries them except to count due jobs in the worker's drain mode. Each job names one step (`onebe.engine.execute_step`) or the periodic sweep, on queue `engine`. Successful jobs are deleted by the worker. The downgrade removes every Procrastinate object.

### 11. `export_jobs` (`0003_export_jobs`, `0005_phase6_export_and_settings`)
Tracks export job requests and packaged ZIP artifacts once a course has passed Domain Reviewer approval (`E10-S03`, `E14-S01`).

| Column | Type | Constraints | Notes |
| --- | --- | --- | --- |
| `id` | `varchar(72)` | PK | Prefixed ULID (`exp_...`) |
| `course_id` | `varchar(72)` | FK -> `courses.id` (`ON DELETE CASCADE`), NOT NULL | Approved course being exported |
| `course_version` | `integer` | NOT NULL | Course version exported |
| `status` | `varchar(32)` | NOT NULL | `queued`, `running`, `succeeded`, `failed` |
| `requested_by` | `varchar(72)` | FK -> `users.id` (`ON DELETE SET NULL`), NULLABLE | Requesting designer |
| `download_url` | `text` | NULLABLE | Relative download endpoint `/api/v1/exports/{id}/download` (`0005`) |
| `storage_key` | `text` | NULLABLE | Object storage key `exports/{course_id}/{export_id}.zip` (`0005`) |
| `size_bytes` | `integer` | NULLABLE | ZIP byte length (`0005`) |
| `sha256` | `varchar(64)` | NULLABLE | SHA-256 hex digest of the packaged ZIP (`0005`) |
| `manifest_summary` | `jsonb` | NULLABLE | Export manifest asset counts (`0005`) |
| `error` | `text` | NULLABLE | Failure detail if export assembly fails (`0005`) |
| `expires_at` | `timestamptz` | NULLABLE | Link expiration timestamp (7 days from creation) |
| `created_at` | `timestamptz` | NOT NULL | UTC creation timestamp |
| `updated_at` | `timestamptz` | NOT NULL | UTC last update timestamp |

Indexes: `ix_export_jobs_course_id (course_id)`, `ix_export_jobs_status (status)`.

### 12. `game_pack_overrides` (`0005_phase6_export_and_settings`)
Admin enable/disable persistence overrides keyed by `pack_id` (`E20-S02`).

| Column | Type | Constraints | Notes |
| --- | --- | --- | --- |
| `pack_id` | `varchar(40)` | PK | Game pack slug (`bgmi`, `free-fire`, `valorant`) |
| `enabled` | `boolean` | NOT NULL | Admin override for whether new courses may target this pack |
| `updated_by` | `varchar(72)` | FK -> `users.id` (`ON DELETE SET NULL`), NULLABLE | Admin who updated the override |
| `updated_at` | `timestamptz` | NOT NULL | UTC last update timestamp |

### 13. `platform_settings` (`0005_phase6_export_and_settings`)
Admin-configured operational settings such as model endpoint & monthly cost budget configuration (`E20-S03`).

| Column | Type | Constraints | Notes |
| --- | --- | --- | --- |
| `key` | `varchar(64)` | PK | Setting namespace key (e.g. `model_config`) |
| `value_doc` | `jsonb` | NOT NULL | Validated configuration JSON document |
| `updated_by` | `varchar(72)` | FK -> `users.id` (`ON DELETE SET NULL`), NULLABLE | Admin who last updated the setting |
| `updated_at` | `timestamptz` | NOT NULL | UTC last update timestamp |


