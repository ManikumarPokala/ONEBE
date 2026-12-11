import type { Meta, StoryObj } from "@storybook/react-vite";

import { Button } from "../Button/Button";
import { icons } from "../icons";
import { SaveStatus } from "../SaveStatus/SaveStatus";
import { StatusBadge } from "../StatusBadge/StatusBadge";
import { PageHeader } from "./PageHeader";

const meta = {
  title: "Layout/Page header",
  component: PageHeader,
  parameters: { layout: "padded" },
  args: {
    breadcrumb: [{ label: "Courses", to: "/" }, { label: "Zone rotations for new squads" }],
    title: "Zone rotations for new squads",
    status: <StatusBadge status="in_review" />,
    meta: "BGMI · patch 3.6 · Intermediate · India",
    actions: (
      <Button variant="primary" icon={icons.review}>
        Start review
      </Button>
    ),
  },
} satisfies Meta<typeof PageHeader>;

export default meta;
type Story = StoryObj<typeof meta>;

/** A course page: breadcrumb, title with status, meta line and the primary action. */
export const CoursePage: Story = {};

/** An editor: the save state sits before the actions. */
export const WithSaveState: Story = {
  args: {
    breadcrumb: [{ label: "Courses", to: "/" }, { label: "Zone rotations for new squads", to: "/c" }, { label: "Curriculum" }],
    title: "Curriculum",
    status: undefined,
    meta: undefined,
    aside: <SaveStatus state="saved" />,
    actions: (
      <Button variant="secondary" icon={icons.regenerate}>
        Regenerate course
      </Button>
    ),
  },
};

/** A top-level page: no breadcrumb. */
export const TopLevel: Story = { args: { breadcrumb: undefined, title: "Courses", status: undefined, meta: "Every course your team is making.", actions: undefined } };
