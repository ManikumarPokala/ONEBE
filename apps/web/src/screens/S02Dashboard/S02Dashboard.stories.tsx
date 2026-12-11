import type { Meta, StoryObj } from "@storybook/react-vite";

import { admin, courseList, designer, gamePacks, NOW, reviewer, viewer } from "../fixtures";
import { withFrame } from "../storyFrame";
import { S02Dashboard } from "./S02Dashboard";

const progress = { [courseList[1]?.id ?? ""]: "Step 5 of 9: Write lessons" };
const activeRun = { to: `/courses/${courseList[1]?.id ?? ""}/runs/latest`, label: "Generating", progress: "Step 5 of 9" };

const meta = {
  title: "Screens/S02 Dashboard",
  component: S02Dashboard,
  tags: ["screen"],
  decorators: [withFrame],
  parameters: { layout: "fullscreen", route: "/" },
  args: { user: designer, state: "ready", courses: courseList, gamePacks, progress, now: NOW, hasMore: true },
} satisfies Meta<typeof S02Dashboard>;

export default meta;
type Story = StoryObj<typeof meta>;

/** Course Designer: their changes requested, running, draft and failed courses need them; one action each. */
export const Designer: Story = { parameters: { frame: { activeRun } } };

/** Domain Reviewer: courses in review need them. No New course in the top bar. */
export const Reviewer: Story = { args: { user: reviewer } };

/** Admin: no course actions, so no attention list; Settings appears in the navigation. */
export const Admin: Story = { args: { user: admin } };

/** Viewer: the list only. */
export const Viewer: Story = { args: { user: viewer } };

/** Loading: skeletons in the shape of the attention list and the table. */
export const Loading: Story = { args: { state: "loading" } };

/** Empty, for a Course Designer: the illustration and New course. */
export const EmptyDesigner: Story = { args: { courses: [] } };

/** Empty, for every other role: who creates courses, and no action. */
export const EmptyOtherRoles: Story = { args: { user: viewer, courses: [] } };

/** Filtered to nothing: Clear filters. */
export const FilteredToNothing: Story = {
  args: { filters: { status: "exported", game: "free-fire", query: "" } },
};

/** Error: what failed and Try again. The shell keeps working. */
export const LoadError: Story = { args: { state: "error" } };

/** Tablet: navigation behind Menu, filters on their own row. */
export const DesignerTablet: Story = { tags: ["tablet"], parameters: { frame: { activeRun } } };
