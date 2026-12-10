# UI and UX guidelines: journeys, information architecture and navigation

- Owner: ws:experience. Date: 2026-12-10. Stories: E16-S01 (journey map and IA). This document is the reference for E16-S02 (shell and navigation), E16-S03 (screen states), E16-S07 (error and recovery) and E16-S08 (journey audit).
- Inputs: PRD §3 (roles), §4 (inputs), §5 (outputs), §8 (review gate), §10 (screens), §12 (targets); [USER_RESEARCH.md](research/USER_RESEARCH.md) (provisional personas); `contracts/openapi.yaml` (the API each screen calls).
- **CLAUDE.md Rule 2:** every screen has a clear way in, a clear next step and a way back. No orphan pages, dead ends or broken links. This document lists each of these per screen, and the journey audit (E16-S08) tests them.
- Visual design (brand, tokens, components) is in `docs/DESIGN_SYSTEM.md` and `design/` (later Phase 2 PRs). This document covers structure, flow, behaviour and wording.

## 1. Screen inventory

Every v1 screen in PRD §10 has an ID used across the designs, tests and code. Routes are the planned web routes.

| ID | Screen (PRD §10) | Route | Roles | Main API (contracts) |
| --- | --- | --- | --- | --- |
| S01 | Sign-in | `/sign-in` | everyone (signed out) | auth |
| S02 | Dashboard | `/` | all | `listCourses`, `listGamePacks` |
| S03 | Course wizard (7 inputs) | `/courses/new` | designer | `createCourse` |
| S04 | Inference review (plan) | `/courses/:id/plan` | designer edits; others read | `getCoursePlan`, `updateCoursePlan`, `startGeneration` |
| S05 | Generation monitor | `/courses/:id/runs/:runId` | all (read); designer acts | `getRun` |
| S06 | Course overview | `/courses/:id` | all | `getCourse`, `getQaReport` |
| S07 | Curriculum editor | `/courses/:id/curriculum` | designer edits; others read | `getCourse`, `updateCourse`, `requestRegeneration` |
| S08 | Lesson editor | `/courses/:id/lessons/:lessonId` | designer edits; others read | `getLesson`, `updateLesson`, `requestRegeneration` |
| S09 | Assessment builder | `/courses/:id/assessments` | designer edits; others read | `listAssessmentItems`, `createAssessmentItem`, `updateAssessmentItem`, `deleteAssessmentItem` |
| S10 | Video workspace (storyboard and scenes) | `/courses/:id/lessons/:lessonId/video` | designer edits; others read | `listScenes`, `updateScene`, `requestRegeneration` |
| S11 | Asset library | `/assets` and `/courses/:id/assets` | all | planned (Phase 5) |
| S12 | QA and review | `/courses/:id/review` | reviewer decides; designer responds; others read | `getQaReport`, `submitReview` |
| S13 | Course preview | `/courses/:id/preview` | all | `getCourse`, `getLesson` |
| S14 | Export | `/courses/:id/export` | designer starts; others see status | `startExport`, `getExport` |
| S15 | Generation history | `/courses/:id/history` and `/history` | all | `listRuns`, `getRun` |
| S16 | Settings: users | `/settings/users` | admin | planned (Phase 3, E03) |
| S17 | Settings: game packs | `/settings/game-packs` | admin | `listGamePacks`; management planned (E20-S02) |
| S18 | Settings: models and cost | `/settings/models` | admin | planned (E20) |
| S19 | Review list (part of "QA and review") | `/review` | reviewer | `listCourses` filtered by status `in_review` |
| S20 | Error and recovery states | in place on every screen, plus `/error` | all | n/a |
| S21 | Not found | any unknown route | all | n/a |
| S22 | Access denied | in place, when a role may not open a screen | all | n/a |

Notes:
- **S04, S06 and S19 are not separate screens in PRD §10, but the flow needs them.** S04 is the PRD §4 step "shows its inferences for editing before full generation". S06 is the course's landing page that ties the course screens together. S19 is the list view of the PRD's "QA and review" screen, so reviewers can find work. They add no new capability.
- "Others read": every role can open course content read-only (`x-onebe-roles` allows all four roles on every GET). Edit controls appear only for a designer.
- **Viewer export access** is open (BLOCKERS Q-6). The default follows the current contract: `getExport` includes `viewer`, so Viewers see **Download** for approved exports but cannot start one. If the PO chooses preview-only, the contract and this table change together.
- Audit log (E03-S03) is part of S16 for admins.

## 2. Navigation model

### 2.1 Global navigation (always visible when signed in)

A left navigation rail on desktop, collapsible at tablet width (768 px and up, PRD §10). Items appear only if the user's roles can use them. Hiding an item never replaces the server-side check.

| Item | Goes to | Shown for |
| --- | --- | --- |
| Courses | S02 Dashboard | all |
| Review | S19 | reviewer |
| Assets | S11 (all courses) | all |
| History | S15 (all runs) | all |
| Settings | S16, S17, S18 (tabs) | admin |

The top bar holds the ONEBE wordmark (home link to S02), a primary **New course** button (designer only, goes to S03) and the account menu (name, roles, sign out). A person with several roles sees the union of their items (USER_RESEARCH A8).

### 2.2 Course navigation (inside any course)

When a course is open, a secondary navigation shows its sections, in workflow order. A breadcrumb above the page title reads `Courses / <course title> / <section>`.

| Order | Section | Screen | Available when |
| --- | --- | --- | --- |
| 1 | Overview | S06 | always |
| 2 | Plan | S04 | always (editable until generation starts; read-only after) |
| 3 | Curriculum | S07 | after the first successful run |
| 4 | Lessons | S08 (list on S07, editor per lesson) | after the first successful run |
| 5 | Assessments | S09 | after the first successful run |
| 6 | Videos | S10 (per lesson) | after media generation (Phase 5) |
| 7 | QA and review | S12 | after the first successful run |
| 8 | Preview | S13 | after the first successful run |
| 9 | Export | S14 | always visible; the action unlocks after approval |
| 10 | History | S15 | always |

A section that is not available yet is **shown but disabled**, with a one-line reason (for example "Available after the first generation run"). It is never silently hidden, so people learn the whole flow.

### 2.3 Information architecture

```mermaid
flowchart TD
  S01[S01 Sign-in] --> S02[S02 Dashboard]
  S02 --> S03[S03 Course wizard]
  S02 --> S06[S06 Course overview]
  S02 --> S19[S19 Review list]
  S02 --> S11[S11 Asset library]
  S02 --> S15[S15 History]
  S02 --> SET[Settings]
  SET --> S16[S16 Users]
  SET --> S17[S17 Game packs]
  SET --> S18[S18 Models and cost]
  S03 --> S04[S04 Inference review]
  S04 --> S05[S05 Generation monitor]
  S05 --> S06
  S06 --> S07[S07 Curriculum]
  S07 --> S08[S08 Lesson editor]
  S08 --> S10[S10 Video workspace]
  S06 --> S09[S09 Assessments]
  S06 --> S12[S12 QA and review]
  S06 --> S13[S13 Preview]
  S06 --> S14[S14 Export]
  S06 --> S15
  S19 --> S12
```

## 3. Screen contracts: way in, next step, way back

For every screen: how people arrive, the one primary next step, and how they leave. "Back" always means the breadcrumb parent, never only the browser's back button.

| ID | Ways in | Primary next step | Way back / exits |
| --- | --- | --- | --- |
| S01 | Any route while signed out (returns to it after sign-in); sign-out | Sign in → the route they asked for, or S02 | None needed (entry point) |
| S02 | Sign-in; wordmark; Courses nav | Designer: **New course** (S03). Others: open a course (S06) | Global nav; account menu |
| S03 | **New course** (top bar or empty dashboard) | **Continue to plan**: creates the draft course, then S04 | **Cancel** → S02 (confirms if inputs were entered) |
| S04 | S03; course nav Plan; S06 for drafts | **Start generation** → S05 | Breadcrumb → S06; **Back to inputs** returns to S03 with the inputs filled in |
| S05 | **Start generation**; a running course on S02 or S06; history entry | When done: **Open course** → S06. On failure: **Resume** (retries failed steps only) | Breadcrumb → S06; leave at any time and come back; the run continues |
| S06 | S02 course card; breadcrumb; S19 | The next action for the course's status (see 3.1) | Breadcrumb → S02 |
| S07 | Course nav | Open a lesson (S08); **Regenerate** a module or the course | Breadcrumb → S06 |
| S08 | S07 lesson row; QA issue link from S12 | Edit (autosaves); **Regenerate lesson**; **Open video** (S10); next or previous lesson | Breadcrumb → S07 |
| S09 | Course nav; QA issue link | Edit an item (autosaves); **Add item**; **Regenerate item** | Breadcrumb → S06 |
| S10 | S08 **Open video**; course nav Videos (lesson picker) | Edit a scene; **Regenerate scene**; **Re-assemble video** | Breadcrumb → S08 |
| S11 | Global nav Assets; course nav (filtered) | Open an asset's parent (lesson, scene) | Global nav; breadcrumb |
| S12 | Course nav; S19; S06 status banner | Reviewer: **Approve**, **Request changes** or **Reject**. Designer: open each issue's location, then **Send for review** | Breadcrumb → S06 |
| S13 | Course nav; S06 | Next or previous lesson; **Back to editing** (designer) | Breadcrumb → S06 |
| S14 | Course nav; S06 when approved | **Start export**, then **Download ZIP** | Breadcrumb → S06 |
| S15 | Global nav History; course nav | Open a run (S05) | Breadcrumb; global nav |
| S16–S18 | Settings nav (admin) | Invite user / enable pack / review cost | Settings tabs; global nav |
| S19 | Global nav (reviewer) | Open a course's review (S12) | Global nav |
| S20 | Any failed load or action | The recovery action for that error (see section 5) | Always a link to the parent screen or S02 |
| S21 | Unknown route | **Go to dashboard** | Global nav (if signed in) |
| S22 | Opening a screen the role may not use | **Go to dashboard** | Global nav |

### 3.1 Course status drives the next step

Course status comes from the contract (`course.status`). S06 and S02 show the status and one primary action for the user's role.

| Status (`course.status`) | Designer sees | Reviewer sees | Admin / Viewer see |
| --- | --- | --- | --- |
| `draft` | **Review plan** → S04 | "Not ready for review" | Status only |
| `planning`, `generating` | **View progress** → S05 | Status only | Status only |
| `failed` | **See what failed** → S05 (**Resume**) | Status only | Status only |
| `in_review` | Open QA issues; **Preview** | **Start review** → S12 | Status; Preview |
| `changes_requested` | **See requested changes** → S12 | Status; Preview | Status; Preview |
| `approved` | **Export** → S14 | Status; Preview | Status; Preview |
| `exported` | **Download** → S14; **Preview** | Preview; Download | Preview; Download (Viewer per Q-6) |

How a course enters `in_review` (automatically after a successful run, or by the designer's **Send for review**) is decided with the generation workflow in Phase 3. The UI shows **Send for review** only if that step is manual.

## 4. Core journeys

Each journey is an end-to-end test in E16-S08. Steps name the screen IDs.

**J1 Designer: idea to export (the main journey).**
S01 → S02 → **New course** → S03 (7 inputs) → **Continue to plan** → S04 (review and edit inferences) → **Start generation** → S05 (watch, or leave and return from S02) → **Open course** → S06 → S07/S08/S09/S10 (edit) → S12 (fix QA issues, send for review) → *(reviewer approves, J2)* → S14 **Start export** → **Download ZIP**.

**J2 Reviewer: review and decide.**
S01 → S02 or S19 → S12 (QA summary, unverified claims first) → open an issue's location (S08/S09/S10, read-only) → back to S12 → comment and decide per lesson and for the course (E10-S02) → **Approve** / **Request changes** / **Reject**, with a confirmation that says what happens next → S19.

*Contract gap:* `submitReview` currently takes one decision and one comment for the whole course. Per-lesson comments and decisions need a `contract-change` PR in Phase 4 (E10). Until then, S12 is designed for both, and builds the course-level part first.

**J3 Designer: targeted regeneration.**
S08 (or S07/S09/S10) → **Regenerate** with optional instructions → confirmation (what will be replaced, and that everything else is kept) → S05 for that regeneration run → back to the item, which shows the new version. **Compare with previous** opens the version diff (E09-S04). The previous version is never lost.

**J4 Designer: recover from a failed run.**
S05 shows a failed step with a plain reason → **Resume** (retries only the failed and pending steps, PRD §12) → completes → S06. If it fails three times: the error says so, keeps the completed work, and offers **Contact admin** information.

**J5 Admin: invite a user and manage game packs.**
S02 → Settings → S16 **Invite user** (email and roles) → confirmation → S17 enable a game pack, see its patch version → S18 cost this month against budget.

**J6 Viewer: preview a course.**
S02 → S06 (read-only banner) → S13 Preview → back to S06.

```mermaid
flowchart LR
  A[S03 Inputs] --> B[S04 Plan] --> C[S05 Generate] --> D[S06 Course]
  D --> E[Edit S07-S10] --> F[S12 QA and review]
  F -->|changes requested| E
  F -->|approved| G[S14 Export]
```

## 5. Screen states (every screen)

Every screen designs and implements four states (PRD §10, E16-S03). Shared patterns:

| State | Pattern | Rules |
| --- | --- | --- |
| Loading | Skeleton of the final layout, not a page-wide spinner | Announced to screen readers (`role="status"`). Long operations show progress instead (S05). |
| Empty | A short explanation, an original illustration (design system), and the primary action | Never a bare "No data". Example (S02, designer): "No courses yet" + **New course**. |
| Error | What happened, in plain words, and a recovery action | Never a stack trace or raw status code alone. Keep the user's unsaved input. |
| Success | Confirmation in place (inline message or toast) plus the next step | Toasts never carry the only copy of important information. |

**Error and recovery patterns** (E16-S07):

| Situation | Message pattern | Recovery |
| --- | --- | --- |
| Network or server error on load | "We couldn't load this course." | **Try again**; link to parent |
| Validation error (400) | Field-level messages from `Problem.errors`, focus moved to the first field | Fix and resubmit |
| Signed out (401) | Return to S01, then back to the same route | Sign in |
| Not allowed (403) | S22: "Your role can't open this page." | **Go to dashboard** |
| Not found (404) | S21 | **Go to dashboard** |
| Edit conflict (409) | "Someone saved a newer version while you were editing." | **Review their changes**, **Keep mine** (as a new version), **Discard mine** |
| Run step failed | Step name, plain reason, completed steps kept | **Resume** |
| Export blocked (not approved) | "Export unlocks after a Domain Reviewer approves this course." | Link to S12 |

## 6. Interaction rules

- **One primary action per screen region.** Primary buttons use the brand primary colour. Destructive actions use the danger style and confirm with a dialog that names the object ("Delete assessment item 3?").
- **Save model.** Editors autosave within 2 seconds of the last change (E09-S02), with a visible save state ("Saving…", "Saved", "Couldn't save" with **Retry**). Content that fails schema validation is never saved: the error shows next to the field, and the last valid version stays. Each save is sent with its `base_version`, and the version history (E09-S04) keeps every change.
- **Long-running work never blocks navigation.** Runs continue on the server. The top bar shows a running indicator that links to S05.
- **Regeneration always states its scope** before it starts. The previous version stays in the version history.
- **Read-only is explicit.** Read-only views show a banner ("You're viewing this course read-only") instead of disabled form fields everywhere.
- **Keyboard first.** Every action is reachable by keyboard, in a logical tab order. A skip link goes to the main content. Dialogs trap focus and return it to the trigger. Keyboard-only journeys J1–J6 pass end to end (E16-S04).
- **Accessibility.** WCAG 2.2 AA (PRD §10): focus visible and not obscured, targets at least 24×24 px, AA contrast, no meaning by colour alone, motion reduced when the user asks. Automated axe checks run on every screen in the e2e suite (already in place for S01 and the blank page).
- **Responsive.** Every screen works from 768 px wide upwards. Below 1024 px the navigation rail collapses to icons with labels on focus or hover.

## 7. Wording

- **Voice:** direct, plain and precise, like GG Life's own copy (GG_LIFE.md). Short sentences. No hype and no exclamation marks.
- **Labels are verbs for actions** ("Start generation", "Approve course") and nouns for places ("Curriculum", "History").
- **Same word, same thing.** Course, module, lesson, assessment item, scene, run, export and review mean exactly what the contracts mean. Use "regenerate", not "redo" or "retry", for regeneration. Use "resume" for continuing a failed run.
- **Status names** match `course.status`, shown as: Draft, Planning, Generating, In review, Changes requested, Approved, Exported, Failed.
- **Game names are descriptive only**, never in a logo style (GAME_IP_POLICY guardrail 1). The patch version appears wherever game content is shown.
- **No emoji.** Icons come from Lucide (CLAUDE.md Rule 3), with labels or `aria-label`s.

## 8. How this is checked

- **E16-S08 journey audit.** Playwright walks J1–J6 end to end, including keyboard-only runs. A link checker visits every route and asserts each page has a breadcrumb or navigation way back and no broken links.
- **Screen states.** Each screen's four states have a catalogue entry (Storybook, E15-S03) and a visual regression snapshot.
- **This document is updated in the same PR** whenever a screen, route or journey changes (CLAUDE.md: docs updated with the code).
