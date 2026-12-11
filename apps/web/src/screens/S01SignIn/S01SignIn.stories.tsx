import type { Meta, StoryObj } from "@storybook/react-vite";

import { S01SignIn } from "./S01SignIn";

const meta = {
  title: "Screens/S01 Sign-in",
  component: S01SignIn,
  tags: ["screen"],
  parameters: { layout: "fullscreen", route: "/sign-in" },
} satisfies Meta<typeof S01SignIn>;

export default meta;
type Story = StoryObj<typeof meta>;

/** Signed out. Success returns to the route that was asked for, or S02 (no screen of its own). */
export const Default: Story = {};

/** Loading: the Google round trip is under way; the button keeps its place and says so. */
export const SigningIn: Story = { args: { state: "pending" } };

/** Error: an inline alert above the button, which stays. */
export const SignInError: Story = { args: { state: "error" } };

/** Local and test builds: the development sign-in, visibly marked as a tool (ADR 0008). */
export const DevelopmentBuild: Story = { args: { devSignIn: { role: "designer" } } };

/** Tablet: the board becomes a short band above the form. */
export const Tablet: Story = { tags: ["tablet"] };
