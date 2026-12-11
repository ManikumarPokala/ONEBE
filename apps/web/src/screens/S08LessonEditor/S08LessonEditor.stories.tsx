import type { Meta, StoryObj } from "@storybook/react-vite";

import { course, designer, lessonDetail, LESSON_ID, reviewer, sources } from "../fixtures";
import { courseFrame, withFrame } from "../storyFrame";
import { S08LessonEditor } from "./S08LessonEditor";

const changes = { ...course, status: "changes_requested" as const };
const lessons = course.modules?.[0]?.lessons ?? [];
const previous = lessons[0] && { ...lessons[0], number: "1.1" };
const next = lessons[2] && { ...lessons[2], number: "1.3" };

const meta = {
  title: "Screens/S08 Lesson editor",
  component: S08LessonEditor,
  tags: ["screen"],
  decorators: [withFrame],
  parameters: {
    layout: "fullscreen",
    route: `/courses/${course.id}/lessons/${LESSON_ID}`,
    frame: { course: courseFrame(changes, "lessons", { lessonId: LESSON_ID }) },
  },
  args: { user: designer, state: "ready", course: changes, gameName: "BGMI", lesson: lessonDetail, sources, previous, next },
} satisfies Meta<typeof S08LessonEditor>;

export default meta;
type Story = StoryObj<typeof meta>;

/** Saving: an edit is on its way. The unverified claim is flagged in place with Add a source. */
export const DesignerSaving: Story = { args: { save: "saving" } };

/** Saved. */
export const DesignerSaved: Story = {};

/** Couldn't save: Retry, with the edit kept. */
export const SaveFailed: Story = { args: { save: "error" } };

/** Validation: the message is beside the block; the last valid version stays saved. */
export const ValidationError: Story = {
  args: {
    invalidBlock: {
      block: "tactical_breakdowns",
      message: "Step 2 is empty. Write the step or remove it; until then the last valid version stays saved.",
    },
  },
};

/** Edit conflict (409). */
export const EditConflict: Story = { tags: ["overlay"], args: { conflict: { by: "Rohan Mehta", at: "10:52" } } };

/** Domain Reviewer, opened from a QA issue: read-only, with the claim still flagged. */
export const ReviewerReadOnly: Story = {
  args: { user: reviewer, course },
  parameters: { frame: { course: courseFrame(course, "lessons", { lessonId: LESSON_ID }) } },
};

/** Loading: skeleton text. */
export const Loading: Story = { args: { state: "loading" } };

/** Error: Try again and back to the curriculum. */
export const LoadError: Story = { args: { state: "error" } };

/** Tablet: sources and claims follow the text in two narrower columns. */
export const DesignerTablet: Story = { tags: ["tablet"] };
