import {
  Alert,
  Button,
  buttonClassName,
  EmptyState,
  Icon,
  icons,
  LinkButton,
  PageHeader,
  Panel,
  Skeleton,
  StatusBadge,
  type IconName,
} from "../../components";
import { formatDay } from "../format";
import { LoadError, Loading } from "../shared/parts";
import type { Course, ExportJob, LoadState, User } from "../types";
import "../../components/internal/utilities.css";
import "../screens.css";
import "./S14Export.css";

export interface S14ExportProps {
  user: User;
  state: LoadState;
  course: Course;
  /** The export started in this session (`startExport`, then `getExport`). Listing earlier ones needs gap G4. */
  job?: ExportJob;
  /** Start export was pressed and the request is in flight. */
  starting?: boolean;
  onStartExport?: () => void;
  onRetry?: () => void;
}

/**
 * S14 Export (WIREFRAMES §2): what the package holds (PRD §5), Start export for Course Designers once
 * the course is approved, progress, then Download ZIP until the link expires.
 */
export function S14Export({ user, state, course, job, starting = false, onStartExport, onRetry }: S14ExportProps) {
  const designer = user.roles.includes("designer");
  const base = `/courses/${course.id}`;
  const title = course.frame?.title ?? course.input.topic;
  const exportable = course.status === "approved" || course.status === "exported";
  const modules = course.modules ?? [];
  const lessonCount = modules.reduce((sum, m) => sum + m.lessons.length, 0);
  const videos = lessonCount * (course.plan?.media_plan.videos_per_lesson ?? 1);
  const running = job?.status === "queued" || job?.status === "running";

  const contents: { id: string; icon: IconName; what: string; detail: string }[] = [
    { id: "manifest", icon: "manifest", what: "Course manifest", detail: "JSON: structure, objectives, sources and version" },
    { id: "lessons", icon: "lesson", what: `${String(lessonCount)} lessons`, detail: "Markdown and HTML" },
    { id: "assessments", icon: "assessment", what: "Assessments", detail: "In the manifest and in each lesson's HTML" },
    { id: "handouts", icon: "handout", what: `${String(lessonCount)} handouts`, detail: "PDF, one per lesson" },
    { id: "slides", icon: "slides", what: `${String(modules.length)} slide decks`, detail: "PPTX and PDF, one per module" },
    { id: "videos", icon: "video", what: `${String(videos)} videos`, detail: "MP4, with WebVTT subtitles" },
    { id: "images", icon: "diagram", what: "Diagrams and images", detail: "SVG and PNG" },
  ];

  const header = (
    <PageHeader
      breadcrumb={[{ label: "Courses", to: "/" }, { label: title, to: base }, { label: "Export" }]}
      title="Export"
      status={<StatusBadge status={course.status} />}
      meta="One ZIP with everything a learner needs, ready for your learning platform."
    />
  );

  if (state === "error") {
    return (
      <div className="screen">
        {header}
        <LoadError title="We couldn't load the export." onRetry={onRetry} parent={{ to: base, label: "Back to the course" }}>
          Check your connection, then try again. An export that was already running keeps running.
        </LoadError>
      </div>
    );
  }

  if (state === "loading") {
    return (
      <div className="screen">
        {header}
        <Loading label="Loading the export" className="screen-columns">
          <Skeleton shape="block" height="calc(var(--onebe-space-80) + var(--onebe-space-80) + var(--onebe-space-80))" />
          <Skeleton shape="block" height="calc(var(--onebe-space-80) + var(--onebe-space-40))" />
        </Loading>
      </div>
    );
  }

  if (!exportable) {
    return (
      <div className="screen">
        {header}
        <div className="screen-empty">
          <EmptyState
            illustration="review"
            title="Export unlocks after approval"
            description="A Domain Reviewer approves the course first, so nothing unchecked reaches learners."
            action={
              <LinkButton to={`${base}/review`} variant="secondary" icon={icons.review}>
                Go to QA and review
              </LinkButton>
            }
          />
        </div>
      </div>
    );
  }

  const download = job?.status === "succeeded" && job.download_url && (
    <a className={buttonClassName("primary")} href={job.download_url} download>
      <Icon icon={icons.download} />
      Download ZIP
    </a>
  );

  return (
    <div className="screen">
      {header}
      <div className="screen-columns">
        <Panel title="Package contents" description="Everything included in the exported ZIP.">
          <ul className="screen-plain-list export-contents">
            {contents.map((item) => (
              <li key={item.id}>
                <Icon icon={icons[item.icon]} />
                <span className="screen-strong">{item.what}</span>
                <span className="screen-small screen-muted">{item.detail}</span>
              </li>
            ))}
          </ul>
        </Panel>

        <Panel title="Package" tone="next">
          {running && (
            <div className="export-running" role="status">
              <Icon icon={icons.stepRunning} className="export-running__icon" />
              <div>
                <p className="screen-strong">Building the package</p>
                <p className="screen-small screen-muted">This usually takes a few minutes. You can leave this page; the export keeps running.</p>
              </div>
            </div>
          )}

          {job?.status === "succeeded" && (
            <div className="export-ready" role="status">
              <Icon icon={icons.success} />
              <div>
                <p className="screen-strong">Export ready</p>
                <p className="screen-small screen-muted">
                  {job.expires_at ? `The download link works until ${formatDay(job.expires_at)}.` : "The download link works for seven days."}
                </p>
              </div>
            </div>
          )}

          {job?.status === "failed" && (
            <Alert tone="danger" title="The package couldn't be built">
              Nothing in the course changed. Start the export again; if it fails twice, tell your administrator.
            </Alert>
          )}

          {!job && !designer && (
            <p className="screen-small">
              A Course Designer starts the export. The download link is shown when it finishes, and works for seven days.
            </p>
          )}

          {!job && designer && (
            <p className="screen-small">
              The package is built from the approved version of the course. The download link works for seven days.
            </p>
          )}

          <div className="screen-actions">
            {download}
            {designer && !running && (
              <Button
                variant={job?.status === "succeeded" ? "secondary" : "primary"}
                icon={job ? icons.regenerate : icons.download}
                onClick={onStartExport}
                pending={starting}
                pendingLabel="Starting export"
              >
                {job ? "Start export again" : "Start export"}
              </Button>
            )}
          </div>
        </Panel>
      </div>
    </div>
  );
}
