import type { Meta, StoryObj } from "@storybook/react-vite";

import {
  course,
  courseAt,
  designer,
  runCancelled,
  runFailed,
  runFullDone,
  runPlanDone,
  runRunning,
  stepSeconds,
  viewer,
} from "../fixtures";
import { courseFrame, withFrame } from "../storyFrame";
import { S05GenerationMonitor } from "./S05GenerationMonitor";

const title = course.frame?.title ?? "";
const generating = courseFrame(courseAt("generating"), "run");
const activeRun = { to: `/courses/${course.id}/runs/${runRunning.id}`, label: "Generating", progress: "Step 5 of 9" };

const meta = {
  title: "Screens/S05 Generation monitor",
  component: S05GenerationMonitor,
  tags: ["screen"],
  decorators: [withFrame],
  parameters: { layout: "fullscreen", route: `/courses/${course.id}/runs/${runRunning.id}`, frame: { course: generating } },
  args: { user: designer, state: "ready", run: runRunning, runNumber: 2, courseTitle: title, stepSeconds },
} satisfies Meta<typeof S05GenerationMonitor>;

export default meta;
type Story = StoryObj<typeof meta>;

/** Running: completed steps joined by the route line, the current step marked, telemetry beside. */
export const Running: Story = { parameters: { frame: { course: generating, activeRun } } };

/** Planning run finished: Review plan goes to S04. */
export const PlanReady: Story = {
  args: { run: runPlanDone, runNumber: 1 },
  parameters: { frame: { course: courseFrame(courseAt("draft"), "run") } },
};

/** Full run finished: Open course goes to S06. */
export const FullRunDone: Story = {
  args: { run: runFullDone },
  parameters: { frame: { course: courseFrame(courseAt("in_review"), "run") } },
};

/**
 * Failed, interim for gap G3: no Resume yet. The failed step is open with its plain reason, completed
 * steps stay ticked, and the text says what was kept and who can restart it. Never a dead end.
 */
export const FailedWithoutResume: Story = {
  args: { run: runFailed },
  parameters: { frame: { course: courseFrame(courseAt("failed"), "run") } },
};

/** Cancelled: a neutral alert and the way back to the course. */
export const Cancelled: Story = {
  args: { run: runCancelled },
  parameters: { frame: { course: courseFrame(courseAt("failed"), "run") } },
};

/** Loading: skeleton steps. */
export const Loading: Story = { args: { state: "loading" }, parameters: { frame: { course: generating, activeRun } } };

/** Error loading: the run keeps going; Try again. */
export const LoadError: Story = { args: { state: "error" } };

/** Viewer watching a run: same progress, nothing to act on. */
export const ViewerRunning: Story = { args: { user: viewer }, parameters: { frame: { course: generating, activeRun } } };
