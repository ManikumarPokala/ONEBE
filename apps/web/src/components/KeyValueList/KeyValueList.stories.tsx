import type { Meta, StoryObj } from "@storybook/react-vite";

import { KeyValueList } from "./KeyValueList";

const meta = {
  title: "Data/Key value list",
  component: KeyValueList,
  args: {
    items: [
      { id: "in", term: "Tokens in", value: "48,210", numeric: true },
      { id: "out", term: "Tokens out", value: "31,480", numeric: true },
      { id: "gpu", term: "GPU-seconds", value: "412", numeric: true },
      { id: "cost", term: "Estimated cost", value: "$0.21", numeric: true },
    ],
  },
  decorators: [
    (Story) => (
      <div className="catalogue-stack">
        <Story />
      </div>
    ),
  ],
} satisfies Meta<typeof KeyValueList>;

export default meta;
type Story = StoryObj<typeof meta>;

/** Run telemetry: numbers right-aligned in tabular figures. */
export const Rows: Story = {};

/** Answers and inputs: the term above its value. */
export const Stacked: Story = {
  args: {
    layout: "stacked",
    items: [
      { id: "topic", term: "Topic", value: "Zone rotations for new squads" },
      { id: "region", term: "Region", value: "India" },
    ],
  },
};
