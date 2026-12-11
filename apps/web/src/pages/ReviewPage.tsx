import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useParams } from "react-router";

import { api, ApiError, type ReviewComment, type ReviewDecision, type User } from "../api";
import { Alert, Button, Checkbox, Select, TextField } from "../components";
import { S12QaReview } from "../screens/S12QaReview/S12QaReview";
import { emptyCoursePlaceholder, formatGameName, useCourseBase } from "./courseHelpers";
import { extractProblemMessage } from "./errorHelpers";
import { ShellLayout } from "./ShellLayout";

interface LessonOption {
  value: string;
  label: string;
}

function ReviewPageInner({ courseId, user }: { courseId: string; user: User }) {
  const queryClient = useQueryClient();
  const { packsQuery, courseQuery, activeRun } = useCourseBase(courseId);

  const [comment, setComment] = useState("");
  const [commentError, setCommentError] = useState<string | undefined>();
  const [confirm, setConfirm] = useState<ReviewDecision | undefined>();
  const [confirmError, setConfirmError] = useState<string | undefined>();
  const [mapLayoutVerified, setMapLayoutVerified] = useState(false);
  const [mapVerifyError, setMapVerifyError] = useState<string | undefined>();
  const [lessonComments, setLessonComments] = useState<ReviewComment[]>([]);
  const [selectedLessonId, setSelectedLessonId] = useState("");
  const [lessonNote, setLessonNote] = useState("");
  const [lessonNoteError, setLessonNoteError] = useState<string | undefined>();
  const [resubmitError, setResubmitError] = useState<string | undefined>();

  const qaQuery = useQuery({
    queryKey: ["course-qa", courseId],
    queryFn: () => api.getQaReport(courseId),
    enabled: Boolean(courseId),
    retry: (count, error) => !(error instanceof ApiError && error.status === 404) && count < 1,
  });

  const versionsQuery = useQuery({
    queryKey: ["course-versions", courseId],
    queryFn: () => api.listVersions(courseId),
    enabled: Boolean(courseId),
  });

  const versions = versionsQuery.data ?? [];
  const latestVersion = versions[0]?.version;
  const priorReviewVersion =
    latestVersion !== undefined
      ? versions.find(
          (v) =>
            v.version !== latestVersion &&
            v.reason.startsWith("review.") &&
            v.reason !== "review.resubmitted",
        )?.version
      : undefined;
  const previousVersion =
    priorReviewVersion ??
    (latestVersion !== undefined ? versions.find((v) => v.version !== latestVersion)?.version : undefined);

  const qaReport = qaQuery.data;
  const round =
    qaReport?.review.round !== undefined
      ? qaReport.review.status === "pending"
        ? qaReport.review.round + 1
        : qaReport.review.round
      : 1;

  const diffQuery = useQuery({
    queryKey: ["course-version-diff", courseId, previousVersion, latestVersion],
    queryFn: () =>
      api.compareVersions(courseId, previousVersion ?? 1, latestVersion ?? 1),
    enabled:
      Boolean(courseId) &&
      round > 1 &&
      previousVersion !== undefined &&
      latestVersion !== undefined &&
      previousVersion !== latestVersion,
  });

  const invalidateReviewQueries = async () => {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: ["course", courseId] }),
      queryClient.invalidateQueries({ queryKey: ["course-qa", courseId] }),
      queryClient.invalidateQueries({ queryKey: ["course-versions", courseId] }),
      queryClient.invalidateQueries({ queryKey: ["courses"] }),
      queryClient.invalidateQueries({ queryKey: ["review-queue"] }),
    ]);
  };

  const reviewMutation = useMutation({
    mutationFn: (decision: ReviewDecision) => {
      const trimmed = comment.trim();
      return api.submitReview(courseId, {
        decision,
        ...(trimmed ? { comment: trimmed } : {}),
        ...(lessonComments.length > 0 ? { lesson_comments: lessonComments } : {}),
      });
    },
    onSuccess: async () => {
      setConfirm(undefined);
      setConfirmError(undefined);
      setComment("");
      setCommentError(undefined);
      setLessonComments([]);
      setLessonNote("");
      setLessonNoteError(undefined);
      setMapLayoutVerified(false);
      setMapVerifyError(undefined);
      setResubmitError(undefined);
      await invalidateReviewQueries();
    },
    onError: (err) => {
      setConfirmError(extractProblemMessage(err));
    },
  });

  const resubmitMutation = useMutation({
    mutationFn: () => api.submitForReview(courseId),
    onSuccess: async () => {
      setResubmitError(undefined);
      await invalidateReviewQueries();
    },
    onError: (err) => {
      setResubmitError(extractProblemMessage(err));
    },
  });

  const course = courseQuery.data ?? emptyCoursePlaceholder(courseId);
  const pack = packsQuery.data?.find((p) => p.id === course.input.game);
  const lessonOptions: LessonOption[] = [];
  const lessonTitleById = new Map<string, string>();
  for (const mod of course.modules ?? []) {
    for (const les of mod.lessons) {
      const label = `${String(mod.order)}.${String(les.order)} ${les.title}`;
      lessonOptions.push({ value: les.id, label });
      lessonTitleById.set(les.id, label);
    }
  }
  const activeLessonChoice = selectedLessonId || lessonOptions[0]?.value || "";

  const loadState =
    courseQuery.isError || qaQuery.isError
      ? "error"
      : courseQuery.isPending || qaQuery.isPending
        ? "loading"
        : "ready";

  const handleAddLessonComment = () => {
    setLessonNoteError(undefined);
    if (!activeLessonChoice) {
      setLessonNoteError("Select a lesson first.");
      return;
    }
    const trimmed = lessonNote.trim();
    if (!trimmed) {
      setLessonNoteError("Enter a lesson note before adding it.");
      return;
    }
    setLessonComments((prev) => [
      ...prev.filter((entry) => entry.lesson_id !== activeLessonChoice),
      { lesson_id: activeLessonChoice, comment: trimmed },
    ]);
    setLessonNote("");
  };

  const handleDecide = (decision: ReviewDecision) => {
    setCommentError(undefined);
    setMapVerifyError(undefined);
    setConfirmError(undefined);

    if ((decision === "changes_requested" || decision === "rejected") && comment.trim() === "") {
      setCommentError("Add a comment that says what to change or why. The course designer sees it with your decision.");
      return;
    }
    if (decision === "approved" && !mapLayoutVerified) {
      setMapVerifyError(
        "Confirm that you checked lesson claims and spatial/map layout callouts against the current patch before approving.",
      );
      return;
    }
    setConfirm(decision);
  };

  const decisionExtra = (
    <div className="screen-stack">
      {lessonOptions.length > 0 && (
        <div className="screen-stack">
          <p className="screen-strong">Per-lesson comments (optional)</p>
          <div className="screen-columns">
            <Select
              label="Lesson"
              options={lessonOptions}
              value={activeLessonChoice}
              onChange={(event) => {
                setSelectedLessonId(event.target.value);
              }}
            />
            <TextField
              label="Lesson comment"
              placeholder="Note a tactical claim or adjustment for this lesson"
              maxLength={2000}
              value={lessonNote}
              error={lessonNoteError}
              onChange={(event) => {
                setLessonNote(event.target.value);
                if (lessonNoteError) setLessonNoteError(undefined);
              }}
            />
          </div>
          <div>
            <Button variant="secondary" onClick={handleAddLessonComment}>
              Add lesson comment
            </Button>
          </div>
          {lessonComments.length > 0 && (
            <ul className="screen-plain-list">
              {lessonComments.map((entry) => (
                <li key={entry.lesson_id} className="screen-actions">
                  <span className="screen-small">
                    <strong>{lessonTitleById.get(entry.lesson_id) ?? entry.lesson_id}:</strong> {entry.comment}
                  </span>
                  <Button
                    variant="quiet"
                    onClick={() => {
                      setLessonComments((prev) => prev.filter((item) => item.lesson_id !== entry.lesson_id));
                    }}
                  >
                    Remove
                  </Button>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}

      <div className="screen-stack">
        <Checkbox
          checked={mapLayoutVerified}
          onChange={(event) => {
            setMapLayoutVerified(event.target.checked);
            if (event.target.checked && mapVerifyError) setMapVerifyError(undefined);
          }}
          label="I verified map/spatial callouts, generic terminology, and verified claims for this patch before approving."
          hint="Required before clicking Approve course (Domain Reviewer spatial & accuracy check)."
        />
        {mapVerifyError && (
          <Alert tone="danger" announce>
            {mapVerifyError}
          </Alert>
        )}
      </div>
    </div>
  );

  const resubmitAction =
    user.roles.includes("designer") && course.status === "changes_requested" ? (
      <Button
        variant="primary"
        pending={resubmitMutation.isPending}
        pendingLabel="Submitting for review"
        onClick={() => {
          setResubmitError(undefined);
          resubmitMutation.mutate();
        }}
      >
        Submit for review
      </Button>
    ) : undefined;

  return (
    <ShellLayout user={user} course={courseQuery.data} activeRun={activeRun}>
      {resubmitError && (
        <Alert tone="danger" announce>
          {resubmitError}
        </Alert>
      )}
      <S12QaReview
        user={user}
        state={loadState}
        course={course}
        gameName={formatGameName(packsQuery.data, course.input.game)}
        report={qaReport}
        context={{
          round,
          designer: "Course Designer",
          currentPatch: pack?.patch_version ?? course.game_patch_version,
          changedSinceLastRound:
            round > 1
              ? (diffQuery.data?.lesson_changes ?? []).map((change) => change.title)
              : undefined,
        }}
        comment={comment}
        commentError={commentError}
        confirm={confirm}
        confirmError={confirmError}
        submitting={reviewMutation.isPending}
        decisionExtra={decisionExtra}
        resubmitAction={resubmitAction}
        onCommentChange={(text) => {
          setComment(text);
          if (commentError) setCommentError(undefined);
        }}
        onDecide={handleDecide}
        onConfirm={() => {
          if (confirm) reviewMutation.mutate(confirm);
        }}
        onCancelConfirm={() => {
          if (!reviewMutation.isPending) {
            setConfirm(undefined);
            setConfirmError(undefined);
          }
        }}
        onRetry={() => {
          void courseQuery.refetch();
          void qaQuery.refetch();
        }}
      />
    </ShellLayout>
  );
}

export function ReviewPage({ user }: { user: User }) {
  const { courseId = "" } = useParams();
  return <ReviewPageInner key={courseId} courseId={courseId} user={user} />;
}
