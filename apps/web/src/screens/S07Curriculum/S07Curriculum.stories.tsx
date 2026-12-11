import type { Meta, StoryObj } from "@storybook/react-vite";

import { course, designer, reviewer } from "../fixtures";
import { courseFrame, withFrame } from "../storyFrame";
import { S07Curriculum } from "./S07Curriculum";

const changes = { ...course, status: "changes_requested" as const };

const meta = {
  title: "Screens/S07 Curriculum",
  component: S07Curriculum,
  tags: ["screen"],
  decorators: [withFrame],
  parameters: { layout: "fullscreen", route: `/courses/${course.id}/curriculum`, frame: { course: courseFrame(changes, "curriculum") } },
  args: { user: designer, state: "ready", course: changes },
} satisfies Meta<typeof S07Curriculum>;

export default meta;
type Story = StoryObj<typeof meta>;

/** Course Designer: titles edit in place, reorder by buttons, regenerate a module or the course. */
export const Designer: Story = {};

/** Saving after an edit. */
export const Saving: Story = { args: { save: "saving" } };

/** Couldn't save: the edit stays on the page, with Retry. */
export const SaveFailed: Story = { args: { save: "error" } };

/** Regenerate module 2: the dialog states exactly what is replaced and what is kept. */
export const RegenerateModule: Story = {
  tags: ["overlay"],
  args: { regenerate: { target: "module", moduleId: course.modules?.[1]?.id ?? "" }, regenerateInstructions: "More examples for squads that land late." },
};

/** Edit conflict (409): review their changes, keep mine as a new version, or discard mine. */
export const EditConflict: Story = {
  tags: ["overlay"],
  args: {
    conflict: { by: "Rohan Mehta", at: "10:41", change: "Your new title for module 2 isn't saved yet." },
  },
};

/** Domain Reviewer: the same curriculum, read-only. */
export const ReviewerReadOnly: Story = {
  args: { user: reviewer, course },
  parameters: { frame: { course: courseFrame(course, "curriculum") } },
};

/** Loading: skeleton modules. */
export const Loading: Story = { args: { state: "loading" } };

/** Error: Try again and a way back to the course. */
export const LoadError: Story = { args: { state: "error" } };
