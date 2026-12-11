# Database Schema

ONEBE uses PostgreSQL 16 as its single operational data store (ADR 0003), managed through SQLAlchemy 2.0 ORM models (`apps/api/src/onebe_api/models.py`) and versioned Alembic migrations (`apps/api/alembic/versions/`).

When `ONEBE_DATABASE_URL` is unset (unit tests and zero-setup local runs), the API starts against an ephemeral in-memory SQLite database created from the same SQLAlchemy metadata. Every JSONB column uses `JSON().with_variant(JSONB(), "postgresql")`.

## Migration commands

```bash
# Apply migrations to head
uv run --directory apps/api python -m onebe_api.cli migrate

# Roll back one revision (or pass --target base)
uv run --directory apps/api python -m onebe_api.cli downgrade --target -1

# Seed or promote the first Admin account (idempotent, ADR 0008)
uv run --directory apps/api python -m onebe_api.cli seed-admin --email admin@example.com --name "GG Life Admin"
```

Every migration is verified in CI (`apps/api/tests/test_db_integration.py`) against a real PostgreSQL 16 database by running `upgrade head` → `downgrade base` → `upgrade head`.

## Tables (`0001_initial_schema`)

### 1. `users`
Allow-listed internal users, their roles, and their bound Google OIDC subject (`ADR 0008`, `E03-S01`, `E03-S02`).

| Column | Type | Constraints | Notes |
| --- | --- | --- | --- |
| `id` | `varchar(80)` | PK | Prefixed id (`usr_...`) |
| `email` | `varchar(320)` | UNIQUE, NOT NULL, indexed | Stored lowercase |
| `google_sub` | `varchar(255)` | UNIQUE, NULLABLE, indexed | Bound on first verified Google sign-in; stable identifier |
| `display_name` | `varchar(120)` | NOT NULL | User-facing name |
| `roles` | `jsonb` | NOT NULL | Non-empty list of roles (`admin`, `designer`, `reviewer`, `viewer`) |
| `active` | `boolean` | NOT NULL, default `true` | Deactivating revokes all active sessions |
| `created_at` | `timestamptz` | NOT NULL | UTC creation timestamp |
| `updated_at` | `timestamptz` | NOT NULL | UTC last update timestamp |
| `last_login_at` | `timestamptz` | NULLABLE | Updated on sign-in |

### 2. `sessions`
Server-side opaque sessions (`ADR 0008`).

| Column | Type | Constraints | Notes |
| --- | --- | --- | --- |
| `token_hash` | `varchar(64)` | PK | SHA-256 hex digest of the opaque `onebe_session` cookie token |
| `user_id` | `varchar(80)` | FK → `users.id` (`ON DELETE CASCADE`), indexed | Owner account |
| `created_at` | `timestamptz` | NOT NULL | Session creation time |
| `last_seen_at` | `timestamptz` | NOT NULL | Idle expiry reference |
| `expires_at` | `timestamptz` | NOT NULL, indexed | Absolute expiry deadline |

### 3. `audit_logs`
Append-only security and workflow audit trail (`PRD §12`, `E03-S03`).

| Column | Type | Constraints | Notes |
| --- | --- | --- | --- |
| `id` | `varchar(80)` | PK | Prefixed id (`aud_...`) |
| `actor_id` | `varchar(80)` | FK → `users.id` (`ON DELETE SET NULL`), NULLABLE, indexed | Acting user (null for CLI/unauthenticated refusals) |
| `actor_email` | `varchar(320)` | NULLABLE | Preserved snapshot even if actor is later edited |
| `action` | `varchar(80)` | NOT NULL, indexed | E.g. `auth.sign_in`, `auth.sign_in_refused`, `auth.sign_out`, `auth.email_changed`, `user.invited`, `user.updated`, `user.admin_seeded` |
| `target_kind` | `varchar(40)` | NOT NULL | E.g. `user`, `course`, `run`, `game_pack` |
| `target_id` | `varchar(80)` | NULLABLE | Affected entity id |
| `details` | `jsonb` | NOT NULL | Structured non-secret context |
| `created_at` | `timestamptz` | NOT NULL, indexed | UTC event timestamp |

### 4. `courses`
Course records, inputs, approved plan, current generated frame, and optimistic concurrency version (`E03-S05`, `E05`).

| Column | Type | Constraints | Notes |
| --- | --- | --- | --- |
| `id` | `varchar(80)` | PK | Prefixed id (`crs_...`) |
| `game_pack_id` | `varchar(40)` | NOT NULL, indexed | E.g. `bgmi`, `free_fire`, `valorant` |
| `game_patch_version` | `varchar(80)` | NOT NULL | Captured from the Game Pack at creation |
| `topic` | `varchar(140)` | NOT NULL | Course topic from wizard |
| `title` | `varchar(200)` | NULLABLE | Generated title once planned/framed |
| `status` | `varchar(40)` | NOT NULL, indexed | Lifecycle status (`draft`, `planned`, `generating`, `generated`, `in_review`, `approved`, `rejected`, `exported`) |
| `inputs` | `jsonb` | NOT NULL | Validated 7-input contract (`course-inputs.schema.json`) |
| `plan` | `jsonb` | NULLABLE | Validated editable `CoursePlan` (`course-plan.schema.json`) |
| `frame` | `jsonb` | NULLABLE | Course overview, modules, objectives, bibliography |
| `qa_report` | `jsonb` | NULLABLE | Latest deterministic QA report (`qa-report.schema.json`) |
| `version` | `integer` | NOT NULL, default `1` | Monotonic optimistic-concurrency version |
| `created_by` | `varchar(80)` | FK → `users.id` (`ON DELETE RESTRICT`), NOT NULL | Creator user id |
| `created_at` | `timestamptz` | NOT NULL | UTC creation timestamp |
| `updated_at` | `timestamptz` | NOT NULL, indexed | UTC last update timestamp |

### 5. `course_versions`
Immutable snapshots taken on plan edits, generation runs, manual edits, and review transitions (`E03-S05`, `E09-S04`).

| Column | Type | Constraints | Notes |
| --- | --- | --- | --- |
| `id` | `varchar(80)` | PK | Prefixed id (`ver_...`) |
| `course_id` | `varchar(80)` | FK → `courses.id` (`ON DELETE CASCADE`), NOT NULL | Parent course |
| `version` | `integer` | NOT NULL | Unique together with `course_id` |
| `reason` | `varchar(120)` | NOT NULL | Why this snapshot was taken |
| `snapshot` | `jsonb` | NOT NULL | Full serialized course state |
| `created_by` | `varchar(80)` | FK → `users.id` (`ON DELETE SET NULL`), NULLABLE | Author or system |
| `created_at` | `timestamptz` | NOT NULL | UTC timestamp |

### 6. `lessons`
Generated and edited lessons belonging to a course (`lesson.schema.json`).

| Column | Type | Constraints | Notes |
| --- | --- | --- | --- |
| `id` | `varchar(80)` | PK | Prefixed id (`les_...`) |
| `course_id` | `varchar(80)` | FK → `courses.id` (`ON DELETE CASCADE`), NOT NULL, indexed | Parent course |
| `module_id` | `varchar(80)` | NOT NULL, indexed | Owning module id |
| `order_index` | `integer` | NOT NULL | Display ordering within module |
| `title` | `varchar(200)` | NOT NULL | Lesson title |
| `payload` | `jsonb` | NOT NULL | Full validated `lesson.schema.json` document |
| `version` | `integer` | NOT NULL, default `1` | Optimistic-concurrency version |
| `created_at` | `timestamptz` | NOT NULL | UTC timestamp |
| `updated_at` | `timestamptz` | NOT NULL | UTC timestamp |

### 7. `assessment_items`
Quizzes and assignments linked to modules, lessons, and learning objectives (`assessment-item.schema.json`).

| Column | Type | Constraints | Notes |
| --- | --- | --- | --- |
| `id` | `varchar(80)` | PK | Prefixed id (`itm_...`) |
| `course_id` | `varchar(80)` | FK → `courses.id` (`ON DELETE CASCADE`), NOT NULL, indexed | Parent course |
| `module_id` | `varchar(80)` | NOT NULL, indexed | Owning module id |
| `lesson_id` | `varchar(80)` | NULLABLE | Optional owning lesson id |
| `item_type` | `varchar(32)` | NOT NULL | `mcq`, `short_answer`, `assignment`, `scenario` |
| `payload` | `jsonb` | NOT NULL | Full validated `assessment-item.schema.json` document |
| `version` | `integer` | NOT NULL, default `1` | Optimistic-concurrency version |
| `created_at` | `timestamptz` | NOT NULL | UTC timestamp |
| `updated_at` | `timestamptz` | NOT NULL | UTC timestamp |

### 8. `runs`
Durable generation, planning, and regeneration workflow runs (`ADR 0004`, `E06-S01`).

| Column | Type | Constraints | Notes |
| --- | --- | --- | --- |
| `id` | `varchar(80)` | PK | Prefixed id (`run_...`) |
| `course_id` | `varchar(80)` | FK → `courses.id` (`ON DELETE CASCADE`), NOT NULL, indexed | Target course |
| `kind` | `varchar(32)` | NOT NULL | `plan`, `full`, `regeneration` |
| `status` | `varchar(32)` | NOT NULL, indexed | `queued`, `running`, `succeeded`, `failed`, `cancelled` |
| `triggered_by` | `varchar(80)` | FK → `users.id` (`ON DELETE SET NULL`), NULLABLE | Initiating user |
| `telemetry` | `jsonb` | NOT NULL | Aggregated `tokens_in`, `tokens_out`, `gpu_seconds`, `render_seconds`, `wall_seconds`, `estimated_cost_usd` |
| `error` | `text` | NULLABLE | Terminal failure summary if failed |
| `created_at` | `timestamptz` | NOT NULL, indexed | UTC timestamp |
| `updated_at` | `timestamptz` | NOT NULL | UTC timestamp |

### 9. `run_steps`
Persisted DAG steps inside a run, enabling retries, lease recovery, and crash resume without repeating succeeded work (`ADR 0004`, `E06-S01`, `E06-S04`, `E06-S05`).

| Column | Type | Constraints | Notes |
| --- | --- | --- | --- |
| `id` | `varchar(80)` | PK | Prefixed id (`stp_...`) |
| `run_id` | `varchar(80)` | FK → `runs.id` (`ON DELETE CASCADE`), NOT NULL, indexed | Parent run |
| `step_key` | `varchar(80)` | NOT NULL | Unique per `run_id` |
| `agent` | `varchar(40)` | NOT NULL | Runtime agent name |
| `order_index` | `integer` | NOT NULL | Execution order |
| `depends_on` | `jsonb` | NOT NULL | List of upstream `step_key` values |
| `status` | `varchar(32)` | NOT NULL | `pending`, `running`, `succeeded`, `failed`, `skipped` |
| `attempts` | `integer` | NOT NULL, default `0` | Retry counter |
| `lease_expires_at` | `timestamptz` | NULLABLE | Lease timeout for crashed workers |
| `output` | `jsonb` | NULLABLE | Schema-validated step output |
| `telemetry` | `jsonb` | NOT NULL | Step-level token, latency, and cost metrics |
| `error` | `text` | NULLABLE | Last failure message |
| `started_at` | `timestamptz` | NULLABLE | UTC start time |
| `finished_at` | `timestamptz` | NULLABLE | UTC finish time |
