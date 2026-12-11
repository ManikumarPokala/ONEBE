import type { Meta, StoryObj } from "@storybook/react-vite";

import { Button } from "../Button/Button";
import { icons } from "../icons";
import { Alert } from "./Alert";

const meta = {
  title: "Feedback/Alert",
  component: Alert,
  args: { tone: "info", children: "You're viewing this course read-only. Only Course Designers can edit it." },
  decorators: [
    (Story) => (
      <div className="catalogue-wide">
        <Story />
      </div>
    ),
  ],
} satisfies Meta<typeof Alert>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Info: Story = {};
export const Success: Story = { args: { tone: "success", children: "Export ready. The ZIP holds 6 lessons, 2 decks and 6 videos." } };
export const Warning: Story = {
  args: {
    tone: "warning",
    title: "Game patch changed",
    children: "This course was generated for patch 3.4. The game pack is now on 3.5. Check map and weapon references.",
  },
};
export const Danger: Story = {
  args: {
    tone: "danger",
    announce: true,
    children: "Sign-in failed: the service is unavailable. Try again in a moment.",
  },
};
export const WithAction: Story = {
  args: {
    tone: "danger",
    title: "We couldn't load this course",
    children: "The server did not respond. Your changes are kept.",
    action: (
      <Button variant="secondary" icon={icons.regenerate}>
        Try again
      </Button>
    ),
  },
};
export const ActionFocusVisible: Story = {
  tags: ["focus"],
  args: {
    tone: "warning",
    children: "Export unlocks after a Domain Reviewer approves this course.",
    action: <Button variant="quiet">Open QA and review</Button>,
  },
};
