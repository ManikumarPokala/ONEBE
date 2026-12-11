# ADR 0005: Model serving and scale-to-zero GPU hosting

- Status: Accepted for the serving stack and hosting design. Creating any GCP resource (GPU service, quota request) is **hard stop 2** and needs PO approval.
- Date: 2026-12-10
- Workstream: ws:ai (with ws:platform)

## Context
One shared model server must serve all agent roles (PRD §9). It must support JSON-schema-constrained generation and run open-weight models only, with no paid AI APIs (Rule 1). It must scale to zero, with no always-on GPU (PRD §2), and keep the monthly total under USD 500. Local development must work without GCP or a GPU.

## Serving software

| | **A. vLLM** | B. llama.cpp server | C. SGLang | D. HF TGI |
| --- | --- | --- | --- | --- |
| Quality / fit | High-throughput batching (PagedAttention). OpenAI-compatible API. Structured outputs via `response_format: json_schema` (xgrammar, guidance or outlines backends; vLLM docs, 2026-12-10). Supports AWQ, GPTQ and compressed-tensors W4A16 quantisation. | Excellent for CPU and laptops (GGUF). JSON grammar support. Lower GPU throughput under concurrency. | Fast, structured outputs. Smaller deployment community. | **Archived**, maintenance mode. Licence history includes a non-OSI period (HFOIL, 2023-07-28 to 2024-04-08). |
| Licence | Apache-2.0 | MIT | Apache-2.0 | Apache-2.0 (current) |
| Maintenance | v0.35.0, 2026-12-08 | v1.1.1, 2026-12-04 | v1.0.0, 2026-12 | Archived |

## Hosting

| | **A. Cloud Run service with 1× NVIDIA L4, min-instances 0** | B. Compute Engine Spot g2-standard-4 via Cloud Batch | C. GKE with GPU node pool | D. Always-on L4 |
| --- | --- | --- | --- | --- |
| Fit | Scales to zero. Instance start about 5 s plus model load (Cloud Run GPU docs, 2026-12-10). Idle instances may stay up to 10 min after the last request (billed). Default quota: 3 GPUs, zonal redundancy off. | Cheapest per hour, but preemptible, slow VM boot, and we must build the job glue. Good for batch rendering, poor for an interactive editor. | Most control, highest operational load, cluster fee | Simplest, always warm |
| Price (us-central1, 2026-12-10) | L4 $0.0001867/s non-zonal ($0.67/h) plus 4 vCPU/16 GiB, about $1.05/h in total | $0.423/h Spot (disk extra, not verified) | Node cost plus management fee | About $764/month. **Breaks the budget** |
| Regions | us-central1, us-east4, europe-west1/4, asia-southeast1. asia-south1 (Mumbai) is invitation only. | asia-south1 and us-central1 zones have L4 | — | — |

## Decision
- **vLLM** serves the chosen model (ADR 0006) behind its OpenAI-compatible API, on a **Cloud Run GPU service** with:
  - 1× L4, 4 vCPU / 16 GiB to start (raise to 8/32 if measured throughput needs it)
  - `min-instances=0`, `max-instances=1` (raised only with PO approval)
  - **zonal redundancy explicitly off**
  - model weights loaded from Cloud Storage at startup, per Google's GPU best practices
  - region as decided in ADR 0009. It proposes us-central1, pending PO confirmation (B-009).
- **One client in the backend** (`LLMClient`) with two providers. *Amended by [ADR 0015](0015-local-development-model-server.md): the client is the `ModelClient` protocol in `onebe_api.llm`, with styles `openai` (this `openai_compatible` provider), `ollama` (local only, because Ollama's OpenAI-compatible endpoint ignores vLLM's thinking switch) and `fake`.*
  - `openai_compatible`: vLLM in GCP. Locally it can point at llama.cpp or Ollama on a laptop.
  - `fake`: deterministic canned responses validated against the contracts, used in unit, integration and CI tests.

  No hosted commercial API is ever configured. A CI check enforces this (E18-S05).
- Generation runs are **batched** into as few GPU sessions as possible, so the 10-minute idle tail is paid rarely. GPU-seconds are logged per run.
- **Spot VMs via Cloud Batch** are kept for **batch media rendering** if Cloud Run Jobs CPU rendering proves too slow or costly (ADR 0007, ADR 0009). They are not used for the interactive model server.

## Consequences
- Cold start (instance plus model load) is seen in the UI as a "warming up" state on the generation monitor. It must be measured in Phase 3.
- A Cloud Run spend-cap budget plus billing alerts guard against runaway GPU cost (ADR 0009). They are created only after PO approval.
- If the model cannot meet quality targets on an L4, the options are an RTX PRO 6000 (about 2× the price) or a larger model. Either is a cost increase that needs PO approval.
