import { Alert, Button, icons, KeyValueList, LinkButton, PageHeader, Panel, RunProgress, Skeleton } from "../../components";
import { AGENT_LABELS, formatClock, formatCount, formatDayTime, formatDuration, formatUsd, RUN_KIND_LABELS } from "../format";
import { LoadError, Loading } from "../shared/parts";
import type { LoadState, Run, User } from "../types";
import "../screens.css";
import "./S05GenerationMonitor.css";

export interface S05GenerationMonitorProps {
  user: User;
  state: LoadState;
  run: Run;
  /** The run's number in the course history, as people refer to it ("Run 3"). */
  runNumber: number;
  courseTitle: string;
  /** Seconds per step. UI only: `Run.steps[]` has no timing yet (SCREENS.md, open questions). */
  stepSeconds?: Readonly<Record<string, number>>;
  onResume?: () => void;
  resumePending?: boolean;
  resumeError?: string;
  onRetry?: () => void;
}

/**
 * S05 Generation monitor (WIREFRAMES §2): each step's status and time, and the run's telemetry
 * (`getRun`). People can leave at any time; the run continues and the top bar shows it.
 */
export function S05GenerationMonitor({
  user,
  state,
  run,
  runNumber,
  courseTitle,
  stepSeconds,
  onResume,
  resumePending = false,
  resumeError,
  onRetry,
}: S05GenerationMonitorProps) {
  const base = `/courses/${run.course_id}`;
  const designer = user.roles.includes("designer");
  const t = run.telemetry ?? {};
  const kind = RUN_KIND_LABELS[run.kind];
  const failedStep = run.steps.find((step) => step.status === "failed");
  const done = run.steps.filter((step) => step.status === "succeeded").length;

  const statusWords: Record<Run["status"], string> = {
    queued: "Queued",
    running: `Running · ${formatDuration(t.wall_seconds ?? 0)} elapsed`,
    succeeded: `Finished in ${formatDuration(t.wall_seconds ?? 0)}`,
    failed: `Stopped after ${formatDuration(t.wall_seconds ?? 0)}`,
    cancelled: "Cancelled",
  };

  const header = (
    <PageHeader
      breadcrumb={[{ label: "Courses", to: "/" }, { label: courseTitle, to: base }, { label: `Run ${String(runNumber)}` }]}
      title={run.kind === "plan" ? "Planning run" : kind}
      meta={`Run ${String(runNumber)} · started ${formatDayTime(run.created_at)}`}
      aside={state === "ready" ? <span className={`monitor-status monitor-status--${run.status}`}>{statusWords[run.status]}</span> : undefined}
    />
  );

  if (state === "error") {
    return (
      <div className="screen">
        {header}
        <LoadError title="We couldn't load this run." parent={{ to: base, label: "Back to the course" }} onRetry={onRetry}>
          The run itself is not affected: it keeps going on the server. Try again to see its progress.
        </LoadError>
      </div>
    );
  }

  if (state === "loading") {
    return (
      <div className="screen">
        {header}
        <Loading label="Loading the run" className="screen-columns">
          <div className="screen-stack">
            {Array.from({ length: 6 }, (_, n) => (
              <div key={n} className="monitor-skeleton-step">
                <Skeleton shape="circle" />
                <Skeleton shape="text" width={`${String(30 + ((n * 13) % 30))}%`} />
              </div>
            ))}
          </div>
          <Skeleton shape="block" height="calc(var(--onebe-space-80) + var(--onebe-space-80) + var(--onebe-space-80))" />
        </Loading>
      </div>
    );
  }

  return (
    <div className="screen">
      {header}

      {run.status === "succeeded" && (
        <Alert
          tone="success"
          title={run.kind === "plan" ? "The plan is ready" : "The course is generated"}
          action={
            run.kind === "plan" ? (
              <LinkButton to={`${base}/plan`} variant="primary" icon={icons.plan}>
                Review plan
              </LinkButton>
            ) : (
              <LinkButton to={base} variant="primary" icon={icons.overview}>
                Open course
              </LinkButton>
            )
          }
        >
          {run.kind === "plan"
            ? "Check the duration, modules, formats and assessments ONEBE inferred, then start full generation."
            : "Every lesson, assessment and the QA report are ready. Open the course to read and edit them."}
        </Alert>
      )}

      {run.status === "cancelled" && (
        <Alert
          tone="info"
          title="This run was cancelled"
          action={
            <LinkButton to={base} variant="secondary">
              Back to the course
            </LinkButton>
          }
        >
          {done} completed {done === 1 ? "step is" : "steps are"} kept. Nothing after the cancelled step was changed.
        </Alert>
      )}

      <div className="screen-columns">
        <div className="screen-stack screen-stack--loose">
          <RunProgress
            title={run.kind === "plan" ? "Planning steps" : "Generation steps"}
            steps={run.steps.map((step) => ({
              key: step.key,
              label: step.attempts > 1 ? `${AGENT_LABELS[step.agent]} (${String(step.attempts)} attempts)` : AGENT_LABELS[step.agent],
              status: step.status,
              elapsedSeconds: step.status === "pending" || step.status === "skipped" ? undefined : stepSeconds?.[step.key],
              error: step.error,
            }))}
            failureNote={
              failedStep && (
                <>
                  The {done} completed {done === 1 ? "step" : "steps"} and everything they made are kept.{" "}
                  {designer
                    ? onResume
                      ? "Resume to continue from the failed step without re-running completed work."
                      : "Resuming a failed run isn't available yet, so ask an Admin to restart it from the failed step."
                    : "The Course Designer has been told."}
                </>
              )
            }
          />
          {run.status === "running" && (
            <p className="screen-small screen-muted monitor-leave">
              You can leave this page. The run continues, and the top bar shows its progress.
            </p>
          )}
          {failedStep && (
            <>
              {resumeError && (
                <Alert tone="danger" announce>
                  Couldn&apos;t resume run: {resumeError}
                </Alert>
              )}
              <div className="screen-actions">
                {onResume && (
                  <Button
                    variant="primary"
                    icon={icons.resume}
                    pending={resumePending}
                    pendingLabel="Resuming…"
                    onClick={onResume}
                  >
                    Resume from failed step
                  </Button>
                )}
                <LinkButton to={base} variant="secondary" icon={icons.overview}>
                  Back to the course
                </LinkButton>
              </div>
            </>
          )}
        </div>
        <Panel title="This run" description="Logged for every run (cost and latency)">
          <KeyValueList
            items={[
              { id: "in", term: "Tokens in", value: formatCount(t.tokens_in ?? 0), numeric: true },
              { id: "out", term: "Tokens out", value: formatCount(t.tokens_out ?? 0), numeric: true },
              { id: "gpu", term: "GPU-seconds", value: formatCount(Math.round(t.gpu_seconds ?? 0)), numeric: true },
              { id: "render", term: "Render time", value: formatClock(t.render_seconds ?? 0), numeric: true },
              { id: "wall", term: "Elapsed", value: formatDuration(t.wall_seconds ?? 0), numeric: true },
              { id: "cost", term: "Estimated cost", value: formatUsd(t.estimated_cost_usd ?? 0), numeric: true },
            ]}
          />
        </Panel>
      </div>
    </div>
  );
}
