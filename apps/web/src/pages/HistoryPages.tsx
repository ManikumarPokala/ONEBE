import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Navigate, useParams } from "react-router";

import { api, type CourseVersionSummary, type User } from "../api";
import { Alert, EmptyState, LinkButton, PageHeader, Panel, Select, StatusBadge, Table, icons, type TableColumn } from "../components";
import { formatDayTime } from "../screens/format";
import { S15History } from "../screens/S15History/S15History";
import { Loading } from "../screens/shared/parts";
import {
  emptyCoursePlaceholder,
  fetchAllCourseSummaries,
  formatGameName,
  toCourseListItem,
  useCourseBase,
} from "./courseHelpers";
import { extractProblemMessage } from "./errorHelpers";
import { ShellLayout } from "./ShellLayout";

function VersionCompareSection({ courseId }: { courseId: string }) {
  const [selectedFrom, setSelectedFrom] = useState<string | undefined>();
  const [selectedTo, setSelectedTo] = useState<string | undefined>();

  const versionsQuery = useQuery({
    queryKey: ["course-versions", courseId],
    queryFn: () => api.listVersions(courseId),
    enabled: Boolean(courseId),
  });

  const versions = versionsQuery.data ?? [];
  const defaultTo = versions[0]?.version;
  const defaultFrom =
    defaultTo !== undefined ? versions.find((v) => v.version !== defaultTo)?.version : undefined;

  const fromVersion = selectedFrom ? Number(selectedFrom) : defaultFrom;
  const toVersion = selectedTo ? Number(selectedTo) : defaultTo;
  const canCompare =
    fromVersion !== undefined &&
    toVersion !== undefined &&
    !Number.isNaN(fromVersion) &&
    !Number.isNaN(toVersion) &&
    fromVersion !== toVersion;

  const diffQuery = useQuery({
    queryKey: ["course-version-diff", courseId, fromVersion, toVersion],
    queryFn: () => api.compareVersions(courseId, fromVersion ?? 1, toVersion ?? 1),
    enabled: Boolean(courseId) && canCompare,
  });

  const versionOptions = Array.from(new Set(versions.map((v) => v.version))).map((ver) => ({
    value: String(ver),
    label: `Version ${String(ver)}`,
  }));

  const columns: TableColumn<CourseVersionSummary>[] = [
    {
      key: "version",
      header: "Version",
      numeric: true,
      sortValue: (v) => v.version,
      cell: (v) => `v${String(v.version)}`,
    },
    {
      key: "reason",
      header: "Reason",
      sortValue: (v) => v.reason,
      cell: (v) => v.reason,
    },
    {
      key: "actor",
      header: "Actor",
      sortValue: (v) => v.actor_name ?? v.actor_id ?? "",
      cell: (v) => v.actor_name ?? v.actor_id ?? "System",
    },
    {
      key: "status",
      header: "Status",
      cell: (v) => (v.status ? <StatusBadge status={v.status} /> : "—"),
    },
    {
      key: "counts",
      header: "Content",
      cell: (v) =>
        `${String(v.lesson_count ?? 0)} lessons · ${String(v.assessment_count ?? 0)} assessments`,
    },
    {
      key: "created",
      header: "Saved",
      sortValue: (v) => v.created_at,
      cell: (v) => <span className="screen-small">{formatDayTime(v.created_at)}</span>,
    },
  ];

  return (
    <div className="screen-stack">
      <Panel
        tone="flush"
        title="Version history"
        description="Every full generation, manual edit, regeneration, and review transition records an immutable snapshot."
      >
        {versionsQuery.isError ? (
          <Alert tone="danger">
            Couldn&apos;t load course versions: {extractProblemMessage(versionsQuery.error)}
          </Alert>
        ) : (
          <Table
            caption="Course version snapshots, newest first"
            captionHidden
            columns={columns}
            rows={versions}
            rowKey={(v) => `${String(v.version)}-${v.created_at}`}
            state={versionsQuery.isPending ? "loading" : "ready"}
            loadingRows={3}
            empty={
              <EmptyState
                illustration="history"
                headingLevel={3}
                title="No version snapshots yet"
                description="Version history starts once the course has a generated plan or content."
              />
            }
          />
        )}
      </Panel>

      {versionOptions.length >= 2 && (
        <Panel title="Compare versions" description="Inspect exactly which frame fields, modules, lessons, or assessments changed.">
          <div className="screen-columns">
            <Select
              label="From version"
              options={versionOptions}
              value={fromVersion !== undefined ? String(fromVersion) : ""}
              onChange={(event) => {
                setSelectedFrom(event.target.value);
              }}
            />
            <Select
              label="To version"
              options={versionOptions}
              value={toVersion !== undefined ? String(toVersion) : ""}
              onChange={(event) => {
                setSelectedTo(event.target.value);
              }}
            />
          </div>

          {!canCompare && (
            <Alert tone="info">Choose two different versions to view structural changes.</Alert>
          )}

          {diffQuery.isError && (
            <Alert tone="danger">
              Couldn&apos;t compare versions: {extractProblemMessage(diffQuery.error)}
            </Alert>
          )}

          {diffQuery.data && (
            <div className="screen-stack">
              <p className="screen-strong">{diffQuery.data.summary}</p>

              {diffQuery.data.frame_changes.length > 0 && (
                <div>
                  <p className="screen-small screen-strong">Course frame changes</p>
                  <ul className="screen-plain-list">
                    {diffQuery.data.frame_changes.map((fc) => (
                      <li key={fc.field} className="screen-small">
                        <strong>{fc.field}:</strong> {fc.before ?? "none"} -&gt; {fc.after ?? "none"}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {diffQuery.data.module_changes.length > 0 && (
                <div>
                  <p className="screen-small screen-strong">Module changes</p>
                  <ul className="screen-plain-list">
                    {diffQuery.data.module_changes.map((mc) => (
                      <li key={`${mc.module_id}-${mc.change}`} className="screen-small">
                        <strong>{mc.title}</strong> ({mc.change}): {mc.detail}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {diffQuery.data.lesson_changes.length > 0 && (
                <div>
                  <p className="screen-small screen-strong">Lesson changes</p>
                  <ul className="screen-plain-list">
                    {diffQuery.data.lesson_changes.map((lc) => (
                      <li key={`${lc.lesson_id}-${lc.change}`} className="screen-small">
                        <strong>{lc.title}</strong> ({lc.change})
                        {lc.changed_fields.length > 0 && `: ${lc.changed_fields.join(", ")}`}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {diffQuery.data.assessment_changes.length > 0 && (
                <div>
                  <p className="screen-small screen-strong">Assessment changes</p>
                  <ul className="screen-plain-list">
                    {diffQuery.data.assessment_changes.map((ac) => (
                      <li key={`${ac.item_id}-${ac.change}`} className="screen-small">
                        <strong>{ac.label}</strong> ({ac.change}): {ac.detail}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}
        </Panel>
      )}
    </div>
  );
}

export function HistoryPage({ user }: { user: User }) {
  const { courseId = "" } = useParams();
  const { courseQuery, runsQuery, activeRun } = useCourseBase(courseId);
  const course = courseQuery.data ?? emptyCoursePlaceholder(courseId);
  const loadState =
    courseQuery.isError || runsQuery.isError
      ? "error"
      : courseQuery.isPending || runsQuery.isPending
        ? "loading"
        : "ready";

  return (
    <ShellLayout user={user} course={courseQuery.data} activeRun={activeRun}>
      <S15History
        scope="course"
        state={loadState}
        course={course}
        runs={runsQuery.data ?? []}
        onRetry={() => {
          void courseQuery.refetch();
          void runsQuery.refetch();
        }}
      >
        <VersionCompareSection key={courseId} courseId={courseId} />
      </S15History>
    </ShellLayout>
  );
}

export function GlobalHistoryPage({ user }: { user: User }) {
  const packsQuery = useQuery({
    queryKey: ["game-packs"],
    queryFn: api.listGamePacks,
  });

  const coursesQuery = useQuery({
    queryKey: ["history-courses"],
    queryFn: fetchAllCourseSummaries,
  });

  const courses = (coursesQuery.data ?? []).map(toCourseListItem);
  const loadState = coursesQuery.isError ? "error" : coursesQuery.isPending ? "loading" : "ready";
  const newestTimestamp =
    courses.reduce((latest, item) => (item.updated_at > latest ? item.updated_at : latest), "") ||
    new Date().toISOString();

  return (
    <ShellLayout user={user}>
      <S15History
        scope="all"
        state={loadState}
        courses={courses}
        gameName={(gameId) => formatGameName(packsQuery.data, gameId)}
        now={newestTimestamp}
        onRetry={() => {
          void packsQuery.refetch();
          void coursesQuery.refetch();
        }}
      />
    </ShellLayout>
  );
}

export function LessonPickerPage({ user }: { user: User }) {
  const { courseId = "" } = useParams();
  const { courseQuery, activeRun } = useCourseBase(courseId);
  const course = courseQuery.data;
  const firstLessonId = course?.modules?.[0]?.lessons[0]?.id;

  if (course && firstLessonId) {
    return <Navigate to={`/courses/${courseId}/lessons/${firstLessonId}`} replace />;
  }

  const title = course?.frame?.title ?? course?.input.topic ?? "Course";

  return (
    <ShellLayout user={user} course={course} activeRun={activeRun}>
      <div className="screen">
        <PageHeader
          breadcrumb={[
            { label: "Courses", to: "/" },
            { label: title, to: `/courses/${courseId}` },
            { label: "Lessons" },
          ]}
          title="Lessons"
          meta="Select or generate lessons for this course."
        />
        {courseQuery.isPending ? (
          <Loading label="Loading lessons">
            <Alert tone="info">Loading course lessons…</Alert>
          </Loading>
        ) : courseQuery.isError ? (
          <Alert tone="danger" title="Couldn't load lessons">
            {extractProblemMessage(courseQuery.error)}
          </Alert>
        ) : (
          <EmptyState
            illustration="courses"
            headingLevel={2}
            title="No lessons generated yet"
            description="Generate the full course from the plan first, or add modules and lessons in the curriculum editor."
            action={
              <LinkButton to={`/courses/${courseId}/plan`} variant="secondary" icon={icons.plan}>
                Go to plan
              </LinkButton>
            }
          />
        )}
      </div>
    </ShellLayout>
  );
}
