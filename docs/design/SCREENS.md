# High-fidelity screens

- Owner: ws:experience. Date: 2026-12-11. Story E15-S08 (the second half: high-fidelity designs for every v1 screen and state).
- Inputs: [WIREFRAMES.md](WIREFRAMES.md) (layouts and the §6 coverage table), [UI_UX_GUIDELINES.md](../UI_UX_GUIDELINES.md) (routes, roles, journeys, gaps G1–G12, states, wording), [DESIGN_SYSTEM.md](../DESIGN_SYSTEM.md) (tokens and components), `contracts/` 0.1.1.
- **Where they are:** `apps/web/src/screens/`, one folder per screen, shown in the catalogue (`pnpm --filter @onebe/web storybook`) under **Screens**. Each story is one screen in one state, for one role, inside the signed-in frame (AppShell with the right navigation, breadcrumb and active item). S01, S21, S22 and S23 have no frame, as in the wireframes.
- **What they are:** presentational React components. They take typed props (data and callbacks) and fetch nothing. Field names and enums in `screens/types.ts` match the contract. Phase 4 connects them to the API and adds the routes; no routes were added for these designs.
- **Status:** awaiting the Phase 2 brand and design approval (hard stop 1).

## 1. How the screens are built

| Part | File | Notes |
| --- | --- | --- |
| Contract types | `screens/types.ts` | `CourseSummary`, `Course`, `CoursePlan`, `Lesson`, `AssessmentItem`, `QaReport`, `StoryboardScene`, `Run`, `ExportJob` and the rest, field for field. Plus UI-only `LoadState` and `SaveState` |
| Sample data | `screens/fixtures.ts` | One course, "Zone rotations for new squads" (BGMI patch 3.6), with invented people at `coaching.example`. Data that the contract does not carry yet is marked "UI only" where it is defined (section 4) |
| Formatting | `screens/format.ts` | Role, status, format and agent labels; dates in Asia/Kolkata; durations, money, counts |
| Frame | `screens/shared/ScreenFrame.tsx`, `shared/navigation.ts` | AppShell with the global navigation for the user's roles, the open course's ten sections (unavailable ones keep their reason), New course for designers and the run indicator |
| Shared parts | `screens/shared/parts.tsx`, `shared/Standalone.tsx` | Read-only banner, in-place load error (S20), loading region, lesson text renderer, the standalone page for S20–S23 |
| Layout | `screens/screens.css` | Page stack, columns, toolbars, row lists and empty regions. Tokens only (ADR 0012) |
| Catalogue helpers | `screens/storyFrame.tsx` | `withFrame` puts a story in the frame from `parameters.frame` (user, course, run, toasts) |

New components made for the screens, each with its own story and a row in DESIGN_SYSTEM.md §3: **Page header**, **Panel**, **Save status**, **Run indicator**, **Meter**, **Step indicator**, **Key value list** and **Board schematic**. Existing components changed: `icons.ts` (screen icons, §4 of DESIGN_SYSTEM.md), `index.ts` (exports) and `RunProgress` (optional `failureNote`, so S05 does not promise Resume before gap G3 closes).

Every screen story is tagged `screen`. The visual test grows the viewport to the page's full height before its screenshot, so the whole screen is compared, not only the first 800 px. Stories tagged `tablet` render at 820 px.

## 2. Screen index

| ID | Screen | Catalogue title | Wireframe | Stories | States and variants |
| --- | --- | --- | --- | --- | --- |
| S01 | Sign-in | Screens/S01 Sign-in | §1 S01 | 5 | Default, signing in, sign-in error, development build (dev sign-in), tablet |
| S02 | Dashboard | Screens/S02 Dashboard | §2 S02 | 10 | Designer (with a running course), reviewer, admin, viewer, loading, empty for designers, empty for other roles, filtered to nothing, error, designer on tablet |
| S03 | Course wizard | Screens/S03 Course wizard | §2 S03 | 10 | Each of the five steps, validation errors, creating the draft, create failed, no game pack, cancel confirmation |
| S04 | Plan review | Screens/S04 Plan review | §2 S04 | 11 | Designer, saving, validation error, save failed, starting generation, locked after generation, reviewer and viewer read-only, view inputs (G6), loading, error |
| S05 | Generation monitor | Screens/S05 Generation monitor | §2 S05 | 8 | Running, plan ready, full run done, failed without Resume (G3), cancelled, loading, error, viewer |
| S06 | Course overview | Screens/S06 Course overview | §2 S06 | 16 | Next step by status and role (draft, planning, generating, failed, in review, changes requested, approved, exported, rejected under G9), loading, error, reviewer on tablet |
| S07 | Curriculum | Screens/S07 Curriculum | §2 S07 | 8 | Designer, saving, save failed, regenerate module, edit conflict, reviewer read-only, loading, error |
| S08 | Lesson editor | Screens/S08 Lesson editor | §2 S08 | 9 | Saving, saved, save failed, validation error, edit conflict, reviewer read-only, loading, error, designer on tablet |
| S09 | Assessments | Screens/S09 Assessments | §2 S09 | 8 | Designer, saving, save failed, delete confirmation, empty module, viewer read-only, loading, error |
| S10 | Video workspace | Screens/S10 Video workspace | §2 S10 | 8 | Tactical map scene, comparison scene, render failed, scene regenerated (G8), before media, reviewer read-only, loading, error |
| S11 | Asset library | Screens/S11 Asset library | §2 S11 | 8 | Before the media listing exists (G11), populated, filtered, filtered to nothing, empty, viewer, loading, error |
| S12 | QA and review | Screens/S12 QA and review | §2 S12 | 15 | Reviewer with the decision panel, patch changed, comment required, approve, request changes and reject confirmations (G9), submitting, approved (toast, then S19), all checks passed, designer with changes requested, designer in review, viewer, loading, error, reviewer on tablet |
| S13 | Course preview | Screens/S13 Course preview | §2 S13 | 4 | Designer (Back to editing, G11 placeholders), viewer, loading, error |
| S14 | Export | Screens/S14 Export | §2 S14 | 10 | Not approved, approved, starting, running, ready, failed, viewer download only (Q-6), reviewer before export, loading, error |
| S15 | Generation history | Screens/S15 History | §2 S15 | 8 | Course runs, with a running run, empty, loading, error; global History as a course list (G1), empty, loading |
| S16–S18 | Settings | Screens/S16-S18 Settings | §4 | 12 | Users, invite dialog, invite errors, invite sent, loading, error; game packs, pack enabled, no packs; models and cost, no runs this month, loading |
| S19 | Review list | Screens/S19 Review list | §3 S19 | 4 | Default, empty, loading, error |
| S20 | Error and recovery | Screens/S20 Error and recovery | §5 S20 | 2 | In place (inside a course), full page |
| S21 | Not found | Screens/S21 Not found | §5 S21 | 2 | Signed in, signed out |
| S22 | Access denied | Screens/S22 Access denied | §5 S22 | 1 | Default |
| S23 | Account not allowed | Screens/S23 Account not allowed | §1 S23 | 1 | Default |

160 screen stories in all. Every one has exactly one h1, and the catalogue's axe run covers them with the rest of the catalogue.

## 3. Departures from the wireframes

| Screen | Wireframe | Design | Why |
| --- | --- | --- | --- |
| All course screens | Course sections across the top of the content | Course sections in the side rail under the global navigation; in the Menu drawer below 1024 px | AppShell's course navigation, as built and reviewed in the component library. One place for navigation at every width |
| All course screens | `>` marks Courses in the global navigation inside a course | Inside a course only the course section is highlighted | AppShell marks active items from the route; marking Courses too would need a change to the shared component, which this work avoids. The breadcrumb starts with Courses |
| S01 | Google button with the Google mark | Log-in icon and "Sign in with Google" | No third-party logo is shipped until Google's branding terms are checked (open question 1) |
| S02, S12 examples | VALORANT example courses and map-named titles | BGMI and Free Fire courses with generic titles | The VALORANT pack is disabled pending Q-5, and titles avoid map names (GAME_IP_POLICY guardrails) |
| S03 | The step indicator links back to completed steps | Completed steps are buttons | The wizard is one route with its state in the page, so a step is an action, not an address |
| S04 | A checkbox for every format | Checkboxes for the optional formats only; the fixed ones are named in the legend | Text, video, slides and handouts are always made. Disabled checkboxes said nothing extra and their hints failed contrast at disabled opacity |
| S05 | Horizontal route with a step table | Vertical run progress with telemetry beside it | Uses the reviewed RunProgress component; nine steps fit without scrolling sideways at tablet width |
| S10 | Narration as one block, and a text summary of the visual spec | Narration per segment, each with its pause; the visual spec is drawn as a board schematic instead of summarised | `narration.segments[]` in the contract. A drawing of the zones, markers and paths says more than their counts |
| S11 | Course, type and search on one line with the title | Count of files with the filters beside it | Same controls; the count tells the filters' effect |
| S12 | Context, checks and decision stacked | Checks and decision on the left; context, summary and objective coverage on the right; context first in reading order and stacked below 1024 px | The reviewer keeps the patch and round in view while reading checks |
| S13 | Previous and next only | Previous and next with the lesson titles, contents on the left; route `/courses/:id/preview/:lessonId` | A lesson needs its own address so links from S11 and S08 land on it; Phase 4 adds the route |
| S14 | Start export under the contents | Package panel on the right with progress, ready and failure states | One region for the export's state and its actions |
| S16 | Emails masked (`a***@...`) | Full emails | Admins invite by email and need to read it; the table is admin-only |
| S16–S18 | Each tab a separate route | One page with tabs; stories pass the open tab | Routes `/settings/users`, `/settings/game-packs`, `/settings/models` remain; Phase 4 maps each to its tab |

## 4. Data the designs show that the contract does not carry yet

These are marked "UI only" in `screens/fixtures.ts` and need a `contract-change` PR, or a decision, in the phase that builds the screen.

| Data | Screens | Proposed source |
| --- | --- | --- |
| Elapsed seconds per run step | S05 | `Run.steps[].started_at` and `finished_at` |
| `game_patch_version` on `CourseSummary` | S02, S15, S19 | Add to `CourseSummary` |
| Knowledge-base source titles | S08, S13 | A source lookup by `source_ids` |
| Narration length per scene | S10 | From the narration audio (Phase 5) |
| Review round, course creator and changes since the last round | S12, S19 | Gap G5 (creator fields, review history) and G10 (versions) |
| Team status, last active and audit log | S16 | User management API (Phase 3) |
| Cost by course for the month and shared platform cost | S18 | Cost API (Phase 3, E20-S04) |
| The media listing with formats and where each file is used | S11 | Gap G11 (Phase 5) |
| A run id for "View progress" and "See what failed" | S02, S06 | `CourseSummary` has no run id; the designs link to `runs/latest`, which Phase 4 must resolve |

## 5. Open questions and decisions needed

1. **Google sign-in button.** Use Google's own button and mark (their branding terms allow it with conditions) or keep the neutral ONEBE button? PO decision; the design works either way.
2. **Lessons and Videos in the course navigation.** They link to `/courses/:id/lessons` and `/courses/:id/videos`, which the guidelines do not define. Proposal: a lesson picker (the curriculum's lesson list) for each. Phase 4 decides and routes them.
3. **Global Courses highlight inside a course** (section 3). If wanted, AppShell needs an "active for" option; a small component change in the library.
4. **Export download after leaving the page** (G4) and **Viewer download** (Q-6). The designs show Download ZIP only to whoever holds the export job; S14 tells others that a Course Designer starts the export.
5. **"Mark as opinion"** on unverified claims (S08) is kept from the wireframe. Whether an opinion needs a marker in the exported lesson is an instructional design question for Phase 4.
6. **Reject** (G9, Q-9) stays final, as UI_UX_GUIDELINES §3.1 says; the confirmation says so.

## 6. Checks

- `pnpm --filter @onebe/web test:catalogue catalogue/a11y.spec.ts` runs axe on every story, the screens included.
- `catalogue/visual.spec.ts` compares one screenshot per story with the committed Linux baselines. The screen stories are new, so their baselines come from the manual "Visual baselines" workflow in CI (ADR 0013); none were generated locally.
