# ONEBE

**One Network, Every Brain, Engaged.**

ONEBE is an internal tool for the GG Life Esports team. It is used to research, generate, review and package Esports courses for BGMI, Free Fire and Valorant. A course designer enters seven inputs. ONEBE then produces a full course: curriculum, lessons, exercises, assessments, animated explainer videos, slides and graphics. People on the team review it, edit it, regenerate parts of it and export it.

ONEBE is not a learning management system, a student enrolment or payment system, a tournament manager, a game launcher or a general course generator for non-gaming subjects.

## Status

| Phase | Scope | State |
| --- | --- | --- |
| 1 Foundation | Architecture decisions, contracts, skeleton, CI | Done (`PHASE_1_REPORT.md`) |
| 2 Design | Brand, design system, component catalogue, visual baselines, wireframes | Done (`PHASE_2_REPORT.md`, Hard Stop 1 approved) |
| 3 Generation core | Game packs, wizard, durable step engine, 9-agent pipeline | Done (`PHASE_3_REPORT.md`) |
| 4 Editing & review | Editors, targeted regeneration, version compare, QA & Domain Reviewer approval | Done (`PHASE_4_REPORT.md`) |
| 5 Media production | Manim/FFmpeg 1080p MP4, pluggable TTS/lexicons, WebVTT, Video Workspace (`S10`), Asset Library (`S11`) | Done (`PHASE_5_REPORT.md`) |
| 6 Export & hardening | Export ZIP (`S14`, manifest schema), Admin Settings (`S16`–`S18`), `SECURITY.md`, security headers, route/a11y audit | Done (`PHASE_6_REPORT.md`) |
| 7 Deployment & release prep | GCS HTTP storage, JSON logging, Terraform IaC (`infra/terraform/`), CI/CD workflows, `CloudRunJobRunner`, Google OIDC sign-in UI, FFmpeg runtime, ops runbooks, `FINAL_REVIEW.md`, `RELEASE_REPORT.md` | Offline deliverables complete (`PHASE_7_REPORT.md`, **Hard Stop 2 & 3 awaiting PO sign-off**) |

This table shows only what exists in the repository today. A phase report with evidence links is written at the end of each phase in `docs/delivery/sprints/`.

## Where things are

| Path | What it holds |
| --- | --- |
| [docs/PRD.md](docs/PRD.md) | The product baseline. Read it first. |
| [CLAUDE.md](CLAUDE.md) | Operating rules for everyone building ONEBE |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Architecture overview |
| [docs/adr/](docs/adr/README.md) | Architecture Decision Records |
| [docs/MODEL_EVALUATION.md](docs/MODEL_EVALUATION.md), [docs/THIRD_PARTY_LICENSES.md](docs/THIRD_PARTY_LICENSES.md) | Licence registers for models and third-party components |
| [docs/SECURITY.md](docs/SECURITY.md) | Security threat model, hardening controls, and audit verification (`E03-S06`) |
| [docs/delivery/](docs/delivery/) | Review checklist, blockers log, traceability and phase reports |
| [contracts/](contracts/README.md) | Shared JSON Schemas and the OpenAPI contract, with their tests |
| [apps/api/](apps/api/) | FastAPI service (Python 3.12, uv) |
| [game_packs/](game_packs/) | One JSON file per game (BGMI, Free Fire India, VALORANT): config, sourced patch version, source-tagged knowledge base, pronunciation lexicon and real map names. Loaded by the API at startup; see [how to add a game pack](docs/ARCHITECTURE.md#how-to-add-a-game-pack) |
| [apps/web/](apps/web/) | Web app (React, TypeScript, Vite; pnpm workspace) |
| [design/](design/) | Brand identity, design tokens (`tokens.json`), and media/slide templates |
| [scripts/](scripts/) | Policy checks run in CI (licences, no paid AI) and repository tooling |
| [.github/workflows/ci.yml](.github/workflows/ci.yml) | CI gates ([ADR 0011](docs/adr/0011-monorepo-tooling-and-ci.md)) |
| [CHANGELOG.md](CHANGELOG.md) | Notable changes, including approved scope changes |

## Run it locally

Prerequisites: [uv](https://docs.astral.sh/uv/) 0.11+, Node.js 22 and pnpm 10 (`corepack enable`). Docker is optional.

**Without Docker** (local SQLite test mode; API, worker engine, and web app):

```sh
cp .env.example .env                                       # local settings: dev sign-in, local environment
(cd apps/api && uv sync && uv run uvicorn onebe_api.main:app_factory --factory --reload)   # http://localhost:8000
pnpm install && pnpm --filter @onebe/web dev               # http://localhost:5173 (proxies /api to :8000)
```

Open http://localhost:5173, pick a role and sign in. The API and the Vite dev server read the root `.env`; variables set in the shell take precedence. Without any settings the API assumes production with Google sign-in, so the `.env` step is what turns on local sign-in. Local sign-in exists only when `ONEBE_ENV` is `local` or `test`, and the API refuses to start with it anywhere else ([ADR 0008](docs/adr/0008-authentication.md)). The dev server listens on localhost only.

**With Docker Compose** (API, web and PostgreSQL 16; add `--profile storage` for the GCS emulator):

```sh
docker compose up --build
```

**Checks** (the same commands CI runs):

```sh
(cd apps/api && uv run ruff check . && uv run ruff format --check . && uv run mypy src tests && uv run pytest)
(cd contracts && uv run pytest)
pnpm --filter @onebe/web lint && pnpm --filter @onebe/web typecheck && pnpm --filter @onebe/web test && pnpm --filter @onebe/web build
pnpm --filter @onebe/web exec playwright install chromium && pnpm --filter @onebe/web e2e   # starts the API and web servers
python3 -m unittest discover -s scripts -p "test_*.py" && python3 scripts/check_licences.py && python3 scripts/check_no_paid_ai.py
```

**Component catalogue and visual tests** ([ADR 0013](docs/adr/0013-component-catalogue-and-visual-regression.md)):

```sh
pnpm --filter @onebe/web storybook                  # catalogue at http://localhost:6006
pnpm --filter @onebe/web build-storybook            # static build in apps/web/storybook-static
pnpm --filter @onebe/web test:catalogue catalogue/a11y.spec.ts     # axe on every story (needs the static build)
pnpm --filter @onebe/web test:catalogue catalogue/visual.spec.ts   # one screenshot per story
pnpm --filter @onebe/web test:catalogue catalogue/behaviour.spec.ts  # keyboard and pointer behaviour (dialog, drawer, tooltip, tabs, toast)
```

Screenshot baselines are per platform, and only the Linux set in `apps/web/catalogue/__screenshots__/linux/` is committed, because CI runs on Ubuntu. On macOS the visual run writes `darwin/` baselines on its first run, and git ignores them. To review screenshots outside the repository, set `CATALOGUE_SNAPSHOT_DIR=/some/folder`. To update the Linux baselines after an intended visual change, run the **Visual baselines** workflow (Actions, "Run workflow" on your branch), or take the `catalogue-baselines-linux` artifact from a failed "Visual regression" job. Review the images, copy them into `apps/web/catalogue/__screenshots__/linux/`, and commit them in the same PR.

The integration test for `/ready` with a real database runs when `ONEBE_TEST_DATABASE_URL` is set, for example with the Compose database: `ONEBE_TEST_DATABASE_URL=postgresql+psycopg://onebe:onebe-local-only@localhost:5432/onebe`.

### Running the worker

Generation runs execute in a separate worker process: the durable step engine of [ADR 0004](docs/adr/0004-workflow-engine.md) on PostgreSQL, with [Procrastinate](https://procrastinate.readthedocs.io/) (MIT) as the job queue. The worker needs `ONEBE_DATABASE_URL` and a migrated database (`onebe-api migrate`, or `ONEBE_AUTO_MIGRATE=true` on the API), because migration 0002 installs the queue tables.

```sh
cd apps/api
export ONEBE_DATABASE_URL=postgresql+psycopg://onebe:onebe-local-only@localhost:5432/onebe
uv run python -m onebe_api.cli migrate
uv run python -m onebe_api.worker            # runs jobs until Ctrl+C (finishes running jobs first)
uv run python -m onebe_api.worker --drain    # exits once active runs finish (Cloud Run Job style)
uv run python -m onebe_api.cli worker        # the same, through the operational CLI
```

With Docker Compose the worker is opt-in: `docker compose --profile worker up --build`. It is a profile because the default stack (and the CI Compose job) does not need it yet, and Docker is not available on the machine where this was written (B-004), so the profile has not been run.

Tuning uses `ONEBE_ENGINE_*` variables: `LEASE_SECONDS` (300), `HEARTBEAT_SECONDS` (60), `DEFAULT_MAX_ATTEMPTS` (3), `BACKOFF_BASE_SECONDS` (5), `BACKOFF_MAX_SECONDS` (300), `SWEEP_CRON` (every minute) and `WORKER_CONCURRENCY` (4).

The engine's PostgreSQL tests (including one that kills a worker process with SIGKILL mid-step) run with the other integration tests when `ONEBE_TEST_DATABASE_URL` is set. Without Docker, a throwaway cluster works too, for example with Homebrew PostgreSQL: `initdb -D /tmp/pg -U onebe --auth=trust && pg_ctl -D /tmp/pg -o "-p 55432" start && createdb -p 55432 -U onebe onebe_test`, then `ONEBE_TEST_DATABASE_URL=postgresql+psycopg://onebe@127.0.0.1:55432/onebe_test`.

### Running a local model

Unit tests and CI never call a model: they use the deterministic `FakeModelClient`. To try the runtime agents against a real model on your own machine, use [Ollama](https://ollama.com) (MIT) with Qwen3-8B (Apache-2.0), as [ADR 0015](docs/adr/0015-local-development-model-server.md) describes. Production uses vLLM on a GCP GPU instead (ADR 0005), through the same client.

```sh
ollama pull qwen3:8b      # about 5.2 GB on disk; needs about 6 GB of free memory when loaded
ollama serve              # if the Ollama app is not already running; listens on http://127.0.0.1:11434
```

Then set these in `.env` (see [.env.example](.env.example)):

```sh
ONEBE_MODEL_API_STYLE=ollama
ONEBE_MODEL_BASE_URL=http://127.0.0.1:11434
ONEBE_MODEL_ID=qwen3:8b
ONEBE_MODEL_CONTEXT_TOKENS=8192   # Ollama's default context (4096) silently truncates longer prompts
```

Check it with the `local_model` test, which is skipped when no model server is reachable:

```sh
(cd apps/api && uv run pytest -m local_model -s)
```

Known limitations:
- **Partial JSON Schema support.** vLLM's structured outputs and Ollama's `format` enforce only part of JSON Schema. A keyword such as `pattern` or `uniqueItems` may be ignored by the server, or the schema may be rejected. The client validates every reply itself and retries with the errors, so loosely enforced output is caught. Which keywords vLLM enforces for the agent schemas is to be checked in the L4 smoke test (ADR 0015, B-003).
- **Self-contained schemas only.** Schemas passed to the client may use only local `#/` references, because the server receives them too. Contract schemas that reference `common.schema.json` must be bundled first.
- **Timeouts.** One call is limited to `ONEBE_MODEL_CALL_DEADLINE_SECONDS` (600 by default) across all attempts, and each attempt to `ONEBE_MODEL_TIMEOUT_SECONDS` (180).

Timings from a laptop are local measurements, labelled as such. They are not the model bake-off and do not count towards the performance targets (ADR 0015, BLOCKERS B-010). Without `ONEBE_MODEL_BASE_URL` and `ONEBE_MODEL_ID` no model is ever called.

## Ways of working

- Branches are named `feat/`, `fix/`, `docs/` or `chore/`. Commits follow [Conventional Commits](https://www.conventionalcommits.org/). Nobody pushes directly to `main`.
- Every pull request uses the PR template. An independent reviewer checks it against [docs/delivery/REVIEW_CHECKLIST.md](docs/delivery/REVIEW_CHECKLIST.md) before merge.
- Shared interfaces live in `contracts/`. Changing one needs an ADR or a PR labelled `contract-change`.
- Documentation is updated in the same PR as the code it describes.
- Secrets are never committed. Locally they go in `.env` (copy [.env.example](.env.example)). In GCP they come from Secret Manager.
- Only free, open-source tools, assets and models whose licences allow commercial use. No paid AI APIs.

## Licence

No licence has been granted yet: all rights reserved. Which licence to use is a PO decision, tracked in [docs/delivery/BLOCKERS.md](docs/delivery/BLOCKERS.md).
