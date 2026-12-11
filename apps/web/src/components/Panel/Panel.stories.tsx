import type { Meta, StoryObj } from "@storybook/react-vite";

import { Button } from "../Button/Button";
import { icons } from "../icons";
import { Panel } from "./Panel";

const meta = {
  title: "Layout/Panel",
  component: Panel,
  args: {
    title: "Course frame",
    description: "Audience, outcomes and prerequisites",
    children: <p>Squads of four in their first ranked season who survive the early game but lose players at the zone edge.</p>,
  },
  decorators: [
    (Story) => (
      <div className="catalogue-wide">
        <Story />
      </div>
    ),
  ],
} satisfies Meta<typeof Panel>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Default: Story = {};

/** The "Next step" band: the route rule marks the one thing to do now. */
export const NextStep: Story = {
  args: {
    tone: "next",
    title: "Next step",
    description: undefined,
    children: <p>Ananya Rao asked for changes on 11 Dec. Fix the two high-severity checks, then the course goes back for review.</p>,
    actions: (
      <Button variant="primary" icon={icons.review}>
        See requested changes
      </Button>
    ),
  },
};

/** Flush: lists and tables draw their own rows to the edges. */
export const Flush: Story = {
  args: {
    tone: "flush",
    title: "Modules",
    description: undefined,
    children: (
      <ul className="catalogue-stack" style={{ padding: "var(--onebe-space-12) var(--onebe-space-20)", margin: 0 }}>
        <li>1 Reading the zone</li>
        <li>2 Early rotations</li>
      </ul>
    ),
  },
};
