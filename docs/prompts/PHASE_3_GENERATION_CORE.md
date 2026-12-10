Read CLAUDE.md and docs/PRD.md. Phase 2 must be approved first.
Goal: a working text course generated end to end for all three games.
Deliverables:
1.  Database schema and migrations, authentication with allow-listed Google accounts, role checks on every endpoint, audit log.
2.  Game packs for BGMI, Free Fire and Valorant: config, source-tagged knowledge base template, patch version, pronunciation lexicon.
3.  The 7-input course wizard and the inference review step, connected to real APIs.
4.  Workflow engine with the runtime agents (Orchestrator, Research, Instructional Design, Curriculum, Content, Assessment, QA), persisted step state, retries and resume after failure.
5.  Self-hosted language model served from one shared server, chosen per the Phase 1 ADR, with schema-validated outputs and unverified claims flagged.
6.  Generation monitor screen showing live step progress.
7.  Tests: unit, integration, API and one end-to-end journey per game.
End with docs/delivery/sprints/PHASE_3_REPORT.md including cost per generated course, then stop for PO review.