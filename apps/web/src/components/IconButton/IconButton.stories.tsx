import type { Meta, StoryObj } from "@storybook/react-vite";

import { icons } from "../icons";
import { IconButton } from "./IconButton";

const meta = {
  title: "Actions/Icon button",
  component: IconButton,
  args: { icon: icons.edit, label: "Edit lesson" },
  parameters: { layout: "centered" },
} satisfies Meta<typeof IconButton>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Quiet: Story = {};
export const Secondary: Story = { args: { variant: "secondary", icon: icons.download, label: "Download handout" } };
export const HoverShowsTooltip: Story = { tags: ["hover"] };
export const FocusShowsTooltip: Story = { tags: ["focus"] };
export const TooltipAbove: Story = { args: { forceTooltip: true, tooltipPlacement: "top", icon: icons.delete, label: "Delete item" } };
export const Disabled: Story = { args: { disabled: true, icon: icons.regenerate, label: "Regenerate lesson" } };

export const Toolbar: Story = {
  render: () => (
    <div className="catalogue-row" role="toolbar" aria-label="Lesson actions">
      <IconButton icon={icons.edit} label="Edit lesson" />
      <IconButton icon={icons.regenerate} label="Regenerate lesson" />
      <IconButton icon={icons.versionHistory} label="Compare with previous" />
      <IconButton icon={icons.delete} label="Delete lesson" />
    </div>
  ),
};
