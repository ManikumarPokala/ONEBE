import type { Meta, StoryObj } from "@storybook/react-vite";

import { S23AccountNotAllowed } from "./S23AccountNotAllowed";

const meta = {
  title: "Screens/S23 Account not allowed",
  component: S23AccountNotAllowed,
  tags: ["screen"],
  parameters: { layout: "fullscreen", route: "/sign-in?error=not-allowed" },
  args: { email: "arjun.kapoor@mail.example" },
} satisfies Meta<typeof S23AccountNotAllowed>;

export default meta;
type Story = StoryObj<typeof meta>;

/** The masked address shows which account was used, and nothing about who is invited. */
export const Default: Story = {};
