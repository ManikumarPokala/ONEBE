import type { Meta, StoryObj } from "@storybook/react-vite";

import { icons } from "../icons";
import { Button } from "./Button";

/**
 * Tags used by the catalogue tests (apps/web/catalogue): `hover` hovers the first control before
 * the screenshot, `focus` gives it keyboard focus, `overlay` captures the whole viewport.
 */
const meta = {
  title: "Actions/Button",
  component: Button,
  args: { children: "Start generation", variant: "primary" },
} satisfies Meta<typeof Button>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Primary: Story = { args: { icon: icons.generate } };
export const Secondary: Story = { args: { variant: "secondary", children: "View inputs" } };
export const Danger: Story = { args: { variant: "danger", icon: icons.delete, children: "Delete item" } };
export const Quiet: Story = { args: { variant: "quiet", children: "Cancel" } };

export const AllVariants: Story = {
  render: () => (
    <div className="catalogue-row">
      <Button variant="primary" icon={icons.generate}>
        Start generation
      </Button>
      <Button variant="secondary" icon={icons.download}>
        Download ZIP
      </Button>
      <Button variant="danger" icon={icons.delete}>
        Delete item
      </Button>
      <Button variant="quiet">Cancel</Button>
    </div>
  ),
};

export const PrimaryHover: Story = { tags: ["hover"], args: { icon: icons.generate } };
export const SecondaryHover: Story = { tags: ["hover"], args: { variant: "secondary", children: "View inputs" } };
export const FocusVisible: Story = { tags: ["focus"], args: { icon: icons.generate } };

export const Disabled: Story = {
  render: () => (
    <div className="catalogue-row">
      <Button variant="primary" disabled>
        Start export
      </Button>
      <Button variant="secondary" disabled>
        View inputs
      </Button>
      <Button variant="danger" disabled>
        Delete item
      </Button>
      <Button variant="quiet" disabled>
        Cancel
      </Button>
    </div>
  ),
};

export const Pending: Story = {
  render: () => (
    <div className="catalogue-row">
      <Button variant="primary" icon={icons.signIn} pending pendingLabel="Signing in…">
        Sign in
      </Button>
      <Button variant="secondary" icon={icons.signOut} pending>
        Sign out
      </Button>
    </div>
  ),
};
