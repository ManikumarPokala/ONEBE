# ADR 0004: Workflow engine for runtime agents

- Status: Accepted
- Date: 2026-12-10
- Workstream: ws:ai (with ws:platform)

## Context
PRD §9 defines nine logical agent roles (Orchestrator, Esports Research, Instructional Design, Curriculum Design, Content Generation, Assessment Design, Media Production, QA, Content Refinement). They share one model server and one workflow engine. The engine must provide:

- schema-validated outputs
- persisted state per step
- resume after failure, without redoing completed steps (PRD §12)
- targeted regeneration of a course, module, lesson, assessment item or video scene
- per-run cost and latency logging

The text course must finish in under 20 minutes. It runs on GCP with scale-to-zero and a cost ceiling.

Most of the "agents" are deterministic code around a single structured LLM call (Rule 1: code first). The engine is about **durable orchestration**, not autonomous agent loops.

## Options

| | **A. Postgres-backed step engine on Procrastinate** | B. LangGraph | C. Temporal (self-hosted) | D. Celery + Redis | E. Prefect / Hatchet (self-hosted) |
| --- | --- | --- | --- | --- | --- |
| How it works | Our own `runs` and `steps` tables model each run as a DAG. Each step's validated output is persisted. Procrastinate (a Postgres task queue) dispatches ready steps to workers. Regeneration marks a target subtree stale and re-runs only those steps. | Graph of LLM nodes with checkpointers that persist graph state | Durable workflow-as-code with event-sourced history, replay and retries | Task queue. Orchestration and state are left to us. | Workflow orchestrators with UIs, retries, scheduling |
| Resume / retries | Step-level: completed steps are never re-run. Retries with backoff per step. | Checkpoint-level resume. Retries are ours. | Best in class | Retries yes. Resume is ours. | Good |
| Targeted regeneration | Natural: invalidate the target step and its dependants, keep everything else | Possible but awkward: state is one graph blob per thread | Possible via child workflows. Versioning of workflow code is strict. | Ours to build | Possible, flow-level |
| Extra infrastructure | **None**: uses the same Postgres | None for the library (Postgres checkpointer). The LangGraph server packages (`langgraph-api`) are **Elastic-2.0**, not OSI. | Temporal server plus its database, always on | Redis always on | Server plus DB (and broker for some) |
| Licence (LICENSE files, 2026-12-10) | Procrastinate MIT | Library MIT. Server Elastic-2.0. | MIT | Celery BSD-3. Redis server licence must be checked. | Prefect Apache-2.0, Hatchet MIT |
| Cost | $0 extra. Workers scale to zero. | $0 (library only) | An always-on server (Cloud Run min-instances or VM) for under 25 users: poor value | An always-on Redis (Memorystore costs money) | An always-on server |
| Maintainability | Small surface we own (about 1–2k lines), plain SQL, easy to test. Procrastinate active (3.12.0, 2026-11-19). | Very active, fast-changing API, ties orchestration to an LLM framework | Mature, but heavy to operate | Mature | Active |

## Decision
**Option A.** ONEBE owns a small durable step engine on PostgreSQL, using **Procrastinate** for job dispatch, locking and retries.

- **Model.**
  - A run is a DAG of steps.
  - Each step has a key (for example `lesson:les_…:content`), an agent role, its inputs (hashes of upstream outputs) and a status (`pending | running | succeeded | failed | skipped`).
  - Each step stores its attempts, its validated output (a JSONB document matching `contracts/`) and telemetry (tokens in and out, GPU-seconds, wall time, render time).
- **Resume.** A worker crash leaves the step `running` with an expired lease, and it is retried. Completed steps are never re-executed, because their outputs are already persisted.
- **Targeted regeneration.** A regeneration run copies the current version graph, marks the target step and its dependants stale, and executes only those. Every other document stays byte-identical. The E09-S03 test asserts this.
- **Validation.**
  - Every LLM output is validated against its JSON Schema before it is stored.
  - vLLM structured outputs constrain generation to the schema.
  - Invalid output is retried with the validation errors as feedback, up to a limit. After that the step fails visibly.
- **Agents are plain Python classes** with one interface (`run(inputs) -> validated output`), sharing one model client (ADR 0005). No agent framework is adopted. LangGraph can be revisited if real multi-turn agent loops become necessary.
- **Workers on GCP.** The plan is for workers to run as Cloud Run Jobs that the API starts when work is enqueued; each job drains the queue and exits, giving scale-to-zero. A local worker process runs in development. That this works with Procrastinate on Cloud Run, including the cold-start cost, is to be verified in Phase 3 and measured in Phase 7.

## Consequences
- No Redis, Temporal or orchestrator server to run or pay for.
- We own retry and DAG code. It must be covered by integration tests: crash and resume, retry exhaustion, regeneration isolation.
- Long media steps (render, TTS) run as their own job types, so a text run is not blocked by a render.
