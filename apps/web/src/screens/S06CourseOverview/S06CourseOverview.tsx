import type { ReactNode } from "react";
import { Link } from "react-router";

import {
  Alert,
  Icon,
  icons,
  KeyValueList,
  LinkButton,
  PageHeader,
  Panel,
  Skeleton,
  StatusBadge,
} from "../../components";
import { formatDay, formatMinutes, formatUsd, gameLine, SKILL_LEVEL_LABELS } from "../format";
import { LoadError, Loading, ReadOnlyBanner } from "../shared/parts";
import type { Course, LoadState, QaReport, Run, User } from "../types";
import "../../components/internal/utilities.css";
import "../screens.css";
import "./S06CourseOverview.css";

export interface S06CourseOverviewProps {
  user: User;
  state: LoadState;
  course: Course;
  gameName: string;
  /** `getQaReport`, once the course has content. */
  qa?: QaReport;
  /** `listRuns`: the cost so far is the sum of their estimated costs (E18-S02). */
  runs?: readonly Run[];
  /** Display names for the review status line (reviewer and designer). */
  reviewerName?: string;
  designerName?: string;
  /** Running courses: "Step 5 of 9: Write lessons", from `getRun`. */
  progress?: string;
  /** Interim for gap G9: the course was rejected (a review decision `course.status` can't hold). */
  rejection?: { reviewer: string; decided_at: string; comment: string };
  onRetry?: () => void;
}

interface NextStep {
  text: ReactNode;
  primary?: ReactNode;
  secondary?: ReactNode;
}

/** The next step and the one primary action, by status and role (UI_UX_GUIDELINES §3.1). */
function nextStep(props: S06CourseOverviewProps): NextStep {
  const { user, course, reviewerName = "a Domain Reviewer", designerName = "the Course Designer", progress, rejection } = props;
  const base = `/courses/${course.id}`;
  const designer = user.roles.includes("designer");
  const reviewer = user.roles.includes("reviewer");
  const preview = (
    <LinkButton to={`${base}/preview`} variant="secondary" icon={icons.preview}>
      Preview
    </LinkButton>
  );
  const download = (variant: "primary" | "secondary") => (
    <LinkButton to={`${base}/export`} variant={variant} icon={icons.download}>
      Download
    </LinkButton>
  );

  if (rejection) {
    return designer
      ? {
          text: "This course can't be resubmitted. Start a new course with the same inputs; the comment above says what to change.",
          primary: (
            <LinkButton to="/courses/new" variant="primary" icon={icons.newCourse}>
              Start a new course
            </LinkButton>
          ),
        }
      : { text: `Rejected by ${rejection.reviewer}. The course stays readable but won't be exported.` };
  }

  switch (course.status) {
    case "draft":
      return designer
        ? {
            text: "The plan is ready. Check what ONEBE inferred from your inputs, then start full generation.",
            primary: (
              <LinkButton to={`${base}/plan`} variant="primary" icon={icons.plan}>
                Review plan
              </LinkButton>
            ),
          }
        : { text: reviewer ? "Not ready for review. The Course Designer is still checking the plan." : "The Course Designer is checking the plan." };
    case "planning":
    case "generating":
      return {
        text: `${course.status === "planning" ? "Planning" : "Generating"}${progress ? `: ${progress}` : ""}. Sections open as soon as the run finishes.`,
        primary: designer ? (
          <LinkButton to={`${base}/runs/latest`} variant="primary" icon={icons.stepRunning}>
            View progress
          </LinkButton>
        ) : undefined,
      };
    case "failed":
      return designer
        ? {
            text: "The last run stopped at a step it couldn't finish. Everything it made before that is kept.",
            primary: (
              <LinkButton to={`${base}/runs/latest`} variant="primary" icon={icons.error}>
                See what failed
              </LinkButton>
            ),
          }
        : { text: "The last run stopped before it finished. The Course Designer has been told." };
    case "in_review":
      if (reviewer)
        return {
          text: `Waiting for your review. Unverified claims and high-severity checks are listed first.`,
          primary: (
            <LinkButton to={`${base}/review`} variant="primary" icon={icons.review}>
              Start review
            </LinkButton>
          ),
          secondary: preview,
        };
      return designer
        ? {
            text: `In review with ${reviewerName}. You can still fix open QA issues while you wait.`,
            primary: (
              <LinkButton to={`${base}/review`} variant="secondary" icon={icons.review}>
                Open QA issues
              </LinkButton>
            ),
            secondary: preview,
          }
        : { text: `In review with ${reviewerName}.`, secondary: preview };
    case "changes_requested":
      return designer
        ? {
            text: `${reviewerName} asked for changes. Fix what they listed, then the course goes back for review.`,
            primary: (
              <LinkButton to={`${base}/review`} variant="primary" icon={icons.review}>
                See requested changes
              </LinkButton>
            ),
          }
        : { text: `${reviewerName} asked ${designerName} for changes.`, secondary: preview };
    case "approved":
      return designer
        ? {
            text: `Approved by ${reviewerName}. Build the export package when you're ready.`,
            primary: (
              <LinkButton to={`${base}/export`} variant="primary" icon={icons.download}>
                Export
              </LinkButton>
            ),
            secondary: preview,
          }
        : { text: `Approved by ${reviewerName}. ${designerName} builds the export.`, secondary: preview };
    case "rejected":
      return designer
        ? {
            text: "This course can't be resubmitted. Start a new course with the same inputs; see QA & review for what to change.",
            primary: (
              <LinkButton to="/courses/new" variant="primary" icon={icons.newCourse}>
                Start a new course
              </LinkButton>
            ),
          }
        : { text: `Rejected by ${reviewerName}. The course stays readable but won't be exported.` };
    case "exported":
      return {
        text: "Exported. The package holds every lesson, deck, handout and video.",
        primary: download("primary"),
        secondary: preview,
      };
  }
}

/**
 * S06 Course overview (WIREFRAMES §2): the course's landing page. The next step and its one
 * primary action follow the status and the person's role.
 */
export function S06CourseOverview(props: S06CourseOverviewProps) {
  const { user, state, course, gameName, qa, runs = [], rejection, onRetry } = props;
  const base = `/courses/${course.id}`;
  const designer = user.roles.includes("designer");
  const title = course.frame?.title ?? course.input.topic;
  const step = nextStep(props);
  const cost = runs.reduce((sum, run) => sum + (run.telemetry?.estimated_cost_usd ?? 0), 0);
  const lessons = course.modules?.reduce((sum, module) => sum + module.lessons.length, 0) ?? 0;

  const header = (
    <PageHeader
      breadcrumb={[{ label: "Courses", to: "/" }, { label: title }]}
      title={title}
      status={rejection ? <span className="overview-rejected">Rejected</span> : <StatusBadge status={course.status} />}
      meta={`${gameLine(gameName, course.game_patch_version)} · ${SKILL_LEVEL_LABELS[course.input.skill_level]} · ${course.input.region}`}
      actions={
        state === "ready" && (step.primary || step.secondary) ? (
          <>
            {step.secondary}
            {step.primary}
          </>
        ) : undefined
      }
    />
  );

  if (state === "error") {
    return (
      <div className="screen">
        <PageHeader breadcrumb={[{ label: "Courses", to: "/" }, { label: "Course" }]} title="Course" />
        <LoadError title="We couldn't load this course." parent={{ to: "/", label: "Back to courses" }} onRetry={onRetry} />
      </div>
    );
  }

  if (state === "loading") {
    return (
      <div className="screen">
        <h1 className="onebe-visually-hidden">Course overview</h1>
        <Loading label="Loading the course">
          <Skeleton shape="text" width="22%" />
          <Skeleton shape="heading" width="55%" height="var(--onebe-space-32)" />
          <Skeleton shape="text" width="30%" />
        </Loading>
        <div className="screen-columns" aria-hidden="true">
          <div className="screen-stack">
            <Skeleton shape="block" />
            <Skeleton shape="block" height="calc(var(--onebe-space-80) + var(--onebe-space-80) + var(--onebe-space-80))" />
          </div>
          <div className="screen-stack">
            <Skeleton shape="block" height="calc(var(--onebe-space-80) + var(--onebe-space-40))" />
            <Skeleton shape="block" />
          </div>
        </div>
      </div>
    );
  }

  const failures = qa?.checks.filter((check) => check.severity === "high" || check.severity === "critical").length ?? 0;
  const others = (qa?.checks.length ?? 0) - failures;

  return (
    <div className="screen">
      {header}
      {!designer && <ReadOnlyBanner />}
      {rejection && (
        <Alert tone="danger" title={`Rejected by ${rejection.reviewer} on ${formatDay(rejection.decided_at)}`}>
          <q className="overview-quote">{rejection.comment}</q>
        </Alert>
      )}

      <Panel tone="next" title="Next step">
        <p className="screen-measure">{step.text}</p>
      </Panel>

      {course.frame && course.modules && (
        <div className="screen-columns">
          <div className="screen-stack screen-stack--loose">
            <Panel title="Course frame" description={`${formatMinutes(course.frame.duration_minutes)} · ${String(course.modules.length)} modules · ${String(lessons)} lessons`}>
              <p className="screen-measure">{course.frame.description}</p>
              <KeyValueList
                layout="stacked"
                items={[
                  { id: "audience", term: "Audience", value: course.frame.audience },
                  {
                    id: "outcomes",
                    term: "By the end, players can",
                    value: (
                      <ul className="screen-list">
                        {course.frame.outcomes.map((outcome) => (
                          <li key={outcome}>{outcome}</li>
                        ))}
                      </ul>
                    ),
                  },
                  {
                    id: "prerequisites",
                    term: "Before starting",
                    value: (
                      <ul className="screen-list">
                        {course.frame.prerequisites.map((item) => (
                          <li key={item}>{item}</li>
                        ))}
                      </ul>
                    ),
                  },
                ]}
              />
            </Panel>
            <Panel
              title="Pathway"
              description="Modules in the order learners take them"
              actions={
                <LinkButton to={`${base}/curriculum`} variant="quiet" icon={icons.curriculum}>
                  {designer ? "Edit curriculum" : "Open curriculum"}
                </LinkButton>
              }
            >
              <ol className="overview-pathway">
                {course.frame.pathway.map((stage) => (
                  <li key={stage.stage} className="overview-pathway__stage">
                    <h3 className="overview-pathway__title">{stage.stage}</h3>
                    <p className="screen-small screen-muted">{stage.summary}</p>
                    <ul className="overview-pathway__modules">
                      {stage.module_ids.map((moduleId) => {
                        const module = course.modules?.find((m) => m.id === moduleId);
                        if (!module) return null;
                        const minutes = module.lessons.reduce((sum, lesson) => sum + (lesson.estimated_minutes ?? 0), 0);
                        return (
                          <li key={module.id} className="overview-module">
                            <span className="overview-module__order" aria-hidden="true">
                              {module.order}
                            </span>
                            <span className="overview-module__text">
                              <Link className="screen-link" to={`${base}/curriculum#${module.id}`}>
                                Module {module.order}: {module.title}
                              </Link>
                              <span className="screen-small screen-muted">
                                {module.lessons.length} lessons · {formatMinutes(minutes)}
                              </span>
                            </span>
                          </li>
                        );
                      })}
                    </ul>
                  </li>
                ))}
              </ol>
            </Panel>
          </div>

          <div className="screen-stack screen-stack--loose">
            {qa && (
              <Panel
                title="QA summary"
                description={`${String(qa.summary.passed)} checks passed`}
              >
                <ul className="overview-qa">
                  <li className="overview-qa__row overview-qa__row--high">
                    <Icon icon={icons.error} />
                    <span>
                      <span className="screen-strong screen-numeric">{failures}</span> high severity
                    </span>
                  </li>
                  <li className="overview-qa__row">
                    <Icon icon={icons.warning} />
                    <span>
                      <span className="screen-strong screen-numeric">{others}</span> lower severity
                    </span>
                  </li>
                  <li className="overview-qa__row">
                    <Icon icon={icons.unverified} />
                    <span>
                      <span className="screen-strong screen-numeric">{qa.summary.unverified_claims}</span> unverified claims
                    </span>
                  </li>
                </ul>
                <div>
                  <LinkButton to={`${base}/review`} variant="secondary" icon={icons.review}>
                    Open QA and review
                  </LinkButton>
                </div>
              </Panel>
            )}
            <Panel title="Cost so far">
              <p className="overview-cost">
                <span className="overview-cost__value">{formatUsd(cost)}</span>
                <span className="screen-small screen-muted">
                  estimated, across {runs.length} {runs.length === 1 ? "run" : "runs"}
                </span>
              </p>
              <div>
                <LinkButton to={`${base}/history`} variant="secondary" icon={icons.history}>
                  See history
                </LinkButton>
              </div>
            </Panel>
            <Panel title="Objectives">
              <ol className="overview-objectives">
                {course.frame.objectives.map((objective) => (
                  <li key={objective.id}>
                    <span className="screen-chip">{objective.id}</span>
                    <span className="screen-small">{objective.text}</span>
                  </li>
                ))}
              </ol>
            </Panel>
          </div>
        </div>
      )}
    </div>
  );
}
