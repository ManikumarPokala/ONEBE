import type { Meta, StoryObj } from "@storybook/react-vite";

import { S21NotFound } from "./S21NotFound";

const meta = {
  title: "Screens/S21 Not found",
  component: S21NotFound,
  tags: ["screen"],
  parameters: { layout: "fullscreen", route: "/courses/crs_unknown/lesons" },
} satisfies Meta<typeof S21NotFound>;

export default meta;
type Story = StoryObj<typeof meta>;

/** Signed in: Go to home leads to the dashboard (S02). */
export const SignedIn: Story = {};

/** Signed out: home is the sign-in page (S01). */
export const SignedOut: Story = { args: { signedIn: false } };
