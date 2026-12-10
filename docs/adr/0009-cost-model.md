# ADR 0009: Monthly cost model (dev, staging, production)

- Status: **Proposed**. The PO needs to review the assumptions (expected courses per month: PRD §14 Q2) and the region. **Nothing here is created until the PO approves GCP spend (hard stop 2).**
- Date: 2026-12-10
- Workstream: ws:platform
- Prices: official Google Cloud pricing pages, USD list prices, accessed 2026-12-10. Workload figures are **estimates** to be replaced by measured values in Phases 3, 5 and 7.

## Constraints
- GCP hosting is the only paid cost (Rule 5). The total must stay under **USD 500/month** and be kept as low as possible (PRD §2).
- GPU scales to zero. Use batch jobs and free tiers. Set budgets and alerts.

## Region options

| | **A. Everything in us-central1** | B. API/DB/storage in asia-south1 (Mumbai), GPU in asia-southeast1 (Singapore) |
| --- | --- | --- |
| L4 on Cloud Run | Available. Automatic 3-GPU quota. | Mumbai L4 is **invitation only**, so the GPU would sit in Singapore at a Tier-2 price |
| Free tiers | Cloud Storage Always Free (5 GB, 100 GB egress from North America) applies in US regions only | None for Cloud Storage |
| Latency for users in India | Roughly 250 ms round trip (estimate). Acceptable for an internal editor. Generation is batch. | Lower |
| Estimated total | **≈ $175/month** | ≈ $206/month (Option A plus the ≈ $30 regional difference from the research) |

## Key unit prices (us-central1, 2026-12-10)

| Item | Price |
| --- | --- |
| Cloud Run L4 GPU, zonal redundancy off | $0.0001867 per second ($0.67/h). With 4 vCPU / 16 GiB, about $1.05/h in total. |
| Cloud Run CPU / memory (instance-based, jobs) | $0.000018 per vCPU-s, $0.000002 per GiB-s |
| Cloud Run free tier (per billing account) | 240k vCPU-s and 450k GiB-s (instance-based); 180k / 360k plus 2M requests (request-based) |
| Cloud SQL db-f1-micro / db-g1-small (shared core, no SLA) | $7.67 / $25.55 per month. SSD $0.17/GiB-mo. Backups $0.08/GiB-mo. |
| Cloud Storage Standard | $0.02/GiB-mo. Egress $0.12/GiB. |
| Secret Manager / Artifact Registry / Scheduler | $0.06 per secret version (6 free) / $0.10 per GiB (0.5 free) / $0.10 per job (3 free) |
| Budgets and alerts, IAP on Cloud Run | Free |
| Spot g2-standard-4 (L4) / Spot c2d-highcpu-8 (CPU) | $0.423/h / $0.144/h, disk extra (not verified) |

## Assumptions (to be measured)
1. **40 courses/month** in production (PO question Q-2). About 10 lessons each, one 3.5-minute video per lesson, so 1,400 minutes of video a month.
2. LLM: about 45 active GPU-minutes per course **over its whole life**: planning, one full generation, and the designer's later regenerations. The full generation itself must finish in under 20 minutes wall time (PRD §12). vLLM batches the course's lesson and assessment requests concurrently on one GPU, so wall time is far below the sum of the requests. GPU work comes in 2 sessions per course. Each session adds about 3 minutes of cold start and model load plus up to **10 minutes of billed idle tail**. That gives about **47 billed GPU-hours** a month. If regenerations open extra GPU sessions, see the "4 GPU sessions per course" sensitivity row (≈ +$18).
3. Rendering: Manim plus FFmpeg on a CPU Cloud Run Job (4 vCPU / 8 GiB) at 4× real time, plus 50% for re-renders, giving about 140 job-hours. TTS on CPU at 0.5× real time, giving about 18 job-hours.
4. API and frontend: request-based Cloud Run, min-instances 0, about 60 billable hours a month.
4a. Workflow workers (ADR 0004): Cloud Run Jobs at 1 vCPU / 2 GiB, running while generation is active, about 47 hours a month (≈ $0.079/h).
5. Production DB: db-g1-small, 20 GiB SSD. Staging DB: db-f1-micro, stopped out of hours by Cloud Scheduler.
6. Storage: about 220 GiB in production, with lifecycle rules (intermediates deleted after 30 days, noncurrent versions expired) and about 150 GiB egress a month.
7. Staging: GPU 8 h, render 15 h, TTS 2 h, workers 8 h and API 10 h a month. 20 GiB storage, 5 GiB egress. db-f1-micro running 220 h a month, 10 GiB SSD, 5 GiB backups. The Cloud Storage Always Free tier (5 GB) is counted once, against production.
8. Not costed: Cloud SQL point-in-time-recovery log storage (expected to be small at this scale), Spot VM disks, and taxes. Shared-core Cloud SQL instances have low connection limits (to be checked against current Cloud SQL quotas before Phase 3), so the API and workers use a small connection pool.

## Estimate (Option A, us-central1)

| Line | Production | Staging |
| --- | --- | --- |
| Cloud Run GPU (vLLM) | $49.54 | $8.37 |
| Render jobs (CPU) | $44.35 | $4.75 |
| TTS jobs (CPU) | $2.77 | $0.32 |
| Workflow worker jobs (CPU) | $3.72 | $0.63 |
| API + frontend | $5.45 | $0.91 |
| Cloud SQL | $29.75 | $9.51 |
| Cloud Storage (storage, ops, egress) | $11.70 | $1.14 |
| **Environment subtotal** | **≈ $147.28** | **≈ $25.63** |
| Shared: Artifact Registry, Secret Manager, Scheduler, alert policies, minus free-tier credit | ≈ $2.40 | |
| **Total** | **≈ $175/month** | |

**Development:** $0. Everything runs locally with the fake model provider (PRD §2). Developers do not use GCP.

**Cost per course (production, estimate):** ≈ $147.28 / 40 ≈ **$3.68**. Measured values will replace this and appear in the UI (E18-S02).

## Sensitivities

| Change | Production effect |
| --- | --- |
| GPU min-instances = 1 (always on) | ≈ **$764/month on its own: breaks the budget. Never do this.** |
| Zonal redundancy left on (Cloud Run default) | +≈ $18 |
| GPU at 8 vCPU / 32 GiB | +≈ $18 |
| 4 GPU sessions per course instead of 2 (idle tails) | +≈ $18 |
| Rendering on Cloud Batch Spot c2d-highcpu-8 | Render cost $44 → ≈ $10, plus disk and preemption handling |
| Render at 8× real time instead of 4× | Render cost doubles to ≈ $89 |
| SLA-covered DB (db-custom-1-3840) | +≈ $24 |
| 100 courses/month instead of 40 | Variable lines (GPU, render, TTS, workers, storage, API) ×2.5; Cloud SQL, staging and shared unchanged: ≈ $352. The 100 GB free egress does not scale, so egress adds ≈ $18 more, giving **≈ $370 total** (estimate) |

## Decision (proposed)
- **Region us-central1** for all services. Re-evaluate if Mumbai L4 becomes generally available.
- **Controls**, applied when the PO approves GCP setup:
  - an alerts-only billing budget at $250 with 50/90/100% actual and 100% forecast thresholds
  - Cloud Run spend-cap budgets on the GPU service (launch stage to confirm)
  - GPU `max-instances=1` and `min-instances=0`, zonal redundancy off
  - staging DB stopped out of hours
  - lifecycle rules on buckets
  - Artifact Registry cleanup policies
- **Measure, then revise:** Phases 3 and 5 record GPU-seconds, tokens and render time per run, and this ADR is updated with real cost per course before Phase 7.

## Consequences
- The projection sits well under the $500 ceiling (500 / 175 ≈ 2.9× headroom), provided the GPU scales to zero. About 100 courses a month (≈ $370) would still fit.
- Any step that creates billable resources, requests GPU quota or raises max-instances is a PO hard stop.
