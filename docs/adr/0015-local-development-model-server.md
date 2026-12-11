# ADR 0015: Local development model server and the shared model client

- Status: Accepted
- Date: 2026-12-11
- Workstream: ws:ai. Affects ws:platform (settings, CI) and ws:quality (test markers).
- Amends: [ADR 0005](0005-model-serving-and-gpu-hosting.md), on the client's name and providers only (see "Amendment to ADR 0005"). Serving and hosting stay as ADR 0005 decides.
- Licence evidence: [docs/MODEL_EVALUATION.md](../MODEL_EVALUATION.md) (Qwen3-8B), [docs/THIRD_PARTY_LICENSES.md](../THIRD_PARTY_LICENSES.md) (Ollama)

## Context
Phase 3 deliverable 5 needs a self-hosted language model behind one shared client, with schema-validated outputs. Production serving is already decided: vLLM on a Cloud Run L4 GPU service (ADR 0005), running the model that the ADR 0006 bake-off picks. Creating that service is hard stop 2 (GCP cost), and GCP access does not exist yet (BLOCKERS B-003). So until the PO approves GCP spend, the runtime agents and the workflow engine (ADR 0004) can only be exercised against a model on a developer machine, or against fakes.

### Why a model is needed at all (Rule 1)
ONEBE renders diagrams, maps, charts, slides, PDFs, subtitles and video from code (ADR 0007, ADR 0014). What code cannot do is write the course text: lesson explanations, examples and drills, quiz items with plausible distractors and explanations, and narration scripts, each tailored to seven free-text inputs. Templates and rules cannot produce varied, correct instructional prose for open-ended topics. That is the only job the language model does. Everything around it is code: prompt assembly, schema validation, retries, telemetry, storage and the unverified-claim check against the game pack knowledge base (E07-S04).

### The development machine (measured 2026-12-11)
- Apple M4, 16 GB unified memory (`hw.memsize` 17179869184).
- About 6.2 GB free disk (`df -h /`). The Qwen3-8B Q4_K_M blob already takes 5.2 GB, so **no second model and no second copy of the weights fit**.
- Ollama 0.13.5 (MIT) is installed and running at `http://127.0.0.1:11434`, started by the user, with `qwen3:8b` pulled. Loaded, it holds 5.65 GB of memory at Ollama's default 4096-token context (`/api/ps`).

## Options

| | **A. Ollama + Qwen3-8B (Q4_K_M)** | B. llama.cpp server | C. No local model (fakes only) | D. vLLM on CPU |
| --- | --- | --- | --- | --- |
| Quality / fit | Real model output on the laptop. Same family as the ADR 0006 fallback (`Qwen/Qwen3-14B-AWQ`), smaller. Uses the M4 GPU through Metal. Schema-constrained output via `format` (native API) or `response_format` json_schema (OpenAI-compatible API); both verified below. Thinking can be switched off (`think: false`). | Same GGUF weights and similar speed (Ollama is built on llama.cpp's engine). OpenAI-compatible server with JSON-schema grammars, so the `openai` client style should work unchanged (not tested here). | Deterministic and fast, but proves nothing about prompts, schema adherence, truncation or latency with a real model. | The production serving stack, in theory. vLLM's macOS support is experimental, has no prebuilt wheels (build from source) and supports only FP32 and FP16 on Apple silicon (vLLM CPU installation docs, 2026-12-11). Qwen3-8B in FP16 is about 16 GB: **more than the free disk and the whole memory**. |
| Licence | Ollama MIT. Qwen3-8B Apache-2.0. | MIT | n/a | Apache-2.0 |
| Cost | $0. Already installed by the user. Nothing new downloaded. | $0, but needs a new install and a separately managed GGUF; no disk room for a second copy. | $0 | $0, but does not fit the machine |
| Maintainability | Very active project. One small native-API adapter in our client. | Very active. Flags and chat-template options change often. | Nothing to run | Heavy build, experimental platform |

Verified against the running server (Ollama 0.13.5, `qwen3:8b`, 2026-12-11):
- **OpenAI-compatible endpoint** (`/v1/chat/completions`): `response_format` json_schema **is enforced** (a schema with invented keys and an enum was followed for an unrelated prompt). Thinking is **on by default**: with only `chat_template_kwargs.enable_thinking=false` (the vLLM switch) the reply had empty `content`, the reasoning in a separate `reasoning` field, and was cut off at `max_tokens` (`finish_reason: length`). `reasoning_effort: "none"` switches thinking off there (Ollama docs list `reasoning_effort` with model-defined values; `none` maps to `false` for boolean thinking models). vLLM documents neither that value nor that field for Qwen3, so one request body cannot serve both servers.
- **Native endpoint** (`/api/chat`): `format: <schema>` enforced the same schema, `think: false` switched thinking off, and the reply carries `prompt_eval_count`, `eval_count` and durations.

## Decision
**Option A for local development, with C (fakes) for unit tests and CI.** Production stays exactly as ADR 0005 and ADR 0006 say: vLLM on a Cloud Run L4, with the model chosen by the Phase 3 bake-off. Qwen3-8B is a **development stand-in only**, never configured in staging or production.

### One client, interchangeable servers
`apps/api/src/onebe_api/llm/` holds the only model client (ADR 0005 "one client in the backend"). Agents depend on the `ModelClient` protocol:

```python
generate_json(*, system, user, schema, schema_name, max_tokens, temperature) -> ModelResult
```

`build_model_client(settings)` returns one of:

| `ONEBE_MODEL_API_STYLE` | Server | Request | Thinking off |
| --- | --- | --- | --- |
| `openai` (default) | vLLM (production), llama.cpp server | `POST {base}/v1/chat/completions` with `response_format: {type: json_schema, json_schema: {name, schema, strict: true}}` | `chat_template_kwargs: {enable_thinking: false}` (vLLM reasoning docs) |
| `ollama` | Ollama (local only) | `POST {base}/api/chat` with `format: <schema>`, `options.num_predict`, `options.temperature`, optional `options.num_ctx` | `think: false` |
| `fake` | none (in-process) | `FakeModelClient`: canned or callback documents, validated, calls recorded | n/a |

Whatever the server, the client then does the same things:
- strips leading `<think>…</think>` blocks (or leading reasoning ending in `</think>`) and a Markdown fence, in case a server ignores the switch, and ignores separate reasoning fields. Tags inside the JSON document itself are left alone;
- validates the reply with `jsonschema` (draft 2020-12) against the caller's schema, which must be self-contained (local `#/…` references only), because the server receives it too;
- on invalid output, sends the reply back with the validation errors (at most 20, each at most 300 characters) and asks again, up to `ONEBE_MODEL_SCHEMA_RETRIES` extra attempts (default 2, ADR 0004), then raises `ModelOutputInvalidError` with every attempt's errors. A reply cut off at `max_tokens` is reported to the model as truncated;
- keeps one call, all attempts included, within `ONEBE_MODEL_CALL_DEADLINE_SECONDS` (default 600). Each attempt's timeouts are cut to the time left, and once the deadline passes it raises `ModelTimeoutError` with the telemetry spent so far;
- raises typed errors with a `retryable` flag for the engine: `ModelTimeoutError`, `ModelConnectionError` (retryable; this covers every httpx request error, including undecodable bodies and redirect loops), `ModelResponseError` (retryable for HTTP 429 and 5xx), `ModelSchemaError` and `ModelConfigurationError` (programming or setup errors);
- returns telemetry per call, summed over attempts: tokens in and out (from `usage`, or Ollama's `prompt_eval_count` and `eval_count`), wall seconds, GPU-seconds and how they were derived (`gpu_seconds_basis`). Locally GPU-seconds are 0 (basis `none`), because no paid GPU is used. In staging and production, which use the GCP GPU server, each call's wall time is recorded as GPU-seconds (basis `wall_clock`). This is an upper-bound estimate of the GPU time the call held. It is on by default there, and `ONEBE_MODEL_COUNT_GPU_SECONDS=false` is refused, so a forgotten setting cannot silently log 0. `as_step_telemetry()` is the JSON stored on `run_steps.telemetry`; `as_run_telemetry()` has only the contract `Telemetry` keys.

### Amendment to ADR 0005
ADR 0005 named the client `LLMClient`, with an `openai_compatible` provider that "locally can point at llama.cpp or Ollama on a laptop", and a `fake` provider. This ADR changes that as follows:
- The interface is the `ModelClient` protocol in `onebe_api.llm`, and the HTTP implementation is `OpenAICompatibleClient`.
- The providers are the styles in the table above: `openai`, which is ADR 0005's `openai_compatible`, plus `ollama` and `fake`.
- Ollama gets its own style because its OpenAI-compatible endpoint cannot be driven with the vLLM request body. It ignores `chat_template_kwargs`, so Qwen3 keeps thinking (see "Verified against the running server").

The decision that there is **one** client for every agent, and no hosted API, is unchanged.

The httpx-based client was chosen over the `openai` Python SDK: httpx is already a dependency, the request is one POST, and the SDK would not cover Ollama's native API. The no-paid-AI check (`scripts/check_no_paid_ai.py`) denies the `openai` package anyway.

### Settings and safe defaults
`ONEBE_MODEL_BASE_URL` (server root), `ONEBE_MODEL_ID`, `ONEBE_MODEL_API_STYLE`, `ONEBE_MODEL_TIMEOUT_SECONDS` (180, per attempt), `ONEBE_MODEL_CONNECT_TIMEOUT_SECONDS` (10), `ONEBE_MODEL_CALL_DEADLINE_SECONDS` (600, whole call), `ONEBE_MODEL_SCHEMA_RETRIES` (2), `ONEBE_MODEL_CONTEXT_TOKENS` (Ollama only, unset), `ONEBE_MODEL_COUNT_GPU_SECONDS` (unset: on in staging and production, off locally).
- No endpoint and no model are assumed. A client is built only when both are set, so nothing calls a model by accident.
- The URL must be http(s) with no credentials, query or fragment. It must not end in an API path (`/v1`, `/chat/completions`, `/api/chat`, `/api/generate`), which would double the path.
- Deployed environments (staging, production) require https. They refuse the `fake` and `ollama` styles, so the local stand-ins can never be configured there. They also refuse turning off GPU-second counting.
- **Deadline and cold start.** The worst case without a deadline would be (retries + 1) × timeout, 540 s by default. The 600 s deadline caps that. On Cloud Run, the first request after scale-to-zero waits for the instance to start (about 5 s) plus the model load from Cloud Storage. ADR 0005 says this load must be measured in Phase 3 (B-003), so 180 s per attempt is a starting value, not a measurement. If the measured cold start approaches the per-attempt timeout, raise the timeout and keep the deadline above it. The engine retries a `ModelTimeoutError` step with backoff anyway (ADR 0004).
- There is no API key setting. The server is self-hosted; service-to-service authentication on Cloud Run (an IAM identity token) is added with the deployment in Phase 7, through Secret Manager or the metadata server, never in git.

### Limits of the local setup
- **Disk.** Do not pull other models on this machine: about 6 GB is free and the Qwen3-8B blob is 5.2 GB. A bigger local model, or a second quantisation, needs disk space freed first.
- **Memory.** 5.65 GB loaded at a 4096-token context. Ollama's default context silently truncates longer prompts, so real agent prompts should set `ONEBE_MODEL_CONTEXT_TOKENS` (8192 is a reasonable start; the KV cache grows with it, estimated at roughly 0.15 MB per token for this model, about 1.2 GB at 8192; not measured). Changing it makes Ollama reload the model.
- **vLLM supports only part of JSON Schema.** vLLM's structured-output backends (xgrammar, guidance, outlines) each enforce a subset of JSON Schema, and the vLLM docs do not list which keywords each one covers.
  - A schema that passes `check_schema` may be rejected by vLLM, or enforced only loosely (for example `minLength`, `pattern` or `uniqueItems`).
  - The client's own validation and retries catch output that is loosely enforced. A schema that vLLM rejects outright should come back as an HTTP 4xx, which the client raises as a non-retryable `ModelResponseError`; this is expected, not yet observed.
  - Ollama's `format` probably has similar gaps. That was not checked keyword by keyword.
  - **To do in the L4 smoke test (B-003):** send every bundled agent schema to vLLM and record which keywords are enforced, which are ignored and which are rejected.
- **Quality.** An 8B Q4 model is weaker than the 12–14B production candidates. Local output is good for exercising prompts, schemas, retries and the engine, not for judging course quality.

### Local measurements are labelled local
Every timing from this setup is a **local measurement**, recorded as progress evidence only. It is **not** the ADR 0006 bake-off, which must run on an L4 with vLLM (B-003), and it does not count towards performance acceptance, which happens on GCP staging in Phase 7 (B-010, TRACEABILITY note on performance criteria).

Evidence (local, 2026-12-11, Ollama 0.13.5, `qwen3:8b` Q4_K_M, Apple M4 16 GB): `uv run pytest -m local_model -s` with the `ollama` style asked for one quiz item (4 options, answer index, explanation) against a draft 2020-12 schema. Every run returned a schema-valid document on the first attempt, with no `<think>` text and `gpu_seconds` 0 (basis `none`):

| Run | When (UTC) | Code | tokens in | tokens out | wall seconds | attempts |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 11:12:40 | before review | 66 | 123 | 14.53 | 1 |
| 2 | 11:12:56 | before review | 66 | 128 | 7.49 | 1 |
| 3 | about 11:17, just after commit `e4b8527` (exact time not recorded) | before review | 66 | 128 | 8.00 | 1 |
| 4 | 11:25:35 | after the round 1 review fixes (`f69f9f7`) | 66 | 127 | 8.14 | 1 |
| Reviewer | during PR #42 round 1 review | `e4b8527` | 66 | 132 | 7.28 | 1 |

The "Reviewer" row is the independent reviewer's own run, recorded in the PR #42 round 1 review. Run 1 probably included reloading the model, since Ollama unloads idle models after five minutes; this was not separately measured. Warm runs (2 to 4) work out at about 16 to 17 output tokens per second, wall clock.

## Consequences
- Agents and the engine can be developed and tested end to end on a laptop now, and unit and CI tests stay deterministic with `FakeModelClient`.
- Switching to vLLM in production is configuration only (`ONEBE_MODEL_API_STYLE=openai`, the Cloud Run URL and the served model ID). The `openai` style is tested against recorded vLLM-shaped responses, not a live vLLM server; the first live check happens with the L4 smoke test (B-003).
- The local model's licence is recorded in MODEL_EVALUATION.md, and Ollama is recorded as a dev-only tool in THIRD_PARTY_LICENSES.md. Neither is shipped or deployed.
- Prompts tuned on Qwen3-8B may need retuning for the production model. The bake-off decides that.
- `jsonschema` moves from a dev-only to a runtime dependency of `apps/api` (MIT, already in the lockfile).
