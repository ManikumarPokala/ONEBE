import type { Meta, StoryObj } from "@storybook/react-vite";
import { expect, userEvent, within } from "storybook/test";

import { Breadcrumb } from "../Breadcrumb/Breadcrumb";
import { Button } from "../Button/Button";
import { EmptyState } from "../EmptyState/EmptyState";
import { icons } from "../icons";
import { StatusBadge } from "../StatusBadge/StatusBadge";
import { AppShell } from "./AppShell";
import type { NavItem } from "./navTypes";

const designerNav: NavItem[] = [
  { to: "/", label: "Courses", icon: icons.courses, end: true },
  { to: "/assets", label: "Assets", icon: icons.assets },
  { to: "/history", label: "History", icon: icons.history },
];

const everyRoleNav: NavItem[] = [
  { to: "/", label: "Courses", icon: icons.courses, end: true },
  { to: "/review", label: "Review", icon: icons.review },
  { to: "/assets", label: "Assets", icon: icons.assets },
  { to: "/history", label: "History", icon: icons.history },
  { to: "/settings/users", label: "Settings", icon: icons.settings },
];

const firstRun = "Available after the first generation run";

const courseSections: NavItem[] = [
  { to: "/courses/c1", label: "Overview", icon: icons.courses, end: true },
  { to: "/courses/c1/plan", label: "Plan", icon: icons.diagram },
  { to: "/courses/c1/curriculum", label: "Curriculum", icon: icons.lesson, disabledReason: firstRun },
  { to: "/courses/c1/assessments", label: "Assessments", icon: icons.assessment, disabledReason: firstRun },
  { to: "/courses/c1/review", label: "QA and review", icon: icons.review, disabledReason: firstRun },
  { to: "/courses/c1/export", label: "Export", icon: icons.download },
  { to: "/courses/c1/history", label: "History", icon: icons.history },
];

const newCourse = (
  <Button variant="primary" icon={icons.newCourse}>
    New course
  </Button>
);

/** The top bar already has the primary New course, so the empty state repeats it as secondary. */
const newCourseSecondary = (
  <Button variant="secondary" icon={icons.newCourse}>
    New course
  </Button>
);

const meta = {
  title: "Layout/App shell and navigation",
  component: AppShell,
  tags: ["overlay"],
  parameters: { layout: "fullscreen" },
  args: {
    nav: designerNav,
    account: { name: "Dev Designer", roles: ["Course Designer"] },
    primaryAction: newCourse,
    onSignOut: () => undefined,
    children: (
      <div className="catalogue-wide">
        <h1 className="onebe-text-heading-1">Courses</h1>
        <EmptyState
          illustration="courses"
          title="No courses yet"
          description="Create your first course. ONEBE plans it from seven inputs, and you review the plan before anything is generated."
          action={newCourseSecondary}
        />
      </div>
    ),
  },
} satisfies Meta<typeof AppShell>;

export default meta;
type Story = StoryObj<typeof meta>;

/** S02 for a Course Designer at desktop width. */
export const DesignerDesktop: Story = {};

/** A person with every role sees the union of the items (UI_UX_GUIDELINES §2.1). */
export const AllRoles: Story = {
  args: {
    nav: everyRoleNav,
    account: { name: "Dev Admin", roles: ["Admin", "Domain Reviewer", "Course Designer"] },
  },
};

/** Inside a course: course sections in workflow order; unavailable ones stay visible with a reason. */
export const CourseOpen: Story = {
  parameters: { route: "/courses/c1" },
  args: {
    courseNav: { title: "Rotations for new in-game leaders", sections: courseSections },
    children: (
      <div className="catalogue-wide">
        <Breadcrumb items={[{ label: "Courses", to: "/" }, { label: "Rotations for new in-game leaders" }]} />
        <h1 className="onebe-text-heading-1">Rotations for new in-game leaders</h1>
        <div className="catalogue-row">
          <StatusBadge status="draft" />
          <span className="catalogue-caption">BGMI, patch 3.4</span>
        </div>
        <p>The plan is ready. Review the inferred duration, modules and formats before full generation starts.</p>
        <div className="catalogue-row">
          <Button variant="primary" icon={icons.diagram}>
            Review plan
          </Button>
        </div>
      </div>
    ),
  },
};

/** Keyboard users get a skip link first: it appears on focus. */
export const SkipLinkFocusVisible: Story = { tags: ["focus"] };

/** Tablet (768 to 1023 px): the side navigation moves behind the Menu button. */
export const Tablet: Story = { tags: ["tablet"] };

/** The Menu drawer: the same labelled navigation, modal, Esc closes it. */
export const TabletMenuOpen: Story = {
  tags: ["tablet"],
  args: { courseNav: { title: "Rotations for new in-game leaders", sections: courseSections } },
  parameters: { route: "/courses/c1" },
  play: async ({ canvasElement }) => {
    const canvas = within(canvasElement);
    await userEvent.click(canvas.getByRole("button", { name: "Menu" }));
    await expect(within(document.body).getByRole("dialog", { name: "Menu" })).toBeVisible();
  },
};
