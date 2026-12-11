import type { Meta, StoryObj } from "@storybook/react-vite";

import { Breadcrumb } from "./Breadcrumb";

const meta = {
  title: "Navigation/Breadcrumb",
  component: Breadcrumb,
  args: {
    items: [
      { label: "Courses", to: "/" },
      { label: "Rotations for new in-game leaders", to: "/courses/c1" },
      { label: "Curriculum" },
    ],
  },
} satisfies Meta<typeof Breadcrumb>;

export default meta;
type Story = StoryObj<typeof meta>;

export const CourseSection: Story = {};
export const LessonEditor: Story = {
  args: {
    items: [
      { label: "Courses", to: "/" },
      { label: "Rotations for new in-game leaders", to: "/courses/c1" },
      { label: "Curriculum", to: "/courses/c1/curriculum" },
      { label: "Lesson 3: Reading the first circle" },
    ],
  },
};
export const LinkHover: Story = { tags: ["hover"] };
export const LinkFocusVisible: Story = { tags: ["focus"] };
