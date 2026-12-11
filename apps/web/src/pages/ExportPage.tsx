import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useParams } from "react-router";

import { api, ApiError, type ExportJob, type User } from "../api";
import { Alert, Button, COURSE_STATUS_LABELS, KeyValueList, LinkButton, PageHeader, Panel, StatusBadge, icons } from "../components";
import { emptyCoursePlaceholder, useCourseBase } from "./courseHelpers";
import { extractProblemMessage } from "./errorHelpers";
import { ShellLayout } from "./ShellLayout";

function ExportPageInner({ courseId, user }: { courseId: string; user: User }) {
  const { courseQuery, activeRun } = useCourseBase(courseId);
  const [createdJob, setCreatedJob] = useState<ExportJob | undefined>();
  const [exportError, setExportError] = useState<string | undefined>();
  const [isApprovalBlocked, setIsApprovalBlocked] = useState(false);

  const exportStatusQuery = useQuery({
    queryKey: ["export-job", createdJob?.id],
    queryFn: () => api.getExport(createdJob?.id ?? ""),
    enabled: Boolean(createdJob?.id),
  });

  const startMutation = useMutation({
    mutationFn: () => api.startExport(courseId),
    onSuccess: (job) => {
      setCreatedJob(job);
      setExportError(undefined);
      setIsApprovalBlocked(false);
    },
    onError: (err) => {
      setExportError(extractProblemMessage(err));
      setIsApprovalBlocked(err instanceof ApiError && err.status === 409);
    },
  });

  const course = courseQuery.data ?? emptyCoursePlaceholder(courseId);
  const title = course.frame?.title ?? course.input.topic;
  const designer = user.roles.includes("designer");
  const approved = course.status === "approved";
  const job = exportStatusQuery.data ?? createdJob;

  return (
    <ShellLayout user={user} course={courseQuery.data} activeRun={activeRun}>
      <div className="screen">
        <PageHeader
          breadcrumb={[
            { label: "Courses", to: "/" },
            { label: title, to: `/courses/${courseId}` },
            { label: "Export" },
          ]}
          title="Export course bundle"
          status={<StatusBadge status={course.status} />}
          meta="Export requests require Domain Reviewer approval before packaging."
          actions={
            <LinkButton to={`/courses/${courseId}/review`} variant="secondary" icon={icons.review}>
              QA & review
            </LinkButton>
          }
        />

        {courseQuery.isError && (
          <Alert
            tone="danger"
            title="We couldn't load the course"
            action={
              <Button
                variant="secondary"
                onClick={() => {
                  void courseQuery.refetch();
                }}
              >
                Try again
              </Button>
            }
          >
            {extractProblemMessage(courseQuery.error)}
          </Alert>
        )}

        {exportError && (
          <Alert
            tone={isApprovalBlocked ? "warning" : "danger"}
            announce
            title={isApprovalBlocked ? "Domain Reviewer approval required before export" : "Export request failed"}
            action={
              isApprovalBlocked ? (
                <LinkButton to={`/courses/${courseId}/review`} variant="secondary" icon={icons.review}>
                  Open QA & review
                </LinkButton>
              ) : (
                <Button
                  variant="secondary"
                  onClick={() => {
                    startMutation.mutate();
                  }}
                >
                  Try again
                </Button>
              )
            }
          >
            {exportError}
          </Alert>
        )}

        {job && (
          <Alert
            tone={job.status === "succeeded" ? "success" : job.status === "failed" ? "danger" : "info"}
            announce
            title={
              job.status === "succeeded"
                ? "Course export bundle ready"
                : job.status === "failed"
                  ? "Export job failed"
                  : "Export job queued"
            }
            action={
              <Button
                variant="secondary"
                pending={exportStatusQuery.isFetching}
                pendingLabel="Refreshing"
                onClick={() => {
                  void exportStatusQuery.refetch();
                }}
              >
                Refresh status
              </Button>
            }
          >
            <p className="screen-measure">
              Job <code>{job.id}</code> is currently <strong>{job.status}</strong>. Full media rendering and ZIP
              archive assembly run in Phase 5.
            </p>
            {job.download_url && (
              <p className="screen-small">Download URL: {job.download_url}</p>
            )}
          </Alert>
        )}

        <Panel
          title="Export readiness"
          description="ONEBE exports an approved ZIP bundle with lesson handouts, assessments, and media assets once Phase 5 packaging completes."
        >
          <KeyValueList
            items={[
              {
                id: "status",
                term: "Review status",
                value: approved ? "Approved for export" : `Not approved (${COURSE_STATUS_LABELS[course.status]})`,
              },
              { id: "version", term: "Course version", value: String(course.meta?.version ?? 1), numeric: true },
              { id: "bundle", term: "Package contents", value: "Lessons, assessments, claims summary, and Phase 5 media ZIP" },
            ]}
          />

          {!approved && (
            <Alert tone="info" title="Approval gate active">
              A Domain Reviewer must approve this course before final export packaging can succeed.
            </Alert>
          )}

          {designer && (
            <div className="screen-actions">
              <Button
                variant="primary"
                icon={icons.download}
                pending={startMutation.isPending}
                pendingLabel="Requesting export"
                onClick={() => {
                  startMutation.mutate();
                }}
              >
                Start export
              </Button>
            </div>
          )}
        </Panel>
      </div>
    </ShellLayout>
  );
}

export function ExportPage({ user }: { user: User }) {
  const { courseId = "" } = useParams();
  return <ExportPageInner key={courseId} courseId={courseId} user={user} />;
}
