import type { Meta, StoryObj } from "@storybook/react-vite";
import { expect, userEvent, within } from "storybook/test";

import { Breadcrumb } from "../Breadcrumb/Breadcrumb";
import { Button } from "../Button/Button";
import { EmptyState } from "../EmptyState/EmptyState";
import { icons } from "../icons";
import { StatusBadge } from "../StatusBadge/StatusBadge";
import { AppShell, type ShellPrimaryAction } from "./AppShell";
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
  { to: "/courses/c1/plan", label: "Plan", icon: icons.plan },
  { to: "/courses/c1/curriculum", label: "Curriculum", icon: icons.lesson, disabledReason: firstRun },
  { to: "/courses/c1/assessments", label: "Assessments", icon: icons.assessment, disabledReason: firstRun },
  { to: "/courses/c1/review", label: "QA and review", icon: icons.review, disabledReason: firstRun },
  { to: "/courses/c1/export", label: "Export", icon: icons.download },
  { to: "/courses/c1/history", label: "History", icon: icons.history },
];

/** New course as data, so the shell can collapse it to an icon button on phones. */
const newCourse: ShellPrimaryAction = { label: "New course", icon: icons.newCourse, to: "/courses/new" };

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
          <Button variant="primary" icon={icons.plan}>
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

const allRoles = {
  nav: everyRoleNav,
  account: { name: "Dev Admin", roles: ["Admin", "Domain Reviewer", "Course Designer"] },
};

/** Wide desktop with every role: the bar has room for the name and roles in full. */
export const Wide1440AllRoles: Story = { tags: ["vw-1440"], args: allRoles };

/** 768 px with every role: the roles truncate on one line and the bar stays 64 px tall. */
export const Tablet768AllRoles: Story = { tags: ["vw-768"], args: allRoles };

/** 768 px without a primary action (Domain Reviewer). */
export const Tablet768NoPrimary: Story = {
  tags: ["vw-768"],
  args: { ...allRoles, primaryAction: undefined, account: { name: "Dev Reviewer", roles: ["Domain Reviewer"] } },
};

/** 375 px with New course: it and Sign out become icon buttons with their words as name and tooltip. */
export const Phone375WithPrimary: Story = { tags: ["vw-375"], args: allRoles };

/** 320 px with New course: one row, no overflow; roles give way to the name. */
export const Phone320WithPrimary: Story = { tags: ["vw-320"], args: allRoles };

/** 320 px without a primary action. */
export const Phone320NoPrimary: Story = {
  tags: ["vw-320"],
  args: { ...allRoles, primaryAction: undefined, account: { name: "Dev Viewer", roles: ["Viewer"] } },
};

/** 320 px, Menu open: the drawer ends with the full name, every role and Sign out. */
export const Phone320MenuOpen: Story = {
  tags: ["vw-320"],
  args: allRoles,
  play: async ({ canvasElement }) => {
    const canvas = within(canvasElement);
    await userEvent.click(canvas.getByRole("button", { name: "Menu" }));
    await expect(within(document.body).getByRole("dialog", { name: "Menu" })).toBeVisible();
  },
};

/** 320 px while signing out: the icon-only Sign out shows a spinner and keeps focus. */
export const Phone320SignOutPending: Story = {
  tags: ["vw-320"],
  args: { ...allRoles, signOutPending: true },
};
