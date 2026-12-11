import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router";

import { api, ApiError, type ClaimEdit, type Lesson, type LessonEdit, type User } from "../api";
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

export function LessonPage({ user }: { user: User }) {
  const { courseId = "", lessonId = "" } = useParams();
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
  const [draftState, setDraftState] = useState<{
    lessonId: string;
    baseVersion: number;
    edit: LessonEdit;
  } | null>(null);
  const [save, setSave] = useState<SaveState>("saved");
  const [validationError, setValidationError] = useState<string | undefined>(undefined);
  const [invalidBlock, setInvalidBlock] = useState<{ block: "tactical_breakdowns" | "drills"; message: string } | undefined>(
    undefined,
  );
  const [conflictDraft, setConflictDraft] = useState<LessonEdit | null>(null);

  const [sourceModalClaim, setSourceModalClaim] = useState<string | null>(null);
  const [selectedSources, setSelectedSources] = useState<string[]>([]);

  const [newClaimModal, setNewClaimModal] = useState(false);
  const [newClaimText, setNewClaimText] = useState("");
  const [newClaimSources, setNewClaimSources] = useState<string[]>([]);

  const [regenOpen, setRegenOpen] = useState(false);
  const [regenInstructions, setRegenInstructions] = useState("");

  const timerRef = useRef<number | null>(null);

  const clearTimer = useCallback(() => {
    if (timerRef.current !== null) {
      window.clearTimeout(timerRef.current);
      timerRef.current = null;
    }
  }, []);

  useEffect(() => () => {
    clearTimer();
  }, [lessonId, clearTimer]);

  const saveMutation = useMutation({
    mutationFn: async (edit: LessonEdit) => api.updateLesson(courseId, lessonId, edit),
    onMutate: () => {
      setSave("saving");
      setValidationError(undefined);
      setInvalidBlock(undefined);
    },
    onSuccess: (updated) => {
      setSave("saved");
      setConflictDraft(null);
      setDraftState(null);
      queryClient.setQueryData(["lesson", courseId, lessonId], updated);
      void queryClient.invalidateQueries({ queryKey: ["course", courseId] });
      void queryClient.invalidateQueries({ queryKey: ["course-qa", courseId] });
      void queryClient.invalidateQueries({ queryKey: ["course-versions", courseId] });
    },
    onError: (err, vars) => {
      setSave("error");
      if (err instanceof ApiError && err.status === 409) {
        setConflictDraft(vars);
        return;
      }
      const msg = extractProblemMessage(err);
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
    onSuccess: () => {
      setRegenOpen(false);
      setRegenInstructions("");
      setValidationError(undefined);
      void queryClient.invalidateQueries({ queryKey: ["course", courseId] });
      void queryClient.invalidateQueries({ queryKey: ["course-runs", courseId] });
    },
    onError: (err) => {
      setValidationError(extractProblemMessage(err));
    },
  });

  const scheduleAutosave = (nextDraft: LessonEdit, immediate = false) => {
    setDraftState({
      lessonId,
      baseVersion: lessonQuery.data?.meta.version ?? nextDraft.base_version,
      edit: nextDraft,
    });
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
      saveMutation.mutate(nextDraft);
      return;
    }
    timerRef.current = window.setTimeout(() => {
      saveMutation.mutate(nextDraft);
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

  const activeDraft: LessonEdit | null = (() => {
    if (!lessonQuery.data) return null;
    if (
      draftState &&
      draftState.lessonId === lessonId &&
      (Boolean(conflictDraft) || draftState.baseVersion === lessonQuery.data.meta.version)
    ) {
      return draftState.edit;
    }
    return toLessonEdit(lessonQuery.data);
  })();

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
            onClick={() => { setEditing((v) => !v); }}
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
                  setNewClaimModal(true);
                }}
              >
                Add claim
              </Button>
              <Button
                variant="primary"
                onClick={() => { scheduleAutosave(activeDraft, true); }}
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
                onChange={(e) => { scheduleAutosave({ ...activeDraft, title: e.target.value }); }}
              />
              <TextField
                label="Estimated minutes"
                type="number"
                min={1}
                max={240}
                value={String(activeDraft.estimated_minutes ?? 20)}
                onChange={(e) => { scheduleAutosave({
                    ...activeDraft,
                    estimated_minutes: Math.max(1, Math.min(240, Number.parseInt(e.target.value, 10) || 1)),
                  }); }
                }
              />
              <TextArea
                label="Explanation"
                required
                rows={5}
                value={activeDraft.explanation}
                onChange={(e) => { scheduleAutosave({ ...activeDraft, explanation: e.target.value }); }}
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
        save={save}
        invalidBlock={invalidBlock}
        validationError={validationError}
        editorSlot={editorSlot}
        conflict={
          conflictDraft
            ? { by: "Another contributor", at: "just now" }
            : undefined
        }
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
                setRegenOpen(true);
              }
            : undefined
        }
        onAddSource={
          canEdit
            ? (claimText) => {
                const existing = activeDraft?.claims.find((c) => c.text === claimText);
                setSelectedSources(existing?.source_ids ?? []);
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
          setDraftState(null);
          setSave("saved");
          void lessonQuery.refetch();
        }}
        onConflictReview={() => {
          setConflictDraft(null);
          void navigate(`/courses/${courseId}/history`);
        }}
        onConflictKeepMine={() => {
          if (!conflictDraft) return;
          void api.getLesson(courseId, lessonId).then((latest) => {
            saveMutation.mutate({ ...conflictDraft, base_version: latest.meta.version });
          });
        }}
      >
        <Dialog
          open={regenOpen}
          size="md"
          onClose={() => { setRegenOpen(false); }}
          title={`Regenerate ${displayLesson.title}?`}
          description="Only this lesson is regenerated with the Refinement agent; all other lessons and assessments remain unchanged."
          actions={
            <>
              <Button variant="secondary" onClick={() => { setRegenOpen(false); }}>
                Cancel
              </Button>
              <Button
                variant="primary"
                icon={icons.regenerate}
                disabled={regenMutation.isPending}
                onClick={() => { regenMutation.mutate(); }}
              >
                Regenerate lesson
              </Button>
            </>
          }
        >
          <TextArea
            label="Instructions (optional)"
            rows={3}
            value={regenInstructions}
            maxLength={2000}
            hint="Describe what to improve or emphasize in this lesson."
            onChange={(e) => { setRegenInstructions(e.target.value); }}
          />
        </Dialog>

        <Dialog
          open={sourceModalClaim !== null}
          size="md"
          onClose={() => { setSourceModalClaim(null); }}
          title="Attach Game Pack source"
          description={sourceModalClaim ?? undefined}
          actions={
            <>
              <Button variant="secondary" onClick={() => { setSourceModalClaim(null); }}>
                Cancel
              </Button>
              <Button
                variant="primary"
                onClick={() => {
                  if (!activeDraft || sourceModalClaim === null) return;
                  const nextClaims = activeDraft.claims.map((c) =>
                    c.text === sourceModalClaim
                      ? { ...c, ...(selectedSources.length ? { source_ids: selectedSources } : { source_ids: undefined }) }
                      : c,
                  );
                  scheduleAutosave({ ...activeDraft, claims: nextClaims }, true);
                  setSourceModalClaim(null);
                }}
              >
                Verify sources
              </Button>
            </>
          }
        >
          <div className="screen-stack">
            {kbEntries.map((entry) => (
              <Checkbox
                key={entry.id}
                label={`${entry.title} (${entry.status})`}
                hint={entry.fact}
                checked={selectedSources.includes(entry.id)}
                onChange={() => { setSelectedSources((prev) =>
                    prev.includes(entry.id) ? prev.filter((id) => id !== entry.id) : [...prev, entry.id],
                  ); }
                }
              />
            ))}
          </div>
        </Dialog>

        <Dialog
          open={newClaimModal}
          size="md"
          onClose={() => { setNewClaimModal(false); }}
          title="Add game claim"
          description="Claims are verified against the selected Game Pack knowledge base on save."
          actions={
            <>
              <Button variant="secondary" onClick={() => { setNewClaimModal(false); }}>
                Cancel
              </Button>
              <Button
                variant="primary"
                disabled={!newClaimText.trim()}
                onClick={() => {
                  if (!activeDraft || !newClaimText.trim()) return;
                  const added: ClaimEdit = {
                    text: newClaimText.trim(),
                    ...(newClaimSources.length ? { source_ids: newClaimSources } : {}),
                  };
                  scheduleAutosave({ ...activeDraft, claims: [...activeDraft.claims, added] }, true);
                  setNewClaimModal(false);
                }}
              >
                Add claim
              </Button>
            </>
          }
        >
          <div className="screen-stack">
            <TextArea
              label="Claim statement"
              required
              rows={2}
              value={newClaimText}
              onChange={(e) => { setNewClaimText(e.target.value); }}
            />
            {kbEntries.map((entry) => (
              <Checkbox
                key={entry.id}
                label={`${entry.title} (${entry.status})`}
                checked={newClaimSources.includes(entry.id)}
                onChange={() => { setNewClaimSources((prev) =>
                    prev.includes(entry.id) ? prev.filter((id) => id !== entry.id) : [...prev, entry.id],
                  ); }
                }
              />
            ))}
          </div>
        </Dialog>
      </S08LessonEditor>
    </ShellLayout>
  );
}
