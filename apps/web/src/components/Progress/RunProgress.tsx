import { useEffect, useId, useRef, useState, type ReactNode } from "react";

import { Alert } from "../Alert/Alert";
import { Button } from "../Button/Button";
import { icons } from "../icons";
import { Icon } from "../internal/Icon";
import { cx } from "../internal/cx";
import "../internal/utilities.css";
import { formatElapsed } from "./formatElapsed";
import "./RunProgress.css";

/** Step statuses, exactly as `Run.steps[].status` in contracts/openapi.yaml. */
export type RunStepStatus = "pending" | "running" | "succeeded" | "failed" | "skipped";

export interface RunStep {
  /** `Run.steps[].key`. */
  key: string;
  /** What the step does, in people's words, for example "Write lessons". */
  label: string;
  status: RunStepStatus;
  /** Seconds spent on the step so far. */
  elapsedSeconds?: number;
  /** `Run.steps[].error`: the plain reason a step failed. */
  error?: string;
}

const STATUS = {
  pending: { word: "Waiting", icon: icons.stepPending },
  running: { word: "Running", icon: icons.stepRunning },
  succeeded: { word: "Done", icon: icons.success },
  failed: { word: "Failed", icon: icons.error },
  skipped: { word: "Skipped", icon: icons.stepSkipped },
} as const;

export interface RunProgressProps {
  /** Heading for the list, for example "Generation run". */
  title: string;
  steps: readonly RunStep[];
  /** Retries the failed and pending steps only. Shown when a step has failed. */
  onResume?: () => void;
  resumePending?: boolean;
  /**
   * Replaces the failure text. Use it when Resume is not offered (gap G3), so the text never
   * promises an action that is not there.
   */
  failureNote?: ReactNode;
}

/**
 * A generation run's steps with status icons and elapsed time. The route motif links completed
 * steps. Step changes are announced politely; a failure offers Resume (DESIGN_SYSTEM.md section 3).
 */
export function RunProgress({ title, steps, onResume, resumePending = false, failureNote }: RunProgressProps) {
  const titleId = useId();
  const announcement = useStepAnnouncement(steps);
  const failed = steps.find((step) => step.status === "failed");
  const done = steps.filter((step) => step.status === "succeeded" || step.status === "skipped").length;

  return (
    <section className="onebe-run" aria-labelledby={titleId}>
      <header className="onebe-run__header">
        <h2 id={titleId} className="onebe-run__title">
          {title}
        </h2>
        <p className="onebe-run__count">
          {done} of {steps.length} steps done
        </p>
      </header>
      <ol className="onebe-run__steps">
        {steps.map((step, index) => {
          const next = steps[index + 1];
          const linked = step.status === "succeeded" && next !== undefined && next.status !== "pending";
          const { word, icon } = STATUS[step.status];
          return (
            <li
              key={step.key}
              className={cx("onebe-run__step", `onebe-run__step--${step.status}`, linked && "onebe-run__step--linked")}
              aria-current={step.status === "running" ? "step" : undefined}
            >
              <span className="onebe-run__marker">
                <Icon icon={icon} />
              </span>
              <div className="onebe-run__content">
                <p className="onebe-run__label">{step.label}</p>
                <p className="onebe-run__meta">
                  <span className="onebe-run__status">{word}</span>
                  {step.elapsedSeconds !== undefined && (
                    <span className="onebe-run__elapsed">
                      <Icon icon={icons.elapsed} size="sm" />
                      <span className="onebe-visually-hidden">Elapsed </span>
                      {formatElapsed(step.elapsedSeconds)}
                    </span>
                  )}
                </p>
                {step.status === "failed" && step.error && <p className="onebe-run__error">{step.error}</p>}
              </div>
            </li>
          );
        })}
      </ol>
      {failed && (
        <Alert
          tone="danger"
          title={`${failed.label} failed`}
          action={
            onResume && (
              <Button variant="primary" icon={icons.resume} pending={resumePending} pendingLabel="Resuming…" onClick={onResume}>
                Resume
              </Button>
            )
          }
        >
          {failureNote ?? "Completed steps are kept. Resume retries only the failed and waiting steps."}
        </Alert>
      )}
      <p className="onebe-visually-hidden" role="status" aria-live="polite">
        {announcement}
      </p>
    </section>
  );
}

/** "Write lessons: running." when a step changes status. Nothing is announced on first render. */
function useStepAnnouncement(steps: readonly RunStep[]): string {
  const previous = useRef<Map<string, RunStepStatus> | null>(null);
  const [message, setMessage] = useState("");

  useEffect(() => {
    const before = previous.current;
    previous.current = new Map(steps.map((step) => [step.key, step.status]));
    if (!before) return;
    const changed = steps.filter((step) => before.get(step.key) !== step.status);
    if (changed.length === 0) return;
    setMessage(changed.map((step) => `${step.label}: ${STATUS[step.status].word.toLowerCase()}.`).join(" "));
  }, [steps]);

  return message;
}
