import type { Meta, StoryObj } from "@storybook/react-vite";

import { Meter } from "./Meter";

const meta = {
  title: "Data/Meter",
  component: Meter,
  args: { label: "Cost this month", value: 8.4, max: 250, valueText: "$8.40 of $250.00 budget" },
  decorators: [
    (Story) => (
      <div className="catalogue-wide">
        <Story />
      </div>
    ),
  ],
} satisfies Meta<typeof Meter>;

export default meta;
type Story = StoryObj<typeof meta>;

/** The numbers are text; the bar never carries meaning alone. */
export const Low: Story = {};
export const Nearly: Story = { args: { value: 221.5, valueText: "$221.50 of $250.00 budget" } };
export const Empty: Story = { args: { value: 0, valueText: "$0.00 of $250.00 budget" } };
