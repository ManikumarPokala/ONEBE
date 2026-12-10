# User research summary and personas

- Owner: ws:product. Date: 2026-12-10. Story: E15-S07.
- **Status: provisional.** These personas come from the PRD and from public GG Life research only. **No users were interviewed, surveyed or observed.** Nothing below is a quote from a real person. Each persona stays provisional until it has been checked with GG Life users. The validation plan is in section 5.
- Used by: the journey map and information architecture (`docs/UI_UX_GUIDELINES.md`, Phase 2 deliverable 2, in a later PR), the screen designs, and the acceptance tests for roles.

## 1. Sources and method

| Source | What it gives us | Confidence |
| --- | --- | --- |
| [PRD](../PRD.md) §1–§4, §10, §12 | The four roles and what each can do, the seven inputs, the v1 screens, targets, fewer than 25 users, internal use only | High: PO baseline |
| [GG_LIFE.md](GG_LIFE.md) | What GG Life publishes today: formats (Quick Learns, Guides, Pathways), text-first India pathways, careful hedged tone ("No rank guarantee."), trademark notices, a review step before publication ("GG Life reviews learning content before publication.") | Medium: public pages only, 2026-12-10 |
| [GAME_IP_POLICY.md](GAME_IP_POLICY.md) | Constraints every role works under: descriptive names, notices, schematic diagrams | Medium: our reading, not legal advice |
| [TRACEABILITY.md](../delivery/TRACEABILITY.md) | Stories and acceptance criteria per role | High: derived from the PRD |

Method: each PRD capability was mapped to the role that owns it, then to the screens that role needs (PRD §10). Everything in the personas that is not quoted from a source is **inference**. That includes the main goals, needs, frustrations, success measures and the choice of primary persona, all drawn from the PRD's stated purpose and from how GG Life works in public. Statements that would change a design decision are marked *(assumption)*, and every marked statement has a row in section 4.

## 2. Context all personas share

- **Small, internal, trusted team.** Fewer than 25 users. Google accounts on an allow-list. No public sign-up (PRD §2, §3).
- **The product is a production line for courses, not a learning platform.** Learners never use ONEBE. They use what it exports (PRD §1, §5).
- **Quality is gated by people.** A Domain Reviewer must approve before final export (PRD §8). GG Life states that it reviews content before publication. Its age statements conflict (16+ for content, 18+ for accounts and the India pathways), as GG_LIFE.md records.
- **Three games in v1:** BGMI, Free Fire and Valorant. Each is a game pack with a patch version and a knowledge base (PRD §2, §8).
- **Long-running work.** The targets are under 20 minutes for a text course and under 15 minutes for a lesson video (PRD §12). People start work, leave and come back.
- **English only in v1** (PRD §4). GG Life's markets today are the United States, India and Canada, and its BGMI and Free Fire pathways are India-only (GG_LIFE.md).
- **One person can hold several roles** (`User.roles` in the contracts), for example Designer and Reviewer *(assumption, A8: that this happens in practice)*.
- **Accessibility applies to everyone.** All screens meet WCAG 2.2 AA and work by keyboard (PRD §10). Users with visual, motor or other needs are assumed to be among the team *(assumption, A13)*.

## 3. Personas

### 3.1 Course Designer (primary persona: the most frequent user and the owner of the main journey, by inference)

**Role in the PRD:** "Create projects, run generation, edit everything, request regeneration."

| | |
| --- | --- |
| Who | A GG Life instructional or content specialist who knows esports well and builds courses for one or more games *(assumption, A1: background and seniority not known)* |
| Main goal | Turn a course idea into a complete, accurate, on-brand course pack quickly, without hand-building every lesson, video and quiz |
| How often | The main daily user. Works on several courses at once over days *(assumption, A2)* |
| Devices | Laptop or desktop. Tablet width must work (PRD §10). Long editing sessions *(assumption, A7)* |

**Key tasks** (PRD §4, §5, §10):
1. Start a course with the seven inputs, then check and edit what ONEBE inferred (duration, modules, formats, assessment types, media plan) before full generation.
2. Watch generation progress, leave, and come back to a run that resumes after failures.
3. Edit the curriculum, lessons, assessment items and storyboard scenes.
4. Regenerate one course, module, lesson, item or scene, with instructions, without losing other work.
5. Fix the issues that QA and the reviewer flag (unverified claims, coverage gaps, media checks).
6. Find and reuse media in the asset library, and check past runs in generation history (cost, duration, status).
7. Recover from errors: resume a failed run, resolve an edit conflict.
8. Preview the course as a learner would see it, then export it.

**Needs → design implications:**
- *Confidence in what was inferred* → the inference review screen shows each inferred value with its reason (`course-plan.rationale`) and lets them edit it inline.
- *Never lose work* → visible save state, version history per item, optimistic-concurrency conflicts explained in plain words (409 → "Someone saved a newer version").
- *Know where they are in a long run* → the generation monitor shows per-step status, time and cost, and can be left and returned to from the dashboard.
- *Targeted fixes* → a regenerate action on every course, module, lesson, item and scene (scenes in Phase 5). Each regeneration creates a new version, and the previous version stays in the version history for comparison (E09-S03, E09-S04).
- *Accuracy cues while editing* → unverified claims are visible inline, not just in the QA report.

**Likely frustrations** *(assumptions, A10)*: generic or wrong game content; one change forcing a full rerun; unclear progress on long jobs; reviewer comments that are hard to find.

**Success looks like:** a reviewable course for one game in one sitting, with time spent on editing judgement rather than drafting.

### 3.2 Domain Reviewer (GG Life expert)

**Role in the PRD:** "Review, comment, approve or reject game accuracy." Approval is required before final export (PRD §8).

| | |
| --- | --- |
| Who | A GG Life esports expert for a specific game: coach, analyst or experienced player *(assumption, A3)*. Named reviewers are not yet known (BLOCKERS Q-3). |
| Main goal | Make sure nothing inaccurate or off-patch ships under GG Life's name, while spending as little time as possible |
| How often | Occasional. Reviews in bursts when a course is ready *(assumption, A3)* |
| Devices | Laptop or tablet *(assumption, A7)* |

**Key tasks:**
1. Find courses waiting for review (the PRD's "QA and review" screen, with a list filtered to courses in review), then see each course's game, patch version and QA results first.
2. Read lessons, watch videos, and check claims against sources (verified or unverified, with knowledge-base sources).
3. Comment on each lesson and mark its game accuracy as approved or rejected (E10-S02).
4. Give the course decision: approve, request changes or reject.

Contract gap: today `submitReview` takes one decision and one comment for the whole course. Per-lesson comments and decisions (E10-S02) need a `contract-change` PR in Phase 4. Comments on single assessment items or scenes are not in the PRD or E10-S02, so they are not planned.

**Needs → design implications:**
- *Focus on what matters* *(assumption, A4)* → the review view lists unverified claims and QA warnings first, each linking to its exact location.
- *Patch awareness* → the course's patch version is prominent and compared with the game pack's current version.
- *Low-effort comments* → comment on a lesson while reading it, and see which lessons changed since the last review round.
- *Clear decision, clear consequence* → approve, reject and request changes say what happens next (for example "Export unlocks for the designer").
- *No authoring by accident* → reviewers cannot edit content (PRD §3; enforced by `x-onebe-roles`).

**Likely frustrations** *(assumptions, A10)*: having to read everything to find the few risky claims; unclear sources; re-reviewing unchanged content.

**Success looks like:** a confident decision on a course in a single focused session, with comments the designer can act on without a meeting.

### 3.3 Admin

**Role in the PRD:** "Manage users, game packs, model config; view costs and infrastructure." Admin alone grants no authoring or review rights (`contracts/openapi.yaml`, description of roles).

| | |
| --- | --- |
| Who | A GG Life team lead or technical owner who runs the tool and controls access and cost *(assumption, A5)* |
| Main goal | Keep ONEBE secure, current and within budget (under USD 500 a month, PRD §2) |
| How often | Weekly, and whenever someone joins or a game patch lands *(assumption, A11)* |
| Devices | Laptop or desktop *(assumption, A7)* |

**Key tasks:** invite users and assign roles (allow-list); enable or disable game packs and see their patch versions (E20-S02); review model configuration; watch cost per course and monthly spend (PRD §12); read the audit log (E03-S03).

**Needs → design implications:**
- *Safe access control* → invitations are bound to the Google account at first sign-in (ADR 0008), and role changes are shown and audited.
- *Cost visibility before surprise* → cost per course and month-to-date spend against the budget on the settings and history screens.
- *Patch hygiene* → game pack status and patch version shown in one place, with the courses generated on older patches.

**Likely frustrations** *(assumptions, A10)*: unexpected GCP spend; not knowing who can do what; stale game packs.

**Success looks like:** access, game packs and spend checked in a few minutes a week, with no surprises on the bill.

### 3.4 Viewer

**Role in the PRD:** "Read-only preview."

| | |
| --- | --- |
| Who | A GG Life stakeholder (management, partner manager, another team) who needs to see courses but not change them *(assumption, A12)* |
| Main goal | See finished or in-progress courses and their status without risk of changing anything |
| How often | Occasional *(assumption, A12)* |
| Devices | Laptop or tablet *(assumption, A7)* |

**Key tasks:** browse courses and their status; open the course preview; download an approved export. The PRD says only "read-only preview". The current contract already lets Viewers read an export's status and download URL (`getExport`). That is the default until the PO decides (Q-6, A6).

**Needs → design implications:** read-only screens show no inactive edit controls, and clearly say the view is read-only. Course status is always visible, using the contract's eight states: draft, planning, generating, in review, changes requested, approved, exported, failed.

**Success looks like:** the current state of any course understood in under a minute, without asking the team.

## 4. Assumptions to validate

| # | Assumption | Why it matters | How to check |
| --- | --- | --- | --- |
| A1 | Course Designers are esports-literate content specialists, not developers | Wording, how much to explain AI settings | Ask GG Life who will use ONEBE |
| A2 | Designers work on several courses over several days | Dashboard design, resume and notification needs | Ask; later, observe a pilot |
| A3 | Domain Reviewers are game-specific experts who review in bursts | The review list, filters by game, notifications | Ask GG Life (Q-3: named reviewers) |
| A4 | Reviewers want unverified claims and QA warnings first | Order of the review screen | Usability test with one reviewer per game |
| A5 | Admin is one technical owner, not a separate IT team | Settings depth, cost views | Ask the PO |
| A6 | Viewers may download approved exports, not only preview | Role permissions on the export screen | **PO decision (Q-6)**. Default: what the current contract allows (`getExport` includes `viewer`): Viewers can download approved exports, which is still read-only. Restricting Viewers to preview only would need a `contract-change` PR |
| A7 | People work on laptops, sometimes tablets; not phones | Responsive scope (PRD: tablet and up) | Ask; matches the PRD |
| A8 | A person may hold several roles (for example Designer and Reviewer) | Navigation must merge role menus cleanly | Ask; the contracts already allow several roles |
| A9 | Self-approval should be visible, not forbidden | Separation of duties in review | **PO decision (Q-7)**. "Designed" means the user who created the course or started any of its generation runs. Default: a person holding both roles may approve a course they designed, because a small team could otherwise have no one able to approve a game (release acceptance item 3). The approval is marked as self-approval in the QA report and the audit log. Enforcing either rule needs a `contract-change` in Phase 3: a creator field on the course, who started each run (`Run` has no `started_by` today, though audit records carry the actor), and a self-approval flag in `qa-report.review`. The PO can make it strict |
| A10 | The listed frustrations are the real ones | Priorities for the editor, review and settings screens | Interviews (section 5) |
| A11 | Admin work is weekly plus event-driven (new user, new patch) | Settings screens and notifications | Ask the PO |
| A12 | Viewers are occasional stakeholders who need status at a glance | Dashboard and preview design | Ask the PO |
| A13 | Team members may rely on keyboard, screen readers or zoom | Accessibility is tested, not just designed (E16-S04) | Ask during interviews; test with assistive technology regardless |

## 5. Validation plan

No research with users can happen until the PO gives access to GG Life users. This is tracked as BLOCKERS Q-8, an open question rather than a blocker, because the design can proceed on the PRD.

1. **Short interviews (30 minutes, one per role), when access is granted:** current course-building process, tools, pain points, review habits, devices. Notes are recorded with consent, and only roles are named in the repository.
2. **Usability test of the Phase 2 prototypes** with at least one Designer and one Reviewer: the 7-input flow, inference review, regeneration and the review decision.
3. **Update this document**: mark each assumption confirmed, changed or rejected, with the date and method. Personas lose the "provisional" label only after step 1.

Questions for the PO now: the named Domain Reviewers per game (Q-3), Viewer export access (Q-6), self-approval (Q-7) and access to GG Life users for research (Q-8). They are recorded in [BLOCKERS.md](../delivery/BLOCKERS.md).
