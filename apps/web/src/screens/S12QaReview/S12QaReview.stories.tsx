import type { Meta, StoryObj } from "@storybook/react-vite";

import { course, designer, LESSON_ID, qaReport, qaReportPassed, reviewer, scenes, viewer } from "../fixtures";
import { courseFrame, withFrame } from "../storyFrame";
import type { Course, QaReport } from "../types";
import { S12QaReview } from "./S12QaReview";

const sceneLessons = Object.fromEntries(scenes.map((scene) => [scene.id, LESSON_ID]));
const context = { round: 2, designer: "Meera Iyer", currentPatch: "3.6", changedSinceLastRound: ["Lesson 1.2", "Lesson 3.1"] };
const comment =
  "Lesson 1.2 states a rotation timing as fact without a source. Add the source or present it as a coaching opinion, and add an assessment item for objective 3.";

const changes: Course = { ...course, status: "changes_requested" };
const changesReport: QaReport = {
  ...qaReport,
  review: { status: "changes_requested", reviewer_id: reviewer.id, decided_at: "2026-12-11T03:58:00Z", comment },
};
const approved: Course = { ...course, status: "approved" };
const approvedReport: QaReport = {
  ...qaReportPassed,
  review: { status: "approved", reviewer_id: reviewer.id, decided_at: "2026-12-11T05:00:00Z" },
};

const meta = {
  title: "Screens/S12 QA and review",
  component: S12QaReview,
  tags: ["screen"],
  decorators: [withFrame],
  parameters: { layout: "fullscreen", route: `/courses/${course.id}/review`, frame: { course: courseFrame(course, "review") } },
  args: { user: reviewer, state: "ready", course, gameName: "BGMI", report: qaReport, context, sceneLessons, reviewerName: "Ananya Rao" },
} satisfies Meta<typeof S12QaReview>;

export default meta;
type Story = StoryObj<typeof meta>;

/** Domain Reviewer, round 2: checks with unverified claims first, review context, and the decision panel. */
export const Reviewer: Story = {};

/** The pack moved to patch 3.7 after this course was generated: the context says so before the decision. */
export const PatchChanged: Story = { args: { context: { ...context, currentPatch: "3.7" } } };

/** Request changes without a comment: the comment field says what is needed. */
export const CommentRequired: Story = {
  args: { commentError: "Add a comment that says what to change. The course designer sees it with your decision." },
};

/** Approve: the confirmation says what happens next. Cancel has focus. */
export const ConfirmApprove: Story = { tags: ["overlay"], args: { confirm: "approved" } };

/** Request changes, with the comment repeated in the confirmation. */
export const ConfirmRequestChanges: Story = { tags: ["overlay"], args: { confirm: "changes_requested", comment } };

/** Reject: the confirmation says the course cannot be resubmitted (gap G9, BLOCKERS Q-9). */
export const ConfirmReject: Story = {
  tags: ["overlay"],
  args: { confirm: "rejected", comment: "This course teaches a strategy that relies on an exploit. Start again without it." },
};

/** Saving the decision. */
export const SubmittingDecision: Story = { tags: ["overlay"], args: { confirm: "approved", submitting: true } };

/** Success: "Course approved" toast, and the next step back to the review list (S19). */
export const Approved: Story = {
  args: { course: approved, report: approvedReport },
  parameters: {
    frame: {
      course: courseFrame(approved, "review"),
      toasts: [{ message: "Course approved. Meera Iyer can export it now.", tone: "success" }],
    },
  },
};

/** No issues: all checks passed, the decision panel is still there. */
export const AllChecksPassed: Story = { args: { report: qaReportPassed, context: { ...context, changedSinceLastRound: [] } } };

/** Course Designer, changes requested: the reviewer's comment, and each issue opens where it is. No decision panel. */
export const DesignerChangesRequested: Story = {
  args: { user: designer, course: changes, report: changesReport },
  parameters: { frame: { course: courseFrame(changes, "review") } },
};

/** Course Designer while the course is in review: the same checks with Open links. */
export const DesignerInReview: Story = { args: { user: designer } };

/** Viewer: read-only, no decision panel. */
export const Viewer: Story = { args: { user: viewer } };

/** Loading: skeleton checks. */
export const Loading: Story = { args: { state: "loading" } };

/** Error: Try again, and back to the course. */
export const LoadError: Story = { args: { state: "error" } };

/** Domain Reviewer on a tablet. */
export const ReviewerTablet: Story = { tags: ["tablet"] };
