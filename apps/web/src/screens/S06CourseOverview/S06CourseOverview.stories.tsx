import type { Meta, StoryObj } from "@storybook/react-vite";

import { admin, course, courseAt, designer, qaReport, reviewer, runHistory, viewer } from "../fixtures";
import { courseFrame, withFrame } from "../storyFrame";
import type { CourseStatus } from "../types";
import { S06CourseOverview } from "./S06CourseOverview";

const at = (status: CourseStatus) => ({ args: { course: courseAt(status) }, parameters: { frame: { course: courseFrame(courseAt(status), "overview") } } });

const meta = {
  title: "Screens/S06 Course overview",
  component: S06CourseOverview,
  tags: ["screen"],
  decorators: [withFrame],
  parameters: { layout: "fullscreen", route: `/courses/${course.id}`, frame: { course: courseFrame(course, "overview") } },
  args: {
    user: reviewer,
    state: "ready",
    course,
    gameName: "BGMI",
    qa: qaReport,
    runs: runHistory,
    reviewerName: "Ananya Rao",
    designerName: "Meera Iyer",
  },
} satisfies Meta<typeof S06CourseOverview>;

export default meta;
type Story = StoryObj<typeof meta>;

/** In review, Domain Reviewer: Start review is the primary action; read-only banner. */
export const InReviewReviewer: Story = {};

/** In review, Course Designer: open QA issues while waiting, and Preview. */
export const InReviewDesigner: Story = { args: { user: designer } };

/** In review, Viewer: status and Preview only, read-only. */
export const InReviewViewer: Story = { args: { user: viewer } };

/** Changes requested, Course Designer: See requested changes. */
export const ChangesRequestedDesigner: Story = { ...at("changes_requested"), args: { ...at("changes_requested").args, user: designer } };

/** Approved, Course Designer: Export. */
export const ApprovedDesigner: Story = { ...at("approved"), args: { ...at("approved").args, user: designer, qa: { ...qaReport, checks: [] } } };

/** Approved, Admin: status and Preview; Settings in the navigation. */
export const ApprovedAdmin: Story = { ...at("approved"), args: { ...at("approved").args, user: admin, qa: { ...qaReport, checks: [] } } };

/** Exported, Viewer: Download and Preview (BLOCKERS Q-6 default). */
export const ExportedViewer: Story = { ...at("exported"), args: { ...at("exported").args, user: viewer, qa: { ...qaReport, checks: [] } } };

/** Draft, Course Designer: no frame yet, so one Next step panel and Review plan. */
export const DraftDesigner: Story = { ...at("draft"), args: { ...at("draft").args, user: designer, qa: undefined, runs: runHistory.slice(3) } };

/** Draft, Domain Reviewer: "Not ready for review". */
export const DraftReviewer: Story = { ...at("draft"), args: { ...at("draft").args, qa: undefined, runs: runHistory.slice(3) } };

/** Planning, Course Designer: View progress. */
export const PlanningDesigner: Story = {
  ...at("planning"),
  args: { ...at("planning").args, user: designer, qa: undefined, runs: [], progress: "step 2 of 3, research the game pack" },
};

/** Generating, Course Designer: View progress; content sections disabled with their reason. */
export const GeneratingDesigner: Story = {
  ...at("generating"),
  args: { ...at("generating").args, user: designer, qa: undefined, runs: runHistory.slice(3), progress: "step 5 of 9, write lessons" },
};

/** Failed, Course Designer: See what failed (Resume arrives with gap G3). */
export const FailedDesigner: Story = { ...at("failed"), args: { ...at("failed").args, user: designer } };

/**
 * Rejected, interim for gap G9: `course.status` has no rejected value, so the page shows the
 * reviewer and comment, removes edit actions and offers Start a new course.
 */
export const RejectedDesigner: Story = {
  args: {
    user: designer,
    rejection: {
      reviewer: "Ananya Rao",
      decided_at: "2026-12-11T03:58:00Z",
      comment:
        "The rotation timings in modules 2 and 3 describe an older zone. Rebuild the course on patch 3.6 with the new phase timers before it goes to players.",
    },
  },
};

/** Loading: a skeleton of the header and panels. */
export const Loading: Story = { args: { state: "loading" } };

/** Error: Try again and a link back to the courses list. */
export const LoadError: Story = { args: { state: "error" } };

/** Tablet: navigation behind Menu; panels stack into two narrower columns. */
export const ReviewerTablet: Story = { tags: ["tablet"] };
