import type { Meta, StoryObj } from "@storybook/react-vite";

import { course, courseAt, designer, reviewer, viewer } from "../fixtures";
import { courseFrame, withFrame } from "../storyFrame";
import { S04PlanReview } from "./S04PlanReview";

const draft = courseAt("draft");
const plan = draft.plan ?? course.plan;

const meta = {
  title: "Screens/S04 Plan review",
  component: S04PlanReview,
  tags: ["screen"],
  decorators: [withFrame],
  parameters: { layout: "fullscreen", route: `/courses/${course.id}/plan`, frame: { course: courseFrame(draft, "plan") } },
  args: { user: designer, state: "ready", course: draft, gameName: "BGMI", plan },
} satisfies Meta<typeof S04PlanReview>;

export default meta;
type Story = StoryObj<typeof meta>;

/** Course Designer, draft: every inference editable, autosaved, "edited by you". */
export const Designer: Story = {};

/** Saving: the save state says so while a change is sent. */
export const Saving: Story = { args: { save: "saving" } };

/** Validation: the value is out of range, so it isn't sent; the last valid plan stays saved. */
export const ValidationError: Story = {
  args: {
    plan: plan && { ...plan, duration_minutes: 5 },
    errors: { duration_minutes: "Enter 15 to 3000 minutes. This change isn't saved until it's valid." },
  },
};

/** Couldn't save: the edit stays on screen with Retry. */
export const SaveFailed: Story = { args: { save: "error" } };

/** Success path: Start generation is starting the full run, then S05. */
export const StartingGeneration: Story = { args: { startPending: true } };

/** After full generation starts: plain values, and why they're fixed. */
export const LockedAfterGeneration: Story = {
  args: { course, locked: true },
  parameters: { frame: { course: courseFrame(course, "plan") } },
};

/** Other roles read the plan with the read-only banner. */
export const ReviewerReadOnly: Story = { args: { user: reviewer } };

/** The seven inputs, read-only (editing them needs gap G6). */
export const ViewInputs: Story = { tags: ["overlay"], args: { inputsOpen: true } };

/** Loading: a skeleton of the four panels. */
export const Loading: Story = { args: { state: "loading" } };

/** Error: Try again and a way back to the course. */
export const LoadError: Story = { args: { state: "error" } };

/** Viewer, draft. */
export const Viewer: Story = { args: { user: viewer } };
