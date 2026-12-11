import type { Meta, StoryObj } from "@storybook/react-vite";

import { COURSE_STATUSES } from "./courseStatus";
import { StatusBadge } from "./StatusBadge";

const meta = {
  title: "Feedback/Status badge",
  component: StatusBadge,
  args: { status: "draft" },
} satisfies Meta<typeof StatusBadge>;

export default meta;
type Story = StoryObj<typeof meta>;

/** Every `course.status` value from the contract, in workflow order. */
export const AllStatuses: Story = {
  render: () => (
    <div className="catalogue-row">
      {COURSE_STATUSES.map((status) => (
        <StatusBadge key={status} status={status} />
      ))}
    </div>
  ),
};

export const Draft: Story = { args: { status: "draft" } };
export const Planning: Story = { args: { status: "planning" } };
export const Generating: Story = { args: { status: "generating" } };
export const InReview: Story = { args: { status: "in_review" } };
export const ChangesRequested: Story = { args: { status: "changes_requested" } };
export const Approved: Story = { args: { status: "approved" } };
export const Exported: Story = { args: { status: "exported" } };
export const Failed: Story = { args: { status: "failed" } };
