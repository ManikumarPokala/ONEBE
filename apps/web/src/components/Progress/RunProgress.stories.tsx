import type { Meta, StoryObj } from "@storybook/react-vite";
import { useEffect, useState } from "react";

import { RunProgress, type RunStep } from "./RunProgress";

const labels: [string, string][] = [
  ["research", "Research sources"],
  ["instructional_design", "Design the learning path"],
  ["curriculum", "Write the curriculum"],
  ["content", "Write lessons"],
  ["assessment", "Write assessments"],
  ["qa", "Check quality"],
];

function steps(statuses: RunStep["status"][], elapsed: (number | undefined)[] = []): RunStep[] {
  return labels.map(([key, label], index) => ({
    key,
    label,
    status: statuses[index] ?? "pending",
    elapsedSeconds: elapsed[index],
  }));
}

const meta = {
  title: "Feedback/Progress (generation run)",
  component: RunProgress,
  args: {
    title: "Generation run",
    steps: steps(["succeeded", "succeeded", "running"], [48, 75, 132]),
  },
} satisfies Meta<typeof RunProgress>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Running: Story = {};
export const Queued: Story = { args: { title: "Planning run", steps: steps([]) } };
export const Succeeded: Story = {
  args: {
    steps: steps(
      ["succeeded", "succeeded", "succeeded", "succeeded", "succeeded", "succeeded"],
      [48, 75, 160, 742, 205, 64],
    ),
  },
};
export const FailedWithResume: Story = {
  args: {
    steps: steps(["succeeded", "succeeded", "succeeded", "failed", "pending", "pending"], [48, 75, 160, 311]).map(
      (step) =>
        step.status === "failed"
          ? { ...step, error: "The model server did not answer within 5 minutes. Lessons 1 to 4 are saved." }
          : step,
    ),
    onResume: () => undefined,
  },
};
export const ResumeFocusVisible: Story = { ...FailedWithResume, tags: ["focus"] };
export const ResumePending: Story = {
  args: { ...FailedWithResume.args, resumePending: true },
};
export const WithSkippedStep: Story = {
  args: {
    steps: steps(["succeeded", "skipped", "succeeded", "running"], [52, 0, 140, 30]),
  },
};

function Live() {
  const [count, setCount] = useState(1);
  useEffect(() => {
    if (count >= labels.length) return;
    const timer = window.setTimeout(() => {
      setCount((value) => value + 1);
    }, 2000);
    return () => {
      window.clearTimeout(timer);
    };
  }, [count]);
  const statuses = labels.map((_, index) => (index < count - 1 ? "succeeded" : index === count - 1 ? "running" : "pending"));
  return <RunProgress title="Generation run" steps={steps(statuses)} />;
}

/** Try it with a screen reader: each step change is announced politely. Not screenshotted. */
export const LiveUpdates: Story = { tags: ["no-visual"], render: () => <Live /> };
