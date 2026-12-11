import type { Meta, StoryObj } from "@storybook/react-vite";

import { assessmentItems, course, designer, viewer } from "../fixtures";
import { courseFrame, withFrame } from "../storyFrame";
import { S09Assessments } from "./S09Assessments";

const changes = { ...course, status: "changes_requested" as const };
const moduleOne = course.modules?.[0]?.id ?? "";

const meta = {
  title: "Screens/S09 Assessments",
  component: S09Assessments,
  tags: ["screen"],
  decorators: [withFrame],
  parameters: { layout: "fullscreen", route: `/courses/${course.id}/assessments`, frame: { course: courseFrame(changes, "assessments") } },
  args: { user: designer, state: "ready", course: changes, items: assessmentItems, moduleId: moduleOne, openItemId: assessmentItems[0]?.id },
} satisfies Meta<typeof S09Assessments>;

export default meta;
type Story = StoryObj<typeof meta>;

/** Course Designer: one item open; the coverage line flags obj-3 with no items. */
export const Designer: Story = {};

/** Saving an edit. */
export const Saving: Story = { args: { save: "saving" } };

/** Couldn't save: Retry, edit kept. */
export const SaveFailed: Story = { args: { save: "error" } };

/** Delete confirms by name; Cancel has focus. */
export const DeleteConfirmation: Story = { tags: ["overlay"], args: { confirmDelete: 1 } };

/** Empty: no items in this module yet. */
export const Empty: Story = { args: { items: [], moduleId: course.modules?.[3]?.id ?? "" } };

/** Viewer: read-only. */
export const ViewerReadOnly: Story = {
  args: { user: viewer, course },
  parameters: { frame: { course: courseFrame(course, "assessments") } },
};

/** Loading: skeleton items. */
export const Loading: Story = { args: { state: "loading" } };

/** Error: Try again. */
export const LoadError: Story = { args: { state: "error" } };
