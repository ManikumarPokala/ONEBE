# ONEBE Architecture

Status: **Implemented across Phases 1–6** (`main`); GCP staging deployment awaits Phase 7 (`B-003` / Hard Stop 2). This overview summarises the ADRs in [docs/adr/](adr/README.md) and built subsystems.

## Components

```mermaid
flowchart LR
  subgraph Browser
    WEB[Web app<br/>React + Vite SPA]
  end
  subgraph "Cloud Run (CPU, scale to zero)"
    API[API<br/>FastAPI]
  end
  subgraph "Cloud Run Jobs (CPU, on demand)"
    WRK[Workflow workers<br/>agent steps]
    MED[Media workers<br/>Kokoro TTS, Manim, FFmpeg]
  end
  subgraph "Cloud Run GPU (L4, min 0)"
    LLM[vLLM<br/>open-weight LLM]
  end
  DB[(PostgreSQL<br/>Cloud SQL)]
  GCS[(Cloud Storage<br/>media and exports)]
  GOOG[Google sign-in<br/>OIDC]

  WEB -- "REST /api/v1 (contracts/openapi.yaml)" --> API
  API -- "OIDC code flow" --> GOOG
  API --> DB
  API -- "enqueue (Procrastinate)" --> DB
  API -- "start job" --> WRK
  WRK --> DB
  WRK -- "JSON-schema constrained" --> LLM
  WRK -- "media steps" --> MED
  MED --> GCS
  API -- "signed URLs" --> GCS
```

| Concern | Decision | ADR |
| --- | --- | --- |
| Backend / frontend | Python 3.12 + FastAPI; React + TypeScript + Vite SPA; monorepo | [0002](adr/0002-backend-and-frontend-frameworks.md) |
| Data | PostgreSQL 16 (JSONB for contract documents); Cloud Storage behind a storage interface (local filesystem in dev) | [0003](adr/0003-database-and-object-storage.md) |
| Runtime agents | Own durable step engine on Postgres plus Procrastinate. Step outputs persisted and validated. Targeted regeneration by invalidating a subtree. | [0004](adr/0004-workflow-engine.md) |
| Model serving | vLLM on a Cloud Run L4, min-instances 0, max 1, zonal redundancy off. One client (`onebe_api.llm`) for every agent: `fake` in tests and CI, optionally Ollama with Qwen3-8B on a developer machine. | [0005](adr/0005-model-serving-and-gpu-hosting.md), [0015](adr/0015-local-development-model-server.md) |
| Models | LLM: Gemma 4 12B QAT (primary) or Qwen3-14B-AWQ (fallback). TTS: Kokoro-82M with lexicon. Both pending evaluation. | [0006](adr/0006-open-weight-model-selection.md) |
| Video | Manim CE scenes, FFmpeg assembly, subtitles from per-segment narration timings | [0007](adr/0007-video-renderer-and-subtitles.md) |
| Auth | Google OIDC (Authlib), allow-list and roles in DB, server-side sessions, role guard on every route | [0008](adr/0008-authentication.md) |
| Cost | us-central1. About $175/month estimated for staging plus production at 40 courses/month. | [0009](adr/0009-cost-model.md) |

## Game packs (built, Phase 3)
Each game is one JSON file in `game_packs/` (`<id>.json`), validated against `contracts/schemas/game-pack.schema.json` (PRD §2, §8; E04-S01 to E04-S03). [ADR 0016](adr/0016-game-pack-registry.md) records the loading decisions.

- **Loading.** `GamePackRegistry` (`apps/api/src/onebe_api/game_packs.py`) reads every `*.json` file once when the API starts, validates it against the schema and checks the rules JSON Schema cannot express (id equals file name, unique knowledge-base ids and lexicon terms, `generic_terms` listed in the map or location lists). Any bad file stops the API from starting; CI catches it first (`contracts/tests/test_contracts.py::test_repo_game_packs_validate` and the API tests).
- **Deployment.** The API image copies `game_packs/` and `contracts/schemas/` from the repository root (`apps/api/Dockerfile`, build context `.`). A new or changed pack needs no code change, but it ships with an image rebuild and redeploy. `ONEBE_GAME_PACKS_DIR` overrides the directory for local runs and tests.
- **API.** `GET /api/v1/game-packs` lists enabled packs (Admins can pass `include_disabled=true` for Settings, S17). `GET /api/v1/game-packs/{pack_id}` returns the full document; disabled packs are visible to Admins only, and malformed ids get 400.
- **Knowledge base.** Game-fact categories (`mechanics`, `weapons`, `maps`, `economy`, `roles`, `strategy`, `meta`, `rules`, `edition`) can back a lesson claim. `scope` entries (what a GG Life page says it teaches) and `ip_policy` entries (publisher legal terms) are reference only. `find_matching_kb_entries` shortlists game-fact entries that share at least two content words with a claim; it is a shortlist for the Phase 3 claim check, not a verification decision.
- **Map names.** `real_map_and_location_names` is the denylist for the guardrail 3 diagram check (E10-S01). `find_real_map_references` matches whole-word phrases and counts `generic_terms` (ordinary words such as "School") only beside a distinctive real name in the same diagram.

### How to add a game pack
1. Copy an existing file in `game_packs/` to `<id>.json`, where `<id>` matches `^[a-z0-9]+(-[a-z0-9]+)*$` and equals the `id` field.
2. Fill in the exact edition, the publisher's legal entity and a trademark and non-affiliation notice (GAME_IP_POLICY guardrail 2). Put ONEBE's own guardrails in `onebe_policy_notes`, never in a knowledge-base fact.
3. Record the current patch from the publisher's official patch notes (or its own store listing) with `patch_status: "verified"`, `patch_source` and `patch_checked_at`. If no official source confirms it, set `patch_version` and `patch_status` to `"unverified"`. Never invent a version.
4. Add knowledge-base entries. Mark an entry `verified` only when it says what its source says, quoted or closely paraphrased, and the source is an official publisher page or a named person in a GG Life role (`named_expert` with `name` and `role`). Everything else is `unverified` with a `review_note`. GG Life pages back only `scope` entries (`reference_url`). A GG Life Domain Reviewer signs off coaching content (BLOCKERS Q-3).
5. List real map and location names with a source and check date per list, and mark ordinary-word names in `generic_terms`.
6. Run `cd contracts && uv run pytest` and the API tests. The `enabled` field decides whether designers see the pack by default, and Admins can toggle packs dynamically via `PUT /api/v1/game-packs/{pack_id}` persisted in `game_pack_overrides` (`E20-S02`) without changing the underlying game-pack JSON files.

## Principles
1. **Code first, models last** (Rule 1). Only lesson and assessment writing (LLM) and narration (TTS) use models.
2. **Contracts first.** Every document an agent produces is validated against `contracts/` before it is stored.
3. **Durable and targeted.** Every step's output is persisted. Retries and regeneration never touch completed, unrelated work.
4. **Scale to zero.** Nothing GPU-backed runs while idle. Every run logs tokens, GPU-seconds and render time.
5. **Local first.** The full stack runs on a laptop without GCP (fake model provider or a local Ollama model, local storage).
