# ONEBE Architecture

Status: **decided, not yet built** (Phase 1). This overview summarises the ADRs in [docs/adr/](adr/README.md). As code lands, this file is updated to describe what was actually built.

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

## Principles
1. **Code first, models last** (Rule 1). Only lesson and assessment writing (LLM) and narration (TTS) use models.
2. **Contracts first.** Every document an agent produces is validated against `contracts/` before it is stored.
3. **Durable and targeted.** Every step's output is persisted. Retries and regeneration never touch completed, unrelated work.
4. **Scale to zero.** Nothing GPU-backed runs while idle. Every run logs tokens, GPU-seconds and render time.
5. **Local first.** The full stack runs on a laptop without GCP (fake model provider or a local Ollama model, local storage).
