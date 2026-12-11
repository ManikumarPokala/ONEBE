import type { Meta, StoryObj } from "@storybook/react-vite";

import { course, designer, LESSON_ID, narrationSeconds, reviewer, scenes } from "../fixtures";
import { courseFrame, withFrame } from "../storyFrame";
import { S10VideoWorkspace } from "./S10VideoWorkspace";

const changes = { ...course, status: "changes_requested" as const };
const frame = { course: courseFrame(changes, "videos", { lessonId: LESSON_ID }) };

const meta = {
  title: "Screens/S10 Video workspace",
  component: S10VideoWorkspace,
  tags: ["screen"],
  decorators: [withFrame],
  parameters: { layout: "fullscreen", route: `/courses/${course.id}/lessons/${LESSON_ID}/video`, frame },
  args: {
    user: designer,
    state: "ready",
    course: changes,
    lesson: { id: LESSON_ID, number: "1.2", title: "Choosing a rotation path" },
    scenes,
    selectedSceneId: scenes[2]?.id,
    narrationSeconds,
  },
} satisfies Meta<typeof S10VideoWorkspace>;

export default meta;
type Story = StoryObj<typeof meta>;

/** Course Designer, the tactical map scene: an original schematic, sides by shape, narration against its target. */
export const Designer: Story = {};

/** Another scene: the comparison card. */
export const ComparisonScene: Story = { args: { selectedSceneId: scenes[3]?.id } };

/** Render failed: the scene is marked in the list, with the reason and Regenerate scene. */
export const RenderFailed: Story = {
  args: {
    selectedSceneId: scenes[3]?.id,
    renderFailure: {
      sceneId: scenes[3]?.id ?? "",
      reason: "The right column's text is longer than the comparison template allows. Shorten a point, or regenerate the scene.",
    },
  },
};

/** Success: the scene was regenerated; the video re-assembles on its own (gap G8 interim). */
export const SceneRegenerated: Story = {
  parameters: {
    frame: {
      ...frame,
      toasts: [{ message: "Scene 3 regenerated. The video re-assembles in about a minute.", tone: "success" }],
    },
  },
};

/** Before media generation: the Videos section is disabled with its reason; this page says what comes and when. */
export const BeforeMedia: Story = {
  args: { mediaReady: false },
  parameters: { frame: { course: courseFrame(changes, "videos", { lessonId: LESSON_ID, hasMedia: false }) } },
};

/** Domain Reviewer: read-only narration. */
export const ReviewerReadOnly: Story = { args: { user: reviewer } };

/** Loading: skeleton scene list and panel. */
export const Loading: Story = { args: { state: "loading" } };

/** Error: Try again and back to the lesson. */
export const LoadError: Story = { args: { state: "error" } };
