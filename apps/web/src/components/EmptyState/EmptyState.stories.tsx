import type { Meta, StoryObj } from "@storybook/react-vite";

import { Button } from "../Button/Button";
import { icons } from "../icons";
import { EmptyState } from "./EmptyState";
import { ILLUSTRATIONS, type IllustrationName } from "./illustrationMap";

const meta = {
  title: "Feedback/Empty state",
  component: EmptyState,
  args: {
    illustration: "courses",
    title: "No courses yet",
    description:
      "Create your first course. ONEBE plans it from seven inputs, and you review the plan before anything is generated.",
    action: (
      <Button variant="primary" icon={icons.newCourse}>
        New course
      </Button>
    ),
  },
} satisfies Meta<typeof EmptyState>;

export default meta;
type Story = StoryObj<typeof meta>;

/** S02 for a Course Designer (UI_UX_GUIDELINES §5). */
export const CoursesDesigner: Story = {};

/** S02 for other roles: there is no action they can take, so the sentence says who can. */
export const CoursesOtherRoles: Story = {
  args: {
    action: undefined,
    title: "No courses to show yet",
    description: "Course Designers create courses, and they appear here.",
  },
};

export const ReviewListClear: Story = {
  args: {
    illustration: "review",
    title: "Nothing to review",
    description: "Courses appear here when a Course Designer sends them for review.",
    action: (
      <Button variant="secondary" icon={icons.courses}>
        Go to courses
      </Button>
    ),
  },
};

export const NoAssets: Story = {
  args: {
    illustration: "assets",
    title: "No assets yet",
    description: "Diagrams, slides and videos appear here after a course's first generation run.",
    action: (
      <Button variant="secondary" icon={icons.courses}>
        Go to courses
      </Button>
    ),
  },
};

export const NoRuns: Story = {
  args: {
    illustration: "history",
    title: "No runs yet",
    description: "Each planning, generation and regeneration run is listed here with its time and cost.",
    action: (
      <Button variant="primary" icon={icons.generate}>
        Start generation
      </Button>
    ),
  },
};

export const NoMatches: Story = {
  args: {
    illustration: "results",
    title: "No courses match",
    description: "Try a shorter search, or clear the filters to see every course.",
    action: <Button variant="secondary">Clear filters</Button>,
  },
};

const names = Object.keys(ILLUSTRATIONS) as IllustrationName[];

/** Every empty-state illustration (E15-S05), drawn from tokens on the brand board. */
export const Illustrations: Story = {
  render: () => (
    <ul className="catalogue-illustrations" aria-label="Illustrations">
      {names.map((name) => {
        const Illustration = ILLUSTRATIONS[name];
        return (
          <li key={name}>
            <Illustration />
            <code>{name}</code>
          </li>
        );
      })}
    </ul>
  ),
};
