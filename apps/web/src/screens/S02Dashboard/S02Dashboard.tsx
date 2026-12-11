import { Link } from "react-router";

import {
  Button,
  EmptyState,
  icons,
  LinkButton,
  PageHeader,
  Panel,
  Select,
  Skeleton,
  StatusBadge,
  Table,
  TextField,
  COURSE_STATUSES,
  COURSE_STATUS_LABELS,
  type CourseStatus,
  type TableColumn,
} from "../../components";
import type { CourseListItem } from "../fixtures";
import { formatAgo, gameLine } from "../format";
import { LoadError, Loading } from "../shared/parts";
import type { GamePackSummary, LoadState, User } from "../types";
import "../screens.css";
import "./S02Dashboard.css";

export interface DashboardFilters {
  status: CourseStatus | "";
  game: string;
  query: string;
}

export interface S02DashboardProps {
  user: User;
  state: LoadState;
  /** Every course loaded so far (`listCourses` pages). Filtering happens here (gap G2). */
  courses: readonly CourseListItem[];
  gamePacks: readonly GamePackSummary[];
  filters?: DashboardFilters;
  /** Progress line for running courses, from `getRun`, for example "Step 5 of 9: Write lessons". */
  progress?: Readonly<Record<string, string>>;
  /** Another `listCourses` page exists (`next_cursor`). */
  hasMore?: boolean;
  now: string;
  onFiltersChange?: (filters: DashboardFilters) => void;
  onClearFilters?: () => void;
  onLoadMore?: () => void;
  onRetry?: () => void;
  onNewCourse?: () => void;
}

const NO_FILTERS: DashboardFilters = { status: "", game: "", query: "" };

/** The one action a course offers this person, from UI_UX_GUIDELINES §3.1. */
function attentionAction(course: CourseListItem, user: User): { label: string; to: string } | null {
  const base = `/courses/${course.id}`;
  if (user.roles.includes("designer")) {
    switch (course.status) {
      case "draft":
        return { label: "Review plan", to: `${base}/plan` };
      case "planning":
      case "generating":
        return { label: "View progress", to: `${base}/runs/latest` };
      case "failed":
        return { label: "See what failed", to: `${base}/runs/latest` };
      case "changes_requested":
        return { label: "See requested changes", to: `${base}/review` };
      default:
        break;
    }
  }
  if (user.roles.includes("reviewer") && course.status === "in_review") return { label: "Start review", to: `${base}/review` };
  return null;
}

/**
 * S02 Dashboard (WIREFRAMES §2). "Needs your attention" holds the courses whose next action is
 * this person's; the table lists every course, each row a link to its overview (S06).
 */
export function S02Dashboard({
  user,
  state,
  courses,
  gamePacks,
  filters = NO_FILTERS,
  progress = {},
  hasMore = false,
  now,
  onFiltersChange,
  onClearFilters,
  onLoadMore,
  onRetry,
  onNewCourse,
}: S02DashboardProps) {
  const designer = user.roles.includes("designer");
  const packName = (id: string) => gamePacks.find((pack) => pack.id === id)?.name ?? id;
  const attention = courses.flatMap((course) => {
    const action = attentionAction(course, user);
    return action ? [{ course, action }] : [];
  });
  const query = filters.query.trim().toLowerCase();
  const visible = courses.filter(
    (course) =>
      (!filters.status || course.status === filters.status) &&
      (!filters.game || course.game === filters.game) &&
      (!query || `${course.title ?? ""} ${course.topic}`.toLowerCase().includes(query)),
  );
  const filtered = filters.status !== "" || filters.game !== "" || query !== "";
  const setFilter = (patch: Partial<DashboardFilters>) => onFiltersChange?.({ ...filters, ...patch });

  const columns: TableColumn<CourseListItem>[] = [
    {
      key: "course",
      header: "Course",
      sortValue: (course) => course.title ?? course.topic,
      cell: (course) => (
        <span className="dashboard-course">
          <Link className="screen-link" to={`/courses/${course.id}`}>
            {course.title ?? course.topic}
          </Link>
          {course.title === null && <span className="screen-caption">Title comes with full generation</span>}
        </span>
      ),
    },
    {
      key: "game",
      header: "Game",
      sortValue: (course) => packName(course.game),
      cell: (course) => <span className="screen-small">{gameLine(packName(course.game), course.game_patch_version)}</span>,
    },
    { key: "status", header: "Status", sortValue: (course) => COURSE_STATUS_LABELS[course.status], cell: (course) => <StatusBadge status={course.status} /> },
    {
      key: "updated",
      header: "Updated",
      sortValue: (course) => course.updated_at,
      cell: (course) => <span className="screen-small screen-muted">{formatAgo(course.updated_at, now)}</span>,
      width: "calc(var(--onebe-space-80) + var(--onebe-space-40))",
    },
  ];

  const header = (
    <PageHeader
      title="Courses"
      meta={designer ? "Every course your team is making, and what each one needs next." : "Every course your team is making."}
    />
  );

  if (state === "error") {
    return (
      <div className="screen">
        {header}
        <LoadError title="We couldn't load your courses." onRetry={onRetry}>
          Check your connection, then try again. Courses that are generating keep running.
        </LoadError>
      </div>
    );
  }

  if (state === "ready" && courses.length === 0) {
    return (
      <div className="screen">
        {header}
        <div className="dashboard-empty">
          {designer ? (
            <EmptyState
              illustration="courses"
              title="No courses yet"
              description="Create your first course. ONEBE plans it from seven inputs, and you review the plan before anything is generated."
              action={
                <Button variant="secondary" icon={icons.newCourse} onClick={onNewCourse}>
                  New course
                </Button>
              }
            />
          ) : (
            <EmptyState
              illustration="courses"
              title="No courses to show yet"
              description="Course Designers create courses, and they appear here."
            />
          )}
        </div>
      </div>
    );
  }

  return (
    <div className="screen">
      {header}

      {state === "loading" && (
        <Loading label="Loading what needs your attention">
          <Skeleton shape="heading" width="24%" />
          <Skeleton shape="block" height="calc(var(--onebe-space-80) + var(--onebe-space-40))" />
        </Loading>
      )}

      {state === "ready" && attention.length > 0 && (
        <Panel tone="flush" title={`Needs your attention (${String(attention.length)})`}>
          <ul className="screen-rows">
            {attention.map(({ course, action }) => (
              <li key={course.id} className={`dashboard-attention dashboard-attention--${course.status}`}>
                <div className="screen-rows__main">
                  <span className="dashboard-attention__title">
                    <Link className="screen-link" to={`/courses/${course.id}`}>
                      {course.title ?? course.topic}
                    </Link>
                    <StatusBadge status={course.status} />
                  </span>
                  <span className="screen-small screen-muted">
                    {gameLine(packName(course.game), course.game_patch_version)} ·{" "}
                    {progress[course.id] ?? `Updated ${formatAgo(course.updated_at, now)}`}
                  </span>
                </div>
                <div className="screen-rows__end">
                  <LinkButton to={action.to} variant="secondary">
                    {action.label}
                  </LinkButton>
                </div>
              </li>
            ))}
          </ul>
        </Panel>
      )}

      <section className="screen-stack" aria-labelledby="all-courses">
        <div className="dashboard-toolbar">
          <h2 id="all-courses" className="screen-section-title">
            All courses
          </h2>
          <div className="dashboard-filters">
            <Select
              label="Status"
              value={filters.status}
              placeholder="Any status"
              options={COURSE_STATUSES.map((status) => ({ value: status, label: COURSE_STATUS_LABELS[status] }))}
              onChange={(event) => {
                setFilter({ status: event.target.value as CourseStatus | "" });
              }}
            />
            <Select
              label="Game"
              value={filters.game}
              placeholder="Any game"
              options={gamePacks.map((pack) => ({ value: pack.id, label: pack.name }))}
              onChange={(event) => {
                setFilter({ game: event.target.value });
              }}
            />
            <TextField
              type="search"
              label="Search courses"
              value={filters.query}
              placeholder="Title or topic"
              onChange={(event) => {
                setFilter({ query: event.target.value });
              }}
            />
          </div>
        </div>
        <Table
          caption="All courses"
          captionHidden
          columns={columns}
          rows={visible}
          rowKey={(course) => course.id}
          state={state === "loading" ? "loading" : "ready"}
          loadingRows={6}
          defaultSort={{ key: "updated", direction: "descending" }}
          empty={
            filtered ? (
              <EmptyState
                illustration="results"
                headingLevel={3}
                title="No courses match these filters"
                description="Try another status or game, or clear the filters to see every course."
                action={
                  <Button variant="secondary" onClick={onClearFilters}>
                    Clear filters
                  </Button>
                }
              />
            ) : null
          }
        />
        {state === "ready" && hasMore && visible.length > 0 && (
          <div className="screen-actions screen-actions--end">
            <Button variant="secondary" onClick={onLoadMore}>
              Load more courses
            </Button>
          </div>
        )}
      </section>
    </div>
  );
}
