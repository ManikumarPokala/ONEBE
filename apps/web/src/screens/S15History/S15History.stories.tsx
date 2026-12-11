import type { Meta, StoryObj } from "@storybook/react-vite";

import { course, courseAt, courseList, designer, gameName, NOW, runHistory, runRunning, viewer } from "../fixtures";
import { courseFrame, withFrame } from "../storyFrame";
import { S15History } from "./S15History";

const changes = { ...course, status: "changes_requested" as const };
/** The course frame is set per story: Storybook merges parameters, so a meta-level course could not be removed. */
const inCourse = { frame: { user: designer, course: courseFrame(changes, "history") } };

const meta = {
  title: "Screens/S15 History",
  component: S15History,
  tags: ["screen"],
  decorators: [withFrame],
  parameters: { layout: "fullscreen", route: `/courses/${course.id}/history` },
} satisfies Meta<typeof S15History>;

export default meta;
type Story = StoryObj<typeof meta>;

/** A course's runs, newest first: kind, status, duration, GPU-seconds and cost; each opens S05. */
export const CourseRuns: Story = { args: { scope: "course", state: "ready", course: changes, runs: runHistory }, parameters: inCourse };

/** A run in progress is listed too. */
export const WithRunningRun: Story = {
  args: { scope: "course", state: "ready", course: changes, runs: [{ ...runRunning, kind: "regeneration" as const, id: "01JRUN0000000000000000000R" }, ...runHistory] },
  parameters: { ...inCourse, frame: { ...inCourse.frame, activeRun: { to: `/courses/${course.id}/runs/01JRUN0000000000000000000R`, label: "Regenerating", progress: "Step 2 of 3" } } },
};

/** No runs yet (a draft whose plan has not been generated). */
export const CourseEmpty: Story = {
  args: { scope: "course", state: "ready", course: courseAt("draft"), runs: [] },
  parameters: { frame: { user: designer, course: courseFrame(courseAt("draft"), "history") } },
};

/** Loading: skeleton rows. */
export const CourseLoading: Story = { args: { scope: "course", state: "loading", course: changes, runs: [] }, parameters: inCourse };

/** Error: Try again, and back to the course. */
export const CourseLoadError: Story = { args: { scope: "course", state: "error", course: changes, runs: [] }, parameters: inCourse };

/** Global History until gap G1 closes: courses, each linking to its own history. */
export const AllCourses: Story = {
  args: { scope: "all", state: "ready", courses: courseList, gameName, now: NOW },
  parameters: { route: "/history", frame: { user: viewer } },
};

/** Global History with nothing generated yet. */
export const AllEmpty: Story = {
  args: { scope: "all", state: "ready", courses: [], gameName, now: NOW },
  parameters: { route: "/history", frame: { user: viewer } },
};

/** Global History loading. */
export const AllLoading: Story = {
  args: { scope: "all", state: "loading", courses: [], gameName, now: NOW },
  parameters: { route: "/history", frame: { user: viewer } },
};
