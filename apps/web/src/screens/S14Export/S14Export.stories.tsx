import type { Meta, StoryObj } from "@storybook/react-vite";

import { course, designer, reviewer, viewer } from "../fixtures";
import { courseFrame, withFrame } from "../storyFrame";
import type { Course, ExportJob } from "../types";
import { S14Export } from "./S14Export";

const approved: Course = { ...course, status: "approved" };
const exported: Course = { ...course, status: "exported" };
const job: ExportJob = { id: "01JEXP0000000000000000000A", course_id: course.id, status: "running" };
const ready: ExportJob = {
  ...job,
  status: "succeeded",
  download_url: "https://downloads.onebe.example/exports/zone-rotations-for-new-squads.zip",
  expires_at: "2026-12-18T05:00:00Z",
};
const frame = (c: Course) => ({ course: courseFrame(c, "export") });

const meta = {
  title: "Screens/S14 Export",
  component: S14Export,
  tags: ["screen"],
  decorators: [withFrame],
  parameters: { layout: "fullscreen", route: `/courses/${course.id}/export`, frame: frame(approved) },
  args: { user: designer, state: "ready", course: approved },
} satisfies Meta<typeof S14Export>;

export default meta;
type Story = StoryObj<typeof meta>;

/** Not approved yet: export unlocks after a Domain Reviewer approves, with a link to QA and review. */
export const NotApproved: Story = { args: { course }, parameters: { frame: frame(course) } };

/** Approved, Course Designer: the package contents and Start export. */
export const ApprovedDesigner: Story = {};

/** Starting: the request is in flight. */
export const Starting: Story = { args: { starting: true } };

/** Running: progress announced politely; leaving the page is safe. */
export const Running: Story = { args: { job } };

/** Ready: Download ZIP, and the date the link expires. */
export const Ready: Story = {
  args: { job: ready, course: exported },
  parameters: { frame: { ...frame(exported), toasts: [{ message: "Export ready", tone: "success" }] } },
};

/** Failed: the reason and Start export again. */
export const Failed: Story = { args: { job: { ...job, status: "failed" } } };

/** Viewer, exported course: Download ZIP only (BLOCKERS Q-6 default). */
export const ViewerExported: Story = { args: { user: viewer, course: exported, job: ready }, parameters: { frame: frame(exported) } };

/** Domain Reviewer, approved, no export yet: says who starts it. */
export const ReviewerBeforeExport: Story = { args: { user: reviewer } };

/** Loading. */
export const Loading: Story = { args: { state: "loading" } };

/** Error: Try again, and back to the course. */
export const LoadError: Story = { args: { state: "error" } };

