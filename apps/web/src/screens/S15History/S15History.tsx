import type { ReactNode } from "react";
import { Link } from "react-router";

import {
  EmptyState,
  Icon,
  icons,
  LinkButton,
  PageHeader,
  StatusBadge,
  Table,
  type TableColumn,
} from "../../components";
import type { CourseListItem } from "../fixtures";
import { formatAgo, formatCount, formatDayTime, formatDuration, formatUsd, gameLine, RUN_KIND_LABELS } from "../format";
import { LoadError } from "../shared/parts";
import type { Course, LoadState, Run } from "../types";
import "../../components/internal/utilities.css";
import "../screens.css";
import "./S15History.css";

interface CourseHistory {
  scope: "course";
  course: Course;
  /** `listRuns`, newest first. */
  runs: readonly Run[];
  /** Optional follow-up panels rendered below the runs table (e.g. Version history & compare). */
  children?: ReactNode;
}

interface AllHistory {
  scope: "all";
  /**
   * Gap G1: `listRuns` is per course, so the global History lists courses, each linking to its own
   * history, until an all-courses run listing exists (Phase 3).
   */
  courses: readonly CourseListItem[];
  gameName: (gameId: string) => string;
  now: string;
}

export type S15HistoryProps = (CourseHistory | AllHistory) & {
  state: LoadState;
  onRetry?: () => void;
};

const RUN_STATUS: Record<Run["status"], { label: string; icon: keyof typeof icons; tone: string }> = {
  queued: { label: "Queued", icon: "stepPending", tone: "muted" },
  running: { label: "Running", icon: "stepRunning", tone: "info" },
  succeeded: { label: "Done", icon: "success", tone: "success" },
  failed: { label: "Failed", icon: "error", tone: "danger" },
  cancelled: { label: "Cancelled", icon: "stepSkipped", tone: "muted" },
};

/**
 * S15 Generation history (WIREFRAMES §2). For a course: every run with its kind, status, duration
 * and estimated cost, each opening the generation monitor (S05).
 */
export function S15History(props: S15HistoryProps) {
  return props.scope === "course" ? <CourseRuns {...props} /> : <AllCourses {...props} />;
}

function CourseRuns({ course, runs, children, state, onRetry }: CourseHistory & { state: LoadState; onRetry?: () => void }) {
  const base = `/courses/${course.id}`;
  const title = course.frame?.title ?? course.input.topic;
  const numbered = runs.map((run, index) => ({ run, number: runs.length - index }));
  const total = runs.reduce((sum, run) => sum + (run.telemetry?.estimated_cost_usd ?? 0), 0);
  const gpu = runs.reduce((sum, run) => sum + (run.telemetry?.gpu_seconds ?? 0), 0);

  const columns: TableColumn<(typeof numbered)[number]>[] = [
    {
      key: "number",
      header: "Run",
      numeric: true,
      sortValue: (row) => row.number,
      width: "var(--onebe-space-64)",
      cell: (row) => (
        <Link className="screen-link" to={`${base}/runs/${row.run.id}`}>
          <span className="onebe-visually-hidden">Run </span>
          {row.number}
        </Link>
      ),
    },
    { key: "kind", header: "Kind", sortValue: (row) => RUN_KIND_LABELS[row.run.kind], cell: (row) => RUN_KIND_LABELS[row.run.kind] },
    {
      key: "status",
      header: "Status",
      sortValue: (row) => RUN_STATUS[row.run.status].label,
      cell: (row) => {
        const status = RUN_STATUS[row.run.status];
        return (
          <span className={`history-status history-status--${status.tone}`}>
            <Icon icon={icons[status.icon]} size="sm" />
            {status.label}
          </span>
        );
      },
    },
    {
      key: "started",
      header: "Started",
      sortValue: (row) => row.run.created_at,
      cell: (row) => <span className="screen-small">{formatDayTime(row.run.created_at)}</span>,
    },
    {
      key: "duration",
      header: "Duration",
      numeric: true,
      sortValue: (row) => row.run.telemetry?.wall_seconds ?? 0,
      cell: (row) => formatDuration(row.run.telemetry?.wall_seconds ?? 0),
    },
    {
      key: "gpu",
      header: "GPU-seconds",
      numeric: true,
      sortValue: (row) => row.run.telemetry?.gpu_seconds ?? 0,
      cell: (row) => formatCount(row.run.telemetry?.gpu_seconds ?? 0),
    },
    {
      key: "cost",
      header: "Est. cost",
      numeric: true,
      sortValue: (row) => row.run.telemetry?.estimated_cost_usd ?? 0,
      cell: (row) => formatUsd(row.run.telemetry?.estimated_cost_usd ?? 0),
    },
  ];

  const header = (
    <PageHeader
      breadcrumb={[{ label: "Courses", to: "/" }, { label: title, to: base }, { label: "History" }]}
      title="History"
      meta={
        state === "ready" && runs.length > 0
          ? `${String(runs.length)} runs · ${formatCount(gpu)} GPU-seconds · ${formatUsd(total)} estimated in total`
          : "Every generation run for this course, with its cost."
      }
    />
  );

  if (state === "error") {
    return (
      <div className="screen">
        {header}
        <LoadError title="We couldn't load this course's runs." onRetry={onRetry} parent={{ to: base, label: "Back to the course" }} />
      </div>
    );
  }

  return (
    <div className="screen">
      {header}
      <Table
        caption="Generation runs, newest first"
        columns={columns}
        rows={numbered}
        rowKey={(row) => row.run.id}
        state={state === "loading" ? "loading" : "ready"}
        loadingRows={4}
        defaultSort={{ key: "number", direction: "descending" }}
        empty={
          <EmptyState
            illustration="history"
            headingLevel={2}
            title="No runs yet"
            description="Runs appear here when the plan is generated. Each one records its steps, time and estimated cost."
            action={
              <LinkButton to={`${base}/plan`} variant="secondary" icon={icons.plan}>
                Go to the plan
              </LinkButton>
            }
          />
        }
      />
      {children}
    </div>
  );
}

function AllCourses({ courses, gameName, now, state, onRetry }: AllHistory & { state: LoadState; onRetry?: () => void }) {
  const columns: TableColumn<CourseListItem>[] = [
    {
      key: "course",
      header: "Course",
      sortValue: (c) => c.title ?? c.topic,
      cell: (c) => (
        <Link className="screen-link" to={`/courses/${c.id}/history`}>
          {c.title ?? c.topic}
          <span className="onebe-visually-hidden">: runs</span>
        </Link>
      ),
    },
    { key: "game", header: "Game", sortValue: (c) => gameName(c.game), cell: (c) => <span className="screen-small">{gameLine(gameName(c.game), c.game_patch_version)}</span> },
    { key: "status", header: "Status", cell: (c) => <StatusBadge status={c.status} /> },
    {
      key: "updated",
      header: "Last activity",
      sortValue: (c) => c.updated_at,
      cell: (c) => <span className="screen-small screen-muted">{formatAgo(c.updated_at, now)}</span>,
    },
  ];

  const header = <PageHeader title="History" meta="Generation runs by course. Open a course to see each run, its time and its cost." />;

  if (state === "error") {
    return (
      <div className="screen">
        {header}
        <LoadError title="We couldn't load the history." onRetry={onRetry} parent={{ to: "/", label: "Back to courses" }} />
      </div>
    );
  }

  return (
    <div className="screen">
      {header}
      <Table
        caption="Courses"
        captionHidden
        columns={columns}
        rows={courses}
        rowKey={(c) => c.id}
        state={state === "loading" ? "loading" : "ready"}
        loadingRows={6}
        defaultSort={{ key: "updated", direction: "descending" }}
        empty={
          <EmptyState
            illustration="history"
            headingLevel={2}
            title="No runs yet"
            description="Each course's generation runs are listed here once it has been planned."
            action={
              <LinkButton to="/" variant="secondary" icon={icons.courses}>
                Go to courses
              </LinkButton>
            }
          />
        }
      />
    </div>
  );
}
