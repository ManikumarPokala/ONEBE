import type { Meta, StoryObj } from "@storybook/react-vite";

import { SaveStatus } from "./SaveStatus";

const meta = {
  title: "Feedback/Save status",
  component: SaveStatus,
  args: { state: "saved" },
} satisfies Meta<typeof SaveStatus>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Saving: Story = { args: { state: "saving" } };
export const Saved: Story = {};
/** Plan review: "edited by you" mirrors `edited_by_designer`. */
export const SavedWithDetail: Story = { args: { detail: "edited by you" } };
/** The edit stays in the editor; Retry sends it again. */
export const CouldNotSave: Story = { args: { state: "error", onRetry: () => undefined } };
