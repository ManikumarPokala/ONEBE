import type { Meta, StoryObj } from "@storybook/react-vite";

import { StepIndicator } from "./StepIndicator";

const steps = [
  { id: "game", label: "Game" },
  { id: "topic", label: "Topic and audience" },
  { id: "level", label: "Level and region" },
  { id: "objectives", label: "Objectives" },
  { id: "check", label: "Check" },
];

const meta = {
  title: "Navigation/Step indicator",
  component: StepIndicator,
  args: { label: "New course steps", steps, current: 2, onSelect: () => undefined },
} satisfies Meta<typeof StepIndicator>;

export default meta;
type Story = StoryObj<typeof meta>;

export const FirstStep: Story = { args: { current: 0 } };
/** Completed steps are buttons back to them; answers are kept. */
export const Middle: Story = {};
export const LastStep: Story = { args: { current: 4 } };
export const FocusVisible: Story = { tags: ["focus"] };
