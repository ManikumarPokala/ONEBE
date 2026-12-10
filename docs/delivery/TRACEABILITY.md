# Requirements Traceability

Baseline: [docs/PRD.md](../PRD.md) v1.0 (2026-12-10). This file is owned by **ws:product**.

Each PRD section maps to one or more epics. Each epic breaks into stories with testable acceptance criteria (AC). Each epic is a GitHub issue labelled `type:epic`, its workstream and its planned phase. The stories appear as a checklist in that issue. A story is done only when its ACs are met with evidence: a test, CI run, screenshot or merged PR. The **Evidence** column is filled in as work lands. Today it is empty for anything not yet built.

Story IDs are stable: `E<epic>-S<story>`. When the PRD changes (only with PO approval), update this file in the same PR.

## 1. PRD section → epics

| PRD section | Requirement summary | Epics |
| --- | --- | --- |
| §1 What ONEBE is | Internal course research/generation/review/export tool. Not an LMS, payments, tournaments or general course generator | E05, E07, E09, E10, E14 (scope guard: every epic) |
| §2 Fixed constraints | Zero spend except GCP under USD 500/month. Under 25 GG Life users. BGMI, Free Fire, Valorant as game packs. Code first, open-weight self-hosted models only. GCP, nothing deployed until access confirmed | E02, E04, E06, E18, E19 |
| §3 Users and roles | Admin, Course Designer, Domain Reviewer, Viewer. Google sign-in with an allow-list | E03, E20 |
| §4 Seven inputs | Exactly 7 mandatory inputs. Inferences shown for editing before full generation | E05 |
| §5 Outputs | Course frame, curriculum, lessons, assessments mapped to objectives, media, QA, export ZIP | E07, E08, E10, E11, E12, E13, E14 |
| §6 Media rules | Deterministic code-rendered pipeline. 1080p30 H.264. Subtitles from timings. Pronunciation lexicon. No avatars | E11, E12, E13 |
| §7 Game IP and content safety | No extracted assets. Schematic diagrams only. Publisher policies documented. Public-pages-only research | E17, E11 |
| §8 Game accuracy | Source-tagged knowledge base per game pack, patch version, unverified claims flagged, reviewer approval before export | E04, E10 |
| §9 Runtime AI agents | 9 logical agents on one model server and one workflow engine. Schema-validated output, persisted step state, resume, targeted regeneration, cost/latency logs | E06, E07, E09, E18 |
| §10 Screens | 15 v1 screens, each with all states, WCAG 2.2 AA, responsive to tablet | E15, E16, E20 (screen stories also sit in feature epics) |
| §11 Brand and design | Logo, icon, favicon, colour, free fonts, Lucide, illustrations, video/slide templates as tokens in design/ | E15 |
| §12 Non-functional | Text course under 20 min. Video under 15 min. Cost per course shown. Retries. Security. Backups | E18, E19, E03, E06 |
| §13 Release acceptance | 8 release criteria | See §3 below |
| §14 Open questions | PO questions | [BLOCKERS.md](BLOCKERS.md) Q-1 to Q-4 |

## 2. Epics and stories

Workstream owner in brackets. Phase = planned phase from `docs/prompts/`.

### E01 Delivery foundation [ws:platform] — Phase 1 — PRD header, §2
| ID | Story | Acceptance criteria | Evidence |
| --- | --- | --- | --- |
| E01-S01 | Repo foundation | README, .gitignore, .env.example, PR and issue templates, review checklist, blockers log and CHANGELOG exist. Licence decision logged for PO | |
| E01-S02 | Traceability | Every PRD section maps to epics and stories with AC. An epic issue exists per epic with `ws:*` labels | |
| E01-S03 | Phase reports | Each phase ends with a report in `docs/delivery/sprints/` listing verified-done items with evidence links, defects, risks and cost to date | |

### E02 Architecture and contracts [ws:platform] — Phase 1 — §2, §9, §12
| ID | Story | Acceptance criteria | Evidence |
| --- | --- | --- | --- |
| E02-S01 | Architecture ADRs | ADRs for backend/frontend, database/storage, workflow engine, model serving, model candidates, video renderer and subtitles, auth, and cost model. Each compares at least 2 options on quality, licence, cost and maintainability | |
| E02-S02 | Model evaluation | `docs/MODEL_EVALUATION.md` records each candidate model's licence from its official source, with commercial use verified, before adoption | |
| E02-S03 | Contracts | JSON Schemas for the 7 inputs, course, lesson, assessment item, storyboard scene and QA report, plus an OpenAPI draft, in `contracts/`. CI validates the schemas and their examples | |
| E02-S04 | Skeleton and CI | Monorepo runs locally. `GET /health` returns 200. One authenticated blank page. Docker Compose for local services. CI runs lint, type-check, tests, secret scan and dependency scan, and is green | |

### E03 Authentication, roles and audit [ws:platform] — Phase 3 — §3, §12
| ID | Story | Acceptance criteria | Evidence |
| --- | --- | --- | --- |
| E03-S01 | Google sign-in with allow-list | Only allow-listed Google accounts can sign in. Others get a clear refusal screen and the attempt is audit-logged. The session cookie is HttpOnly, Secure and SameSite | |
| E03-S02 | Role checks on every API call | Every endpoint declares its allowed roles (Admin, Designer, Reviewer, Viewer). An automated test lists all routes and fails if any lacks a role guard. A Viewer cannot change anything | |
| E03-S03 | Audit log | Sign-in, role changes, generation start, regeneration, approval/rejection and export each write an audit record (actor, action, target, time). Admins can view it | |
| E03-S04 | Secrets | No secrets in git (secret scan in CI). Runtime secrets come from env locally and Secret Manager in GCP | |

### E04 Game packs and knowledge base [ws:ai] — Phase 3 — §2, §8
| ID | Story | Acceptance criteria | Evidence |
| --- | --- | --- | --- |
| E04-S01 | Game pack format | A game pack is config plus knowledge base plus patch version plus pronunciation lexicon, validated by a JSON Schema. Adding a game needs no code change | |
| E04-S02 | BGMI, Free Fire, Valorant packs | All three packs load and validate. Each has a current patch version and source-tagged knowledge entries | |
| E04-S03 | Source tagging | Every knowledge entry carries a source (URL or named GG Life expert) and a verified date. Entries without a source are marked unverified | |
| E04-S04 | Course records patch | Every course stores the game pack patch version it was generated against, shown in the UI and the export manifest | |

### E05 Course wizard and inference review [ws:experience] — Phase 3 — §4
| ID | Story | Acceptance criteria | Evidence |
| --- | --- | --- | --- |
| E05-S01 | Seven-input wizard | The wizard collects exactly: game (enabled packs only), topic, audience, skill level (Beginner/Intermediate/Advanced/Pro), region, language (English only in v1), 1 to 8 objectives. All mandatory. Validated on client and server against `contracts/course-input` | |
| E05-S02 | Inference review | Before full generation the system shows its inferred duration, module count, formats, assessment types and media plan. The designer can edit them, and the edits are saved | |
| E05-S03 | Wizard states | Loading, validation error, server error, draft-saved and success states. Fully keyboard operable. WCAG 2.2 AA | |

### E06 Workflow engine and runtime agents [ws:ai] — Phase 3 — §9, §12
| ID | Story | Acceptance criteria | Evidence |
| --- | --- | --- | --- |
| E06-S01 | Durable step engine | Each run is a graph of steps with state persisted in Postgres. Killing a worker mid-run and restarting resumes without redoing completed steps (integration test) | |
| E06-S02 | Retries | A failed step retries with backoff up to a configured limit. Completed steps are never lost. A final failure is shown with a recovery action | |
| E06-S03 | Agent roles | Orchestrator, Research, Instructional Design, Curriculum, Content, Assessment, Media Production, QA and Refinement are implemented as roles sharing one model server | |
| E06-S04 | Schema-validated outputs | Every agent output is validated against its contract. Invalid output is repaired or retried, never stored unvalidated | |
| E06-S05 | Run telemetry | Each step logs tokens in/out, GPU-seconds, wall time and render time. Totals per run and per course are stored | |
| E06-S06 | Generation monitor | The monitor screen shows live step progress, failures and retry controls | |

### E07 Text course generation [ws:ai] — Phase 3 — §5
| ID | Story | Acceptance criteria | Evidence |
| --- | --- | --- | --- |
| E07-S01 | Course frame | Generates title, description, audience, prerequisites, objectives, outcomes, duration and learning pathway, valid against `contracts/course` | |
| E07-S02 | Curriculum | Generates modules, then lessons, then topics in sequence. Every objective is covered by at least one lesson | |
| E07-S03 | Lessons | Each lesson has an explanation, game-specific examples, tactical breakdowns, drills, training routines and scenarios, valid against `contracts/lesson` | |
| E07-S04 | Unverified claims | Claims not supported by the game pack knowledge base are flagged unverified in the content and the QA report | |
| E07-S05 | Performance | A full text course for each of the 3 games is generated in under 20 minutes (measured, logged) | |

### E08 Assessments [ws:ai] — Phase 3 — §5
| ID | Story | Acceptance criteria | Evidence |
| --- | --- | --- | --- |
| E08-S01 | Quizzes | Quiz items with answer explanations, each mapped to an objective, valid against `contracts/assessment-item` | |
| E08-S02 | Assignments and rubrics | Assignments with rubrics (criteria × levels), mapped to objectives | |
| E08-S03 | Assessment builder | Designers can add, edit, reorder and delete items and regenerate a single item | |

### E09 Editing and targeted regeneration [ws:experience] — Phase 4 — §5, §9, §10
| ID | Story | Acceptance criteria | Evidence |
| --- | --- | --- | --- |
| E09-S01 | Curriculum editor | Add, rename, reorder and delete modules and lessons. Changes persist and are versioned | |
| E09-S02 | Lesson editor | Rich editing of every lesson section, with autosave and validation | |
| E09-S03 | Targeted regeneration | Regenerating one course, module, lesson, assessment item or video scene changes only that target (test asserts everything else is byte-identical) | |
| E09-S04 | Version history and compare | Every change and regeneration creates a version. A diff view compares any two | |
| E09-S05 | Refinement agent | Regeneration requests carry designer instructions to the Content Refinement agent | |

### E10 QA and domain review [ws:quality] — Phase 4 — §5, §8
| ID | Story | Acceptance criteria | Evidence |
| --- | --- | --- | --- |
| E10-S01 | Automated QA report | Each course gets a report covering structure completeness, objective coverage, unverified-claim flags and media checks, valid against `contracts/qa-report` | |
| E10-S02 | Domain review | A Domain Reviewer can comment on, approve or reject game accuracy per lesson and per course | |
| E10-S03 | Approval gate | Final export is refused until a Domain Reviewer has approved (API test) | |
| E10-S04 | QA dashboard | A screen shows QA results and review status, with links to each issue's location | |

### E11 Video pipeline: script, storyboard, scenes [ws:media] — Phase 5 — §6, §7
| ID | Story | Acceptance criteria | Evidence |
| --- | --- | --- | --- |
| E11-S01 | Script and storyboard | Each lesson gets a script and storyboard saved as scene specs valid against `contracts/storyboard-scene` | |
| E11-S02 | Deterministic renderer | Diagrams, map schematics, text and motion graphics are rendered from code with the brand template. The same spec renders identically twice (hash test) | |
| E11-S03 | Assembly | FFmpeg assembles 1920×1080, 30 fps, H.264 MP4, 2 to 5 minutes per lesson. ffprobe check in tests | |
| E11-S04 | Scene regeneration | One scene re-renders and re-assembles without re-rendering the others | |
| E11-S05 | Video workspace | Storyboard editor, scene preview and scene regeneration screen | |
| E11-S06 | Render performance | One lesson video, including narration, renders in under 15 minutes (measured) | |

### E12 Narration and subtitles [ws:media] — Phase 5 — §6
| ID | Story | Acceptance criteria | Evidence |
| --- | --- | --- | --- |
| E12-S01 | Narration | Narration uses the licence-verified open-weight TTS model from the ADR | |
| E12-S02 | Pronunciation lexicon | Gaming terms from the game pack lexicon are pronounced as specified (lexicon test fixtures) | |
| E12-S03 | Subtitles | VTT subtitles are timed from the script and narration timings. Sync drift stays within tolerance (media QA check) | |

### E13 Learning media [ws:media] — Phase 5 — §5, §6
| ID | Story | Acceptance criteria | Evidence |
| --- | --- | --- | --- |
| E13-S01 | Tactical diagrams and infographics | Code-generated SVG/PNG with the brand style. Original schematics only | |
| E13-S02 | Slide deck per module | A PPTX and PDF slide deck per module, generated from code with the brand template | |
| E13-S03 | PDF handouts | A PDF handout per lesson, generated from code | |
| E13-S04 | Thumbnails | A course thumbnail and a video thumbnail per lesson, from code | |
| E13-S05 | Generative images (only if needed) | Used only where code cannot do the job, with an ADR and a licence-verified model | |

### E14 Export and packaging [ws:platform] — Phase 6 — §5
| ID | Story | Acceptance criteria | Evidence |
| --- | --- | --- | --- |
| E14-S01 | Export ZIP | The ZIP contains a JSON manifest (validated), Markdown/HTML lessons, PDFs, MP4s, VTTs, PPTX/PDF slides and images | |
| E14-S02 | Export screen | Shows package contents, approval status, progress and download | |
| E14-S03 | Package integrity | An automated test opens the ZIP, validates the manifest and plays/probes each MP4 | |

### E15 Brand and design system [ws:experience] — Phase 2 — §11
| ID | Story | Acceptance criteria | Evidence |
| --- | --- | --- | --- |
| E15-S01 | Brand identity | Logo and variations, app icon and favicon in `design/brand/`. Free-licensed fonts recorded | |
| E15-S02 | Design tokens | Colour, type, spacing, radius, shadow and motion tokens in `design/`, consumed by the frontend | |
| E15-S03 | Component library | Components in code with a visual catalogue and visual regression tests | |
| E15-S04 | Video and slide templates | Brand templates from licence-checked open-source assets | |
| E15-S05 | Icon and illustration usage | Lucide usage guide, empty-state illustrations. No emoji or placeholder icons | |
| E15-S06 | PO design approval | PO approves brand and designs at the end of Phase 2 (hard stop 1) | |

### E16 Application shell and journey [ws:experience] — Phases 2–6 — §10, Rule 2
| ID | Story | Acceptance criteria | Evidence |
| --- | --- | --- | --- |
| E16-S01 | Journey map and IA | `docs/UI_UX_GUIDELINES.md` maps sign-in to export. Every screen has an entry, a next step and an exit | |
| E16-S02 | App shell and navigation | Every v1 screen is reachable from the main navigation or a logical step in the flow. No orphan pages | |
| E16-S03 | Screen states | Every screen has loading, empty, error and success states | |
| E16-S04 | Accessibility | Automated axe checks are clean. Keyboard journeys pass. WCAG 2.2 AA contrast | |
| E16-S05 | Responsive | Every screen works at tablet width (768 px) and above | |
| E16-S06 | Dashboard, preview, history, asset library | Built per the designs, linked into the journey | |
| E16-S07 | Error and recovery | Dedicated error states with recovery actions (retry, resume, back) | |
| E16-S08 | Journey audit | E2E tests walk full journeys. A link checker finds no dead ends | |

### E17 Game IP and content safety [ws:product] — Phases 1, 5 — §7
| ID | Story | Acceptance criteria | Evidence |
| --- | --- | --- | --- |
| E17-S01 | Publisher policy summary | `docs/research/GAME_IP_POLICY.md` summarises the Krafton, Garena and Riot policies from official sources | |
| E17-S02 | GG Life research | `docs/research/GG_LIFE.md` uses public pages only, respects robots.txt, and separates facts from assumptions | |
| E17-S03 | No extracted assets | A release check confirms no official logos, maps, art, screenshots or audio exist in the repo or outputs | |

### E18 Cost, observability, performance [ws:platform] — Phases 1, 3–7 — §2, §12
| ID | Story | Acceptance criteria | Evidence |
| --- | --- | --- | --- |
| E18-S01 | Cost model | ADR with a monthly estimate for dev, staging and prod under USD 500, with assumptions | |
| E18-S02 | Cost per course in UI | The UI shows measured cost per course from run telemetry | |
| E18-S03 | Performance tests | Measured against the PRD targets: under 20 min per text course, under 15 min per video | |

### E19 Deployment, backup and release [ws:platform] — Phase 7 — §12, §13
| ID | Story | Acceptance criteria | Evidence |
| --- | --- | --- | --- |
| E19-S01 | Staging and production on GCP | Infrastructure as code. GPU scales to zero. Spot GPUs for batch. Budgets and alerts (PO approval required: hard stop 2) | |
| E19-S02 | CI/CD | Deploys to staging on merge. Production only after PO approval | |
| E19-S03 | Backup and restore | Daily DB backup, storage versioning, restore tested once with evidence | |
| E19-S04 | Rollback | Rollback tested once with evidence | |
| E19-S05 | Release report | `docs/delivery/RELEASE_REPORT.md` covers every acceptance criterion with evidence. PO sign-off (hard stop 3) | |

### E20 Settings and administration [ws:experience] — Phase 6 — §3, §10
| ID | Story | Acceptance criteria | Evidence |
| --- | --- | --- | --- |
| E20-S01 | User and access management | Admin adds and removes allow-listed users and assigns roles. Audit-logged | |
| E20-S02 | Game pack settings | Admin enables or disables game packs and sees their patch versions | |
| E20-S03 | Model configuration | Admin views and edits the model server config (endpoint, model ID, limits). Changes are audit-logged | |
| E20-S04 | Cost view | Admin sees cost per course and month to date (the GCP console covers infrastructure monitoring in v1) | |

## 3. Release acceptance (PRD §13) → stories

| # | Release criterion | Verified by |
| --- | --- | --- |
| 1 | 7-input flow for each of 3 games gives a full course with at least one video per module | E05-S01, E07-S01…S05, E11-S03, E16-S08 (E2E per game) |
| 2 | Everything editable. Scene, lesson and item regeneration works | E08-S03, E09-S01…S04, E11-S04 |
| 3 | Domain Reviewer approval works. Export ZIP opens and plays | E10-S02, E10-S03, E14-S01, E14-S03 |
| 4 | Every model in use has a recorded commercial-use licence check | E02-S02, E12-S01, E13-S05 |
| 5 | CI green. Scans clean of criticals | E02-S04, E03-S04 |
| 6 | Staging on GCP. Production config verified. Rollback tested. Cost projection within budget | E19-S01…S04, E18-S01 |
| 7 | Docs describe what was actually built | Review checklist "Scope and truth", every PR |
| 8 | PO signs off a written release report with evidence links | E19-S05 |

## 4. Screen coverage (PRD §10) → stories

| Screen | Story |
| --- | --- |
| Sign-in | E03-S01 |
| Dashboard | E16-S06 |
| 7-input course wizard | E05-S01, E05-S02 |
| Generation monitor | E06-S06 |
| Curriculum editor | E09-S01 |
| Lesson editor | E09-S02 |
| Assessment builder | E08-S03 |
| Video workspace (storyboard, scene regeneration) | E11-S05 |
| Asset library | E16-S06 |
| QA and review | E10-S04, E10-S02 |
| Course preview | E16-S06 |
| Export | E14-S02 |
| Generation history | E16-S06, E09-S04 |
| Settings (users, game packs, models) | E20-S01…S03 |
| Error and recovery states | E16-S07 |

## 5. GitHub issues

One issue per epic, labelled `type:epic`, owner `ws:*` and `phase:*`. The stories appear in each issue as a checklist. Issue numbers are listed below once created.

| Epic | Issue |
| --- | --- |
| E01 Delivery foundation | [#2](https://github.com/ManikumarPokala/ONEBE/issues/2) |
| E02 Architecture and contracts | [#3](https://github.com/ManikumarPokala/ONEBE/issues/3) |
| E03 Authentication, roles and audit | [#4](https://github.com/ManikumarPokala/ONEBE/issues/4) |
| E04 Game packs and knowledge base | [#5](https://github.com/ManikumarPokala/ONEBE/issues/5) |
| E05 Course wizard and inference review | [#6](https://github.com/ManikumarPokala/ONEBE/issues/6) |
| E06 Workflow engine and runtime agents | [#7](https://github.com/ManikumarPokala/ONEBE/issues/7) |
| E07 Text course generation | [#8](https://github.com/ManikumarPokala/ONEBE/issues/8) |
| E08 Assessments | [#9](https://github.com/ManikumarPokala/ONEBE/issues/9) |
| E09 Editing and targeted regeneration | [#10](https://github.com/ManikumarPokala/ONEBE/issues/10) |
| E10 QA and domain review | [#11](https://github.com/ManikumarPokala/ONEBE/issues/11) |
| E11 Video pipeline: script, storyboard, scenes | [#12](https://github.com/ManikumarPokala/ONEBE/issues/12) |
| E12 Narration and subtitles | [#13](https://github.com/ManikumarPokala/ONEBE/issues/13) |
| E13 Learning media | [#14](https://github.com/ManikumarPokala/ONEBE/issues/14) |
| E14 Export and packaging | [#15](https://github.com/ManikumarPokala/ONEBE/issues/15) |
| E15 Brand and design system | [#16](https://github.com/ManikumarPokala/ONEBE/issues/16) |
| E16 Application shell and journey | [#17](https://github.com/ManikumarPokala/ONEBE/issues/17) |
| E17 Game IP and content safety | [#18](https://github.com/ManikumarPokala/ONEBE/issues/18) |
| E18 Cost, observability, performance | [#19](https://github.com/ManikumarPokala/ONEBE/issues/19) |
| E19 Deployment, backup and release | [#20](https://github.com/ManikumarPokala/ONEBE/issues/20) |
| E20 Settings and administration | [#21](https://github.com/ManikumarPokala/ONEBE/issues/21) |
