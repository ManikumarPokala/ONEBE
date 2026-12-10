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
- Agent outputs pass these schemas to vLLM as the generation constraint and are validated again before storage.
- Contract changes need this ADR process or the `contract-change` label (CLAUDE.md).
