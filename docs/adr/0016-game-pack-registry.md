# ADR 0016: Game pack registry: loading, failure handling and packaging

- Status: Accepted
- Date: 2026-12-11
- Workstream: ws:platform. Affects ws:ai (knowledge base and claim checks), ws:media (pronunciation lexicon, map-name QA check), ws:experience (wizard and Settings game list) and ws:quality (CI checks).

## Context
PRD §2 makes each game a plug-in game pack (config plus knowledge base), and E04-S01 says adding a game needs no code change. Phase 3, deliverable 2 (PR #41) adds `game_packs/<id>.json` files validated against `contracts/schemas/game-pack.schema.json` and a `GamePackRegistry` in the API. The independent review of PR #41 (round 1, finding 11) asked for the loader's design choices to be recorded, because they are code-structure decisions (CLAUDE.md). Three questions needed a decision:

1. What happens when one pack file is invalid?
2. Where do the packs live at runtime?
3. Where is the API image built from, now that it needs files outside `apps/api/`?

All options below use only the existing stack (FastAPI, `jsonschema`, Docker), so licence and cost are the same for every option: free, no new dependency, no GCP cost.

## Options

### 1. An invalid pack at startup

| | **A. Fail fast: the API does not start** | B. Skip the bad pack, log it, start without it |
| --- | --- | --- |
| Quality | A broken pack can never be served. The error names the file and the failing rule | Users silently lose a game; a course could be generated against a different pack set than the team expects |
| Detection | CI already validates every pack (the Contracts job runs `test_repo_game_packs_validate`, the API job runs the registry tests, and the Docker Compose job checks `/health` on the built image), so a bad pack is caught before merge | Needs log alerting to notice, which does not exist yet (Phase 6) |
| Availability | One bad file blocks a deploy. Cloud Run does not send traffic to a revision that fails to start, so the previous revision keeps serving (documented Cloud Run behaviour; not exercised yet because nothing is deployed, B-003) | A bad file never blocks a deploy |
| Maintainability | Simple: one code path | Needs a "degraded" state in the API, the UI and the health check |

### 2. Where packs live at runtime

| | **A. Baked into the API image** | B. Mounted volume or Cloud Storage bucket | C. Rows in PostgreSQL, edited from Settings |
| --- | --- | --- | --- |
| Quality | Each image has exactly one reviewed pack set; packs change only through a reviewed PR (independent review, contract tests) | Packs can change without review or tests | Editable in the UI, but needs an editor, validation and an audit trail per field |
| Reproducibility | A course's patch version maps to a git commit | Files can drift from git | History lives in the DB |
| Change cost | A pack change needs a rebuild and redeploy (minutes) | No redeploy | No redeploy |
| Maintainability | No new infrastructure | A bucket, sync and permissions to manage | A schema, migrations, an editor and its tests |
| Fit for v1 | Three packs, changed per patch (weeks apart), under 25 users (PRD §2) | Not needed at this rate | Planned in part: E20-S02 lets Admins enable or disable packs. That can be a DB override on top of option A later |

### 3. Docker build context for the API image

| | **A. Repository root (`.`), with explicit `COPY` paths** | B. `apps/api/` with copies of `game_packs/` and `contracts/schemas/` kept inside it | C. A separate data image |
| --- | --- | --- | --- |
| Quality | One source of truth for packs and schemas | Copies drift from the originals | One source, but two images to version together |
| Safety | The Dockerfile copies only `apps/api` sources, `alembic`, `game_packs` and `contracts/schemas`. The root `.dockerignore` excludes `.env*`, `.venv` and `node_modules` | Same | Same |
| Maintainability | The compose file and CI build with `context: .` | A sync step that someone will forget | More build plumbing |

## Decision
- **1A, fail fast.** `GamePackRegistry.from_dir` raises `GamePackError` for any invalid file (schema error, id not matching the file name, duplicate knowledge-base id, duplicate lexicon term, a `generic_terms` entry not listed, unreadable JSON, missing directory), and `create_app` lets it propagate, so the API does not start. CI runs the same checks first.
- **2A, packs baked into the image.** The registry loads `game_packs/` once at startup into immutable dataclasses. Endpoints return a fresh copy of each document (`GamePack.to_document`), so no request can change the cached pack. `ONEBE_GAME_PACKS_DIR` overrides the directory for local runs and tests. "No code change" (E04-S01) means no Python change; a new or changed pack still ships with a rebuild and redeploy.
- **3A, build context at the repository root.** `apps/api/Dockerfile` copies explicit paths only. The old `apps/api/.dockerignore` was removed because the root `.dockerignore` now applies.

## Consequences
- A malformed pack blocks deploys until it is fixed. That is intended: game accuracy (PRD §8) outranks shipping a pack change quickly.
- Enabling or disabling a pack from Settings (`E20-S02`) is now implemented via the `game_pack_overrides` PostgreSQL table (`0005_phase6_export_and_settings`) and `PUT /api/v1/game-packs/{pack_id}` (`Admin` only, audit-logged). Reviewed game-pack JSON files under `game_packs/` remain the read-only source of truth for content, while runtime overrides toggle visibility and block new course creation for disabled packs without affecting existing courses.
- Patch versions are checked by hand against official patch notes and recorded with `patch_source` and `patch_checked_at`. Keeping them current is a release-check task (GAME_IP_POLICY guardrail 6 and the Phase 7 re-check), not an automatic one.
- If packs ever need to change without a deploy (for example many more games, or daily meta updates), revisit option 2B or 2C.
