import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useContext, useState } from "react";
import { useParams } from "react-router";

import { api, ApiError, type ExportJobDetail, type MediaAsset, type User } from "../api";
import {
  Alert,
  Button,
  COURSE_STATUS_LABELS,
  EmptyState,
  Icon,
  KeyValueList,
  LinkButton,
  PageHeader,
  Panel,
  StatusBadge,
  Table,
  buttonClassName,
  icons,
} from "../components";
import type { TableColumn } from "../components/Table/Table";
import { ToastContext } from "../components/Toast/toastContext";
import { formatCount, formatDay, formatDayTime, gameLine } from "../screens/format";
import { emptyCoursePlaceholder, formatGameName, useCourseBase } from "./courseHelpers";
import { extractProblemMessage } from "./errorHelpers";
import "./Phase6Pages.css";
import { ShellLayout } from "./ShellLayout";

function formatBytes(bytes: number | undefined): string {
  if (bytes === undefined || !Number.isFinite(bytes) || bytes < 0) return "—";
  if (bytes < 1024) return `${String(bytes)} B`;
  const kb = bytes / 1024;
  if (kb < 1024) return `${kb.toFixed(kb >= 100 ? 0 : 1)} KB`;
  const mb = kb / 1024;
  return `${mb.toFixed(mb >= 100 ? 0 : 1)} MB`;
}

function summarizePackage(
  lessonCount: number,
  moduleCount: number,
  assets: readonly MediaAsset[],
  job: ExportJobDetail | undefined,
): { id: string; icon: (typeof icons)["manifest"]; title: string; detail: string }[] {
  const counts = job?.manifest_summary;
  const videoCount = counts ? counts.videos_mp4 : assets.filter((a) => a.kind === "video_mp4").length;
  const vttCount = counts
    ? counts.subtitles_vtt
    : assets.filter((a) => a.kind === "subtitles_vtt").length || videoCount;
  const deckCount = counts
    ? counts.slide_decks_pptx
    : assets.filter((a) => a.kind === "slide_deck_pptx").length || moduleCount;
  const handoutCount = counts
    ? counts.handouts_pdf
    : assets.filter((a) => a.kind === "handout_pdf").length || lessonCount;
  const diagramCount = counts ? counts.diagrams_svg : assets.filter((a) => a.kind === "diagram_svg").length;

  return [
    {
      id: "manifest",
      icon: icons.manifest,
      title: "Manifest & trademark notice",
      detail: "manifest.json (course tree, objectives, file checksums) and non-affiliation NOTICE.txt",
    },
    {
      id: "lessons",
      icon: icons.lesson,
      title: `${formatCount(counts ? counts.lessons : lessonCount)} lesson packages`,
      detail: "Markdown and self-contained HTML learner pages across every module",
    },
    {
      id: "assessments",
      icon: icons.assessment,
      title: `${formatCount(counts ? counts.assessments : 0)} assessment items`,
      detail: "Verified questions, model answers, and rubrics in structured JSON and Markdown",
    },
    {
      id: "handouts",
      icon: icons.handout,
      title: `${formatCount(handoutCount)} printable handouts`,
      detail: "Multi-page PDF learner guides ready to share offline",
    },
    {
      id: "decks",
      icon: icons.slides,
      title: `${formatCount(deckCount)} slide decks`,
      detail: "PPTX and PDF presenter decks for each module",
    },
    {
      id: "videos",
      icon: icons.video,
      title: `${formatCount(videoCount)} videos · ${formatCount(vttCount)} captions`,
      detail: "Rendered 1080p MP4 lesson videos paired with WebVTT subtitle files",
    },
    {
      id: "visuals",
      icon: icons.diagram,
      title: `${formatCount(diagramCount)} diagrams & thumbnails`,
      detail: "Vector diagrams and course thumbnails referenced by the manifest",
    },
  ];
}

function ExportPageInner({ courseId, user }: { courseId: string; user: User }) {
  const queryClient = useQueryClient();
  const toast = useContext(ToastContext);
  const { packsQuery, courseQuery, activeRun } = useCourseBase(courseId);
  const [createdJob, setCreatedJob] = useState<ExportJobDetail | undefined>();
  const [exportError, setExportError] = useState<string | undefined>();
  const [isApprovalBlocked, setIsApprovalBlocked] = useState(false);

  const exportsQuery = useQuery({
    queryKey: ["course-exports", courseId],
    queryFn: () => api.listCourseExports(courseId),
    enabled: Boolean(courseId),
    refetchInterval: (query) => {
      const latest = query.state.data?.[0];
      return latest && (latest.status === "queued" || latest.status === "running") ? 1000 : false;
    },
  });

  const assetsQuery = useQuery({
    queryKey: ["course-assets", courseId],
    queryFn: () => api.listCourseAssets(courseId),
    enabled: Boolean(courseId),
  });

  const trackedJobId = createdJob?.id ?? exportsQuery.data?.[0]?.id;

  const exportStatusQuery = useQuery({
    queryKey: ["export-job", trackedJobId],
    queryFn: () => api.getExport(trackedJobId ?? ""),
    enabled: Boolean(trackedJobId),
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      return status === "queued" || status === "running" ? 1000 : false;
    },
  });

  const startMutation = useMutation({
    mutationFn: () => api.startExport(courseId),
    onSuccess: (job) => {
      setCreatedJob(job);
      setExportError(undefined);
      setIsApprovalBlocked(false);
      toast?.show({ message: "Export ZIP packaged", tone: "success" });
      void queryClient.invalidateQueries({ queryKey: ["course-exports", courseId] });
      void queryClient.invalidateQueries({ queryKey: ["course", courseId] });
      void queryClient.invalidateQueries({ queryKey: ["courses"] });
    },
    onError: (err) => {
      setExportError(extractProblemMessage(err));
      setIsApprovalBlocked(err instanceof ApiError && err.status === 409);
    },
  });

  const course = courseQuery.data ?? emptyCoursePlaceholder(courseId);
  const title = course.frame?.title ?? course.input.topic;
  const designer = user.roles.includes("designer");
  const exportable = course.status === "approved" || course.status === "exported";
  const historyRows = exportsQuery.data ?? [];
  const activeJob = exportStatusQuery.data ?? createdJob ?? historyRows[0];

  const moduleCount = course.modules?.length ?? 0;
  const lessonCount = (course.modules ?? []).reduce((sum, mod) => sum + mod.lessons.length, 0);
  const packName = formatGameName(packsQuery.data, course.input.game);
  const packageItems = summarizePackage(lessonCount, moduleCount, assetsQuery.data ?? [], activeJob);

  const historyColumns: TableColumn<ExportJobDetail>[] = [
    {
      key: "version",
      header: "Version",
      numeric: true,
      sortValue: (row) => row.course_version ?? 0,
      cell: (row) => <span className="screen-numeric">v{row.course_version ?? course.meta?.version ?? 1}</span>,
    },
    {
      key: "status",
      header: "Status",
      sortValue: (row) => row.status,
      cell: (row) => (row.status === "succeeded" ? "Ready" : row.status === "failed" ? "Failed" : "Packaging"),
    },
    {
      key: "created_at",
      header: "Created",
      sortValue: (row) => row.created_at ?? "",
      cell: (row) => (row.created_at ? formatDayTime(row.created_at) : "—"),
    },
    {
      key: "size",
      header: "Size",
      numeric: true,
      sortValue: (row) => row.size_bytes ?? -1,
      cell: (row) => <span className="screen-numeric">{formatBytes(row.size_bytes)}</span>,
    },
    {
      key: "checksum",
      header: "Checksum",
      cell: (row) =>
        row.sha256 ? <code className="screen-small">{row.sha256.slice(0, 12)}…</code> : "—",
    },
    {
      key: "actions",
      header: "Download",
      cell: (row) =>
        row.status === "succeeded" ? (
          <a
            className={buttonClassName("secondary")}
            href={api.resolveExportDownloadUrl(row)}
            download
          >
            Download ZIP
          </a>
        ) : (
          <span className="screen-muted screen-small">{row.error ?? "Unavailable"}</span>
        ),
    },
  ];

  return (
    <ShellLayout user={user} course={courseQuery.data} activeRun={activeRun}>
      <div className="screen p6-screen">
        <PageHeader
          breadcrumb={[
            { label: "Courses", to: "/" },
            { label: title, to: `/courses/${courseId}` },
            { label: "Export" },
          ]}
          title="Export course bundle"
          status={<StatusBadge status={course.status} />}
          meta={gameLine(packName, course.game_patch_version)}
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

        {courseQuery.isSuccess && !exportable && (
          <Alert
            tone="info"
            title="Export unlocks after approval"
            action={
              <LinkButton to={`/courses/${courseId}/review`} variant="secondary" icon={icons.review}>
                Open QA & review
              </LinkButton>
            }
          >
            This course is {COURSE_STATUS_LABELS[course.status]}. Ask a Domain Reviewer to approve the course on QA &
            review before final packaging.
          </Alert>
        )}

        <div className="screen-columns">
          <Panel
            title="Package contents"
            description="Self-contained ZIP bundle verified against export-manifest.schema.json."
          >
            <ul className="p6-contents">
              {packageItems.map((item) => (
                <li key={item.id} className="p6-contents__item">
                  <Icon icon={item.icon} />
                  <div className="p6-contents__text">
                    <p className="screen-strong">{item.title}</p>
                    <p className="screen-muted screen-small">{item.detail}</p>
                  </div>
                </li>
              ))}
            </ul>
          </Panel>

          <Panel
            tone="next"
            title="Course export"
            description="Package an approved ZIP distribution ready for LMS or offline delivery."
          >
            <KeyValueList
              items={[
                {
                  id: "status",
                  term: "Review status",
                  value: exportable
                    ? course.status === "exported"
                      ? "Approved & exported"
                      : "Approved for export"
                    : `Not approved (${COURSE_STATUS_LABELS[course.status]})`,
                },
                {
                  id: "version",
                  term: "Course version",
                  value: String(course.meta?.version ?? 1),
                  numeric: true,
                },
                {
                  id: "lessons",
                  term: "Lessons covered",
                  value: String(lessonCount),
                  numeric: true,
                },
              ]}
            />

            {activeJob?.status === "succeeded" && (
              <div className="p6-export-ready">
                <Alert tone="success" announce title="Course export bundle ready">
                  <p>
                    Archive <code>{activeJob.id}</code> is packaged and verified.
                  </p>
                </Alert>
                <div className="screen-actions">
                  <a
                    className={buttonClassName("primary")}
                    href={api.resolveExportDownloadUrl(activeJob)}
                    download
                  >
                    Download ZIP
                  </a>
                  {designer && (
                    <Button
                      variant="secondary"
                      icon={icons.download}
                      pending={startMutation.isPending}
                      pendingLabel="Packaging"
                      onClick={() => {
                        startMutation.mutate();
                      }}
                    >
                      Start export
                    </Button>
                  )}
                </div>
                <div className="p6-export-ready__meta">
                  <span className="screen-numeric">{formatBytes(activeJob.size_bytes)}</span>
                  {activeJob.sha256 && <code>sha256:{activeJob.sha256.slice(0, 12)}…</code>}
                  {activeJob.expires_at && <span>Expires {formatDay(activeJob.expires_at)}</span>}
                </div>
              </div>
            )}

            {activeJob && (activeJob.status === "queued" || activeJob.status === "running") && (
              <Alert
                tone="info"
                announce
                title="Export job queued"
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
                Building manifest, PDF handouts, PPTX decks, and media links for <code>{activeJob.id}</code>.
              </Alert>
            )}

            {activeJob?.status === "failed" && (
              <Alert tone="danger" announce title="Export job failed">
                {activeJob.error ?? "Packaging could not complete."}
              </Alert>
            )}

            {(!activeJob || activeJob.status === "failed") && designer && (
              <div className="screen-actions">
                <Button
                  variant="primary"
                  icon={icons.download}
                  pending={startMutation.isPending}
                  pendingLabel="Packaging export"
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

        <Panel
          title="Export history"
          description="Download previously packaged archives or compare package sizes across course versions."
          tone="flush"
        >
          <Table
            caption="Course export history"
            captionHidden
            columns={historyColumns}
            rows={historyRows}
            rowKey={(row) => row.id}
            state={exportsQuery.isError ? "error" : exportsQuery.isPending ? "loading" : "ready"}
            errorMessage={exportsQuery.isError ? extractProblemMessage(exportsQuery.error) : undefined}
            onRetry={() => {
              void exportsQuery.refetch();
            }}
            empty={
              <EmptyState
                headingLevel={3}
                title="No exports yet"
                description={
                  exportable
                    ? "Start your first export above to assemble and download a verified ZIP archive."
                    : "Once a Domain Reviewer approves this course, generated ZIP archives will appear here."
                }
              />
            }
          />
        </Panel>
      </div>
    </ShellLayout>
  );
}

export function ExportPage({ user }: { user: User }) {
  const { courseId = "" } = useParams();
  return <ExportPageInner key={courseId} courseId={courseId} user={user} />;
}
