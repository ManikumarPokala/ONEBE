import type { Meta, StoryObj } from "@storybook/react-vite";

import { RunIndicator } from "./RunIndicator";

const meta = {
  title: "Navigation/Run indicator",
  component: RunIndicator,
  args: { to: "/courses/c1/runs/r2", label: "Generating", progress: "Step 5 of 9" },
} satisfies Meta<typeof RunIndicator>;

export default meta;
type Story = StoryObj<typeof meta>;

/** Shown in the top bar only while a run is active; a link to its monitor (S05). */
export const Default: Story = {};
export const Planning: Story = { args: { label: "Planning", progress: "Step 2 of 3" } };
export const Hover: Story = { tags: ["hover"] };
