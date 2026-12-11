import { Link } from "react-router";

import { EmptyState, LinkButton, PageHeader, Table, icons, type TableColumn } from "../../components";
import type { CourseListItem } from "../fixtures";
import { formatAge, formatDay, gameLine } from "../format";
import "../../components/internal/utilities.css";
import "../screens.css";

export interface ReviewQueueRow {
  course: CourseListItem;
  /** UI only until the creator fields exist (gap G5). */
  designer: string;
  waitingSince: string;
  /** UI only: no review history in the contract yet (gap G5). */
  round: number;
}

export interface S19ReviewListProps {
  state: "loading" | "ready" | "error";
  /** Courses in review (gap G2: every `listCourses` page, filtered here by status `in_review`). */
  queue: readonly ReviewQueueRow[];
  gameName: (gameId: string) => string;
  now: string;
  onRetry?: () => void;
}

/** S19 Review list (WIREFRAMES §3): courses waiting for a Domain Reviewer, oldest first; each opens S12. */
export function S19ReviewList({ state, queue, gameName, now, onRetry }: S19ReviewListProps) {
  const columns: TableColumn<ReviewQueueRow>[] = [
    {
      key: "course",
      header: "Course",
      sortValue: (row) => row.course.title ?? row.course.topic,
      cell: (row) => (
        <Link className="screen-link" to={`/courses/${row.course.id}/review`}>
          {row.course.title ?? row.course.topic}
        </Link>
      ),
    },
    {
      key: "game",
      header: "Game",
      sortValue: (row) => gameName(row.course.game),
      cell: (row) => <span className="screen-small">{gameLine(gameName(row.course.game), row.course.game_patch_version)}</span>,
    },
    { key: "designer", header: "Designer", sortValue: (row) => row.designer, cell: (row) => row.designer },
    {
      key: "waiting",
      header: "Waiting",
      sortValue: (row) => row.waitingSince,
      cell: (row) => (
        <span className="screen-small">
          {formatAge(row.waitingSince, now)}
          <span className="screen-muted"> · since {formatDay(row.waitingSince)}</span>
        </span>
      ),
    },
    { key: "round", header: "Round", numeric: true, sortValue: (row) => row.round, cell: (row) => String(row.round) },
    {
      key: "open",
      header: "Review",
      width: "calc(var(--onebe-space-80) * 1.75)",
      cell: (row) => (
        <LinkButton to={`/courses/${row.course.id}/review`} variant="secondary">
          Start review
          <span className="onebe-visually-hidden">: {row.course.title ?? row.course.topic}</span>
        </LinkButton>
      ),
    },
  ];

  return (
    <div className="screen">
      <PageHeader
        title="Review"
        meta={state === "ready" && queue.length > 0 ? `${String(queue.length)} courses waiting for review, oldest first.` : "Courses waiting for a Domain Reviewer."}
      />
      <Table
        caption="Waiting for review"
        columns={columns}
        rows={queue}
        rowKey={(row) => row.course.id}
        state={state}
        errorMessage="We couldn't load the courses waiting for review. Check your connection, then try again."
        onRetry={onRetry}
        loadingRows={3}
        defaultSort={{ key: "waiting", direction: "ascending" }}
        empty={
          <EmptyState
            illustration="review"
            headingLevel={2}
            title="Nothing is waiting for review."
            description="Courses appear here when their generation and QA finish. You don't need to do anything now."
            action={
              <LinkButton to="/" variant="quiet" icon={icons.courses}>
                Go to courses
              </LinkButton>
            }
          />
        }
      />
    </div>
  );
}
