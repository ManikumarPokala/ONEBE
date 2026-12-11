import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router";

import { api, ApiError, type ClaimEdit, type Lesson, type LessonEdit, type User } from "../api";
import { Alert } from "../components/Alert/Alert";
import { Button } from "../components/Button/Button";
import { Checkbox } from "../components/Choice/Checkbox";
import { Dialog } from "../components/Dialog/Dialog";
import { TextArea } from "../components/Field/TextArea";
import { TextField } from "../components/Field/TextField";
import { icons } from "../components/icons";
import { Panel } from "../components/Panel/Panel";
import { S08LessonEditor } from "../screens/S08LessonEditor/S08LessonEditor";
import type { LessonOutline, SaveState } from "../screens/types";
import { emptyCoursePlaceholder, formatGameName, placeholderLesson, useCourseBase } from "./courseHelpers";
import { extractProblemMessage, isCourseEditable } from "./errorHelpers";
import { ShellLayout } from "./ShellLayout";

function flattenLessons(course: ReturnType<typeof emptyCoursePlaceholder> | undefined): (LessonOutline & { number: string })[] {
  if (!course?.modules) return [];
  return course.modules.flatMap((mod) =>
    mod.lessons.map((les) => ({
      ...les,
      number: `${String(mod.order)}.${String(les.order)}`,
    })),
  );
}

function toLessonEdit(lesson: Lesson): LessonEdit {
  const claims: ClaimEdit[] = lesson.claims.map((c) => ({
    text: c.text,
    ...(c.verification.source_ids?.length ? { source_ids: [...c.verification.source_ids] } : {}),
  }));
  return {
    base_version: lesson.meta.version,
    title: lesson.title,
    objective_ids: [...lesson.objective_ids],
    ...(lesson.estimated_minutes !== undefined ? { estimated_minutes: lesson.estimated_minutes } : {}),
    explanation: lesson.explanation,
    examples: lesson.examples.map((e) => ({ ...e })),
    tactical_breakdowns: lesson.tactical_breakdowns.map((tb) => ({ ...tb, steps: [...tb.steps] })),
    drills: lesson.drills.map((d) => ({ ...d, instructions: [...d.instructions] })),
    training_routines: lesson.training_routines.map((tr) => ({
      ...tr,
      blocks: tr.blocks.map((b) => ({ ...b })),
    })),
    scenarios: lesson.scenarios.map((sc) => ({
      ...sc,
      decision_points: sc.decision_points.map((dp) => ({ ...dp })),
    })),
    claims,
  };
}

function validateLessonDraft(draft: LessonEdit): { block: "tactical_breakdowns" | "drills"; message: string } | null {
  for (const tb of draft.tactical_breakdowns) {
    if (!tb.title.trim() || !tb.situation.trim() || !tb.key_takeaway.trim() || tb.steps.some((s) => !s.trim())) {
      return {
        block: "tactical_breakdowns",
        message: "Every tactical breakdown title, situation, step, and takeaway must be non-blank.",
      };
    }
  }
  for (const d of draft.drills) {
    if (!d.title.trim() || !d.success_criteria.trim() || d.duration_minutes < 1 || d.instructions.some((s) => !s.trim())) {
      return {
        block: "drills",
        message: "Every drill title, instruction step, duration, and success criterion must be valid.",
      };
    }
  }
  return null;
}

function LessonEditorInner({ courseId, lessonId, user }: { courseId: string; lessonId: string; user: User }) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { packsQuery, courseQuery, activeRun } = useCourseBase(courseId);
  const gameId = courseQuery.data?.input.game ?? "";
  const canEdit = user.roles.includes("designer") && isCourseEditable(courseQuery.data?.status);

  const packDetailQuery = useQuery({
    queryKey: ["game-pack", gameId],
    queryFn: () => api.getGamePack(gameId),
    enabled: Boolean(gameId),
  });

  const lessonQuery = useQuery({
    queryKey: ["lesson", courseId, lessonId],
    queryFn: () => api.getLesson(courseId, lessonId),
    enabled: Boolean(courseId && lessonId),
  });

  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState<LessonEdit | null>(null);
  const [minutesInput, setMinutesInput] = useState<string | null>(null);
  const [save, setSave] = useState<SaveState>("saved");
  const [validationError, setValidationError] = useState<string | undefined>(undefined);
  const [invalidBlock, setInvalidBlock] = useState<{ block: "tactical_breakdowns" | "drills"; message: string } | undefined>(
    undefined,
  );
  const [conflictDraft, setConflictDraft] = useState<LessonEdit | null>(null);

  const [sourceModalClaim, setSourceModalClaim] = useState<string | null>(null);
  const [selectedSources, setSelectedSources] = useState<string[]>([]);
  const [sourceError, setSourceError] = useState<string | undefined>(undefined);

  const [newClaimModal, setNewClaimModal] = useState(false);
  const [newClaimText, setNewClaimText] = useState("");
  const [newClaimSources, setNewClaimSources] = useState<string[]>([]);
  const [claimError, setClaimError] = useState<string | undefined>(undefined);

  const [regenOpen, setRegenOpen] = useState(false);
  const [regenInstructions, setRegenInstructions] = useState("");
  const [regenError, setRegenError] = useState<string | undefined>(undefined);

  const timerRef = useRef<number | null>(null);
  const revRef = useRef(0);
  const submittedRevRef = useRef(0);
  const inFlightRef = useRef(false);
  const pendingRef = useRef<{ edit: LessonEdit; revision: number } | null>(null);
  const latestDraftRef = useRef<LessonEdit | null>(null);
  const latestVersionRef = useRef<number | null>(null);

  const clearTimer = useCallback(() => {
    if (timerRef.current !== null) {
      window.clearTimeout(timerRef.current);
      timerRef.current = null;
    }
  }, []);

  useEffect(() => () => {
    clearTimer();
  }, [clearTimer]);

  const saveMutation = useMutation({
    mutationFn: async (vars: { edit: LessonEdit; revision: number; closeModal?: () => void }) =>
      api.updateLesson(courseId, lessonId, vars.edit),
    onMutate: () => {
      inFlightRef.current = true;
      setSave("saving");
      setValidationError(undefined);
      setInvalidBlock(undefined);
    },
    onSuccess: (updated, vars) => {
      inFlightRef.current = false;
      latestVersionRef.current = updated.meta.version;
      vars.closeModal?.();
      queryClient.setQueryData(["lesson", courseId, lessonId], updated);
      void queryClient.invalidateQueries({ queryKey: ["course", courseId] });
      void queryClient.invalidateQueries({ queryKey: ["course-qa", courseId] });
      void queryClient.invalidateQueries({ queryKey: ["course-versions", courseId] });

      const queued = pendingRef.current;
      pendingRef.current = null;
      if (queued || revRef.current > vars.revision) {
        const nextEditSrc = queued?.edit ?? latestDraftRef.current;
        const nextRev = queued?.revision ?? revRef.current;
        if (nextEditSrc) {
          const rebasedEdit: LessonEdit = { ...nextEditSrc, base_version: updated.meta.version };
          latestDraftRef.current = rebasedEdit;
          setDraft(rebasedEdit);
          submittedRevRef.current = nextRev;
          saveMutation.mutate({ edit: rebasedEdit, revision: nextRev });
          return;
        }
      }

      setSave("saved");
      setDraft(null);
      setMinutesInput(null);
      setConflictDraft(null);
    },
    onError: (err, vars) => {
      inFlightRef.current = false;
      pendingRef.current = null;
      setSave("error");
      if (err instanceof ApiError && err.status === 409) {
        vars.closeModal?.();
        setConflictDraft(vars.edit);
        return;
      }
      const msg = extractProblemMessage(err);
      if (sourceModalClaim !== null) {
        setSourceError(msg);
        return;
      }
      if (newClaimModal) {
        setClaimError(msg);
        return;
      }
      const firstPath = err instanceof ApiError ? err.problem?.errors?.[0]?.path ?? "" : "";
      if (firstPath.includes("tactical_breakdowns")) {
        setInvalidBlock({ block: "tactical_breakdowns", message: msg });
      } else if (firstPath.includes("drills")) {
        setInvalidBlock({ block: "drills", message: msg });
      } else {
        setValidationError(msg);
      }
    },
  });

  const regenMutation = useMutation({
    mutationFn: async () =>
      api.requestRegeneration(courseId, {
        target_kind: "lesson",
        target_id: lessonId,
        ...(regenInstructions.trim() ? { instructions: regenInstructions.trim() } : {}),
      }),
    onMutate: () => {
      setRegenError(undefined);
    },
    onSuccess: () => {
      setRegenOpen(false);
      setRegenInstructions("");
      setRegenError(undefined);
      void queryClient.invalidateQueries({ queryKey: ["course", courseId] });
      void queryClient.invalidateQueries({ queryKey: ["course-runs", courseId] });
    },
    onError: (err) => {
      setRegenError(extractProblemMessage(err));
    },
  });

  const dispatchSave = (edit: LessonEdit, revision: number, closeModal?: () => void) => {
    const baseVer = latestVersionRef.current ?? edit.base_version;
    const rebased: LessonEdit = { ...edit, base_version: baseVer };
    if (inFlightRef.current) {
      pendingRef.current = { edit: rebased, revision };
      return;
    }
    submittedRevRef.current = revision;
    saveMutation.mutate({ edit: rebased, revision, closeModal });
  };

  const scheduleAutosave = (nextDraft: LessonEdit, immediate = false, closeModal?: () => void) => {
    const nextRev = revRef.current + 1;
    revRef.current = nextRev;
    latestDraftRef.current = nextDraft;
    setDraft(nextDraft);
    clearTimer();
    const blockError = validateLessonDraft(nextDraft);
    if (blockError) {
      setInvalidBlock(blockError);
      setSave("error");
      return;
    }
    setInvalidBlock(undefined);
    setValidationError(undefined);
    setSave("saving");
    if (immediate) {
      dispatchSave(nextDraft, nextRev, closeModal);
      return;
    }
    timerRef.current = window.setTimeout(() => {
      const latest = latestDraftRef.current ?? nextDraft;
      dispatchSave(latest, revRef.current);
    }, 1000);
  };

  const course = courseQuery.data ?? emptyCoursePlaceholder(courseId);
  const flat = flattenLessons(courseQuery.data);
  const idx = flat.findIndex((item) => item.id === lessonId);
  const previous = idx > 0 ? flat[idx - 1] : undefined;
  const next = idx >= 0 && idx + 1 < flat.length ? flat[idx + 1] : undefined;
  const sources = (packDetailQuery.data?.knowledge_base ?? []).map(({ id, title }) => ({ id, title }));
  const kbEntries = packDetailQuery.data?.knowledge_base ?? [];

  const waitingForPack = Boolean(gameId) && packDetailQuery.isPending;
  const loadState =
    courseQuery.isError || lessonQuery.isError
      ? "error"
      : courseQuery.isPending || lessonQuery.isPending || waitingForPack
        ? "loading"
        : "ready";

  const activeDraft: LessonEdit | null = draft ?? (lessonQuery.data ? toLessonEdit(lessonQuery.data) : null);

  const displayLesson: Lesson = (() => {
    const baseLesson = lessonQuery.data ?? placeholderLesson(courseId, lessonId);
    if (!activeDraft) return baseLesson;
    return {
      ...baseLesson,
      title: activeDraft.title,
      objective_ids: activeDraft.objective_ids,
      estimated_minutes: activeDraft.estimated_minutes,
      explanation: activeDraft.explanation,
      examples: activeDraft.examples,
      tactical_breakdowns: activeDraft.tactical_breakdowns,
      drills: activeDraft.drills,
      training_routines: activeDraft.training_routines,
      scenarios: activeDraft.scenarios,
    };
  })();

  const editorSlot =
    canEdit && loadState === "ready" && activeDraft ? (
      <div className="screen-stack">
        <div className="screen-actions">
          <Button
            variant="secondary"
            icon={icons.edit}
            onClick={() => {
              setEditing((v) => !v);
            }}
          >
            {editing ? "Close editor" : "Edit lesson content"}
          </Button>
          {editing && (
            <>
              <Button
                variant="secondary"
                icon={icons.add}
                onClick={() => {
                  setNewClaimText("");
                  setNewClaimSources([]);
                  setClaimError(undefined);
                  setNewClaimModal(true);
                }}
              >
                Add claim
              </Button>
              <Button
                variant="primary"
                onClick={() => {
                  scheduleAutosave(activeDraft, true);
                }}
                disabled={saveMutation.isPending}
              >
                Save now
              </Button>
            </>
          )}
        </div>

        {editing && (
          <Panel title="Edit lesson fields" description="Changes autosave within 1 second">
            <div className="screen-stack">
              <TextField
                label="Lesson title"
                required
                value={activeDraft.title}
                maxLength={140}
                onChange={(e) => {
                  scheduleAutosave({ ...activeDraft, title: e.target.value });
                }}
              />
              <TextField
                label="Estimated minutes"
                type="number"
                min={1}
                max={240}
                value={minutesInput ?? String(activeDraft.estimated_minutes ?? 20)}
                onChange={(e) => {
                  const rawVal = e.target.value;
                  setMinutesInput(rawVal);
                  const parsed = Number.parseInt(rawVal, 10);
                  if (!Number.isNaN(parsed) && parsed >= 1 && parsed <= 240) {
                    scheduleAutosave({ ...activeDraft, estimated_minutes: parsed });
                  }
                }}
                onBlur={() => {
                  const parsed = Number.parseInt(minutesInput ?? "", 10);
                  const clamped = Number.isNaN(parsed) ? 20 : Math.max(1, Math.min(240, parsed));
                  setMinutesInput(String(clamped));
                  if (clamped !== activeDraft.estimated_minutes) {
                    scheduleAutosave({ ...activeDraft, estimated_minutes: clamped });
                  }
                }}
              />
              <TextArea
                label="Explanation"
                required
                rows={5}
                value={activeDraft.explanation}
                onChange={(e) => {
                  scheduleAutosave({ ...activeDraft, explanation: e.target.value });
                }}
              />
              {activeDraft.tactical_breakdowns[0] && (
                <div className="screen-stack screen-stack--tight">
                  <TextField
                    label="Tactical breakdown title"
                    value={activeDraft.tactical_breakdowns[0].title}
                    onChange={(e) => {
                      const nextTbs = activeDraft.tactical_breakdowns.map((tb, i) =>
                        i === 0 ? { ...tb, title: e.target.value } : tb,
                      );
                      scheduleAutosave({ ...activeDraft, tactical_breakdowns: nextTbs });
                    }}
                  />
                  {activeDraft.tactical_breakdowns[0].steps.map((stepText, stepIdx) => (
                    <TextField
                      key={stepIdx}
                      label={`Tactical step ${String(stepIdx + 1)}`}
                      value={stepText}
                      onChange={(e) => {
                        const nextTbs = activeDraft.tactical_breakdowns.map((tb, i) =>
                          i === 0
                            ? {
                                ...tb,
                                steps: tb.steps.map((s, si) => (si === stepIdx ? e.target.value : s)),
                              }
                            : tb,
                        );
                        scheduleAutosave({ ...activeDraft, tactical_breakdowns: nextTbs });
                      }}
                    />
                  ))}
                </div>
              )}
              {activeDraft.drills[0] && (
                <TextField
                  label="Primary drill title"
                  value={activeDraft.drills[0].title}
                  onChange={(e) => {
                    const nextDrills = activeDraft.drills.map((d, i) =>
                      i === 0 ? { ...d, title: e.target.value } : d,
                    );
                    scheduleAutosave({ ...activeDraft, drills: nextDrills });
                  }}
                />
              )}
            </div>
          </Panel>
        )}
      </div>
    ) : undefined;

  return (
    <ShellLayout user={user} course={courseQuery.data} activeRun={activeRun}>
      <S08LessonEditor
        user={user}
        state={loadState}
        course={course}
        gameName={formatGameName(packsQuery.data, course.input.game)}
        lesson={displayLesson}
        sources={sources}
        editable={canEdit}
        save={save}
        invalidBlock={invalidBlock}
        validationError={validationError}
        editorSlot={editorSlot}
        conflict={conflictDraft ? { by: "Another contributor", at: "just now" } : undefined}
        previous={previous}
        next={next}
        onRetry={() => {
          void courseQuery.refetch();
          void lessonQuery.refetch();
          if (gameId) void packDetailQuery.refetch();
        }}
        onRetrySave={() => {
          if (activeDraft) scheduleAutosave(activeDraft, true);
        }}
        onRegenerate={
          canEdit
            ? () => {
                setRegenInstructions("");
                setRegenError(undefined);
                setRegenOpen(true);
              }
            : undefined
        }
        onAddSource={
          canEdit
            ? (claimText) => {
                const existing = activeDraft?.claims.find((c) => c.text === claimText);
                setSelectedSources(existing?.source_ids ?? []);
                setSourceError(undefined);
                setSourceModalClaim(claimText);
              }
            : undefined
        }
        onMarkOpinion={
          canEdit
            ? (claimText) => {
                if (!activeDraft) return;
                const filtered = activeDraft.claims.filter((c) => c.text !== claimText);
                scheduleAutosave({ ...activeDraft, claims: filtered }, true);
              }
            : undefined
        }
        onConflictDiscardMine={() => {
          setConflictDraft(null);
          setDraft(null);
          setMinutesInput(null);
          setSave("saved");
          void lessonQuery.refetch();
        }}
        onConflictReview={() => {
          setConflictDraft(null);
          void navigate(`/courses/${courseId}/history`);
        }}
        onConflictKeepMine={() => {
          if (!conflictDraft) return;
          void api
            .getLesson(courseId, lessonId)
            .then((latest) => {
              latestVersionRef.current = latest.meta.version;
              dispatchSave({ ...conflictDraft, base_version: latest.meta.version }, revRef.current);
            })
            .catch((err: unknown) => {
              setValidationError(extractProblemMessage(err));
            });
        }}
      >
        <Dialog
          open={regenOpen}
          size="md"
          onClose={() => {
            setRegenOpen(false);
          }}
          title={`Regenerate ${displayLesson.title}?`}
          description="Only this lesson is regenerated with the Refinement agent; all other lessons and assessments remain unchanged."
          actions={
            <>
              <Button
                variant="secondary"
                onClick={() => {
                  setRegenOpen(false);
                }}
              >
                Cancel
              </Button>
              <Button
                variant="primary"
                icon={icons.regenerate}
                disabled={regenMutation.isPending}
                onClick={() => {
                  regenMutation.mutate();
                }}
              >
                Regenerate lesson
              </Button>
            </>
          }
        >
          <div className="screen-stack">
            {regenError && (
              <Alert tone="danger" announce>
                {regenError}
              </Alert>
            )}
            <TextArea
              label="Instructions (optional)"
              rows={3}
              value={regenInstructions}
              maxLength={2000}
              hint="Describe what to improve or emphasize in this lesson."
              onChange={(e) => {
                setRegenInstructions(e.target.value);
              }}
            />
          </div>
        </Dialog>

        <Dialog
          open={sourceModalClaim !== null}
          size="md"
          onClose={() => {
            setSourceModalClaim(null);
          }}
          title="Attach Game Pack source"
          description={sourceModalClaim ?? undefined}
          actions={
            <>
              <Button
                variant="secondary"
                onClick={() => {
                  setSourceModalClaim(null);
                }}
              >
                Cancel
              </Button>
              <Button
                variant="primary"
                disabled={saveMutation.isPending}
                onClick={() => {
                  if (!activeDraft || sourceModalClaim === null) return;
                  const nextClaims = activeDraft.claims.map((c) =>
                    c.text === sourceModalClaim
                      ? { ...c, ...(selectedSources.length ? { source_ids: selectedSources } : { source_ids: undefined }) }
                      : c,
                  );
                  scheduleAutosave({ ...activeDraft, claims: nextClaims }, true, () => {
                    setSourceModalClaim(null);
                  });
                }}
              >
                Verify sources
              </Button>
            </>
          }
        >
          <div className="screen-stack">
            {sourceError && (
              <Alert tone="danger" announce>
                {sourceError}
              </Alert>
            )}
            {kbEntries.map((entry) => (
              <Checkbox
                key={entry.id}
                label={`${entry.title} (${entry.status})`}
                hint={entry.fact}
                checked={selectedSources.includes(entry.id)}
                onChange={() => {
                  setSelectedSources((prev) =>
                    prev.includes(entry.id) ? prev.filter((id) => id !== entry.id) : [...prev, entry.id],
                  );
                }}
              />
            ))}
          </div>
        </Dialog>

        <Dialog
          open={newClaimModal}
          size="md"
          onClose={() => {
            setNewClaimModal(false);
          }}
          title="Add game claim"
          description="Claims are verified against the selected Game Pack knowledge base on save."
          actions={
            <>
              <Button
                variant="secondary"
                onClick={() => {
                  setNewClaimModal(false);
                }}
              >
                Cancel
              </Button>
              <Button
                variant="primary"
                disabled={saveMutation.isPending}
                onClick={() => {
                  if (!activeDraft) return;
                  if (!newClaimText.trim()) {
                    setClaimError("Claim statement is required.");
                    return;
                  }
                  setClaimError(undefined);
                  const added: ClaimEdit = {
                    text: newClaimText.trim(),
                    ...(newClaimSources.length ? { source_ids: newClaimSources } : {}),
                  };
                  scheduleAutosave({ ...activeDraft, claims: [...activeDraft.claims, added] }, true, () => {
                    setNewClaimModal(false);
                  });
                }}
              >
                Add claim
              </Button>
            </>
          }
        >
          <div className="screen-stack">
            {claimError && (
              <Alert tone="danger" announce>
                {claimError}
              </Alert>
            )}
            <TextArea
              label="Claim statement"
              required
              rows={2}
              value={newClaimText}
              onChange={(e) => {
                setNewClaimText(e.target.value);
              }}
            />
            {kbEntries.map((entry) => (
              <Checkbox
                key={entry.id}
                label={`${entry.title} (${entry.status})`}
                checked={newClaimSources.includes(entry.id)}
                onChange={() => {
                  setNewClaimSources((prev) =>
                    prev.includes(entry.id) ? prev.filter((id) => id !== entry.id) : [...prev, entry.id],
                  );
                }}
              />
            ))}
          </div>
        </Dialog>
      </S08LessonEditor>
    </ShellLayout>
  );
}

export function LessonPage({ user }: { user: User }) {
  const { courseId = "", lessonId = "" } = useParams();
  return <LessonEditorInner key={`${courseId}:${lessonId}`} courseId={courseId} lessonId={lessonId} user={user} />;
}
