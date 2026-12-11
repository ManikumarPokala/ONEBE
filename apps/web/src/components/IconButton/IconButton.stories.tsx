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

/**
 * Collision handling: controls at the very edges of the viewport. Their tooltips line up with the
 * control's edge (or flip to the other side) instead of being clipped.
 */
export const TooltipsAtViewportEdges: Story = {
  parameters: { layout: "fullscreen" },
  render: () => (
    <div className="catalogue-edges">
      <IconButton icon={icons.home} label="Back to the course list" forceTooltip />
      <IconButton icon={icons.close} label="Dismiss notification" forceTooltip />
    </div>
  ),
};

/** A tooltip placed to the right flips to the left when the control is at the right edge. */
export const TooltipFlipsSideAtEdge: Story = {
  parameters: { layout: "fullscreen" },
  render: () => (
    <div className="catalogue-edges catalogue-edges--bottom">
      <IconButton icon={icons.versionHistory} label="Compare with previous" forceTooltip tooltipPlacement="right" />
      <IconButton icon={icons.delete} label="Delete lesson" forceTooltip tooltipPlacement="right" />
    </div>
  ),
};

/** Pending (for example Sign out in a narrow top bar): spinner, aria-busy, still focusable. */
export const Pending: Story = { args: { variant: "secondary", icon: icons.signOut, label: "Sign out", pending: true } };
export const PendingFocusVisible: Story = {
  tags: ["focus"],
  args: { variant: "secondary", icon: icons.signOut, label: "Sign out", pending: true },
};
