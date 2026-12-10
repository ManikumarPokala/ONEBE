# ONEBE

**One Network, Every Brain, Engaged.**

ONEBE is an internal tool for the GG Life Esports team. It is used to research, generate, review and package Esports courses for BGMI, Free Fire and Valorant. A course designer enters seven inputs. ONEBE then produces a full course: curriculum, lessons, exercises, assessments, animated explainer videos, slides and graphics. People on the team review it, edit it, regenerate parts of it and export it.

ONEBE is not a learning management system, an enrolment or payment system, a tournament manager or a general course generator.

## Status

| Phase | Scope | State |
| --- | --- | --- |
| 1 Foundation | Architecture decisions, contracts, empty skeleton, CI | In progress |
| 2 Design | Brand, design system, journey map, screens | Not started |
| 3–7 | Generation, editing, media, export, deployment | Not started |

This table shows only what exists in the repository today. Phase reports in [docs/delivery/sprints/](docs/delivery/sprints/) hold the evidence.

## Where things are

| Path | What it holds |
| --- | --- |
| [docs/PRD.md](docs/PRD.md) | The product baseline. Read it first. |
| [CLAUDE.md](CLAUDE.md) | Operating rules for everyone building ONEBE |
| [docs/adr/](docs/adr/) | Architecture Decision Records |
| [docs/delivery/](docs/delivery/) | Review checklist, blockers, traceability, sprint and phase reports |
| [CHANGELOG.md](CHANGELOG.md) | Notable changes, including approved scope changes |

As each part is built, more folders are added here (`apps/`, `contracts/`, `design/`), with run instructions.

## Ways of working

- Branches are named `feat/`, `fix/`, `docs/` or `chore/`. Commits follow [Conventional Commits](https://www.conventionalcommits.org/). Nobody pushes directly to `main`.
- Every pull request uses the PR template. An independent reviewer checks it against [docs/delivery/REVIEW_CHECKLIST.md](docs/delivery/REVIEW_CHECKLIST.md) before merge.
- Shared interfaces live in `contracts/`. Changing one needs an ADR or a PR labelled `contract-change`.
- Documentation is updated in the same PR as the code it describes.
- Secrets are never committed. Locally they go in `.env` (copy [.env.example](.env.example)). In GCP they come from Secret Manager.
- Only free, open-source tools, assets and models whose licences allow commercial use. No paid AI APIs.

## Licence

No licence has been granted yet: all rights reserved. Which licence to use is a PO decision, tracked in [docs/delivery/BLOCKERS.md](docs/delivery/BLOCKERS.md).
