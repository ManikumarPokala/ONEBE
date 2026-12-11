import type { Meta, StoryObj } from "@storybook/react-vite";

import { gameName, NOW, reviewer, reviewQueue } from "../fixtures";
import { withFrame } from "../storyFrame";
import { S19ReviewList } from "./S19ReviewList";

const meta = {
  title: "Screens/S19 Review list",
  component: S19ReviewList,
  tags: ["screen"],
  decorators: [withFrame],
  parameters: { layout: "fullscreen", route: "/review", frame: { user: reviewer } },
  args: { state: "ready", queue: reviewQueue, gameName, now: NOW },
} satisfies Meta<typeof S19ReviewList>;

export default meta;
type Story = StoryObj<typeof meta>;

/** Domain Reviewer: courses waiting, oldest first; each opens S12. */
export const Default: Story = {};

/** Empty: "Nothing is waiting for review." No action needed. */
export const Empty: Story = { args: { queue: [] } };

/** Loading: skeleton rows. */
export const Loading: Story = { args: { state: "loading" } };

/** Error: Try again in the table. */
export const LoadError: Story = { args: { state: "error" } };
