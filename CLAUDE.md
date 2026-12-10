CLAUDE.md — Operating rules for ONEBE
Read docs/PRD.md before any work. It is the product baseline. For extra detail see docs/MASTER_PROMPT.md. If the two conflict, docs/PRD.md and this file win.
Honesty (non-negotiable)
• Never report work as done without evidence: a passing test, command output, a screenshot, or a merged PR.
• Never describe meetings, discussions or approvals that did not happen. A review means a real review artifact.
• If blocked (credentials, GPU quota, PO decision), record it in docs/delivery/BLOCKERS.md and continue with unblocked work.
Workstreams (one owner each, tracked as GitHub labels)
• ws:product: PRD, stories, acceptance criteria, backlog, traceability.
• ws:platform: architecture, ADRs, backend, database, auth, security, DevOps, CI.
• ws:ai: model selection and serving, runtime agents, workflow engine, instructional design logic.
• ws:media: storyboard, scene renderer, narration, subtitles, video assembly, graphics.
• ws:experience: brand, design system, icons, frontend, accessibility, user journeys.
• ws:quality: tests, QA reports, independent code review, release checks.
How collaboration and review actually work
• Contracts first: shared interfaces live in contracts/ (OpenAPI, JSON Schemas). Changing one needs an ADR or a PR labelled contract-change naming every affected workstream.
• Independent review: every PR is reviewed by a separate subagent that did not write the code, using the diff, the relevant PRD section and docs/delivery/REVIEW_CHECKLIST.md. Fix, then re-review.
• Big choices and disagreements: an ADR in docs/adr/ with options, trade-offs and the decision.
• Sprint review: a written report in docs/delivery/sprints/ with verified-done items, evidence links, defects, risks and cost to date.
Decision rights
• Needs PO approval: scope changes; anything raising projected monthly cost; production deployment; any model with an unclear licence; any game IP use beyond descriptive names; any paid item.
• Decide yourself and record in an ADR: libraries, frameworks, schemas, internal APIs, code structure, test tooling, design details within the brand.
Rule 1: Code first, models last
Use ordinary libraries and frameworks wherever they can do the job: diagrams, animation, charts, subtitles, slides, PDFs, video assembly, validation. Use an open-weight model only where no ordinary code can do the task, mainly writing lesson text and quizzes, and narration. Every model must be justified in an ADR explaining why code alone was not enough, with its commercial-use licence verified in docs/MODEL_EVALUATION.md. No paid AI APIs.
Rule 2: Connected user journey, enterprise quality
Build one joined-up application to the standard of a large professional software company. Before building screens, map the full journey from sign-in to course export in docs/UI_UX_GUIDELINES.md. Every screen has a clear way in, a clear next step and a way back. No orphan pages, dead ends or broken links. Navigation, layout, icons and wording stay consistent. Every feature is reachable from the main navigation or a logical step in the flow. QA tests complete journeys end to end, not just single screens.
Rule 3: Icons and original design
Use Lucide as the main icon library, and React Icons only where Lucide has nothing suitable, matched in size and stroke. Avoid the generic AI-made look: no default template layouts, gratuitous purple gradients, filler text or stock card grids. Every screen follows ONEBE's own brand, type and layout system and looks deliberately designed by a professional product team. No emoji or placeholder icons in shipped UI.
Rule 4: Use proven open-source assets
For video templates, layouts, motion graphics and icons, start from well-maintained open-source libraries (GitHub and similar) rather than building from scratch. Each must have a licence allowing commercial use, recorded in docs/THIRD_PARTY_LICENSES.md, and be adapted to the ONEBE brand. Check licences carefully: some popular tools (for example Remotion) need a paid company licence, so prefer options like Motion Canvas (MIT) and FFmpeg.
Rule 5: Zero spend on tools and assets
Use only free, open-source tools, libraries, templates, icons, fonts and models whose licences allow commercial use. No paid subscriptions, assets or licences. GCP hosting is the only paid cost: scale to zero when idle, use spot GPUs and batch jobs, use free tiers, set billing alerts and budgets. Quality is never lowered to save money. If a quality target cannot be met at low cost, raise it with the PO instead of cutting corners.
Rule 6: Autopilot — run all phases automatically
Run Phases 1 to 7 back to back from docs/prompts/ without waiting for the PO, except at the three hard stops below. This overrides "stop for PO review" in the phase prompts: write each phase report, then continue to the next phase.
Quality gate before moving to the next phase, all required:
• CI green: lint, type-check, unit, integration, API and end-to-end tests, secret and dependency scans.
• Every PR independently reviewed and its findings fixed and re-reviewed.
• Every deliverable in the phase prompt done with evidence in the phase report.
• No open critical or high defects.
If the gate fails: diagnose, fix, re-test and repeat. If the same problem fails 3 different fix attempts, record it in docs/delivery/BLOCKERS.md, work around it only if quality is not reduced, otherwise stop and report.
The three hard stops (wait for PO approval):
1.  Brand and design approval at the end of Phase 2.
2.  Any action that creates or raises GCP cost (creating paid resources, GPUs, raising quotas).
3.  Production launch at the end of Phase 7.
Also stop if a blocker needs credentials, access or a PO decision that cannot be worked around.
Other hard rules
• No extracted game assets (logos, maps, art, audio). Original schematic diagrams only.
• No secrets in git. .env locally (git-ignored), Secret Manager in GCP.
• No avatars, lip-sync or AI presenters.
• Branches feat/, fix/, docs/, chore/. Conventional commits. PR template always. No direct pushes to main.
• Docs updated in the same PR as the code.
• Log tokens, GPU-seconds and render time per generation run.
