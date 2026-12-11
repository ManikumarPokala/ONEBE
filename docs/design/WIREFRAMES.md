# Wireframes: every v1 screen

- Owner: ws:experience. Date: 2026-12-11. Story E15-S08 (wireframes, the first half: the high-fidelity designs follow from these in the component catalogue).
- Inputs: [UI_UX_GUIDELINES.md](../UI_UX_GUIDELINES.md) (screen IDs S01–S23, navigation, screen contracts, states, wording), [DESIGN_SYSTEM.md](../DESIGN_SYSTEM.md) (components, icons), `contracts/` 0.1.1 (the fields each screen shows), PRD §4, §5, §8, §10.
- **What these are:** low-fidelity layouts that fix structure, hierarchy, the one primary action per region and the four states, before any visual detail. Boxes are regions, not final sizes. Sample content uses real field names and plausible values. Game names are descriptive only (GAME_IP_POLICY guardrail 1).
- **What they are not:** the visual design. Colour, type and spacing come from the tokens. The high-fidelity versions are built from the real components in the catalogue (Phase 2, deliverables 5 and 7), so the approved design and the shipped code are the same thing.
- **High-fidelity designs:** every screen and state below is built from the components in [SCREENS.md](SCREENS.md), which indexes the catalogue stories, the section each implements and the departures from these wireframes.

Notation: `[ Button ]` is a button and `[*Button*]` is the region's primary button. `( )` is a radio button, `[x]` a checkbox, `<Select v>` a select and `____` a text field. `>` marks the current navigation item. `~~~~` is a skeleton block, and `(i)`, `(!)` and `(ok)` are the info, error and success icons from DESIGN_SYSTEM.md §4.

## 0. The application shell

Every signed-in screen sits in this shell (UI_UX_GUIDELINES §2). Desktop, 1024 px and up:

```
+---------------------------------------------------------------------------------------+
| [ONEBE lockup]                         (running: 1 run ->S05)  [*New course*] [Account v]|
+--------------+------------------------------------------------------------------------+
| > Courses    | Courses / Zone rotations for new squads / Lessons        <- breadcrumb  |
|   Review     |                                                                        |
|   Assets     |  +-- course nav (inside a course only) ---+                            |
|   History    |  | Overview  Plan  Curriculum  Lessons    |                            |
|   Settings   |  | Assessments  Videos  QA and review     |                            |
|              |  | Preview  Export  History               |                            |
|              |  +----------------------------------------+                            |
|              |                                                                        |
|              |  Page title                                    [ secondary ] [*primary*]|
|              |  ------------------------------------------------------------------   |
|              |  main content (max 1280, text measure 72ch)                            |
|              |                                                                        |
+--------------+------------------------------------------------------------------------+
  [Skip to main content] is the first focusable element.
```

- The side nav lists only the items the user's roles can use. **New course** shows for designers only.
- The course nav runs across the top of the content area, in workflow order. Unavailable sections are shown but disabled, with a reason in helper text ("Available after the first generation run").
- The running indicator appears only while a run is active, and links to its S05.
- **Tablet (768–1023 px):** the side nav collapses into a `[Menu]` button at the left of the top bar, which opens the same labelled list as a drawer. The course nav scrolls horizontally, with the current section kept in view.

```
+-----------------------------------------------------------+
| [Menu] [ONEBE lockup]          [*New course*] [Account v] |
+-----------------------------------------------------------+
| Courses / Zone rotations ... / Lessons                    |
| < Overview  Plan  Curriculum  Lessons  Assessments ... >  |
```

## 1. Entry

### S01 Sign-in

```
+-------------------------------------+---------------------------------------------+
|                                     |                                             |
|  [ONEBE lockup]                     |   board panel: route illustration           |
|                                     |   (origin node -> waypoints -> target ring) |
|  Sign in to ONEBE                   |                                             |
|  Course production for esports      |                                             |
|  coaching teams.                    |                                             |
|                                     |                                             |
|  [*Sign in with Google*]            |                                             |
|                                     |                                             |
|  Only invited accounts can sign in. |                                             |
|  Ask an Admin for an invite.        |                                             |
+-------------------------------------+---------------------------------------------+
```

- Under 1024 px the board panel moves above the form as a short band.
- Local and test builds only: the developer sign-in form with a role select (as built today), visibly marked as a development tool (ADR 0008).
- **States.** Loading: the button shows its pending state ("Signing in…"). Error: an inline danger alert ("Sign-in didn't finish. Try again.") with the button kept. Success: redirect to the route that was asked for, or S02. Empty: not applicable.

### S23 Account not allowed

```
+-------------------------------------+
|  [ONEBE lockup]                     |
|                                     |
|  (i) This account isn't invited     |
|  You signed in as a***@example.com. |
|  An Admin can invite you to ONEBE.  |
|                                     |
|  [*Sign in with a different account*]|
+-------------------------------------+
```

- The message never reveals who is on the allow-list. The email is shown partly masked, so people can see which of their accounts they used.

## 2. Courses

### S02 Dashboard

```
Courses                                                           [*New course*]
-------------------------------------------------------------------------------
 Needs your attention (2)
 +---------------------------------------------------------------------------+
 | Zone rotations for new squads   BGMI · patch 3.6   [Changes requested]    |
 |   Updated 2 h ago                              [ See requested changes ]  |
 | Utility lineups for Ascent      VALORANT · 9.10    [Generating]           |
 |   Step 4 of 9: Content                                 [ View progress ]  |
 +---------------------------------------------------------------------------+

 All courses                  <Status v> <Game v>  Search courses ________
 +-------------------------------+------------+-------------------+---------+
 | Course                        | Game       | Status            | Updated |
 +-------------------------------+------------+-------------------+---------+
 | Clash squad economy basics    | Free Fire  | [Approved]        | 1 d     |
 | Entry fragging fundamentals   | VALORANT   | [In review]       | 3 d     |
 | ...                           |            |                   |         |
 +-------------------------------+------------+-------------------+---------+
                                                          [ Load more ]
```

- "Needs your attention" holds the courses whose primary action belongs to this user, from UI_UX_GUIDELINES §3.1: a designer's changes requested, failed or draft courses, and in-review courses for a reviewer. Each row has one action.
- The table is a list of links: each row opens S06. Status badges always carry their text.
- **States.** Loading: skeleton rows in the table's shape. Empty (designer): illustration, "No courses yet", one sentence, **New course**. Empty (other roles): "No courses to show yet. Course Designers create courses, and they appear here." Error: "We couldn't load your courses." **Try again**. Filtered to nothing: "No courses match these filters." **Clear filters**.

### S03 Course wizard (7 inputs)

```
Courses / New course
New course                                                        [ Cancel ]
-------------------------------------------------------------------------------
 1 Game  2 Topic and audience  3 Level and region  4 Objectives  5 Check
 =======
 +-------------------------------------------------------------------------+
 | Game (required)                                                         |
 |   ( ) BGMI        patch 3.6      ( ) Free Fire   patch OB48             |
 |   ( ) VALORANT    patch 9.10                                             |
 |   Only enabled game packs are listed.                                   |
 +-------------------------------------------------------------------------+
                                                   [ Back ] [*Next: Topic*]
```

- The wizard covers the seven inputs in five short steps: (1) game; (2) topic (200) and target audience (300); (3) skill level (Beginner, Intermediate, Advanced, Pro) and region (100); (4) learning objectives, 1 to 8, with **Add objective**, **Move up** and **Move down**, and remove; (5) a check step listing every answer with **Edit** links, and **Continue to plan**. Language is fixed to English in v1 and shown as text on step 5, not as a control.
- Counters show the remaining characters on the text fields. The step indicator is a list of links back to completed steps.
- **Continue to plan** creates the draft and starts the planning run, then goes to S05.
- **States.** No game pack enabled: no form; the empty state reads "No game pack is enabled yet. An Admin enables game packs in Settings." Validation: field errors from `Problem.errors`, with focus on the first one. Pending: **Continue to plan** shows its pending state. Error: an alert above the step, with the inputs kept. **Cancel** after any input opens a confirmation dialog ("Discard this new course?").

### S04 Inference review (plan)

```
Courses / Zone rotations for new squads / Plan
Review the plan                          [ View inputs ] [*Start generation*]
-------------------------------------------------------------------------------
 (i) ONEBE inferred these settings from your inputs. Change anything before
     full generation starts. You can't edit the plan after that.

 +-- Course shape -------------------+  +-- Why this plan -------------------+
 | Duration (minutes)   [ 90  ]      |  | rationale text from the plan,      |
 | Modules              [ 4   ]      |  | 2 to 4 sentences                   |
 | Lessons per module   [ 3   ]      |  |                                    |
 +-----------------------------------+  +------------------------------------+
 +-- Formats --------------------------------------------------------------+
 | [x] Text  [x] Video  [x] Slides  [x] Handout  [x] Diagram  [ ] Infographic|
 +-------------------------------------------------------------------------+
 +-- Assessment types -----------------------------------------------------+
 | [x] Multiple choice  [x] Multiple select  [ ] True or false             |
 | [x] Short answer     [ ] Assignment                                     |
 +-------------------------------------------------------------------------+
 +-- Media plan -----------------------------------------------------------+
 | Videos per lesson, target length, diagram count (from media_plan)      |
 +-------------------------------------------------------------------------+
                                       Saved · edited by you   <- save state
```

- Edits autosave. "Edited by you" reflects `edited_by_designer`.
- After full generation starts, the page is read-only: a banner replaces the controls with plain values.
- **States.** Loading: skeleton of the four panels. Error: "We couldn't load the plan." **Try again**. Validation: per-field messages; a save that fails validation is not sent. Success: **Start generation** goes to S05.

### S05 Generation monitor

```
Courses / Zone rotations for new squads / Run 3
Full generation                                   Running · 12 min elapsed
-------------------------------------------------------------------------------
 o-----o-----o-----o-----*-----.-----.-----.-----.      <- route motif links
 Orch  Rsch  Design Curr  Content Assess Media  QA  Refine   completed steps

 +-------------------------------------------------------+ +----------------+
 | Step                 Status        Attempts  Time     | | This run       |
 | Orchestrator         (ok) Done     1         0:04     | | Tokens in  48k |
 | Research             (ok) Done     1         2:10     | | Tokens out 31k |
 | Instructional design (ok) Done     1         1:02     | | GPU-seconds 412|
 | Curriculum           (ok) Done     1         1:45     | | Render  0:00   |
 | Content              Running...    1         6:59     | | Est. cost $0.21|
 | Assessment           Pending                          | +----------------+
 | ...                                                   |
 +-------------------------------------------------------+
 You can leave this page. The run continues, and the top bar shows its progress.
```

- Step changes are announced politely (`aria-live="polite"`). Times are elapsed times. Telemetry comes from `getRun`.
- When the run ends: a planning run shows **Review plan** (to S04); a full run shows **Open course** (to S06).
- **States.** Loading: skeleton steps. Failed: the failed step is expanded with its plain-language `error`, and the completed steps stay ticked. **Resume** appears once gap G3 closes; until then the text says what was kept and to contact an Admin. Cancelled: a neutral alert and a link to S06. Error loading: **Try again**.

### S06 Course overview

```
Courses / Zone rotations for new squads
Zone rotations for new squads                     [In review]
BGMI · patch 3.6 · Intermediate · India                     [*Start review*]
-------------------------------------------------------------------------------
 course nav
 +-- Next step ------------------------------------------------------------+
 | In review since 10 Dec. Ananya Rao (Domain Reviewer) is assigned.       |
 +-------------------------------------------------------------------------+
 +-- Course frame --------------------+ +-- QA summary --------------------+
 | Audience, outcomes, prerequisites  | | (!) 2 high  (i) 5 low            |
 | (from course.frame)                | | 3 unverified claims              |
 |                                    | | [ Open QA and review ]           |
 +------------------------------------+ +----------------------------------+
 +-- Modules --------------------------+ +-- Cost so far ------------------+
 | 1 Reading the zone        3 lessons | | $0.64 across 3 runs              |
 | 2 Early rotations         3 lessons | | [ See history ]                  |
 | ...                                 | +----------------------------------+
 +-------------------------------------+
```

- The primary action and the "Next step" panel follow the status table in UI_UX_GUIDELINES §3.1, by role. Non-designers see the read-only banner.
- A rejected course shows "Rejected by <reviewer>" with the comment, and **Start a new course** (gap G9).
- **States.** Loading: a skeleton of the panels. Draft or planning (no frame yet): panels are replaced by a single "Next step" panel. Error: "We couldn't load this course." **Try again**, with a link to S02.

### S07 Curriculum editor

```
Courses / Zone rotations for new squads / Curriculum
Curriculum                                         Saved   [ Regenerate course ]
-------------------------------------------------------------------------------
 +-------------------------------------------------------------------------+
 | Module 1  Reading the zone                [Move up][Move down][ ... v ] |
 |   Objectives: obj-1, obj-2                       [ Regenerate module ]  |
 |   1.1 How the zone shrinks       15 min   text video slides   [Open >]  |
 |   1.2 Choosing a rotation path   20 min   text video          [Open >]  |
 |   [ + Add lesson ]                                                       |
 +-------------------------------------------------------------------------+
 | Module 2  Early rotations ...                                           |
 +-------------------------------------------------------------------------+
```

- Module and lesson titles edit in place and autosave. Reordering uses **Move up**, **Move down** and **Move to…** (SC 2.5.7); drag is an extra.
- **Regenerate** opens a dialog that states the scope ("Regenerate module 2? Its 3 lessons, slide deck and handouts are replaced. Everything else is kept.") with optional instructions.
- **States.** Loading: skeleton modules. Error: **Try again**. Save failure: "Couldn't save" with **Retry**, and the edit is kept. Edit conflict (409): the conflict dialog from UI_UX_GUIDELINES §5.

### S08 Lesson editor

```
Courses / Zone rotations ... / Curriculum / 1.2 Choosing a rotation path
1.2 Choosing a rotation path              Saving...   [ Preview lesson ]
                                       [ Open video ] [ Regenerate lesson ]
-------------------------------------------------------------------------------
 +-- Lesson text ---------------------------------------+ +-- Sources -------+
 | Objectives: obj-2 Choose a rotation path from ...    | | [1] patch notes  |
 |                                                      | |     3.6 (link)   |
 | ## Why the edge matters                              | | [2] ...          |
 | Body text, editable ...                     [1]      | +------------------+
 |                                                      | +-- Claims --------+
 | (?) Unverified: "Most squads rotate at 2:30"         | | 3 verified       |
 |     [ Add a source ] [ Mark as opinion ]             | | 1 unverified     |
 +------------------------------------------------------+ +------------------+
 [ < 1.1 How the zone shrinks ]                   [ 1.3 Late-zone fights > ]
```

- Unverified claims are flagged in place with `circle-help`, never by colour alone, and listed in the side panel.
- **States.** Loading: skeleton text. Save states: "Saving…", "Saved", "Couldn't save" with **Retry**. Validation: the error shows next to the block, and the last valid version stays. Conflict: the 409 dialog. Read-only: the banner, with no editing controls.

### S09 Assessment builder

```
Courses / Zone rotations for new squads / Assessments
Assessments                                         <Module v>  [*Add item*]
-------------------------------------------------------------------------------
 +-- 1 Multiple choice · obj-2 · Intermediate ------------- [ ... v ] -----+
 | Stem: Your squad is on the zone's east edge at 2:00 ...                 |
 |  ( ) A ...   (*) B ... (correct)   ( ) C ...   ( ) D ...               |
 |  Explanation: ...                                                       |
 |                                [ Regenerate item ] [ Delete item ]      |
 +-------------------------------------------------------------------------+
 | 2 Short answer · obj-1 ... (collapsed)                          [Open v] |
 +-------------------------------------------------------------------------+
 Objective coverage: obj-1 (3) obj-2 (2) obj-3 (0) (!)
```

- Each item shows its type, objective and difficulty. The coverage line flags objectives with no items.
- **Delete item** confirms by name ("Delete assessment item 3?").
- **States.** Empty: "No assessment items in this module yet." **Add item**. Loading, error and save states as on S08.

### S10 Video workspace

```
Courses / Zone rotations ... / 1.2 Choosing a rotation path / Video
Video: 1.2 Choosing a rotation path                    2:40 of 3:00 target
-------------------------------------------------------------------------------
 +-- Scenes --------------+ +-- Scene 3: Tactical map ------------------------+
 | 1 Title card     0:08  | |  [ preview still or player with captions ]     |
 | 2 Key points     0:30  | |                                                |
 |>3 Tactical map   0:45  | +------------------------------------------------+
 | 4 Comparison     0:35  | | Narration (editable)          0:42 / 0:45      |
 | 5 Callout        0:20  | | Visual spec: zones, markers, paths (summary)   |
 +------------------------+ |                         [ Regenerate scene ]   |
                            +------------------------------------------------+
```

- The scene list follows the storyboard order (not reorderable in the contract). Narration timing is shown against the scene's `target_seconds`.
- Sides on a tactical map differ by shape as well as colour (brand rule).
- **States.** Before media generation (Phase 5): the course nav item is disabled, with its reason. Loading: skeleton. Render failed: the failed scene is marked, with **Regenerate scene**.

### S11 Asset library

```
Assets                                     <Course v> <Type v>  Search ______
-------------------------------------------------------------------------------
 +-------------------------------------------------------------------------+
 | Type      Name                         Course              Used in      |
 | Video     1.2 Choosing a rotation path Zone rotations ...  Lesson 1.2   |
 | Slides    Module 1 deck                Zone rotations ...  Module 1     |
 | Diagram   Rotation timing              Zone rotations ...  Scene 3      |
 +-------------------------------------------------------------------------+
```

- A list, not a thumbnail grid, so type, course and usage scan quickly. Each row has **Preview** (to S13) and a link to its parent.
- **States.** Until gap G11 closes: the empty state says media previews arrive with media generation. Loading, empty and error follow the shared patterns.

### S12 QA and review

```
Courses / Zone rotations for new squads / QA and review
QA and review                                    [In review]  Round 2
-------------------------------------------------------------------------------
 +-- Review context -------------------------------------------------------+
 | Generated on BGMI patch 3.6. Current pack: 3.7 (!) newer patch           |
 | Changed since round 1: lessons 1.2, 3.1                                 |
 +-------------------------------------------------------------------------+
 +-- QA checks (unverified claims first) ----------------------------------+
 | (!) High    Unverified claim       Lesson 1.2      [ Open in lesson ]   |
 | (!) High    Objective obj-3 has no assessment      [ Open assessments ] |
 | (i) Low     Caption line over 42 characters  Scene 2  [ Open scene ]    |
 +-------------------------------------------------------------------------+
 +-- Decision (Domain Reviewer) -------------------------------------------+
 | Comment (required for changes or reject)                                |
 | ______________________________________________________________________ |
 |              [ Reject ] [ Request changes ] [*Approve course*]          |
 +-------------------------------------------------------------------------+
```

- Designers see the same checks with **Open** links, and no decision panel.
- Each decision opens a confirmation dialog that says what happens next. The **Reject** dialog says the course cannot be resubmitted (gap G9, Q-9).
- **States.** Loading: skeleton checks. No issues: (ok) "All checks passed." Error: **Try again**. Success: "Course approved" toast, then S19 for reviewers.

### S13 Course preview

```
Courses / Zone rotations for new squads / Preview
Preview                                         [ Back to editing ] (designer)
-------------------------------------------------------------------------------
 +-- Contents ----------------+ +-- 1.2 Choosing a rotation path ------------+
 | 1 Reading the zone         | | Lesson text as learners see it            |
 |   1.1 How the zone shrinks | | ...                                       |
 |  >1.2 Choosing a rotation  | | Sources [1] [2]                           |
 | 2 Early rotations ...      | | Assessment items for this lesson          |
 +----------------------------+ +-------------------------------------------+
                                [ < Previous lesson ]   [ Next lesson > ]
```

- Until gap G11 closes, the preview shows lesson text and assessments; slides, images, diagrams and videos show a placeholder panel naming what will appear and when, never a broken embed.

### S14 Export

```
Courses / Zone rotations for new squads / Export
Export                                                          [Approved]
-------------------------------------------------------------------------------
 +-- Package contents ----------------------------------------------------+
 | JSON manifest; 12 lessons (Markdown, HTML); handouts (PDF);              |
 | 4 slide decks (PPTX, PDF); 12 videos (MP4) with VTT subtitles; images    |
 +-------------------------------------------------------------------------+
 [*Start export*]
 ...after:  (ok) Export ready · expires 18 Dec          [*Download ZIP*]
```

- The contents list follows the PRD §5 export package. SCORM is a later option.
- **States.** Not approved: "Export unlocks after a Domain Reviewer approves this course." with a link to S12. Running: progress with a polite live region. Failed: the reason and **Start export** again. Viewers see **Download ZIP** only (Q-6 default).

### S15 Generation history

```
Courses / Zone rotations for new squads / History
History
-------------------------------------------------------------------------------
 | Run  | Kind          | Status     | Started   | Duration | Est. cost |
 | 3    | Full          | (ok) Done  | 10 Dec    | 38 min   | $0.41     |
 | 2    | Regeneration  | (!) Failed | 10 Dec    | 4 min    | $0.03     |
 | 1    | Plan          | (ok) Done  | 9 Dec     | 2 min    | $0.02     |
```

- Each row opens S05 for that run. The global History item lists courses until gap G1 closes.

## 3. Review

### S19 Review list

```
Review
-------------------------------------------------------------------------------
 Waiting for review (3)
 | Course                       | Game      | Designer    | Waiting | Round |
 | Entry fragging fundamentals  | VALORANT  | R. Mehta    | 3 d     | 1     |
 | ...
```

- Each row opens S12. **Empty:** "Nothing is waiting for review." with no action needed.

## 4. Settings (admin)

All three screens share tabs: **Users**, **Game packs**, **Models and cost**.

### S16 Users and audit log

```
Settings
 Users | Game packs | Models and cost
-------------------------------------------------------------------------------
 Users                                                       [*Invite user*]
 | Name / email             | Roles                       | Status   |      |
 | Ananya Rao / a***@...    | Domain Reviewer             | Active   | [..v]|
 Audit log                                     <Action v> <Person v>
 | When          | Who       | Action                  | Target           |
```

- **Invite user** opens a dialog with an email field and role checkboxes.

### S17 Game packs

```
 Game packs
 | Game       | Patch    | Status     | Courses |                        |
 | BGMI       | 3.6      | Enabled    | 6       | [ Disable ]            |
 | VALORANT   | 9.10     | Disabled   | 0       | [ Enable ]             |
```

### S18 Models and cost

```
 Cost this month          $8.40 of $250.00 budget  [=.................] 3%
 | Course                      | Runs | GPU-seconds | Est. cost |
 Models in use: text model and voice model with licence links (MODEL_EVALUATION.md)
```

- The budget meter carries its numbers as text; it never relies on colour.

## 5. Errors and access

### S20 Error and recovery (in place)

```
 +-------------------------------------------------------------------------+
 | (!) We couldn't load this course.                                       |
 |     Check your connection, then try again.     [ Try again ] [ Courses ]|
 +-------------------------------------------------------------------------+
```

- Shown inside the region that failed, with the shell kept, so navigation always works. `/error` uses the same block full-page for errors before the shell can load.

### S21 Not found and S22 Access denied

```
 +-----------------------------------------------+
 |  board panel: route ending away from target   |
 |  This page doesn't exist                      |   S22: "Your role can't
 |  Check the address, or go back to your        |        open this page."
 |  courses.                    [*Go to home*]   |
 +-----------------------------------------------+
```

## 6. Coverage check

| ID | Wireframe | Loading | Empty | Error | Success |
| --- | --- | --- | --- | --- | --- |
| S01 | §1 | yes | n/a | yes | yes |
| S02 | §2 | yes | yes (two variants, plus filtered) | yes | n/a (list) |
| S03 | §2 | pending | yes (no game pack) | yes | yes (to S05) |
| S04 | §2 | yes | n/a | yes | yes |
| S05 | §2 | yes | n/a | yes (failed, cancelled) | yes (run done) |
| S06 | §2 | yes | yes (draft, planning) | yes | n/a |
| S07 | §2 | yes | n/a | yes, plus save and conflict | save state |
| S08 | §2 | yes | n/a | yes, plus save and conflict | save state |
| S09 | §2 | yes | yes | yes | save state |
| S10 | §2 | yes | yes (before media) | yes (render failed) | yes |
| S11 | §2 | yes | yes | yes | n/a |
| S12 | §2 | yes | yes (all checks passed) | yes | yes (toast, next step) |
| S13 | §2 | yes | placeholder panels (G11) | yes | n/a |
| S14 | §2 | running | yes (not approved) | yes | yes (download) |
| S15 | §2 | yes | yes | yes | n/a |
| S16–S18 | §4 | yes | yes | yes | yes (invite, enable) |
| S19 | §3 | yes | yes | yes | n/a |
| S20–S23 | §1, §5 | n/a | n/a | these are the error states | n/a |

The high-fidelity design of each screen and state is built from the component library in the catalogue, under "Screens", so each wireframe above has a matching, reviewable, visually tested composition.
