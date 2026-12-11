import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useNavigate, useParams } from "react-router";

import { api, ApiError, type User } from "../api";
import { Alert } from "../components/Alert/Alert";
import { Button } from "../components/Button/Button";
import { Checkbox } from "../components/Choice/Checkbox";
import { Dialog } from "../components/Dialog/Dialog";
import { Select } from "../components/Field/Select";
import { TextArea } from "../components/Field/TextArea";
import { TextField } from "../components/Field/TextField";
import { icons } from "../components/icons";
import { newEntityId } from "../ids";
import { S07Curriculum } from "../screens/S07Curriculum/S07Curriculum";
import type { CourseFrame, LessonOutline, Module, SaveState } from "../screens/types";
import { emptyCoursePlaceholder, useCourseBase } from "./courseHelpers";
import { extractProblemMessage, isCourseEditable } from "./errorHelpers";
import { ShellLayout } from "./ShellLayout";

function renumberCurriculum(frame: CourseFrame, modules: Module[]): { frame: CourseFrame; modules: Module[] } {
  const normalizedModules: Module[] = modules.map((mod, mIdx) => ({
    ...mod,
    order: mIdx + 1,
    lessons: mod.lessons.map((les, lIdx) => ({
      ...les,
      order: lIdx + 1,
    })),
  }));
  const pathway = normalizedModules.map((mod, idx) => ({
    stage: `Stage ${String(idx + 1)}: ${mod.title}`.slice(0, 100).trimEnd(),
    summary: mod.summary,
    module_ids: [mod.id],
  }));
  return {
    frame: { ...frame, pathway },
    modules: normalizedModules,
  };
}

function CurriculumEditorInner({ courseId, user }: { courseId: string; user: User }) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { courseQuery, activeRun } = useCourseBase(courseId);
  const course = courseQuery.data ?? emptyCoursePlaceholder(courseId);
  const loadState = courseQuery.isError ? "error" : courseQuery.isPending ? "loading" : "ready";
  const canEdit = user.roles.includes("designer") && isCourseEditable(courseQuery.data?.status);

  const [save, setSave] = useState<SaveState>("saved");
  const [validationError, setValidationError] = useState<string | undefined>(undefined);
  const [conflictDraft, setConflictDraft] = useState<{ frame: CourseFrame; modules: Module[] } | null>(null);
  const [lastFailedDraft, setLastFailedDraft] = useState<{ frame: CourseFrame; modules: Module[] } | null>(null);

  const [regenerate, setRegenerate] = useState<{ target: "course" } | { target: "module"; moduleId: string } | undefined>(
    undefined,
  );
  const [instructions, setInstructions] = useState("");
  const [regenError, setRegenError] = useState<string | undefined>(undefined);

  const [moduleModal, setModuleModal] = useState<{ mode: "rename" | "add"; moduleId?: string } | null>(null);
  const [modTitle, setModTitle] = useState("");
  const [modSummary, setModSummary] = useState("");
  const [moduleModalError, setModuleModalError] = useState<string | undefined>(undefined);

  const [moreModuleId, setMoreModuleId] = useState<string | null>(null);
  const [moveModulePos, setMoveModulePos] = useState("1");

  const [lessonModal, setLessonModal] = useState<{
    mode: "add" | "edit";
    moduleId: string;
    lessonId?: string;
  } | null>(null);
  const [lesTitle, setLesTitle] = useState("");
  const [lesTopics, setLesTopics] = useState("Core positioning, Team timing");
  const [lesMinutes, setLesMinutes] = useState("20");
  const [lesObjectives, setLesObjectives] = useState<string[]>([]);
  const [lesTargetModuleId, setLesTargetModuleId] = useState("");
  const [lessonModalError, setLessonModalError] = useState<string | undefined>(undefined);

  const saveMutation = useMutation({
    mutationFn: async (vars: {
      baseVersion: number;
      frame: CourseFrame;
      modules: Module[];
      closeModal?: () => void;
    }) =>
      api.updateCourse(courseId, {
        base_version: vars.baseVersion,
        frame: vars.frame,
        modules: vars.modules,
      }),
    onMutate: () => {
      setSave("saving");
      setValidationError(undefined);
    },
    onSuccess: (updated, vars) => {
      setSave("saved");
      setConflictDraft(null);
      setLastFailedDraft(null);
      vars.closeModal?.();
      queryClient.setQueryData(["course", courseId], updated);
      void queryClient.invalidateQueries({ queryKey: ["course-qa", courseId] });
      void queryClient.invalidateQueries({ queryKey: ["course-versions", courseId] });
    },
    onError: (err, vars) => {
      if (err instanceof ApiError && err.status === 409) {
        setSave("error");
        vars.closeModal?.();
        setConflictDraft({ frame: vars.frame, modules: vars.modules });
        return;
      }
      setSave("error");
      setLastFailedDraft({ frame: vars.frame, modules: vars.modules });
      const msg = extractProblemMessage(err);
      if (moduleModal) {
        setModuleModalError(msg);
      } else if (lessonModal) {
        setLessonModalError(msg);
      } else {
        setValidationError(msg);
      }
    },
  });

  const regenMutation = useMutation({
    mutationFn: async () => {
      if (!regenerate) throw new Error("No regeneration target selected");
      const targetKind = regenerate.target === "module" ? "module" : "course";
      const targetId = regenerate.target === "module" ? regenerate.moduleId : courseId;
      return api.requestRegeneration(courseId, {
        target_kind: targetKind,
        target_id: targetId,
        ...(instructions.trim() ? { instructions: instructions.trim() } : {}),
      });
    },
    onMutate: () => {
      setRegenError(undefined);
    },
    onSuccess: () => {
      setRegenerate(undefined);
      setInstructions("");
      setRegenError(undefined);
      void queryClient.invalidateQueries({ queryKey: ["course", courseId] });
      void queryClient.invalidateQueries({ queryKey: ["course-runs", courseId] });
    },
    onError: (err) => {
      setRegenError(extractProblemMessage(err));
    },
  });

  const commitCurriculum = (nextModules: Module[], closeModal?: () => void) => {
    if (!course.frame || !course.meta) return;
    const normalized = renumberCurriculum(course.frame, nextModules);
    saveMutation.mutate({
      baseVersion: course.meta.version,
      frame: normalized.frame,
      modules: normalized.modules,
      closeModal,
    });
  };

  const modules = course.modules ?? [];
  const moreModule = modules.find((m) => m.id === moreModuleId);

  const openRenameModule = (moduleId: string) => {
    const mod = modules.find((m) => m.id === moduleId);
    if (!mod) return;
    setModTitle(mod.title);
    setModSummary(mod.summary);
    setModuleModalError(undefined);
    setModuleModal({ mode: "rename", moduleId });
  };

  const openAddModule = () => {
    setModTitle(`Module ${String(modules.length + 1)}: New Module`);
    setModSummary("Targeted skill progression module.");
    setModuleModalError(undefined);
    setModuleModal({ mode: "add" });
  };

  const submitModuleModal = () => {
    if (!moduleModal || modTitle.trim().length < 3 || !modSummary.trim()) {
      setModuleModalError("Module title (at least 3 characters) and summary are required.");
      return;
    }
    setModuleModalError(undefined);
    if (moduleModal.mode === "rename" && moduleModal.moduleId) {
      commitCurriculum(
        modules.map((m) =>
          m.id === moduleModal.moduleId ? { ...m, title: modTitle.trim(), summary: modSummary.trim() } : m,
        ),
        () => {
          setModuleModal(null);
        },
      );
    } else {
      const defaultObj = course.frame?.objectives[0]?.id ?? "obj-1";
      const newMod: Module = {
        id: newEntityId("mod"),
        order: modules.length + 1,
        title: modTitle.trim(),
        summary: modSummary.trim(),
        lessons: [
          {
            id: newEntityId("les"),
            order: 1,
            title: "New Starter Lesson",
            topics: ["Core concepts"],
            objective_ids: [defaultObj],
            estimated_minutes: 15,
          },
        ],
      };
      commitCurriculum([...modules, newMod], () => {
        setModuleModal(null);
      });
    }
  };

  const openAddLesson = (moduleId: string) => {
    const defaultObj = course.frame?.objectives[0]?.id ?? "obj-1";
    setLesTitle("");
    setLesTopics("Positioning fundamentals, Match drills");
    setLesMinutes("20");
    setLesObjectives([defaultObj]);
    setLesTargetModuleId(moduleId);
    setLessonModalError(undefined);
    setLessonModal({ mode: "add", moduleId });
  };

  const openEditLesson = (moduleId: string, lessonId: string) => {
    const mod = modules.find((m) => m.id === moduleId);
    const les = mod?.lessons.find((l) => l.id === lessonId);
    if (!les) return;
    setLesTitle(les.title);
    setLesTopics(les.topics.join(", "));
    setLesMinutes(String(les.estimated_minutes ?? 20));
    setLesObjectives(les.objective_ids);
    setLesTargetModuleId(moduleId);
    setLessonModalError(undefined);
    setLessonModal({ mode: "edit", moduleId, lessonId });
  };

  const submitLessonModal = () => {
    if (!lessonModal) return;
    const topics = lesTopics
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    const minutes = Math.max(1, Math.min(240, Number.parseInt(lesMinutes, 10) || 20));
    if (lesTitle.trim().length < 3 || topics.length === 0 || lesObjectives.length === 0) {
      setLessonModalError("Lesson title (3+ chars), at least one topic, and one objective are required.");
      return;
    }
    setLessonModalError(undefined);

    if (lessonModal.mode === "add") {
      const newLes: LessonOutline = {
        id: newEntityId("les"),
        order: 1,
        title: lesTitle.trim(),
        topics,
        objective_ids: lesObjectives,
        estimated_minutes: minutes,
      };
      commitCurriculum(
        modules.map((m) => (m.id === lessonModal.moduleId ? { ...m, lessons: [...m.lessons, newLes] } : m)),
        () => {
          setLessonModal(null);
        },
      );
      return;
    }

    let movedLesson: LessonOutline | undefined;
    const withoutSource = modules.map((m) => {
      if (m.id !== lessonModal.moduleId) return m;
      const existing = m.lessons.find((l) => l.id === lessonModal.lessonId);
      if (!existing) return m;
      movedLesson = {
        ...existing,
        title: lesTitle.trim(),
        topics,
        objective_ids: lesObjectives,
        estimated_minutes: minutes,
      };
      if (lesTargetModuleId === m.id) {
        return {
          ...m,
          lessons: m.lessons.map((l) => (l.id === lessonModal.lessonId && movedLesson ? movedLesson : l)),
        };
      }
      return { ...m, lessons: m.lessons.filter((l) => l.id !== lessonModal.lessonId) };
    });
    if (movedLesson && lesTargetModuleId !== lessonModal.moduleId) {
      const targetLesson = movedLesson;
      const sourceMod = withoutSource.find((m) => m.id === lessonModal.moduleId);
      if (sourceMod && sourceMod.lessons.length === 0) {
        setLessonModalError("A module must keep at least one lesson before moving this one out.");
        return;
      }
      commitCurriculum(
        withoutSource.map((m) =>
          m.id === lesTargetModuleId ? { ...m, lessons: [...m.lessons, targetLesson] } : m,
        ),
        () => {
          setLessonModal(null);
        },
      );
    } else {
      commitCurriculum(withoutSource, () => {
        setLessonModal(null);
      });
    }
  };

  const toggleObjective = (oid: string) => {
    setLesObjectives((prev) =>
      prev.includes(oid) ? (prev.length > 1 ? prev.filter((id) => id !== oid) : prev) : [...prev, oid],
    );
  };

  return (
    <ShellLayout user={user} course={courseQuery.data} activeRun={activeRun}>
      <S07Curriculum
        user={user}
        state={loadState}
        course={course}
        editable={canEdit}
        save={save}
        validationError={validationError}
        conflict={
          conflictDraft
            ? {
                by: "Another contributor",
                at: "just now",
                change: "Your curriculum changes conflict with a newer version.",
              }
            : undefined
        }
        regenerate={regenerate}
        regenerateInstructions={instructions}
        regenerateError={regenError}
        onRetry={() => {
          void courseQuery.refetch();
        }}
        onRetrySave={() => {
          if (lastFailedDraft && course.meta) {
            saveMutation.mutate({
              baseVersion: course.meta.version,
              frame: lastFailedDraft.frame,
              modules: lastFailedDraft.modules,
            });
          }
        }}
        onRegenerate={
          canEdit
            ? (moduleId) => {
                setInstructions("");
                setRegenError(undefined);
                setRegenerate(moduleId ? { target: "module", moduleId } : { target: "course" });
              }
            : undefined
        }
        onInstructionsChange={(text) => {
          setInstructions(text);
        }}
        onCancelRegenerate={() => {
          setRegenerate(undefined);
          setRegenError(undefined);
        }}
        onConfirmRegenerate={() => {
          regenMutation.mutate();
        }}
        onConflictDiscardMine={() => {
          setConflictDraft(null);
          setSave("saved");
          void courseQuery.refetch();
        }}
        onConflictReview={() => {
          setConflictDraft(null);
          void navigate(`/courses/${courseId}/history`);
        }}
        onConflictKeepMine={() => {
          if (!conflictDraft) return;
          void api
            .getCourse(courseId)
            .then((latest) => {
              if (latest.meta) {
                saveMutation.mutate({
                  baseVersion: latest.meta.version,
                  frame: conflictDraft.frame,
                  modules: conflictDraft.modules,
                });
              }
            })
            .catch((err: unknown) => {
              setValidationError(extractProblemMessage(err));
            });
        }}
        onRenameModuleClick={canEdit ? openRenameModule : undefined}
        onMoveModule={
          canEdit
            ? (index, delta) => {
                const targetIdx = index + delta;
                if (targetIdx < 0 || targetIdx >= modules.length) return;
                const copy = [...modules];
                const [item] = copy.splice(index, 1);
                if (item) {
                  copy.splice(targetIdx, 0, item);
                  commitCurriculum(copy);
                }
              }
            : undefined
        }
        onMoreModule={
          canEdit
            ? (moduleId) => {
                const idx = modules.findIndex((m) => m.id === moduleId);
                setMoveModulePos(String(idx + 1));
                setMoreModuleId(moduleId);
              }
            : undefined
        }
        onMoveLesson={
          canEdit
            ? (moduleId, lessonIndex, delta) => {
                commitCurriculum(
                  modules.map((m) => {
                    if (m.id !== moduleId) return m;
                    const targetIdx = lessonIndex + delta;
                    if (targetIdx < 0 || targetIdx >= m.lessons.length) return m;
                    const copy = [...m.lessons];
                    const [les] = copy.splice(lessonIndex, 1);
                    if (les) copy.splice(targetIdx, 0, les);
                    return { ...m, lessons: copy };
                  }),
                );
              }
            : undefined
        }
        onAddLessonClick={canEdit ? openAddLesson : undefined}
        onEditLessonClick={canEdit ? openEditLesson : undefined}
        onAddModuleClick={canEdit ? openAddModule : undefined}
      >
        <Dialog
          open={Boolean(moduleModal)}
          size="sm"
          onClose={() => {
            setModuleModal(null);
          }}
          title={moduleModal?.mode === "add" ? "Add module" : "Rename module"}
          actions={
            <>
              <Button
                variant="secondary"
                onClick={() => {
                  setModuleModal(null);
                }}
              >
                Cancel
              </Button>
              <Button variant="primary" disabled={saveMutation.isPending} onClick={submitModuleModal}>
                Save module
              </Button>
            </>
          }
        >
          <div className="screen-stack">
            {moduleModalError && (
              <Alert tone="danger" announce>
                {moduleModalError}
              </Alert>
            )}
            <TextField
              label="Module title"
              required
              value={modTitle}
              maxLength={140}
              onChange={(e) => {
                setModTitle(e.target.value);
              }}
            />
            <TextArea
              label="Module summary"
              required
              rows={3}
              value={modSummary}
              maxLength={300}
              onChange={(e) => {
                setModSummary(e.target.value);
              }}
            />
          </div>
        </Dialog>

        <Dialog
          open={Boolean(moreModule)}
          size="sm"
          onClose={() => {
            setMoreModuleId(null);
          }}
          title={moreModule ? `Module ${String(moreModule.order)}: ${moreModule.title}` : "Module options"}
          actions={
            <>
              <Button
                variant="secondary"
                onClick={() => {
                  setMoreModuleId(null);
                }}
              >
                Close
              </Button>
              {modules.length > 1 && (
                <Button
                  variant="danger"
                  icon={icons.delete}
                  onClick={() => {
                    if (!moreModule) return;
                    commitCurriculum(
                      modules.filter((m) => m.id !== moreModule.id),
                      () => {
                        setMoreModuleId(null);
                      },
                    );
                  }}
                >
                  Delete module
                </Button>
              )}
              <Button
                variant="primary"
                onClick={() => {
                  if (!moreModule) return;
                  const fromIdx = modules.findIndex((m) => m.id === moreModule.id);
                  const toIdx = Math.max(0, Math.min(modules.length - 1, Number.parseInt(moveModulePos, 10) - 1));
                  if (fromIdx >= 0) {
                    const copy = [...modules];
                    const [item] = copy.splice(fromIdx, 1);
                    if (item) copy.splice(toIdx, 0, item);
                    commitCurriculum(copy, () => {
                      setMoreModuleId(null);
                    });
                  } else {
                    setMoreModuleId(null);
                  }
                }}
              >
                Move module
              </Button>
            </>
          }
        >
          <Select
            label="Position"
            value={moveModulePos}
            options={modules.map((_, i) => ({ value: String(i + 1), label: `Position ${String(i + 1)}` }))}
            onChange={(e) => {
              setMoveModulePos(e.target.value);
            }}
          />
        </Dialog>

        <Dialog
          open={Boolean(lessonModal)}
          size="md"
          onClose={() => {
            setLessonModal(null);
          }}
          title={lessonModal?.mode === "add" ? "Add lesson outline" : "Edit lesson outline"}
          actions={
            <>
              <Button
                variant="secondary"
                onClick={() => {
                  setLessonModal(null);
                }}
              >
                Cancel
              </Button>
              {lessonModal?.mode === "edit" &&
                (modules.find((m) => m.id === lessonModal.moduleId)?.lessons.length ?? 0) > 1 && (
                  <Button
                    variant="danger"
                    icon={icons.delete}
                    onClick={() => {
                      commitCurriculum(
                        modules.map((m) =>
                          m.id === lessonModal.moduleId
                            ? { ...m, lessons: m.lessons.filter((l) => l.id !== lessonModal.lessonId) }
                            : m,
                        ),
                        () => {
                          setLessonModal(null);
                        },
                      );
                    }}
                  >
                    Delete lesson
                  </Button>
                )}
              <Button variant="primary" disabled={saveMutation.isPending} onClick={submitLessonModal}>
                {lessonModal?.mode === "add" ? "Add lesson" : "Save lesson"}
              </Button>
            </>
          }
        >
          <div className="screen-stack">
            {lessonModalError && (
              <Alert tone="danger" announce>
                {lessonModalError}
              </Alert>
            )}
            <TextField
              label="Lesson title"
              required
              value={lesTitle}
              maxLength={140}
              onChange={(e) => {
                setLesTitle(e.target.value);
              }}
            />
            <TextField
              label="Topics (comma-separated)"
              required
              value={lesTopics}
              onChange={(e) => {
                setLesTopics(e.target.value);
              }}
            />
            <TextField
              label="Estimated minutes"
              type="number"
              min={1}
              max={240}
              value={lesMinutes}
              onChange={(e) => {
                setLesMinutes(e.target.value);
              }}
            />
            {lessonModal?.mode === "edit" && (
              <Select
                label="Module"
                value={lesTargetModuleId}
                options={modules.map((m) => ({ value: m.id, label: `Module ${String(m.order)}: ${m.title}` }))}
                onChange={(e) => {
                  setLesTargetModuleId(e.target.value);
                }}
              />
            )}
            <div className="screen-stack screen-stack--tight">
              <span className="screen-small screen-strong">Objectives</span>
              {(course.frame?.objectives ?? []).map((obj) => (
                <Checkbox
                  key={obj.id}
                  label={`${obj.id}: ${obj.text}`}
                  checked={lesObjectives.includes(obj.id)}
                  onChange={() => {
                    toggleObjective(obj.id);
                  }}
                />
              ))}
            </div>
          </div>
        </Dialog>
      </S07Curriculum>
    </ShellLayout>
  );
}

export function CurriculumPage({ user }: { user: User }) {
  const { courseId = "" } = useParams();
  return <CurriculumEditorInner key={courseId} courseId={courseId} user={user} />;
}
