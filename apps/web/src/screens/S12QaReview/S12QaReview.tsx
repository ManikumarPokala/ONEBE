import { useRef, type ReactNode } from "react";
import { Link } from "react-router";

import {
  Alert,
  Button,
  Dialog,
  Icon,
  icons,
  KeyValueList,
  LinkButton,
  PageHeader,
  Panel,
  Skeleton,
  StatusBadge,
  TextArea,
} from "../../components";
import { formatDay, formatDayTime, QA_CATEGORY_LABELS, SEVERITY_LABELS } from "../format";
import { LoadError, Loading } from "../shared/parts";
import type { Course, LoadState, QaCheck, QaReport, QaSeverity, ReviewDecision, User } from "../types";
import "../../components/internal/utilities.css";
import "../screens.css";
import "./S12QaReview.css";

/** What a reviewer needs to judge the course in context (USER_RESEARCH.md; UI_UX_GUIDELINES J2). */
export interface ReviewContext {
  /** The review round. UI only: no review history in the contract yet (gap G5). */
  round: number;
  /** Who created the course. UI only until the creator fields exist (gap G5). */
  designer: string;
  /** The pack's patch version now (`GamePackSummary.patch_version`). */
  currentPatch: string;
  /** Lessons changed since the last round, as labels. UI only: needs version history (gap G10). */
  changedSinceLastRound?: readonly string[];
}

export interface S12QaReviewProps {
  user: User;
  state: LoadState;
  course: Course;
  gameName: string;
  report?: QaReport;
  context: ReviewContext;
  /** The lesson each scene belongs to, so scene checks can link to the video workspace. */
  sceneLessons?: Readonly<Record<string, string>>;
  /** Name of the reviewer who decided, for the designer's view. */
  reviewerName?: string;
  comment?: string;
  /** "Add a comment" when Request changes or Reject is chosen without one. */
  commentError?: string;
  /** The decision waiting for confirmation. */
  confirm?: ReviewDecision;
  submitting?: boolean;
  /** Inline error rendered inside the confirmation dialog when submitting fails. */
  confirmError?: string;
  /** Optional extra controls rendered inside the decision panel above action buttons. */
  decisionExtra?: ReactNode;
  /** Optional action rendered inside the changes-requested alert (e.g. Designer resubmit). */
  resubmitAction?: ReactNode;
  /** When set, replaces the interactive decision form until backend review submission ships. */
  decisionUnavailableReason?: string;
  onCommentChange?: (text: string) => void;
  onDecide?: (decision: ReviewDecision) => void;
  onConfirm?: () => void;
  onCancelConfirm?: () => void;
  onRetry?: () => void;
}

const SEVERITY_ORDER: Record<QaSeverity, number> = { critical: 0, high: 1, medium: 2, low: 3, info: 4 };

/** Unverified claims first, then by severity (UI_UX_GUIDELINES J2). */
function orderChecks(checks: readonly QaCheck[]): QaCheck[] {
  return [...checks].sort((a, b) => {
    const claims = Number(b.category === "unverified_claims") - Number(a.category === "unverified_claims");
    return claims !== 0 ? claims : SEVERITY_ORDER[a.severity] - SEVERITY_ORDER[b.severity];
  });
}

function severityIcon(severity: QaSeverity) {
  if (severity === "critical" || severity === "high") return icons.error;
  if (severity === "medium") return icons.warning;
  return icons.info;
}

const DIALOG: Record<ReviewDecision, { title: string; body: (designer: string) => string; confirm: string }> = {
  approved: {
    title: "Approve this course?",
    body: (designer) =>
      `The course moves to Approved and ${designer} can export it. Your comment, if you added one, is saved with the decision.`,
    confirm: "Approve course",
  },
  changes_requested: {
    title: "Request changes?",
    body: (designer) =>
      `The course goes back to ${designer} with your comment. It returns to your review list once the changes are made.`,
    confirm: "Request changes",
  },
  rejected: {
    title: "Reject this course?",
    body: (designer) =>
      `Rejecting is final for this course: it can't be fixed and sent back for review. ${designer} sees your comment and can start a new course with the same inputs.`,
    confirm: "Reject course",
  },
};

/**
 * S12 QA and review (WIREFRAMES §2). Everyone sees the QA checks, unverified claims first, each
 * with a link to where it is. Domain Reviewers decide here; each decision is confirmed first.
 */
export function S12QaReview({
  user,
  state,
  course,
  gameName,
  report,
  context,
  sceneLessons = {},
  reviewerName = "The Domain Reviewer",
  comment = "",
  commentError,
  confirm,
  submitting = false,
  confirmError,
  decisionExtra,
  resubmitAction,
  decisionUnavailableReason,
  onCommentChange,
  onDecide,
  onConfirm,
  onCancelConfirm,
  onRetry,
}: S12QaReviewProps) {
  const cancelRef = useRef<HTMLButtonElement>(null);
  const reviewer = user.roles.includes("reviewer");
  const designer = user.roles.includes("designer");
  const base = `/courses/${course.id}`;
  const title = course.frame?.title ?? course.input.topic;

  const lessonLabels = new Map<string, string>();
  for (const module of course.modules ?? []) {
    for (const lesson of module.lessons) lessonLabels.set(lesson.id, `Lesson ${String(module.order)}.${String(lesson.order)}`);
  }

  const location = (check: QaCheck): { label: string; to: string } | null => {
    const target = check.target;
    if (!target) return null;
    switch (target.kind) {
      case "lesson":
        return { label: `Open ${(lessonLabels.get(target.id) ?? "the lesson").toLowerCase()}`, to: `${base}/lessons/${target.id}` };
      case "scene": {
        const lessonId = sceneLessons[target.id];
        return lessonId ? { label: `Open the scene in ${(lessonLabels.get(lessonId) ?? "the lesson").toLowerCase()}`, to: `${base}/lessons/${lessonId}/video` } : null;
      }
      case "assessment_item":
        return { label: "Open assessments", to: `${base}/assessments` };
      case "module":
        return { label: "Open curriculum", to: `${base}/curriculum` };
      default:
        return check.category === "objective_coverage" ? { label: "Open assessments", to: `${base}/assessments` } : { label: "Open overview", to: base };
    }
  };

  const header = (
    <PageHeader
      breadcrumb={[{ label: "Courses", to: "/" }, { label: title, to: base }, { label: "QA and review" }]}
      title="QA and review"
      status={<StatusBadge status={course.status} />}
      meta={
        report && state === "ready"
          ? `Round ${String(context.round)} · QA checked ${formatDayTime(report.generated_at)} · course version ${String(report.course_version)}`
          : `Round ${String(context.round)}`
      }
      actions={
        <LinkButton to={`${base}/preview`} variant="secondary" icon={icons.preview}>
          Preview course
        </LinkButton>
      }
    />
  );

  if (state === "error") {
    return (
      <div className="screen">
        {header}
        <LoadError title="We couldn't load the QA report." onRetry={onRetry} parent={{ to: base, label: "Back to the course" }}>
          Check your connection, then try again. No review decision has been recorded.
        </LoadError>
      </div>
    );
  }

  if (state === "loading" || !report) {
    return (
      <div className="screen">
        {header}
        <Loading label="Loading the QA report" className="screen-columns">
          <div className="screen-stack">
            {[0, 1, 2, 3].map((n) => (
              <Skeleton key={n} shape="block" height="var(--onebe-space-64)" />
            ))}
          </div>
          <Skeleton shape="block" height="calc(var(--onebe-space-80) + var(--onebe-space-80) + var(--onebe-space-80))" />
        </Loading>
      </div>
    );
  }

  const checks = orderChecks(report.checks);
  const patchChanged = context.currentPatch !== course.game_patch_version;
  const objectiveText = new Map((course.frame?.objectives ?? []).map((o) => [o.id, o.text]));
  const decided = report.review.status === "approved" || report.review.status === "rejected" || report.review.status === "changes_requested";
  const canDecide = reviewer && course.status === "in_review" && !decided;
  const dialog = confirm ? DIALOG[confirm] : undefined;

  return (
    <div className="screen">
      {header}

      {report.review.status === "approved" && (
        <Alert
          tone="success"
          title={`Approved on ${formatDay(report.review.decided_at ?? report.generated_at)}`}
          action={
            reviewer ? (
              <LinkButton to="/review" variant="secondary" icon={icons.review}>
                Back to the review list
              </LinkButton>
            ) : (
              <LinkButton to={`${base}/export`} variant="secondary" icon={icons.download}>
                Go to export
              </LinkButton>
            )
          }
        >
          {reviewer ? "The course designer can now export it." : `${reviewerName} approved this course. It can be exported now.`}
        </Alert>
      )}

      {report.review.status === "changes_requested" && (
        <Alert tone="warning" title={`${reviewerName} asked for changes`} action={resubmitAction}>
          <p className="screen-measure">{report.review.comment}</p>
          {report.review.lesson_comments && report.review.lesson_comments.length > 0 && (
            <ul className="screen-plain-list">
              {report.review.lesson_comments.map((entry, idx) => (
                <li key={`${entry.lesson_id}-${String(idx)}`} className="screen-small">
                  <strong>{lessonLabels.get(entry.lesson_id) ?? entry.lesson_id}:</strong> {entry.comment}
                </li>
              ))}
            </ul>
          )}
          <p className="screen-small">
            {designer
              ? "Open each issue below, fix it, then the course goes back for review."
              : "The course is back with its designer. It returns for review once the changes are made."}
          </p>
        </Alert>
      )}

      {report.review.status === "rejected" && (
        <Alert tone="danger" title={`${reviewerName} rejected this course`}>
          {report.review.comment && <p className="screen-measure">{report.review.comment}</p>}
          {report.review.lesson_comments && report.review.lesson_comments.length > 0 && (
            <ul className="screen-plain-list">
              {report.review.lesson_comments.map((entry, idx) => (
                <li key={`${entry.lesson_id}-${String(idx)}`} className="screen-small">
                  <strong>{lessonLabels.get(entry.lesson_id) ?? entry.lesson_id}:</strong> {entry.comment}
                </li>
              ))}
            </ul>
          )}
          <p className="screen-small">
            This rejection is final for this course. Start a new course if you want to revise and try again.
          </p>
        </Alert>
      )}

      {report.review.self_approval === true && (
        <Alert tone="info" title="Same-account review disclosure">
          This review decision was recorded by the same user account that authored or ran generation for the course.
        </Alert>
      )}

      <div className="review-layout">
        <div className="review-context">
          <Panel title="Review context">
            {patchChanged && (
              <Alert tone="warning" title={`${gameName} is now on patch ${context.currentPatch}`}>
                This course was generated on patch {course.game_patch_version}. Check claims that depend on the patch before approving.
              </Alert>
            )}
            <KeyValueList
              layout="stacked"
              items={[
                {
                  id: "patch",
                  term: "Generated on",
                  value: `${gameName} patch ${course.game_patch_version}${patchChanged ? "" : " (current)"}`,
                },
                { id: "designer", term: "Course designer", value: context.designer },
                {
                  id: "changed",
                  term: context.round > 1 ? `Changed since round ${String(context.round - 1)}` : "Round",
                  value:
                    context.round > 1
                      ? context.changedSinceLastRound && context.changedSinceLastRound.length > 0
                        ? context.changedSinceLastRound.join(", ")
                        : "No lessons changed"
                      : "First review",
                },
              ]}
            />
          </Panel>
        </div>
        <div className="screen-stack screen-stack--loose review-main">
          <Panel
            tone="flush"
            title={checks.length > 0 ? `Open QA checks (${String(checks.length)})` : "QA checks"}
            description={checks.length > 0 ? "Unverified claims first, then by severity. Each opens where the issue is." : undefined}
          >
            {checks.length === 0 ? (
              <div className="review-passed">
                <Icon icon={icons.success} size="lg" />
                <div>
                  <p className="screen-strong">All checks passed.</p>
                  <p className="screen-small screen-muted">
                    {report.summary.passed} checks ran on version {report.course_version}. No claims are unverified and every objective has
                    an assessment.
                  </p>
                </div>
              </div>
            ) : (
              <ul className="screen-rows">
                {checks.map((check, index) => {
                  const where = location(check);
                  return (
                    <li key={`${check.check_id}-${String(index)}`} className={`review-check review-check--${check.severity}`}>
                      <span className="review-check__severity">
                        <Icon icon={severityIcon(check.severity)} size="sm" />
                        {SEVERITY_LABELS[check.severity]}
                      </span>
                      <div className="screen-rows__main">
                        <span className="screen-strong">{check.message}</span>
                        <span className="screen-small screen-muted">
                          {QA_CATEGORY_LABELS[check.category]}
                          {typeof check.measured === "number" && check.check_id === "captions.line_length" && ` · ${String(check.measured)} characters`}
                        </span>
                      </div>
                      {where && (
                        <div className="screen-rows__end">
                          <LinkButton to={where.to} variant="quiet">
                            {where.label}
                          </LinkButton>
                        </div>
                      )}
                    </li>
                  );
                })}
              </ul>
            )}
          </Panel>

          {canDecide &&
            (decisionUnavailableReason ? (
              <Panel title="Domain review decision">
                <Alert tone="info">{decisionUnavailableReason}</Alert>
              </Panel>
            ) : (
              <Panel title="Your decision" description="For the whole course. Your comment goes to the course designer with the decision.">
                <TextArea
                  label="Comment"
                  hint="Required for Request changes and Reject: say what to change, or why."
                  rows={4}
                  maxLength={4000}
                  value={comment}
                  error={commentError}
                  onChange={(event) => onCommentChange?.(event.target.value)}
                />
                {decisionExtra}
                <div className="screen-actions screen-actions--split">
                  <Button variant="secondary" onClick={() => onDecide?.("rejected")}>
                    Reject
                  </Button>
                  <span className="screen-actions">
                    <Button variant="secondary" onClick={() => onDecide?.("changes_requested")}>
                      Request changes
                    </Button>
                    <Button variant="primary" icon={icons.success} onClick={() => onDecide?.("approved")}>
                      Approve course
                    </Button>
                  </span>
                </div>
              </Panel>
            ))}
        </div>

        <div className="screen-stack review-aside">
          <Panel title="Summary">
            <KeyValueList
              items={[
                { id: "passed", term: "Checks passed", value: report.summary.passed, numeric: true },
                { id: "failures", term: "Failures", value: report.summary.failures, numeric: true },
                { id: "warnings", term: "Warnings", value: report.summary.warnings, numeric: true },
                { id: "claims", term: "Unverified claims", value: report.summary.unverified_claims, numeric: true },
              ]}
            />
          </Panel>

          <Panel title="Objective coverage" description="Each objective needs a lesson and an assessment item.">
            <ul className="screen-plain-list review-coverage">
              {report.objective_coverage.map((row) => (
                <li key={row.objective_id} className={row.covered ? "review-coverage__row" : "review-coverage__row review-coverage__row--gap"}>
                  <Icon icon={row.covered ? icons.success : icons.warning} size="sm" />
                  <span>
                    <span className="screen-small">{objectiveText.get(row.objective_id) ?? row.objective_id}</span>
                    <span className="screen-caption">
                      {row.lesson_ids.length} {row.lesson_ids.length === 1 ? "lesson" : "lessons"} · {row.assessment_item_ids.length}{" "}
                      {row.assessment_item_ids.length === 1 ? "assessment item" : "assessment items"}
                      {!row.covered && " · not assessed"}
                    </span>
                  </span>
                </li>
              ))}
            </ul>
            {designer && report.objective_coverage.some((row) => !row.covered) && (
              <Link className="screen-link screen-small" to={`${base}/assessments`}>
                Add assessment items
              </Link>
            )}
          </Panel>
        </div>
      </div>

      {dialog && confirm && (
        <Dialog
          open
          size="md"
          onClose={() => onCancelConfirm?.()}
          title={dialog.title}
          description={dialog.body(context.designer)}
          initialFocusRef={cancelRef}
          actions={
            <>
              <Button ref={cancelRef} variant="secondary" onClick={onCancelConfirm}>
                Cancel
              </Button>
              <Button
                variant={confirm === "rejected" ? "danger" : "primary"}
                onClick={onConfirm}
                pending={submitting}
                pendingLabel="Saving decision"
              >
                {dialog.confirm}
              </Button>
            </>
          }
        >
          {confirmError || comment.trim() !== "" ? (
            <>
              {confirmError && (
                <Alert tone="danger" announce>
                  {confirmError}
                </Alert>
              )}
              {comment.trim() !== "" && (
                <blockquote className="review-quote">
                  <p className="screen-small">{comment}</p>
                </blockquote>
              )}
            </>
          ) : undefined}
        </Dialog>
      )}
    </div>
  );
}
