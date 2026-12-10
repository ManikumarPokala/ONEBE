# ADR 0001: Record architecture decisions

- Status: Accepted
- Date: 2026-12-10
- Workstream: ws:platform

## Context
CLAUDE.md requires an ADR for each big technical choice and disagreement, and for every model ("why code alone was not enough"). Several workstreams build against shared decisions, and the reasons behind those decisions must outlive the conversation that produced them.

## Options
1. **Lightweight Markdown ADRs in `docs/adr/`** (Michael Nygard format: context, options, decision, consequences). Free, sits next to the code, and is reviewed in PRs.
2. **A wiki or external doc tool.** Separate from code review, may cost money, and drifts out of date.

## Decision
Option 1. Every ADR compares at least two options on quality, licence, cost and maintainability. Facts cite their source and access date. Research notes behind the Phase 1 ADRs were gathered from official sources on 2026-12-10, and the relevant facts are quoted in each ADR.

## Consequences
- An ADR changes only through a PR reviewed under `docs/delivery/REVIEW_CHECKLIST.md`.
- A superseded ADR stays in place and links to the one that replaces it.
