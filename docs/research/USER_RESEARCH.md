# User research summary and personas

- Owner: ws:product. Date: 2026-12-10. Story: E15-S07.
- **Status: provisional.** These personas come from the PRD and from public GG Life research only. **No users were interviewed, surveyed or observed.** Nothing below is a quote from a real person. Each persona stays provisional until it has been checked with GG Life users. The validation plan is in section 5.
- Uses: the journey map and information architecture (`docs/UI_UX_GUIDELINES.md`), the screen designs, and the acceptance tests for roles.

## 1. Sources and method

| Source | What it gives us | Confidence |
| --- | --- | --- |
| [PRD](../PRD.md) §1–§4, §10, §12 | The four roles and what each can do, the seven inputs, the v1 screens, targets, fewer than 25 users, internal use only | High: PO baseline |
| [GG_LIFE.md](GG_LIFE.md) | What GG Life publishes today: formats (Quick Learns, Guides, Pathways), text-first India pathways, careful hedged tone ("No rank guarantee."), trademark notices, a review step before publication ("GG Life reviews learning content before publication.") | Medium: public pages only, 2026-12-10 |
| [GAME_IP_POLICY.md](GAME_IP_POLICY.md) | Constraints every role works under: descriptive names, notices, schematic diagrams | Medium: our reading, not legal advice |
| [TRACEABILITY.md](../delivery/TRACEABILITY.md) | Stories and acceptance criteria per role | High: derived from the PRD |

Method: each PRD capability was mapped to the role that owns it, then to the screens that role needs (PRD §10). Goals and pain points are **inferred** from the PRD's stated purpose and from how GG Life works in public. Each inferred statement is marked *(assumption)* and listed again in section 4.

## 2. Context all personas share

- **Small, internal, trusted team.** Fewer than 25 users. Google accounts on an allow-list. No public sign-up (PRD §2, §3).
- **The product is a production line for courses, not a learning platform.** Learners never use ONEBE. They use what it exports (PRD §1, §5).
- **Quality is gated by people.** A Domain Reviewer must approve before final export (PRD §8). Content is "for ages 16+" on GG Life today, and GG Life states that it reviews content before publication (GG_LIFE.md).
- **Three games in v1:** BGMI, Free Fire and Valorant. Each is a game pack with a patch version and a knowledge base (PRD §2, §8).
- **Long-running work.** A text course takes up to 20 minutes and a lesson video up to 15 minutes (PRD §12). People start work, leave and come back.
- **English only in v1, India and US audiences.** GG Life's BGMI and Free Fire pathways are India-only (GG_LIFE.md).

## 3. Personas

### 3.1 Course Designer (primary persona)

**Role in the PRD:** "Create projects, run generation, edit everything, request regeneration."

| | |
| --- | --- |
| Who | A GG Life instructional or content specialist who knows esports well and builds courses for one or more games *(assumption: background and seniority not known)* |
| Main goal | Turn a course idea into a complete, accurate, on-brand course pack quickly, without hand-building every lesson, video and quiz |
| How often | The main daily user. Works on several courses at once over days *(assumption)* |
| Devices | Laptop or desktop. Tablet width must work (PRD §10). Long editing sessions *(assumption)* |

**Key tasks** (PRD §4, §5, §10):
1. Start a course with the seven inputs, then check and edit what ONEBE inferred (duration, modules, formats, assessment types, media plan) before full generation.
2. Watch generation progress, leave, and come back to a run that resumes after failures.
3. Edit the curriculum, lessons, assessment items and storyboard scenes.
4. Regenerate one course, module, lesson, item or scene, with instructions, without losing other work.
5. Fix the issues that QA and the reviewer flag (unverified claims, coverage gaps, media checks).
6. Preview the course as a learner would see it, then export it.

**Needs → design implications:**
- *Confidence in what was inferred* → the inference review screen shows each inferred value with its reason (`course-plan.rationale`) and lets them edit it inline.
- *Never lose work* → visible save state, version history per item, optimistic-concurrency conflicts explained in plain words (409 → "Someone saved a newer version").
- *Know where they are in a long run* → the generation monitor shows per-step status, time and cost, and can be left and returned to from the dashboard.
- *Targeted fixes* → a regenerate action on every course, module, lesson, item and scene, with a preview and the option to keep the old version.
- *Accuracy cues while editing* → unverified claims are visible inline, not just in the QA report.

**Likely frustrations** *(assumptions)*: generic or wrong game content; one change forcing a full rerun; unclear progress on long jobs; reviewer comments that are hard to find.

**Success looks like:** a reviewable course for one game in one sitting, with time spent on editing judgement rather than drafting.

### 3.2 Domain Reviewer (GG Life expert)

**Role in the PRD:** "Review, comment, approve or reject game accuracy." Approval is required before final export (PRD §8).

| | |
| --- | --- |
| Who | A GG Life esports expert for a specific game: coach, analyst or experienced player *(assumption)*. Named reviewers are not yet known (BLOCKERS Q-3). |
| Main goal | Make sure nothing inaccurate or off-patch ships under GG Life's name, while spending as little time as possible |
| How often | Occasional. Reviews in bursts when a course is ready *(assumption)* |
| Devices | Laptop or tablet *(assumption)* |

**Key tasks:**
1. Open a course from a review queue and see its game, patch version and QA results first.
2. Read lessons, watch videos, and check claims against sources (verified or unverified, with knowledge-base sources).
3. Comment on a specific lesson, item or scene.
4. Approve, reject or request changes, per lesson and per course (E10-S02).

**Needs → design implications:**
- *Focus on what matters* → the review view lists unverified claims and QA warnings first, each linking to its exact location.
- *Patch awareness* → the course's patch version is prominent and compared with the game pack's current version.
- *Low-effort comments* → comment directly on the content in context, and see what changed since the last review round.
- *Clear decision, clear consequence* → approve, reject and request changes say what happens next (for example "Export unlocks for the designer").
- *No authoring by accident* → reviewers cannot edit content (PRD §3; enforced by `x-onebe-roles`).

**Likely frustrations** *(assumptions)*: having to read everything to find the few risky claims; unclear sources; re-reviewing unchanged content.

**Success looks like:** a confident decision on a course in a single focused session, with comments the designer can act on without a meeting.

### 3.3 Admin

**Role in the PRD:** "Manage users, game packs, model config; view costs and infrastructure." Admin alone grants no authoring or review rights (contracts, ADR 0010).

| | |
| --- | --- |
| Who | A GG Life team lead or technical owner who runs the tool and controls access and cost *(assumption)* |
| Main goal | Keep ONEBE secure, current and within budget (under USD 500 a month, PRD §2) |
| How often | Weekly, and whenever someone joins or a game patch lands *(assumption)* |

**Key tasks:** invite users and assign roles (allow-list); enable or disable game packs and see their patch versions (E20-S02); review model configuration; watch cost per course and monthly spend (PRD §12); read the audit log (E03-S03).

**Needs → design implications:**
- *Safe access control* → invitations are bound to the Google account at first sign-in (ADR 0008), and role changes are shown and audited.
- *Cost visibility before surprise* → cost per course and month-to-date spend against the budget on the settings and history screens.
- *Patch hygiene* → game pack status and patch version shown in one place, with the courses generated on older patches.

**Likely frustrations** *(assumptions)*: unexpected GCP spend; not knowing who can do what; stale game packs.

### 3.4 Viewer

**Role in the PRD:** "Read-only preview."

| | |
| --- | --- |
| Who | A GG Life stakeholder (management, partner manager, another team) who needs to see courses but not change them *(assumption)* |
| Main goal | See finished or in-progress courses and their status without risk of changing anything |
| How often | Occasional *(assumption)* |

**Key tasks:** browse courses and their status; open the course preview; possibly download an approved export *(assumption: export access for Viewers is not specified in the PRD and needs a PO decision; see section 4)*.

**Needs → design implications:** read-only screens show no inactive edit controls, and clearly say the view is read-only. Course status (draft, in review, approved, exported) is always visible.

## 4. Assumptions to validate

| # | Assumption | Why it matters | How to check |
| --- | --- | --- | --- |
| A1 | Course Designers are esports-literate content specialists, not developers | Wording, how much to explain AI settings | Ask GG Life who will use ONEBE |
| A2 | Designers work on several courses over several days | Dashboard design, resume and notification needs | Ask; later, observe a pilot |
| A3 | Domain Reviewers are game-specific experts who review in bursts | Review queue, per-game assignment, notifications | Ask GG Life (Q-3: named reviewers) |
| A4 | Reviewers want unverified claims and QA warnings first | Order of the review screen | Usability test with one reviewer per game |
| A5 | Admin is one technical owner, not a separate IT team | Settings depth, cost views | Ask the PO |
| A6 | Viewers need preview only, not export downloads | Role permissions on the export screen | **PO decision**. Default: Viewers can preview but not download, as the PRD says "read-only preview" |
| A7 | People work on laptops, sometimes tablets; not phones | Responsive scope (PRD: tablet and up) | Ask; matches the PRD |
| A8 | A person may hold several roles (for example Designer and Reviewer) | Navigation must merge role menus cleanly | Ask; the contracts already allow several roles |
| A9 | A designer must not approve their own course | Separation of duties in review | **PO decision**. Default: not allowed. A person cannot approve a course they designed (separation of duties), and the PO can relax this if the team is too small |

## 5. Validation plan

No research with users can happen until the PO gives access to GG Life users. This is tracked as an open question, not a blocker, because the design can proceed on the PRD.

1. **Short interviews (30 minutes, one per role), when access is granted:** current course-building process, tools, pain points, review habits, devices. Notes are recorded with consent, and only roles are named in the repository.
2. **Usability test of the Phase 2 prototypes** with at least one Designer and one Reviewer: the 7-input flow, inference review, regeneration and the review decision.
3. **Update this document**: mark each assumption confirmed, changed or rejected, with the date and method. Personas lose the "provisional" label only after step 1.

Questions for the PO now: the named Domain Reviewers per game (Q-3), Viewer export access (Q-6) and self-approval (Q-7). They are recorded in [BLOCKERS.md](../delivery/BLOCKERS.md).
