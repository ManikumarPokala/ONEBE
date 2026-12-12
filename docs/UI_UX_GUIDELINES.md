# UI and UX guidelines: journeys, information architecture and navigation

- Owner: ws:experience. Date: 2026-12-10. Stories: E16-S01 (journey map and IA). This document is the reference for E16-S02 (shell and navigation), E16-S03 (screen states), E16-S07 (error and recovery) and E16-S08 (journey audit).
- Inputs: PRD §3 (roles), §4 (inputs), §5 (outputs), §8 (review gate), §10 (screens), §12 (targets); [USER_RESEARCH.md](research/USER_RESEARCH.md) (provisional personas); `contracts/openapi.yaml` (the API each screen calls).
- **CLAUDE.md Rule 2:** every screen has a clear way in, a clear next step and a way back. No orphan pages, dead ends or broken links. This document lists each of these per screen, and the journey audit (E16-S08) tests them.
- Visual design (brand, tokens, components) is in `design/brand/README.md`, `docs/DESIGN_SYSTEM.md` and `design/` (Phase 2, deliverables 3 and 4). This document covers structure, flow, behaviour and wording.

## 1. Screen inventory

Every v1 screen in PRD §10 has an ID used across the designs, tests and code. Routes are the planned web routes.

| ID | Screen (PRD §10) | Route | Roles | Main API (contracts) | Stories |
| --- | --- | --- | --- | --- | --- |
| S01 | Sign-in | `/sign-in` | everyone (signed out) | auth | E03-S01 |
| S02 | Dashboard | `/` | all | `listCourses`, `listGamePacks` | E16-S06, E16-S02 |
| S03 | Course wizard (7 inputs) | `/courses/new` | designer | `listGamePacks`, `createCourse`, `startGeneration` (`stage: plan`) | E05-S01–S03 |
| S04 | Inference review (plan) | `/courses/:id/plan` | designer edits; others read | `getCoursePlan`, `updateCoursePlan`, `startGeneration` (`stage: full`) | E05-S02 |
| S05 | Generation monitor | `/courses/:id/runs/:runId` | all (read); designer acts | `getRun` (per-step progress and telemetry) | E06-S01, E06-S05, E18-S02 |
| S06 | Course overview | `/courses/:id` | all | `getCourse`, `getQaReport`, `listRuns` (cost per course) | E16-S02, E18-S02 |
| S07 | Curriculum editor | `/courses/:id/curriculum` | designer edits; others read | `getCourse`, `updateCourse`, `requestRegeneration` | E07-S02, E09-S01 |
| S08 | Lesson editor | `/courses/:id/lessons/:lessonId` | designer edits; others read | `getLesson`, `updateLesson`, `requestRegeneration` | E07-S03, E09-S02, E09-S03 |
| S09 | Assessment builder | `/courses/:id/assessments` | designer edits; others read | `listAssessmentItems`, `createAssessmentItem`, `updateAssessmentItem`, `deleteAssessmentItem` | E08-S01–S03 |
| S10 | Video workspace (storyboard and scenes) | `/courses/:id/videos` and `/courses/:id/lessons/:lessonId/video` | designer edits; others read | `listLessonScenes`, `updateScene`, `produceMedia`, `listCourseAssets`, `requestRegeneration` | E11, E12 |
| S11 | Asset library | `/assets` | all | `listAssets`, `listCourseAssets`, `assetContentUrl` (live in Phase 5) | E16-S06, E13 |
| S12 | QA and review | `/courses/:id/review` | reviewer decides; designer responds; others read | `getQaReport`, `submitReview` | E10-S01, E10-S02, E10-S04 |
| S13 | Course preview (lessons and assessments; media files via S10/S11) | `/courses/:id/preview` | all | `getCourse`, `getLesson`, `listAssessmentItems` (media previews live in S10/S11) | E16-S06, E13-S06 |
| S14 | Export (package contents, start, download, history) | `/courses/:id/export` | designer starts; reviewer, admin and viewer download | `listCourseExports`, `startExport`, `getExport`, `resolveExportDownloadUrl` (live in Phase 6) | E14-S01, E14-S02, E14-S03 |
| S15 | Generation history | `/courses/:id/history` and `/history` | all | `listRuns`, `getRun` | E16-S06, E06-S05 |
| S16 | Settings: users and audit log | `/settings` and `/settings/users` | admin | `listUsers`, `inviteUser`, `updateUser`, `listAuditLogs` (live in Phase 6) | E20-S01, E03-S03 |
| S17 | Settings: game packs | `/settings/game-packs` | admin | `listAllGamePacks`, `setGamePackEnabled`, `getCostSummary` (live in Phase 6) | E20-S02, E04 |
| S18 | Settings: models and cost | `/settings/models` | admin | `getModelSettings`, `updateModelSettings`, `getCostSummary` (live in Phase 6) | E20-S03, E20-S04 |
| S19 | Review list (part of "QA and review") | `/review` | reviewer | `listCourses` filtered by status `in_review` (gap G2) | E10-S04, E10-S02 |
| S20 | Error and recovery states | in place on every screen + `RouteErrorBoundary` / session fallback | all | n/a (live in Phase 6) | E16-S07 |
| S21 | Not found | any unknown route (`*`) | all | n/a | E16-S07 |
| S22 | Access denied | in place + `/access-denied`, when a role may not open a screen | all | n/a (live in Phase 6) | E16-S07 |
| S23 | Account not allowed | `/account-not-allowed` | Google accounts not on the allow-list | auth (live in Phase 6) | E03-S01 |

Notes:
- **S04, S06 and S19 are not separate screens in PRD §10, but the flow needs them.** S04 is the PRD §4 step "shows its inferences for editing before full generation". S06 is the course's landing page that ties the course screens together. S19 is the list view of the PRD's "QA and review" screen, so reviewers can find work. They add no new capability.
- "Others read": every role can open course content read-only (`x-onebe-roles` allows all four roles on every GET). Edit controls appear only for a designer.
- **Viewer export access** is open (BLOCKERS Q-6). The default follows the current contract: `getExport` includes `viewer`, so Viewers see **Download** for approved exports but cannot start one. If the PO chooses preview-only, the contract and this table change together.
- Audit log (E03-S03) is part of S16 for admins.
- **S23** is the refusal after a Google sign-in from an account that is not on the allow-list: it says the account is not invited, names who can invite (an Admin), and offers **Sign in with a different account**. It never reveals who is on the list.

### 1.1 Where each PRD §5 output is seen and edited

| Output (PRD §5) | Seen | Edited or regenerated |
| --- | --- | --- |
| Course frame (title, audience, outcomes, prerequisites) | S06, S13 | S07, after full generation creates it. The plan in S04 sets duration, module count and formats; it has no frame fields |
| Curriculum (modules, lessons, objectives) | S07, S13 | S07 |
| Lesson text with sources | S08, S13 | S08 |
| Assessments mapped to objectives | S09, S13 | S09 |
| Slide decks (per module) and handouts (per lesson) | S13 (slide and page preview), S11 | A deck is regenerated with its module (S07, **Regenerate module**); a handout with its lesson (S08, **Regenerate lesson**). Regenerating only the media needs gap G12. Final files are in the S14 package |
| Diagrams and images | S10, S11, S13 | S10 (scene spec) |
| Narration and subtitles | S10 (per scene, with timing), S13 (player with captions) | S10: edit the script, then regenerate the scene |
| Videos and thumbnails | S10, S11, S13 | S10 |
| QA report | S06 summary, S12 | Fixed at the source screen; the report re-runs |
| Export ZIP | S14 (package contents list before export) | n/a |

## 2. Navigation model

### 2.1 Global navigation (always visible when signed in)

A left navigation with icons and labels from 1024 px. Between 768 and 1023 px (tablet, PRD §10) it is replaced by a **Menu** button in the top bar that opens the same labelled navigation as a drawer, so labels never depend on hover. Items appear only if the user's roles can use them. Hiding an item never replaces the server-side check.

| Item | Goes to | Shown for |
| --- | --- | --- |
| Courses | S02 Dashboard | all |
| Review | S19 | reviewer |
| Assets | S11 (all courses) | all |
| History | S15 (all runs and per-course history) | all |
| Settings | S16, S17, S18 (tabs) | admin |

The top bar holds the ONEBE horizontal lockup (home link to S02; design/brand/README.md), a primary **New course** button (designer only, goes to S03) and the account menu (name, roles, sign out). A person with several roles sees the union of their items (USER_RESEARCH A8).

### 2.2 Course navigation (inside any course)

When a course is open, a secondary navigation shows its sections, in workflow order. A breadcrumb above the page title reads `Courses / <course title> / <section>`.

| Order | Section | Screen | Available when |
| --- | --- | --- | --- |
| 1 | Overview | S06 | always |
| 2 | Plan | S04 | after the planning run (editable until full generation starts; read-only after) |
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
  S01 -.->|not on allow-list| S23[S23 Account not allowed]
  S03 -->|planning run| S05[S05 Generation monitor]
  S05 -->|plan ready| S04[S04 Inference review]
  S04 -->|full generation| S05
  S05 --> S06
  S06 --> S07[S07 Curriculum]
  S07 --> S08[S08 Lesson editor]
  S08 --> S10[S10 Video workspace]
  S06 --> S09[S09 Assessments]
  S06 --> S12[S12 QA and review]
  S06 --> S13[S13 Preview]
  S06 --> S14[S14 Export]
  S06 --> S15
  S06 --> S04
  S06 --> S05
  S08 --> S12
  S12 --> S08
  S12 --> S09
  S12 --> S10
  S15 --> S05
  S19 --> S12
  S13 --> S08
  S08 --> S13
  S11 --> S10
```

## 3. Screen contracts: way in, next step, way back

For every screen: how people arrive, the one primary next step, and how they leave. "Back" always means the breadcrumb parent, never only the browser's back button.

| ID | Ways in | Primary next step | Way back / exits |
| --- | --- | --- | --- |
| S01 | Any route while signed out (returns to it after sign-in); sign-out | Sign in → the route they asked for, or S02 | None needed (entry point) |
| S02 | Sign-in; wordmark; Courses nav | Designer: **New course** (S03). Others: open a course (S06) | Global nav; account menu |
| S03 | **New course** (top bar or empty dashboard) | **Continue to plan**: creates the draft course and starts the planning run (`startGeneration`, `stage: plan`; status `planning`), then S05 until the plan is ready, then S04 | **Cancel** → S02 (confirms if inputs were entered) |
| S04 | S05 when the planning run ends; course nav Plan; S06 for drafts | **Start generation** (`stage: full`) → S05 | Breadcrumb → S06; **View inputs** shows the seven inputs read-only (editing them needs gap G6) |
| S05 | **Continue to plan**; **Start generation**; a running course on S02 or S06; S15 entry | Planning run done: **Review plan** → S04. Full run done: **Open course** → S06. On failure: **Resume** (gap G3) | Breadcrumb → S06; leave at any time and come back; the run continues |
| S06 | S02 course card; breadcrumb; S19 | The next action for the course's status (see 3.1) | Breadcrumb → S02 |
| S07 | Course nav | Open a lesson (S08); **Regenerate** a module or the course | Breadcrumb → S06 |
| S08 | S07 lesson row; QA issue link from S12; S13 **Back to editing** | Edit (autosaves); **Regenerate lesson**; **Open video** (S10); **Preview lesson** (S13); next or previous lesson | Breadcrumb → S07 |
| S09 | Course nav; QA issue link | Edit an item (autosaves); **Add item**; **Regenerate item** | Breadcrumb → S06 |
| S10 | S08 **Open video**; course nav Videos (lesson picker) | Edit a scene; **Regenerate scene** (the video re-assembles after it, gap G8) | Breadcrumb → S08 |
| S11 | Global nav Assets | **Preview** an asset (`Dialog` modal); open its parent (`Video workspace`, course) | Global nav; course links |
| S12 | Course nav; S19; S06 status banner | Reviewer: **Approve**, **Request changes** or **Reject**. Designer: open each issue's location, then **Send for review** (gap G7) | Breadcrumb → S06 |
| S13 | Course nav; S06; S08 **Preview lesson**; S11 **Preview** | Next or previous lesson; **Back to editing** (designer) opens S08 for the lesson being previewed | Breadcrumb → S06 |
| S14 | Course nav; S06 when approved or exported | Review the package contents, **Start export**, then **Download ZIP** or inspect past exports in the history table | Breadcrumb → S06 |
| S15 | Global nav History; course nav | Open a run (S05) | Breadcrumb; global nav |
| S16–S18 | Settings nav (admin) | Invite user / enable pack / review cost | Settings tabs; global nav |
| S23 | Google sign-in with an account not on the allow-list | **Sign in with a different account** | S01 |
| S19 | Global nav (reviewer) | Open a course's review (S12) | Global nav |
| S20 | Any failed load or action | The recovery action for that error (see section 5) | Always a link to the parent screen or S02 |
| S21 | Unknown route | **Go to home** (S02, or S01 when signed out) | Global nav (if signed in) |
| S22 | Opening a screen the role may not use | **Go to home** | Global nav |

### 3.1 Course status drives the next step

Course status comes from the contract (`course.status`). S06 and S02 show the status and one primary action for the user's role.

| Status (`course.status`) | Designer sees | Reviewer sees | Admin / Viewer see |
| --- | --- | --- | --- |
| `draft` | **Review plan** → S04 | "Not ready for review" | Status only |
| `planning`, `generating` | **View progress** → S05 | Status only | Status only |
| `failed` | **See what failed** → S05 (**Resume**, gap G3) | Status only | Status only |
| `in_review` | Open QA issues; **Preview** | **Start review** → S12 | Status; Preview |
| `changes_requested` | **See requested changes** → S12 | Status; Preview | Status; Preview |
| `approved` | **Export** → S14 | Status; Preview | Status; Preview |
| `exported` | **Download** → S14; **Preview** | Preview; Download | Preview; Download (Viewer per Q-6) |

**Reject.** The contract accepts a `rejected` review decision, but `course.status` has no `rejected` value (gap G9). Until the contract decides, the UI treats a rejection as final for this course: S06 shows "Rejected by <reviewer>" with the comment, edit actions are removed, and the designer's next step is **Start a new course** with the same inputs. The confirmation dialog for **Reject** says this before the reviewer confirms. Whether a rejected course can be fixed and resubmitted is a PO question (BLOCKERS Q-9).

How a course enters `in_review` (automatically after a successful run, or by the designer's **Send for review**) is decided with the generation workflow in Phase 3. The UI shows **Send for review** only if that step is manual.

### 3.2 Cost and progress are always visible (PRD §9, §12)

- **S05** shows each step's status and elapsed time as it runs, and the run's telemetry from `getRun`: tokens in and out, GPU-seconds, render time and estimated cost.
- **S06** shows the course's cost so far (E18-S02): the sum of its runs' `estimated_cost_usd` from `listRuns`, with a link to S15.
- **S15** lists runs with duration and cost. **S18** shows cost per course and month to date against the budget (E20-S04).

## 4. Core journeys

Each journey is an end-to-end test in E16-S08. Steps name the screen IDs.

**J1 Designer: idea to export (the main journey).**
S01 → S02 → **New course** → S03 (7 inputs) → **Continue to plan** → S05 (planning run) → S04 (review and edit inferences) → **Start generation** → S05 (watch, or leave and return from S02) → **Open course** → S06 → S07/S08/S09/S10 (edit) → S12 (fix QA issues, send for review) → *(reviewer approves, J2)* → S14 **Start export** → **Download ZIP**.

**J2 Reviewer: review and decide.**
S01 → S02 or S19 → S12 (QA summary, unverified claims first) → open an issue's location (S08/S09/S10, read-only) → back to S12 → comment and decide per lesson and for the course (E10-S02) → **Approve** / **Request changes** / **Reject**, with a confirmation that says what happens next → S19.

S12 also shows, for each reviewer (USER_RESEARCH.md): the game pack's patch version now against the one the course was generated with; which lessons changed since the last review round; and a "self-approval" marker when the person deciding also created the course (Q-7 default, gap G5).

*Contract gap G5:* `submitReview` currently takes one decision and one comment for the whole course. Per-lesson comments and decisions need a `contract-change` PR in Phase 4 (E10). Until then, S12 is designed for both, and builds the course-level part first.

**J3 Designer: targeted regeneration.**
S08 (or S07/S09/S10) → **Regenerate** with optional instructions → confirmation (what will be replaced, and that everything else is kept) → S05 for that regeneration run → back to the item, which shows the new version. **Compare with previous** opens the version diff (E09-S04). The previous version is never lost.

**J4 Designer: recover from a failed run.**
S05 shows a failed step with a plain reason → **Resume** (retries only the failed and pending steps, PRD §12) → completes → S06. If the step still fails after the configured retry limit (E06-S02, ADR 0004), the error says so, keeps the completed work, and offers **Contact admin** information.

**J5 Admin: invite a user and manage game packs.**
S02 → Settings → S16 **Invite user** (email and roles) → confirmation → S17 enable a game pack, see its patch version → S18 cost this month against budget.

**J6 Viewer: preview a course and download its export.**
S02 → S06 (read-only banner) → S13 Preview → back to S06 → S14 **Download ZIP** for an exported course (Q-6 default; past exports listed in S14 export history).

```mermaid
flowchart LR
  A[S03 Inputs] --> P[S05 Planning run] --> B[S04 Plan] --> C[S05 Generate] --> D[S06 Course]
  D --> E[Edit S07-S10] --> F[S12 QA and review]
  F -->|changes requested, then Send for review G7| E
  F -->|approved| G[S14 Export]
```

## 4.1 Contract gaps

These journeys need API operations that `contracts/openapi.yaml` 0.1.1 does not have yet. Each one is closed by a `contract-change` PR in the phase that builds the screen. Until then the UI does what the "Interim" column says, so no screen is a dead end.

| ID | Needed for | Missing in the contract | Closed in | Interim behaviour |
| --- | --- | --- | --- | --- |
| G1 | S15 all-courses history (`/history`) | `listRuns` is per course only (`open`) | Open (contract unchanged) | Global **History** lists courses and per-course run history links |
| G2 | S19 review list | `listCourses` supports `status` query parameter on API (`courses.py` / `openapi.yaml`); UI still filters loaded pages cleanly for `<25` team scale | Open in UI (partial API support) | Load `listCourses` pages and filter client-side for `in_review` |
| G3 | **Resume** after a failed run (S05, J4) | `POST /api/v1/runs/{run_id}/resume` added | Closed in Phase 3 (`#44`, `#45`) | Live **Resume** button retries only failed and pending steps |
| G4 | Download an export later (S14, J6) | `GET /api/v1/courses/{course_id}/exports` added | Closed in Phase 6 (`#56`, `#58`, `0.7.0-draft`) | S14 Export history and download buttons use live backend export list |
| G5 | Per-lesson review and self-approval marker (S12, J2) | `created_by` / `started_by`, `self_approval`, and `lesson_comments` added in Phase 4 (`#47`, `#50`) | Closed (`#47`, `#50`; course-level decision + per-lesson comments) | Course-level review decision with per-lesson comments and self-approval disclosure |
| G6 | Edit the seven inputs after creating the draft (S04) | `CourseEdit` excludes `input` | Open (deferred) | **View inputs** read-only on S04 |
| G7 | **Send for review** after changes are requested (S12, J1) | `POST /api/v1/courses/{course_id}/submit-review` added | Closed in Phase 4 (`#47`, `#50`) | Designer **Submit for review** moves `changes_requested` back to `in_review` |
| G8 | Re-assemble a video after editing a scene (S10) | `PUT /scenes/{id}` + `POST /regenerations` (`target_kind="scene"`) | Closed in Phase 5 (`#53`, `#54`) | Regenerating one scene re-renders that clip and re-assembles the lesson MP4 |
| G9 | Course status after a rejection | `submitReview` allows `rejected`; `course.status` enum stays 7 values | Open (PO `Q-9`) | See 3.1 "Reject" (terminal for the rejected course; start a new course) |
| G10 | **Compare with previous** (J3) | `GET /courses/{id}/versions` & `/versions/compare` added | Closed in Phase 4 (`#47`, `#50`) | S15 Version History compares any two snapshots |
| G11 | Preview of images, diagrams, slides and videos (S13, S11) | `0.6.0-draft` adds `listAssets` / `listCourseAssets` / `content` for S11 & S10; learner S13 video/slide embed remains optional | Closed for S11/S10 in Phase 5 (`#53`, `#54`) | S13 previews lesson text and assessments; S10 & S11 preview all rendered media files |
| G12 | Regenerate a module's slide deck or a lesson's handout without regenerating its text | `requestRegeneration` has no media-only target | Open (deferred) | Media regenerate with their module (`module`) or lesson (`lesson`) |

## 5. Screen states (every screen)

Every screen designs and implements four states (PRD §10, E16-S03). Shared patterns:

| State | Pattern | Rules |
| --- | --- | --- |
| Loading | Skeleton of the final layout, not a page-wide spinner | Announced to screen readers (`role="status"`). Long operations show progress instead (S05). |
| Empty | A short explanation, an original illustration (design system), and the primary action | Never a bare "No data". S02 for a designer: "No courses yet" + **New course**. S02 for other roles: "No courses to show yet. Course Designers create courses, and they appear here." S03 with no game pack enabled: "No game pack is enabled yet. An Admin enables game packs in Settings." (E05-S03), with no form shown. |
| Error | What happened, in plain words, and a recovery action | Never a stack trace or raw status code alone. Keep the user's unsaved input. |
| Success | Confirmation in place (inline message or toast) plus the next step | Toasts never carry the only copy of important information. |

**Error and recovery patterns** (E16-S07):

| Situation | Message pattern | Recovery |
| --- | --- | --- |
| Network or server error on load | "We couldn't load this course." | **Try again**; link to parent |
| Validation error (400) | Field-level messages from `Problem.errors`, focus moved to the first field | Fix and resubmit |
| Signed out (401) | Return to S01, then back to the same route | Sign in |
| Not allowed (403) | S22: "Your role can't open this page." | **Go to home** |
| Not found (404) | S21 | **Go to home** |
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
- **Accessibility.** WCAG 2.2 AA (PRD §10): focus visible and not obscured, targets at least 24×24 px, AA contrast, no meaning by colour alone, motion reduced when the user asks. Every drag interaction (reordering modules, lessons or assessment items; scene order is set by the storyboard and is not reorderable in the contract) has a single-pointer alternative: **Move up** and **Move down** buttons and a "Move to…" menu (SC 2.5.7). Automated axe checks run in CI on Playwright component catalogue stories (`catalogue/a11y.spec.ts`) and across live application routes at desktop (`1280x800`) and tablet (`768x1024`) viewports in the Playwright E2E suite (`phase6-export-settings-journey.spec.ts`). Full rules: `docs/DESIGN_SYSTEM.md` (Phase 2, deliverable 4).
- **Responsive.** Every screen works from 768 px wide upwards. Below 1024 px the navigation moves into the **Menu** drawer described in 2.1, always with visible labels.

## 7. Wording

- **Voice:** the way a coach annotates a tactics board (design/brand/README.md): direct, plain and specific. Short sentences, sentence case everywhere. No hype and no exclamation marks.
- **Labels are verbs for actions** ("Start generation", "Approve course") and nouns for places ("Curriculum", "History").
- **Same word, same thing.** Course, module, lesson, assessment item, scene, run, export and review mean exactly what the contracts mean. Use "regenerate", not "redo" or "retry", for regeneration. Use "resume" for continuing a failed run.
- **Status names** match `course.status`, shown as: Draft, Planning, Generating, In review, Changes requested, Approved, Exported, Failed.
- **Game names are descriptive only**, never in a logo style (GAME_IP_POLICY guardrail 1). The patch version appears wherever game content is shown.
- **No emoji.** Icons come from Lucide (CLAUDE.md Rule 3), with labels or `aria-label`s.

## 8. How this is checked

- **E16-S08 journey audit.** Playwright walks J1–J6 end to end, including keyboard-only runs. A link checker visits every route and asserts each page has a breadcrumb or navigation way back and no broken links.
- **Screen states.** Each screen's four states have a catalogue entry (Storybook, E15-S03) and a visual regression snapshot.
- **This document is updated in the same PR** whenever a screen, route or journey changes (CLAUDE.md: docs updated with the code).
