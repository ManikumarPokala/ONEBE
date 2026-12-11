# ONEBE contracts

Shared interfaces between workstreams. Producers and consumers both validate against these files, so frontend, backend, the runtime agents and the media pipeline agree on one shape.

| File | What it defines | PRD |
| --- | --- | --- |
| [schemas/common.schema.json](schemas/common.schema.json) | IDs, skill level, language, objective IDs, verification status, claims, generation metadata | §4, §8, §9 |
| [schemas/course-input.schema.json](schemas/course-input.schema.json) | The seven mandatory inputs, exactly | §4 |
| [schemas/course-plan.schema.json](schemas/course-plan.schema.json) | Inferences (duration, module count, formats, assessment types, media plan) shown for editing before full generation | §4 |
| [schemas/course.schema.json](schemas/course.schema.json) | Course frame and curriculum (modules → lessons → topics) | §5 |
| [schemas/game-pack.schema.json](schemas/game-pack.schema.json) | Game pack config, sourced patch version (or the literal `unverified`), source-tagged knowledge base, ONEBE policy notes kept apart from publisher facts, IPA pronunciation lexicon, and sourced real map/location names | §2, §8 |
| [schemas/lesson.schema.json](schemas/lesson.schema.json) | Lesson content: explanation, examples, tactical breakdowns, drills, routines, scenarios, claims | §5, §8 |
| [schemas/assessment-item.schema.json](schemas/assessment-item.schema.json) | Quiz items with explanations, and assignments with rubrics. Each maps to at least one objective | §5 |
| [schemas/storyboard-scene.schema.json](schemas/storyboard-scene.schema.json) | One declarative video scene: narration segments, a code-rendered visual and timed beats | §6, §7 |
| [schemas/qa-report.schema.json](schemas/qa-report.schema.json) | Automated QA checks, objective coverage, domain-review status | §5, §8 |
| [schemas/export-manifest.schema.json](schemas/export-manifest.schema.json) | Export ZIP `manifest.json`: course summary, file inventory with SHA-256 checksums, asset counts, and non-affiliation notice | §5, §13 |
| [openapi.yaml](openapi.yaml) | HTTP API **draft** (OpenAPI 3.1), reusing the schemas above | §3, §9, §10, §12 |

## Conventions

- JSON Schema draft 2020-12. Objects are closed (`additionalProperties: false` or `unevaluatedProperties: false`), so unknown fields are rejected, not ignored.
- `snake_case` field names. IDs are a prefix plus a ULID (`crs_…`, `mod_…`, `les_…`, `itm_…`, `scn_…`, `run_…`).
- Schemas reference each other by relative file name (`common.schema.json#/$defs/id`). They carry no `$id`, so file-based tools resolve references correctly.
- Long text is Markdown (CommonMark), rendered sanitised. Raw HTML is not allowed. Every text field, optional ones included, must contain a non-whitespace character when present (a test checks every string in the schemas and in `openapi.yaml`).
- Server-owned fields are never accepted from clients. Create and edit requests have their own schemas in `openapi.yaml` (`CourseEdit`, `LessonEdit`, `SceneEdit`, `AssessmentItemCreate`, `AssessmentItemEdit`). Claims arrive as `claimEdit` (text plus proposed sources). The server computes `verification` (PRD §8).
- `format` (for example `date-time`, `email`) is only an annotation in JSON Schema 2020-12. Validators must enable format checking, as the tests do (`FormatChecker` with `jsonschema[format-nongpl]`).
- Discriminated documents (assessment items by `type`, scene visuals by `kind`) use `if`/`then` instead of `oneOf`. Errors then point at the exact field, which the agents' repair loop needs.
- These schemas validate. Generation uses simplified per-type schemas derived from them, because model grammar backends support only part of JSON Schema (ADR 0010).
- Roles in `openapi.yaml` follow PRD §3. Writes to course content belong to `designer`, review decisions to `reviewer`, user and pack management to `admin`. A person can hold several roles.
- The course plan always includes the PRD §5 outputs (text, one video per lesson, slides per module, handouts). Only diagrams and infographics are optional.
- Storyboard coordinates are normalised to a 16:9 canvas (0 to 1, origin top-left). Maps are original schematics only (PRD §7).
- **Rules JSON Schema cannot express.** The producing service enforces these, with tests, in Phases 3 to 5:
  - Every `objective_id` used by a lesson, assessment item or rubric criterion exists in the course's `frame.objectives`.
  - Every `module_id` in `frame.pathway` exists in `modules`. Every module appears in the pathway.
  - IDs are unique within their scope: modules, lessons, option ids within an item, rubric level ids, scene element ids, narration segment ids.
  - Module and lesson `order` values are 1..n with no gaps.
  - Rubric `descriptors` keys equal the rubric's level ids.
  - Storyboard beats: `at_segment` names an existing narration segment and `element_id` an existing element. A title card exposes `title` and `subtitle`; a callout exposes `callout`.
  - Chart series have one value per category.
  - `course.status` agrees with the QA report's `review.status`: `approved` only after a Domain Reviewer approval, and `changes_requested` when the reviewer asks for changes. Status changes only through runs, reviews and exports, never through an edit.
  - Claim verification: on every save, new or changed claims are re-checked against the course's game pack knowledge base at its patch version. Only game-fact categories (`mechanics`, `weapons`, `maps`, `economy`, `roles`, `strategy`, `meta`, `rules`, `edition`) can verify a claim; `scope` and `ip_policy` entries never do. Unknown `source_ids` return 400. Client-proposed sources never make a claim verified on their own.
  - QA report: `summary` counts equal the counts of `checks` by status. `covered` is true exactly when both `lesson_ids` and `assessment_item_ids` are non-empty. `unverified_claims` equals the number of claims with status `unverified`.
  - Game packs: each pack file's `id` equals its filename stem (`<id>.json`); `knowledge_base[].id` values are unique within a pack; `pronunciation_lexicon[].term` values are case-insensitively unique within a pack; every `real_map_and_location_names.generic_terms` entry appears in `maps` or `locations`. A `named_expert` source's `name` must be the person's own name (the schema rejects only names that start with "GG Life"; reviewers check the rest).

## Examples and tests

- `examples/valid/<schema>.<case>.json` must validate. `examples/invalid/<schema>.<case>.json` must not, and each fails for one stated reason.
- Run: `cd contracts && uv run pytest`. The tests check:
  - every schema against the 2020-12 metaschema
  - every valid example passes
  - every invalid example fails with exactly the expected `(keyword, JSON path)`, listed in `EXPECTED_FAILURES`
  - the OpenAPI 3.1 document is valid
  - every `$ref` in the OpenAPI file and the schemas resolves (`openapi-spec-validator` alone misses some, such as request bodies)
  - every document schema is used by the API
  - every `/api` operation declares `x-onebe-roles` or is marked `x-onebe-public` (sign-in only, with `security: []`), and no course, run or export write is granted to `admin` or `viewer`
  - create and edit schemas (including `AssessmentItemCreate` and `AssessmentItemEdit`) reject every server-owned field (for example, a designer cannot send `status: approved`)
  - edit schemas require `base_version`, and hand-made assessment items need no server fields
  - clients cannot send a claim's verification status, only text and proposed sources
  - the assessment item's closed objects list every `itemBody` field
  - every string in the schemas and `openapi.yaml` rejects blank text (one listed exception: the whole-body error path in `Problem`)
- Example content under `contracts/examples/` uses game names descriptively and contains no real map or location names (PRD §7). Production game packs under `game_packs/` hold `real_map_and_location_names` solely as the denylist enforced by the automated map-layout QA check (`GAME_IP_POLICY.md` guardrail 3).

## Changing a contract

Conventions are decided in [ADR 0010](../docs/adr/0010-contract-conventions.md). A change to anything in this folder needs an ADR in `docs/adr/`, or a PR labelled `contract-change` that names every affected workstream (CLAUDE.md). Bump the version below and record the change in `CHANGELOG.md`.

| Version | Date | Change |
| --- | --- | --- |
| 0.1.0 | 2026-12-10 | First draft (Phase 1) |
| 0.1.1 | 2026-12-10 | `/ready` and `/api/v1/auth/dev-login` added, logout declares 403 (CSRF), `x-onebe-public` marks sign-in. Skeleton PR, label `contract-change`. |
| 0.2.0 | 2026-12-11 | Google OIDC start/callback, Admin allow-list users (`/api/v1/users`) and audit logs (`/api/v1/audit-logs`) endpoints and schemas; union-typed string blank-text check. PR #40, label `contract-change`. |
| 0.3.0 | 2026-12-11 | `schemas/game-pack.schema.json` (sourced patch version, source-tagged KB with `scope` and `ip_policy` reference categories, ONEBE policy notes, IPA lexicon, sourced real map/location names with `generic_terms`), `GET /api/v1/game-packs/{pack_id}` (400 on a malformed id), and `include_disabled` for Admins on `listGamePacks`. `GamePackSummary.patch_version` is the literal `unverified` when no official source confirmed the patch. PR #41, label `contract-change`. Affected workstreams: ws:platform, ws:ai, ws:media, ws:experience, ws:quality. |
| 0.4.0 | 2026-12-11 | `POST /api/v1/runs/{run_id}/resume` (`resumeRun`), `game_patch_version` on `CourseSummary`, `400` on `listCourses`, and `409` on `updateCoursePlan`. PR #44, label `contract-change`. Affected workstreams: ws:ai, ws:platform, ws:experience, ws:quality. |
| 0.5.0 | 2026-12-11 | `rejected` course status (`course.schema.json`), `qa-report` review metadata (`round`, `self_approval`, `lesson_comments`), `PUT /api/v1/courses/{course_id}/assessment-items/order`, `GET /api/v1/courses/{course_id}/versions` (`CourseVersionSummary`), `GET /api/v1/courses/{course_id}/versions/compare` (`CourseVersionDiff`), `POST /api/v1/courses/{course_id}/submit-review`, and `409` conflict specs on reviews, regenerations, and assessment item writes. PR #47, label `contract-change`. Affected workstreams: ws:platform, ws:ai, ws:experience, ws:quality. |
| 0.6.0-draft | 2026-12-11 | Phase 5 media production and asset library endpoints: `POST /api/v1/courses/{course_id}/media` (`ProduceMediaRequest`, `MediaProductionResponse`), `GET /api/v1/courses/{course_id}/assets`, `GET /api/v1/assets` (`MediaAsset`, `MediaAssetKind`), and `GET /api/v1/assets/{asset_id}/content`. PR #53, label `contract-change`. Affected workstreams: ws:platform, ws:ai, ws:media, ws:experience, ws:quality. |
| 0.7.0-draft | 2026-12-12 | Phase 6.1 export ZIP packaging contract: `schemas/export-manifest.schema.json`, `GET /api/v1/courses/{course_id}/exports` (gap G4), `GET /api/v1/exports/{export_id}/download` (`410` on expired archive), and `ExportJob` package metadata (`course_version`, `size_bytes`, `sha256`, `manifest_summary`, `created_at`, `error`). PR #56, label `contract-change`. Affected workstreams: ws:platform, ws:media, ws:experience, ws:quality. |
| 0.8.0-draft | 2026-12-12 | Phase 6.2 Admin settings and game-pack management endpoints: `PUT /api/v1/game-packs/{pack_id}` (`GamePackToggle`), `GET/PUT /api/v1/settings/models` (`ModelSettings`, `ModelSettingsUpdate`, `ModelInUse`), and `GET /api/v1/settings/cost` (`CostSummary`, `CourseCostRow`). PR #57, label `contract-change`. Affected workstreams: ws:platform, ws:experience, ws:quality. |
