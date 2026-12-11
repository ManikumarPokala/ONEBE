import type { Meta, StoryObj } from "@storybook/react-vite";

import { S22AccessDenied } from "./S22AccessDenied";

const meta = {
  title: "Screens/S22 Access denied",
  component: S22AccessDenied,
  tags: ["screen"],
  parameters: { layout: "fullscreen", route: "/settings/users" },
  args: { page: "Settings", roles: ["Course Designer"] },
} satisfies Meta<typeof S22AccessDenied>;

export default meta;
type Story = StoryObj<typeof meta>;

/** A Course Designer opens Settings, which is for Admins. */
export const Default: Story = {};
