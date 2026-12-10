# Blockers and PO Decisions

Anything that blocks work goes here: credentials, GPU quota, access, or a decision only the PO can make. Work continues on anything that is not blocked. Close an item by moving it to **Resolved** with the date and the decision or evidence.

Status values: `open` (blocking something), `workaround` (progress continues without lowering quality), `resolved`.

## Open

| ID | Raised | Area | Blocker / decision needed | Impact | Workaround | Owner | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| B-001 | 2026-12-10 | Repository | **Repository licence.** Phase 1 asks the PO to choose one. Options: (a) proprietary, all rights reserved (recommended for an internal tool); (b) a permissive open-source licence such as Apache-2.0 or MIT; (c) source-available. | Until decided the repo carries no licence file, so the default is all rights reserved. Note: while the repo is public, GitHub's Terms of Service still let anyone view and fork it, so this depends on B-002. | README says no licence has been granted. Tracked in issue #23. | PO | workaround |
| B-002 | 2026-12-10 | Repository | **Repository visibility.** github.com/ManikumarPokala/ONEBE is **public**, but ONEBE is an internal GG Life tool. Decide whether it should be private. Note: GitHub Actions minutes are free and unlimited for public repos, but limited on private repos on the Free plan (Rule 5). | Research notes, ADRs and cost models are publicly visible. No secrets are ever committed in either case. | Continue. Write nothing confidential to the repo. Tracked in issue #23. | PO | workaround |
| B-003 | 2026-12-10 | Platform | **GCP access.** No confirmed GCP project, billing account or GPU quota (PRD §2, §14 Q4). The `gcloud` CLI is not installed on this machine. | Nothing can be deployed. Cost figures are estimates from public price lists, not measurements. | Everything runs locally. GCP work is designed and written as code but not applied (hard stop 2). | PO | workaround |
| B-004 | 2026-12-10 | Platform | **Docker not installed** on the development machine, so Docker Compose cannot be run locally here. | Local container runs cannot be verified on this machine. | Planned: once the skeleton exists (Phase 1, deliverable 5), CI on GitHub-hosted runners (which have Docker) will validate and start the Compose services. Services will also be runnable natively for local development. `uv` and `pnpm` are installed here. | Platform | workaround |
| B-005 | 2026-12-10 | Repository | **Required status checks on `main`.** Branch protection requiring a PR is enabled now. Required CI checks can only be added once CI exists. | None yet. | Add the required checks in the skeleton PR (Phase 1, deliverable 5). | Platform | workaround |
| B-006 | 2026-12-10 | Product | **Commercial use of game IP (PO + legal).** No publisher grants permission for paid, company-run courses using its game IP. KRAFTON's BGMI guideline forbids paid access to content with BGMI IP. Riot requires a written licence for any commercial or paywalled project. Garena's ToS forbids commercial use and derivative works. All three claim game locations as their IP, and Riot also claims location names. Course text that names and explains characters, items and mechanics is a separate exposure (GAME_IP_POLICY.md implication 2). See `docs/research/GAME_IP_POLICY.md`. Decide: will GG Life charge for ONEBE game courses? If so, seek written permission (KRAFTON: an "official inquiry", with battlegroundsindia_support@krafton.com as the published contact for partnerships; Riot: a written licence agreement; Garena: **no permission route found**, because its legal@garena.com address handles only infringement claims) and get counsel's view on descriptive names, course text and map schematics. Also decide guardrail 3's scope: generic diagram layouts by default and map names allowed in text. Map-specific diagrams would improve game accuracy (PRD §8) but raise the IP exposure. | Paid release of any game course. Faithful real-map diagrams. | ONEBE guardrails apply by default: names only, non-affiliation notice, generic or fictional schematic layouts, no gameplay capture. Building continues. Selling waits. | PO | open |
| B-007 | 2026-12-10 | AI | **Kokoro-82M training-data provenance (PO acknowledgement).** The licence is Apache-2.0, but the model card says training data includes synthetic audio from closed commercial TTS providers. Accept Kokoro (better quality) or choose the Piper fallback (public-domain voice, lower naturalness)? See ADR 0006. | ADR 0006 stays Proposed. Narration work is Phase 5. | Continue. TTS is not needed until Phase 5. | PO | open |
| B-008 | 2026-12-10 | Media | **H.264 patents (PO awareness).** PRD §6 requires H.264 MP4. FFmpeg with libx264 is GPL (fine for internal, non-distributed use), but H.264 is patent-encumbered, and Cisco's free patent coverage applies only to Cisco's prebuilt OpenH264 binary. Not a legal opinion. | None for now. Could matter if exported videos are distributed commercially at scale. | Continue with H.264 as the PRD requires. Raise with legal before external distribution. | PO | open |
| B-009 | 2026-12-10 | Platform | **GCP region.** ADR 0009 proposes us-central1: cheaper, Always Free storage tier, L4 GPUs available without an invitation. asia-south1 (Mumbai) is closer to users but its L4 is invitation-only. Confirm the region and any data-residency requirement. | Cost model and latency | Design assumes us-central1. Nothing is deployed yet. | PO | open |
| B-010 | 2026-12-10 | Quality | **Performance targets need the reference environment.** The under-20-minute text course and under-15-minute video targets (PRD §12) must be measured on GCP staging (one L4), which needs B-003. | Formal performance acceptance (E07-S05, E11-S06, E18-S03) cannot be signed off before staging exists. | Phases 3 to 6 record clearly labelled local measurements. Formal measurement on staging moves to Phase 7. | Platform | workaround |

## PO open questions (from PRD §14)

| ID | Question | Why it matters | Default used until answered |
| --- | --- | --- | --- |
| Q-1 | Which languages come after English (for example Hindi)? | Choice of TTS model and font coverage | English only. Unicode-safe text pipeline. |
| Q-2 | Expected courses per month? | Cost model and GPU sizing | 40 courses/month (planning assumption, stated in ADR 0009) |
| Q-3 | Who are the named GG Life Domain Reviewers? | Allow-list seeding, review flow testing | Roles are tested with test accounts |
| Q-4 | Is a GCP project with billing and GPU quota available now? | Phase 7, cost measurement | See B-003 |
| Q-5 | VALORANT is a v1 game in the PRD. GG Life publishes no VALORANT course today, but its public code suggests one is planned: a game picker on the request-access form and an authoring template (research 2026-12-10). Confirm it stays in v1 and when. | Game pack scope, Riot licence question (B-006) | Keep all three games per PRD |
| Q-6 | Can Viewers download approved exports, or only preview? The PRD says "read-only preview". | Export screen permissions (USER_RESEARCH A6) | Preview only, no downloads |
| Q-7 | May a person approve a course they designed (separation of duties)? | Review flow, approval gate (USER_RESEARCH A9) | Not allowed |

## Resolved

| ID | Raised | Resolved | Decision / evidence |
| --- | --- | --- | --- |
