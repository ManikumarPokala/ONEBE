Read CLAUDE.md and docs/PRD.md first. Follow them.
Goal: a decided architecture and a working, empty skeleton. Do not build product features yet.
Deliverables (one PR per item, each reviewed by an independent reviewer subagent):
1.  Repo foundation: README, .gitignore, .env.example, licence (ask PO which), PR and issue templates, docs/delivery/REVIEW_CHECKLIST.md, docs/delivery/BLOCKERS.md, CHANGELOG.
2.  Requirements traceability: docs/delivery/TRACEABILITY.md mapping every PRD section to epics and stories with acceptance criteria; create GitHub issues with ws:* labels if gh access works, otherwise note the blocker.
3.  Architecture ADRs in docs/adr/, each comparing at least 2 options on quality, licence, cost and maintainability:
    ◦ Backend language and framework; frontend framework
    ◦ Database and object storage
    ◦ Workflow engine for runtime agents (plain job queue vs LangGraph vs others), with resumability and targeted regeneration
    ◦ Model serving (for example vLLM or llama.cpp) and scale-to-zero GPU hosting on GCP
    ◦ Open-weight model candidates (language model, English text-to-speech with gaming-term pronunciation), only where Rule 1 says code cannot do the job; verify each licence from its official source and record it in docs/MODEL_EVALUATION.md
    ◦ Deterministic video renderer (for example Motion Canvas, Manim, FFmpeg; check licences) and subtitle timing
    ◦ Authentication for allow-listed Google accounts
    ◦ Monthly cost model for dev, staging and prod, minimised, with assumptions stated
4.  Contracts in contracts/: JSON Schemas for the 7 inputs, course structure, lesson, assessment item, storyboard scene, QA report; first OpenAPI draft.
5.  Skeleton: monorepo layout from the ADRs, runs locally with a health-check endpoint and one blank authenticated page, Docker Compose for local services, CI (lint, type-check, tests, secret scan, dependency scan) green.
6.  Research: docs/research/GG_LIFE.md (public pages only, facts vs assumptions) and docs/research/GAME_IP_POLICY.md for Krafton, Garena and Riot. Without web access, record a blocker instead of writing from memory.
End by writing docs/delivery/sprints/PHASE_1_REPORT.md with evidence links, ADR decisions, blockers and PO decisions needed, then continue per Rule 6.
