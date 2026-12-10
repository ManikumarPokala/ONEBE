# ADR 0002: Backend and frontend frameworks

- Status: Accepted
- Date: 2026-12-10
- Workstream: ws:platform (frontend part with ws:experience)

## Context
ONEBE is one internal web application for under 25 users (PRD §2). The backend serves a REST API (`contracts/openapi.yaml`). It also runs the workflow engine, calls a self-hosted model server, synthesises narration, renders video from code and assembles it with FFmpeg (PRD §6, §9). The frontend is an authenticated tool with about 15 screens (PRD §10). It needs no public pages and no SEO, but it must be accessible (WCAG 2.2 AA) and work at tablet width.

## Backend options

| | **A. Python 3.12 + FastAPI** | B. TypeScript + NestJS (Node) | C. Go + chi |
| --- | --- | --- | --- |
| Quality / fit | The AI and media ecosystem is Python-first: Kokoro TTS, Manim, PyAV, vLLM's OpenAI-compatible clients, and jsonschema. Pydantic v2 validates against our contracts. FastAPI generates OpenAPI. One language for API and workers. | One language with the frontend. But TTS, Manim and most model tooling are Python, so workers would need a second runtime anyway. | Fast and simple to deploy. The weakest ecosystem for TTS, rendering and ML. Needs a second language for the workers. |
| Licence | FastAPI MIT, Pydantic MIT, SQLAlchemy MIT, Alembic MIT, uvicorn BSD-3, psycopg 3 LGPL-3.0 (used unmodified as a library) | MIT | BSD/MIT |
| Cost | Free. Runs on Cloud Run CPU and scales to zero. | Free | Free |
| Maintainability | Very active projects (FastAPI 0.166.0, 2026-12-09). Type-checked with mypy. | Active | Active |

## Frontend options

| | **A. React + TypeScript + Vite SPA** (React Router, TanStack Query) | B. Next.js (React, SSR) | C. SvelteKit |
| --- | --- | --- | --- |
| Quality / fit | A static single-page app behind auth fits an internal tool. Mature accessible primitives (Radix UI, MIT). Storybook and Playwright support is first-class (Phase 2 component library and visual tests). | SSR and server components add a Node server runtime we do not need (no SEO, no public pages). | Excellent DX, but a smaller ecosystem of accessible component primitives and fewer engineers know it. |
| Licence | React MIT, Vite MIT, React Router MIT, TanStack Query MIT, Lucide ISC | MIT | MIT |
| Cost | Static files served by the API container or Cloud Storage. No extra runtime. | A server runtime on Cloud Run (small, but one more service) | Similar to A if built static |
| Maintainability | Very active (React 19.3.1, Vite 8.4.2, Dec 2026) | Active, faster-moving API surface | Active |

Licences were verified from each project's LICENSE file on 2026-12-10.

## Decision
- **Backend: Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2 and Alembic**, packaged with `uv`. The API and the workflow workers share one Python codebase (`apps/api`), so the same contract models are used everywhere.
- **Frontend: React 19 + TypeScript + Vite SPA**, with React Router and TanStack Query, packaged with `pnpm` (`apps/web`).
  - Icons: Lucide (`lucide-react`), with React Icons only for gaps, from MIT or Apache sets.
  - Styling and the component approach are settled with the design system in Phase 2.
- **Repository: a monorepo** with `apps/api`, `apps/web`, `contracts/`, `design/` and `docs/`. Tooling details are in the skeleton PR.

## Consequences
- TypeScript types for API payloads are generated from `contracts/` so both sides share one contract.
- The SPA has no server-side rendering. Auth is enforced by the API on every call (ADR 0008), and the SPA only reflects it.
- If a non-Python worker is ever needed (for example a Node-based renderer), it runs as a separate container behind the same job contract.
