# ADR 0011: Monorepo tooling, test stack and CI gates

- Status: Accepted
- Date: 2026-12-10
- Workstream: ws:platform. Affects ws:experience and ws:quality.

## Context
ADR 0002 chose Python (FastAPI) for the API and workers and React + TypeScript for the web app. The Phase 1 skeleton needs a repository layout, package managers, linters, test runners and a CI pipeline. CLAUDE.md Rule 6 requires that pipeline to gate every phase: lint, type-check, unit, integration, API and end-to-end tests, plus secret and dependency scans. Rules 1, 4 and 5 add three policy checks: no paid AI APIs, commercial-use licences only, and zero spend on tools. Everything here must be free and open source.

## Options

| | **A. One repo, per-language native tools** (uv + pnpm workspace, GitHub Actions) | B. One repo, a polyglot build tool (Nx, Bazel, Pants) | C. Separate repos for API, web and contracts |
| --- | --- | --- | --- |
| Quality / fit | Each language uses its standard tool (uv lockfiles, pnpm workspace). Contracts sit beside both consumers, so a change and its tests land in one PR. | Caching and task graphs pay off at a scale ONEBE will not reach. Adds a second build model to learn. | A contract change needs coordinated PRs across repos, which breaks "contracts first, docs in the same PR". |
| Licence | uv MIT OR Apache-2.0, pnpm MIT | Nx MIT (some features need the paid Nx Cloud), Bazel Apache-2.0 | n/a |
| Cost | Free (GitHub-hosted runners) | Free core; paid caching tiers exist | Free |
| Maintainability | Few moving parts. Every command can be run locally. | High setup and upkeep | Version drift between repos |

## Decision
Option A.

**Layout.** `apps/api` (Python, uv), `apps/web` (TypeScript, pnpm workspace member), `contracts/` (schemas plus their own uv test project), `scripts/` (policy checks), `docs/`. Later workers live in `apps/api` (ADR 0002) or as more `apps/*` members.

**Python.** uv with committed `uv.lock`. Ruff for lint and format, with security (`S`), bugbear and async rules. mypy in strict mode. pytest, with coverage required at ≥ 85% in CI. The integration tests run against a real PostgreSQL 16 service container. The test client uses `httpx2`, because Starlette 1.10 deprecates `httpx` for `TestClient`.

**Web.** pnpm workspace. Vite, React 19, React Router, TanStack Query. ESLint uses typescript-eslint `strictTypeChecked`, `jsx-a11y` strict and the React hooks rules. **TypeScript is pinned to 6.x**: TypeScript 7 (the native port) is current, but typescript-eslint 8.75 refuses to run with it ("typescript-eslint does not support TS 7.0"). We move to 7 once typescript-eslint supports it. Unit tests use Vitest with Testing Library and jsdom. End-to-end tests use Playwright, which starts the real API and the Vite dev server, with axe-core checking WCAG 2.2 AA on every page in the journey.

**Contract tests on both sides.** `contracts/tests` validate the schemas and examples. `apps/api/tests/test_contract.py` validates live API responses against `contracts/openapi.yaml`, and checks that every served route is in the contract with the same access rule. `apps/api/tests/test_route_guards.py` checks that every `/api` route has a role guard or is explicitly public, and that every unsafe authenticated route checks CSRF.

**CI** (`.github/workflows/ci.yml`, GitHub-hosted runners, `contents: read`, every action pinned by commit SHA, checkout without persisted credentials). Jobs:

| Job | Gate |
| --- | --- |
| API | ruff check and format, mypy strict, pytest (unit, API, contract, integration with Postgres), coverage ≥ 85% |
| Contracts | schema, example and OpenAPI tests |
| Web | ESLint, `tsc -b`, Vitest, production build |
| End-to-end | Playwright journey (sign-in → home → sign-out, not-found → home) with axe checks |
| Visual regression | Storybook 11 static build, axe over every story (zero violations), Playwright keyboard/pointer behaviour suite, and screenshot comparison against committed Linux baselines (ADR 0013) |
| Media templates | `services/media`: ruff, mypy strict, unit tests, then render tests (Manim scenes, FFmpeg assembly checked with ffprobe, frame-hash determinism, loudness) |
| Docker Compose | `docker compose config`, then `up --wait`; `/health`, `/ready` with Postgres, and the web app through its proxy |
| Security and policy | gitleaks over the full history; OSV-Scanner on all lockfiles; pip-audit on the locked requirements, with hashes (apps/api, contracts, services/media); `pnpm audit` at high and above; tests for the policy scripts; licence gate; no-paid-AI check; brand colour contrast; brand SVGs match their generator; design tokens up to date (with contrast rules); zizmor workflow lint |

Scanner choices:
- **gitleaks CLI**, MIT, checksum-verified. The `gitleaks-action` wrapper has a proprietary EULA and is not used.
- **OSV-Scanner**, Apache-2.0, checksum-verified.
- **pip-audit**, Apache-2.0.
- **zizmor**, MIT.
- No paid SaaS scanners.
- **Residual supply-chain risk, accepted for now:** the gitleaks and OSV-Scanner checksums come from the same GitHub release as the binaries, so they catch corrupted downloads but not a tampered release. zizmor is pinned by version through `uvx`, not by hash. pnpm is pinned by hash in `packageManager`. Revisit if the project gains signed-release verification for these tools.

**Policy checks.**
- `scripts/check_licences.py` fails on any installed package whose licence is not on the allow-list in `docs/THIRD_PARTY_LICENSES.md`. Copyleft, unknown or unrecognised licences pass only through a named exception that matches the exact licence string, so a licence change is caught. Compound expressions are evaluated: every `AND` term (and every `;`-joined classifier) must pass, at least one `OR` term must pass, and `X WITH exception` passes only when `X` passes and the exception is a recognised SPDX exception (these only add permissions). Free text is split at commas and slashes, unbalanced parentheses fail, and "custom", "-style" or "-like" licences fail until reviewed.
- `scripts/check_no_paid_ai.py` fails if a lockfile pulls in a hosted-AI vendor SDK, or if any tracked text file (whatever its name: Dockerfiles, shell scripts, docs) names a paid AI API host, including cloud vendors' hosted-model and speech endpoints.
- Both scripts have standard-library tests (`scripts/test_policy_checks.py`) that run in CI before them. The backend reaches its own vLLM server over the OpenAI-compatible HTTP protocol with its own client (ADR 0005), so no vendor SDK is needed.

**Containers.**
- The API image is multi-stage, from `python:3.12-slim` with uv. It runs as a non-root user, has a health check, and contains no dev dependencies.
- The web image is for local development only, running the Vite dev server. How the production web build is served is decided in Phase 3 with the deployment work.
- Compose binds every port to 127.0.0.1, and its database credential is a local-only throwaway.

**Branch protection.** All eight CI jobs (API, Contracts, Web, End-to-end, Visual regression, Media templates, Docker Compose, Security and policy) are required status checks on `main` (strict, admins included, linear history, no force pushes), resolving B-005 and B-011.

## Consequences
- Every gate can be run locally with the same commands, as listed in the README.
- Images are pinned by tag, not digest. Digest pinning and automated update PRs are added with the Phase 3 deployment work, when images are first pushed to Artifact Registry.
- The licence gate is conservative where it matters: every part of an `AND` must pass, unrecognised `WITH` exceptions fail, free-text licences are split at commas and slashes, and "custom" or "-style" licences fail until reviewed. A dual licence (`X OR Y`) passes on its allowed option, because ONEBE can elect that option.
- TypeScript 6 is a temporary pin, revisited when typescript-eslint supports TypeScript 7.
- GitHub-hosted runner minutes are free for this repository today. If the repository becomes private and exceeds the free minutes, that is a cost change for the PO (CLAUDE.md hard stop 2).
