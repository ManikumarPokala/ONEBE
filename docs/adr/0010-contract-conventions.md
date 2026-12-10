# ADR 0010: Contract format and conventions

- Status: Accepted
- Date: 2026-12-10
- Workstream: ws:platform. Affects ws:ai, ws:media, ws:experience and ws:quality.

## Context
CLAUDE.md requires shared interfaces to live in `contracts/` as OpenAPI and JSON Schemas, with "contracts first". PRD §9 requires schema-validated agent outputs. The backend is Python (Pydantic), the frontend is TypeScript, and the model server constrains generation with JSON Schema (vLLM structured outputs). One format has to serve all three.

## Options

| | **A. JSON Schema 2020-12 + OpenAPI 3.1** (schemas as files, referenced by the API) | B. Pydantic models as the source, exported to JSON Schema | C. Protocol Buffers / gRPC |
| --- | --- | --- | --- |
| Quality / fit | Language-neutral. OpenAPI 3.1 is fully JSON Schema 2020-12 compatible. vLLM accepts JSON Schema directly. TS types and Pydantic models can be generated from it. | Python-first. Other workstreams depend on Python tooling to read the contract, and the exported schema shifts when Pydantic changes. | Strong typing, but no browser-native REST, and it is not the format vLLM constrains on |
| Licence | Open specifications. Validators: jsonschema (MIT), openapi-spec-validator (Apache-2.0) | Pydantic MIT | Apache-2.0 |
| Cost | Free | Free | Free |
| Maintainability | Plain files reviewed in PRs. Validity is tested in CI. | Contract changes hide inside code changes | Extra toolchain |

## Decision
Option A, with these conventions:
- `snake_case` fields.
- IDs are a typed prefix plus a ULID.
- Objects are closed (`additionalProperties: false`).
- Text must contain a non-whitespace character.
- Discriminated documents use `if`/`then` on the discriminator, not `oneOf`, so errors name the exact field.
- Schemas reference each other by relative file name and carry no `$id`.
- Valid and invalid examples sit beside the schemas. Each invalid example declares its expected `(keyword, path)` failure.
- Rules a schema cannot express are listed in `contracts/README.md` and enforced by the producing service with tests.

## Consequences
- Pydantic models and TypeScript types are **generated from** or **tested against** these schemas. They are never the source of truth.
- **Generation constraint vs validation.** vLLM's grammar backends (xgrammar, guidance/llguidance, outlines) support only a subset of JSON Schema. llguidance's documentation, for example, does not list `if`/`then`, `not`, `contains`/`maxContains`, `uniqueItems` or `propertyNames`. Generation therefore uses **simplified generation schemas derived from these files**, one per concrete type (for example "multiple-choice item"), with the unsupported keywords removed. The full contract schemas then **validate the output before storage**, and violations go back to the repair loop (ADR 0004). Which keywords each backend supports is verified in Phase 3, and the derivation is unit-tested so the two never drift.
- Create and edit requests use explicit schemas (`CourseEdit`, `LessonEdit`, `SceneEdit`, `AssessmentItemCreate`, `AssessmentItemEdit` in `openapi.yaml`) that exclude server-owned fields and reject them if sent. Clients can never set status, ids, inputs or generation metadata. `readOnly` is not used to do this, because in OpenAPI 3.1 it is only an annotation and does not lift `required`.
- Claim verification is server-owned (PRD §8). Clients send claims as `claimEdit` (text plus proposed source ids). On every save the server re-runs the knowledge-base check for new or changed claims and stores the result, so a designer cannot mark a claim verified.
- Where a stored document and its requests share rules (assessment items), the shared part is a `$defs` body that each one includes through `allOf`. Each closes the object with `additionalProperties: false` and lists the body's fields as `true`; a test keeps those lists in step. `unevaluatedProperties` was rejected for this because it adds a second, misleading error whenever a type rule fails.
- Contract changes need this ADR process or the `contract-change` label (CLAUDE.md).
