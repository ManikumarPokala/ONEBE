# ONEBE contracts

Shared interfaces between workstreams. Producers and consumers both validate against these files, so frontend, backend, the runtime agents and the media pipeline agree on one shape.

| File | What it defines | PRD |
| --- | --- | --- |
| [schemas/common.schema.json](schemas/common.schema.json) | IDs, skill level, language, objective IDs, verification status, claims, generation metadata | §4, §8, §9 |
| [schemas/course-input.schema.json](schemas/course-input.schema.json) | The seven mandatory inputs, exactly | §4 |
| [schemas/course-plan.schema.json](schemas/course-plan.schema.json) | Inferences (duration, module count, formats, assessment types, media plan) shown for editing before full generation | §4 |
| [schemas/course.schema.json](schemas/course.schema.json) | Course frame and curriculum (modules → lessons → topics) | §5 |
| [schemas/lesson.schema.json](schemas/lesson.schema.json) | Lesson content: explanation, examples, tactical breakdowns, drills, routines, scenarios, claims | §5, §8 |
| [schemas/assessment-item.schema.json](schemas/assessment-item.schema.json) | Quiz items with explanations, and assignments with rubrics. Each maps to at least one objective | §5 |
| [schemas/storyboard-scene.schema.json](schemas/storyboard-scene.schema.json) | One declarative video scene: narration segments, a code-rendered visual and timed beats | §6, §7 |
| [schemas/qa-report.schema.json](schemas/qa-report.schema.json) | Automated QA checks, objective coverage, domain-review status | §5, §8 |
| [openapi.yaml](openapi.yaml) | HTTP API **draft** (OpenAPI 3.1), reusing the schemas above | §3, §9, §10, §12 |

## Conventions

- JSON Schema draft 2020-12. Objects are closed (`additionalProperties: false` or `unevaluatedProperties: false`), so unknown fields are rejected, not ignored.
- `snake_case` field names. IDs are a prefix plus a ULID (`crs_…`, `mod_…`, `les_…`, `itm_…`, `scn_…`, `run_…`).
- Schemas reference each other by relative file name (`common.schema.json#/$defs/id`). They carry no `$id`, so file-based tools resolve references correctly.
- Long text is Markdown (CommonMark), rendered sanitised. Raw HTML is not allowed.
- Storyboard coordinates are normalised to a 16:9 canvas (0 to 1, origin top-left). Maps are original schematics only (PRD §7).
- Rules JSON Schema cannot express are enforced by the producing service and listed here, to be implemented with the code in Phases 3 and 5. For example: every `objective_id` must exist in the course, beat `at_segment` and `element_id` must refer to existing segments and elements, and rubric descriptor keys must match the level IDs.

## Examples and tests

- `examples/valid/<schema>.<case>.json` must validate. `examples/invalid/<schema>.<case>.json` must not, and each fails for one stated reason.
- Run: `cd contracts && uv run pytest`. The tests check every schema against the 2020-12 metaschema, the valid and invalid examples, the OpenAPI 3.1 document, and that every `/api` operation declares `x-onebe-roles`.
- Example content uses game names descriptively and contains no real map or location names (PRD §7).

## Changing a contract

A change to anything in this folder needs an ADR in `docs/adr/`, or a PR labelled `contract-change` that names every affected workstream (CLAUDE.md). Bump the version below and record the change in `CHANGELOG.md`.

| Version | Date | Change |
| --- | --- | --- |
| 0.1.0 | 2026-12-10 | First draft (Phase 1) |
