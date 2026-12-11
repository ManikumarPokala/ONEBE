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

## Implementation notes (Phase 3, 2026-12-11)

Built in `apps/api/src/onebe_api/engine/` without runtime agents; they plug in through the `Agent` protocol in a later PR. These notes record how the decision above was implemented. Nothing here departs from it; where the implementation adds detail (input-hash reuse, the drain loop, the packaged schemas), the reason is given.

### Public interface (for the courses/runs API)

The API never writes `runs` or `run_steps` itself. It builds one `WorkflowEngine` (`engine.runtime.build_runtime(settings).engine`) and calls:

| Call | Does | Raises |
| --- | --- | --- |
| `start_run(session, course_id=, kind="plan"\|"full", steps=[StepSpec…], started_by=)` | Validates the DAG, creates the run (`queued`) and its steps (`pending`), enqueues the root steps, writes audit `run.started`, commits | `CourseNotFoundError`, `RunConflictError` (course already has a queued or running run: contract 409), `InvalidGraphError`, `UnknownAgentError`, `UnknownSchemaError` |
| `resume_run(session, run_id=, requested_by=)` | For a `failed` run: failed steps back to `pending` with a fresh attempt budget, waiting steps keep waiting, succeeded steps untouched; enqueues what is ready; audit `run.resumed` | `RunNotFoundError`, `RunStateError`, `RunConflictError` |
| `request_regeneration(session, course_id=, target_step_keys=, target_kind=, target_id=, instructions=, started_by=, source_run_id=None, agent_overrides=None)` | New `regeneration` run copied from the latest succeeded run containing the targets (see below); audit `run.regeneration_requested` | `CourseNotFoundError`, `RunConflictError`, `RegenerationSourceError`, `InvalidGraphError`, `UnknownAgentError` |
| `get_run(session, run_id)`, `list_runs(session, course_id)` | `RunView` (steps in execution order, live telemetry); `RunView.to_contract()` is the contract `Run` document | |
| `course_telemetry(session, course_id)` | Sum of the stored run totals (E06-S05, E18-S02) | |

Mutating calls commit the given session: the run rows, the queued jobs and the audit record land in one transaction. Mapping a contract `target_kind`/`target_id` to step keys (for example `lesson:les_…:content`) belongs to the Orchestrator code that builds the graph, not to the engine.

### Model

- `StepSpec(key, agent, depends_on, params, max_attempts)`. `agent` is the registered implementation name; the step row stores both that name (`agent_name`) and its PRD §9 role (`agent`, the contract enum shown on the monitor). `params` are static inputs; upstream outputs are passed separately, keyed by dependency key.
- Agents: `name`, `role`, `output_schema` (an id in the `SchemaRegistry`) and `run(context, inputs) -> AgentOutput(doc, telemetry)`. `AgentContext` carries the run, the step, the attempt, `instructions` (regeneration targets only) and `previous_error` (the last failure, including JSON Schema errors, to feed back as a repair hint). `PermanentAgentError` fails the step without retries; any other exception is retried.
- Step status follows the contract: `pending | running | succeeded | failed | skipped`. `skipped` means "not executed in this run": in a regeneration run, its output was carried over unchanged. A "waiting" step (monitor) is a pending step with an unfinished dependency.
- `input_hash` is SHA-256 over canonical JSON of the agent name, output schema, params and upstream outputs.
- Migration 0002 adds `run_steps.agent_name, params, output_schema, lease_owner, available_at, source_step_id` and `runs.parent_run_id, target_step_keys` (docs/DATABASE_SCHEMA.md).

### Execution, leases and retries

- One Procrastinate job per ready step (`onebe.engine.execute_step(step_id)`, queue `engine`). The database rows are the truth; a job only points at a step. Jobs are inserted on the caller's own psycopg connection, inside its transaction, so a step is enqueued if and only if the change that made it ready commits. A queueing lock (`step:<id>`) keeps at most one waiting job per step; the insert runs in a savepoint so a lock conflict does not abort the caller's transaction.
- The executor works in three short transactions so that no lock is held while an agent runs: claim (lock the run row, then the step row with `FOR UPDATE SKIP LOCKED`; set `running`, `attempts + 1`, a lease owner token and expiry), run and validate, finish (lock the run, then the step; apply only if the lease token still matches). Every state change in a run takes the run lock first, which serialises completions (so a step whose last two dependencies finish at the same moment is still enqueued) and fixes one lock order. Course rows are locked when a run is created or resumed, so the one-active-run check cannot race.
- A heartbeat thread renews the lease while the agent runs (`ONEBE_ENGINE_LEASE_SECONDS` 300, `HEARTBEAT_SECONDS` 60), so only a dead worker's lease expires. An expired lease is reclaimed by the next job for that step; a result returned later by the lost worker is discarded. If the lost attempt was the last one, the step fails.
- Procrastinate's own retry is off. Retries are step state: on failure the error is stored, the step returns to `pending` with `available_at = now + base * 2^(attempt-1)` (capped) and a delayed job is queued. After `max_attempts` the step fails, the run fails, its dependants stay pending, and steps already running finish and keep their output. Schema-invalid output counts as a failed attempt and is never stored.
- A periodic sweep (every minute, and once when a worker starts) re-enqueues expired leases and ready steps that may have lost their job. Claiming is idempotent, so extra jobs are harmless.

### Targeted regeneration

The regeneration run copies the source run's graph. The targets and their transitive dependants become `pending`; every other step becomes `skipped` with the source's `output_doc` and `input_hash` copied verbatim and `source_step_id` pointing at the original. The source run is never modified. Instructions reach the target steps only. `agent_overrides` lets a target run under another agent (for example the refinement agent, E09-S05). One refinement on top of the decision: a stale dependant whose freshly computed input hash equals its source step's hash reuses that output instead of calling its agent (status `skipped`), because identical inputs would only spend GPU time for an equivalent document. Targets always re-run. Tests assert that every untouched document is identical: canonical JSON in the unit test, and the stored JSONB text compared in SQL in the PostgreSQL test.

### Telemetry and logging

Each step accumulates tokens in/out, GPU-seconds and render seconds as the agent reports them, plus the wall time the executor measures, over every attempt (rejected output still costs tokens). `runs.telemetry` holds the contract `Telemetry` keys: sums over the run's steps, and `wall_seconds` as the run's elapsed active time (time a failed run waits for a resume is not counted). Each finished run logs one `run finished` line with these totals (CLAUDE.md logging rule). `estimated_cost_usd` is left to the cost model work (ADR 0009, E18-S02).

### Worker and dispatch details

- `python -m onebe_api.worker` (or `onebe-api worker`) runs jobs until SIGINT/SIGTERM. `--drain` exits when no job is due. Procrastinate's `wait=False` stops at the first empty fetch, which happens while a step is still running and before it enqueues its dependants, so drain mode repeats worker rounds until the queue has no due job. Retries scheduled for later are left to the next worker or the sweep.
- The Procrastinate 3.12.0 schema ships in migration 0002 as a vendored, unmodified copy (so the migration is stable when the package changes), and the downgrade drops every Procrastinate object. Procrastinate is pinned to 3.12.x; a test fails when a newer release ships SQL migrations that no Alembic migration runs.
- Outputs are validated against `contracts/schemas` through a copy packaged in `onebe_api/engine/contract_schemas/`, because the API image is built from `apps/api` alone. A test fails if the copy drifts from `contracts/schemas`.
- Agents are synchronous; Procrastinate runs synchronous tasks in worker threads, so `WORKER_CONCURRENCY` jobs run in parallel. The worker's connection pool is sized to two connections per concurrent job plus two.

### Verified and not yet verified

- Verified by tests: DAG order, retry then success, retry exhaustion, permanent failures, schema-invalid output, resume without re-running succeeded steps, lease expiry and reclaim, late results discarded, heartbeat renewal, concurrent claims of one step, regeneration isolation, telemetry aggregation, transactional and deduplicated dispatch, migration up and down. On PostgreSQL: real Procrastinate workers, and a worker process killed with SIGKILL mid-step whose run a new worker finishes without redoing completed steps (E06-S01). Run locally on PostgreSQL 15 and 18; CI runs PostgreSQL 16.
- Not yet verified: workers as Cloud Run Jobs and their cold start (Phase 7, needs GCP access, B-003); the Compose `worker` profile (Docker is not installed locally, B-004).
- Open for the PO or the API work: the contract has no resume operation (`resumeRun`), although E06-S02 needs a recovery action on a final failure. Adding one is a `contract-change`.
