import type { Meta, StoryObj } from "@storybook/react-vite";

import { course, COURSE_ID, designer } from "../fixtures";
import { withFrame } from "../storyFrame";
import { S20FullPage, S20InPlace } from "./S20ErrorRecovery";

const meta = {
  title: "Screens/S20 Error and recovery",
  component: S20InPlace,
  tags: ["screen"],
  parameters: { layout: "fullscreen" },
  args: {
    breadcrumb: [{ label: "Courses", to: "/" }, { label: "Zone rotations for new squads", to: `/courses/${COURSE_ID}` }, { label: "Curriculum" }],
    title: "Curriculum",
    message: "We couldn't load the curriculum.",
    parent: { to: `/courses/${COURSE_ID}`, label: "Back to the course" },
  },
} satisfies Meta<typeof S20InPlace>;

export default meta;
type Story = StoryObj<typeof meta>;

/** In place: the shell, header and course navigation stay; the failed region offers Try again and its parent. */
export const InPlace: Story = {
  decorators: [withFrame],
  parameters: {
    route: `/courses/${COURSE_ID}/curriculum`,
    frame: {
      user: designer,
      course: { id: COURSE_ID, title: course.frame?.title ?? "", status: "in_review", hasContent: true, hasMedia: true, section: "curriculum" },
    },
  },
};

/** Full page (`/error`): before the shell can load. A reference, never a stack trace. */
export const FullPage: StoryObj<typeof S20FullPage> = {
  parameters: { route: "/error" },
  render: () => <S20FullPage reference="ERR-7Q4K-2291" />,
};
