import type { Meta, StoryObj } from "@storybook/react-vite";

import { assessmentItems, course, designer, LESSON_ID, lessonDetail, sources, viewer } from "../fixtures";
import { courseFrame, withFrame } from "../storyFrame";
import { S13CoursePreview } from "./S13CoursePreview";

const changes = { ...course, status: "changes_requested" as const };
const lessonItems = assessmentItems.filter((item) => item.lesson_id === LESSON_ID);

const meta = {
  title: "Screens/S13 Course preview",
  component: S13CoursePreview,
  tags: ["screen"],
  decorators: [withFrame],
  parameters: {
    layout: "fullscreen",
    route: `/courses/${course.id}/preview/${LESSON_ID}`,
    frame: { course: courseFrame(changes, "preview") },
  },
  args: { user: designer, state: "ready", course: changes, lesson: lessonDetail, sources, items: lessonItems },
} satisfies Meta<typeof S13CoursePreview>;

export default meta;
type Story = StoryObj<typeof meta>;

/**
 * Course Designer: lesson 1.2 as learners see it, with Back to editing. Until gap G11 closes, the
 * video, slides, handout and diagrams are placeholders that say what appears and when.
 */
export const Designer: Story = {};

/** Viewer: the same preview, without Back to editing. */
export const Viewer: Story = {
  args: { user: viewer, course },
  parameters: { frame: { course: courseFrame(course, "preview") } },
};

/** Loading: skeleton page. */
export const Loading: Story = { args: { state: "loading" } };

/** Error: Try again, and back to the course. */
export const LoadError: Story = { args: { state: "error" } };
