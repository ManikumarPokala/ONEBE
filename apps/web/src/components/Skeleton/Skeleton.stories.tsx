import type { Meta, StoryObj } from "@storybook/react-vite";

import { Skeleton } from "./Skeleton";

const meta = {
  title: "Feedback/Skeleton",
  component: Skeleton,
  args: { shape: "text" },
} satisfies Meta<typeof Skeleton>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Shapes: Story = {
  render: () => (
    <div className="catalogue-stack">
      <Skeleton shape="heading" />
      <Skeleton shape="text" />
      <Skeleton shape="text" width="80%" />
      <Skeleton shape="block" />
      <div className="catalogue-row">
        <Skeleton shape="circle" />
        <Skeleton shape="text" width="40%" />
      </div>
    </div>
  ),
};

/** The course overview (S06) while it loads: the skeleton has the shape of the coming content. */
export const CourseOverviewLoading: Story = {
  render: () => (
    <div className="catalogue-wide catalogue-panel" role="status" aria-label="Loading course">
      <Skeleton shape="text" width="30%" />
      <Skeleton shape="heading" width="70%" height="var(--onebe-space-32)" />
      <div className="catalogue-row">
        <Skeleton shape="text" width="12%" />
        <Skeleton shape="text" width="18%" />
      </div>
      <Skeleton shape="block" />
      <Skeleton shape="text" />
      <Skeleton shape="text" width="90%" />
      <Skeleton shape="text" width="60%" />
    </div>
  ),
};
