import type { Meta, StoryObj } from "@storybook/react-vite";

import { course, designer, gamePacks } from "../fixtures";
import { withFrame } from "../storyFrame";
import { S03CourseWizard, type CourseInputDraft } from "./S03CourseWizard";

const complete: CourseInputDraft = { ...course.input };
const blank: CourseInputDraft = {
  game: "",
  topic: "",
  target_audience: "",
  skill_level: "",
  region: "",
  language: "en",
  learning_objectives: [""],
};

const meta = {
  title: "Screens/S03 Course wizard",
  component: S03CourseWizard,
  tags: ["screen"],
  decorators: [withFrame],
  parameters: { layout: "fullscreen", route: "/courses/new", frame: { user: designer } },
  args: { gamePacks, step: 0, values: { ...blank, game: "bgmi" } },
} satisfies Meta<typeof S03CourseWizard>;

export default meta;
type Story = StoryObj<typeof meta>;

/** Step 1: only enabled game packs, each with its patch. */
export const StepGame: Story = {};

/** Step 2: topic and audience, with characters left. */
export const StepTopicAndAudience: Story = { args: { step: 1, values: { ...blank, game: "bgmi", topic: complete.topic, target_audience: complete.target_audience } } };

/** Step 3: skill level, each with what it means, and region. */
export const StepLevelAndRegion: Story = { args: { step: 2, values: { ...complete, skill_level: "intermediate" } } };

/** Step 4: one to eight objectives; reordering by buttons, never only by dragging (SC 2.5.7). */
export const StepObjectives: Story = { args: { step: 3, values: complete } };

/** Step 5: every answer with Edit, then Continue to plan. */
export const StepCheck: Story = { args: { step: 4, values: complete } };

/** Validation: field messages from `Problem.errors`; the inputs stay as typed. */
export const ValidationErrors: Story = {
  args: {
    step: 1,
    values: { ...blank, game: "bgmi", topic: "Zo", target_audience: "" },
    errors: {
      topic: "Write at least 3 characters, for example \"Zone rotations\".",
      target_audience: "Describe who the course is for.",
    },
  },
};

/** Pending: Continue to plan is creating the draft and starting the planning run. */
export const CreatingDraft: Story = { args: { step: 4, values: complete, submit: "pending" } };

/** Error: an alert above the step, with every input kept. */
export const CreateFailed: Story = { args: { step: 4, values: complete, submit: "error" } };

/** Empty: no game pack is enabled, so there is no form and the page says who can fix it. */
export const NoGamePack: Story = { args: { gamePacks: gamePacks.map((pack) => ({ ...pack, enabled: false })) } };

/** Cancel after input asks first; Keep editing has focus. */
export const CancelConfirmation: Story = {
  tags: ["overlay"],
  args: { step: 1, values: { ...blank, game: "bgmi", topic: complete.topic }, confirmCancel: true },
};
