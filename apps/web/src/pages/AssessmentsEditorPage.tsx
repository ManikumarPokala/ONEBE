import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useParams } from "react-router";

import {
  api,
  type AssessmentItem,
  type AssessmentItemCreate,
  type AssessmentItemEdit,
  type ClaimEdit,
  type User,
} from "../api";
import { Button } from "../components/Button/Button";
import { Checkbox } from "../components/Choice/Checkbox";
import { Dialog } from "../components/Dialog/Dialog";
import { Select } from "../components/Field/Select";
import { TextArea } from "../components/Field/TextArea";
import { TextField } from "../components/Field/TextField";
import { icons } from "../components/icons";
import { S09Assessments } from "../screens/S09Assessments/S09Assessments";
import type { AssessmentOption, AssessmentType, SaveState, SkillLevel } from "../screens/types";
import { emptyCoursePlaceholder, useCourseBase } from "./courseHelpers";
import { extractProblemMessage, isCourseEditable } from "./errorHelpers";
import { ShellLayout } from "./ShellLayout";

function claimEdits(item?: AssessmentItem): ClaimEdit[] | undefined {
  if (!item?.claims?.length) return undefined;
  return item.claims.map((c) => ({
    text: c.text,
    ...(c.verification.source_ids?.length ? { source_ids: [...c.verification.source_ids] } : {}),
  }));
}

export function AssessmentsPage({ user }: { user: User }) {
  const { courseId = "" } = useParams();
  const queryClient = useQueryClient();
  const { courseQuery, activeRun } = useCourseBase(courseId);
  const [selectedModuleId, setSelectedModuleId] = useState("");
  const [openItemId, setOpenItemId] = useState<string | undefined>(undefined);
  const [save, setSave] = useState<SaveState>("saved");
  const [validationError, setValidationError] = useState<string | undefined>(undefined);
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);

  const [regenItemId, setRegenItemId] = useState<string | null>(null);
  const [regenInstructions, setRegenInstructions] = useState("");

  // Shared modal for Add / Edit item
  const [itemModal, setItemModal] = useState<{ mode: "add" | "edit"; item?: AssessmentItem } | null>(null);
  const [formType, setFormType] = useState<AssessmentType>("multiple_choice");
  const [formDifficulty, setFormDifficulty] = useState<SkillLevel>("intermediate");
  const [formLessonId, setFormLessonId] = useState("");
  const [formObjectives, setFormObjectives] = useState<string[]>([]);
  const [formStem, setFormStem] = useState("");
  const [formExplanation, setFormExplanation] = useState("");
  const [formOptions, setFormOptions] = useState<AssessmentOption[]>([
    { id: "a", text: "", correct: true, rationale: "" },
    { id: "b", text: "", correct: false, rationale: "" },
  ]);
  const [formModelAnswer, setFormModelAnswer] = useState("");
  const [formMarkingPoints, setFormMarkingPoints] = useState("");
  const [formTitle, setFormTitle] = useState("");
  const [formBrief, setFormBrief] = useState("");
  const [formDeliverables, setFormDeliverables] = useState("");

  const itemsQuery = useQuery({
    queryKey: ["course-items", courseId],
    queryFn: () => api.listAssessmentItems(courseId),
    enabled: Boolean(courseId),
  });

  const invalidateItems = () => {
    void queryClient.invalidateQueries({ queryKey: ["course-items", courseId] });
    void queryClient.invalidateQueries({ queryKey: ["course", courseId] });
    void queryClient.invalidateQueries({ queryKey: ["course-qa", courseId] });
    void queryClient.invalidateQueries({ queryKey: ["course-versions", courseId] });
  };

  const createMutation = useMutation({
    mutationFn: (body: AssessmentItemCreate) => api.createAssessmentItem(courseId, body),
    onMutate: () => {
      setSave("saving");
      setValidationError(undefined);
    },
    onSuccess: (created) => {
      setSave("saved");
      setItemModal(null);
      setOpenItemId(created.id);
      invalidateItems();
    },
    onError: (err) => {
      setSave("error");
      setValidationError(extractProblemMessage(err));
    },
  });

  const updateMutation = useMutation({
    mutationFn: (vars: { itemId: string; body: AssessmentItemEdit }) =>
      api.updateAssessmentItem(courseId, vars.itemId, vars.body),
    onMutate: () => {
      setSave("saving");
      setValidationError(undefined);
    },
    onSuccess: () => {
      setSave("saved");
      setItemModal(null);
      invalidateItems();
    },
    onError: (err) => {
      setSave("error");
      setValidationError(extractProblemMessage(err));
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (itemId: string) => api.deleteAssessmentItem(courseId, itemId),
    onMutate: () => {
      setSave("saving");
      setValidationError(undefined);
    },
    onSuccess: () => {
      setSave("saved");
      setConfirmDeleteId(null);
      invalidateItems();
    },
    onError: (err) => {
      setSave("error");
      setValidationError(extractProblemMessage(err));
    },
  });

  const reorderMutation = useMutation({
    mutationFn: (itemIds: string[]) => api.reorderAssessmentItems(courseId, itemIds),
    onMutate: () => {
      setSave("saving");
      setValidationError(undefined);
    },
    onSuccess: (updatedList) => {
      setSave("saved");
      queryClient.setQueryData(["course-items", courseId], updatedList);
      void queryClient.invalidateQueries({ queryKey: ["course-versions", courseId] });
    },
    onError: (err) => {
      setSave("error");
      setValidationError(extractProblemMessage(err));
    },
  });

  const regenMutation = useMutation({
    mutationFn: (itemId: string) =>
      api.requestRegeneration(courseId, {
        target_kind: "assessment_item",
        target_id: itemId,
        ...(regenInstructions.trim() ? { instructions: regenInstructions.trim() } : {}),
      }),
    onSuccess: () => {
      setRegenItemId(null);
      setRegenInstructions("");
      setValidationError(undefined);
      void queryClient.invalidateQueries({ queryKey: ["course", courseId] });
      void queryClient.invalidateQueries({ queryKey: ["course-runs", courseId] });
    },
    onError: (err) => {
      setValidationError(extractProblemMessage(err));
    },
  });

  const course = courseQuery.data ?? emptyCoursePlaceholder(courseId);
  const canEdit = user.roles.includes("designer") && isCourseEditable(courseQuery.data?.status);
  const allItems = itemsQuery.data ?? [];
  const moduleId = selectedModuleId || course.modules?.[0]?.id || "";
  const activeModule = course.modules?.find((m) => m.id === moduleId);
  const moduleLessons = activeModule?.lessons ?? [];
  const visibleItems = allItems.filter(
    (item) => !moduleId || !item.module_id || item.module_id === moduleId,
  );
  const loadState =
    courseQuery.isError || itemsQuery.isError
      ? "error"
      : courseQuery.isPending || itemsQuery.isPending
        ? "loading"
        : "ready";

  const confirmDeleteIndex =
    confirmDeleteId !== null
      ? (() => {
          const i = visibleItems.findIndex((item) => item.id === confirmDeleteId);
          return i >= 0 ? i + 1 : undefined;
        })()
      : undefined;

  const openAddDialog = () => {
    const firstObj = course.frame?.objectives[0]?.id ?? "obj-1";
    setFormType("multiple_choice");
    setFormDifficulty("intermediate");
    setFormLessonId(moduleLessons[0]?.id ?? "");
    setFormObjectives([firstObj]);
    setFormStem("");
    setFormExplanation("");
    setFormOptions([
      { id: "a", text: "Coordinated utility and trade positioning", correct: true, rationale: "Preserves squad leverage." },
      { id: "b", text: "Unassisted dry peek", correct: false, rationale: "Forfeits trade distance." },
    ]);
    setFormModelAnswer("");
    setFormMarkingPoints("");
    setFormTitle("");
    setFormBrief("");
    setFormDeliverables("");
    setValidationError(undefined);
    setItemModal({ mode: "add" });
  };

  const openEditDialog = (itemId: string) => {
    const item = allItems.find((x) => x.id === itemId);
    if (!item) return;
    setFormType(item.type);
    setFormDifficulty(item.difficulty ?? "intermediate");
    setFormLessonId(item.lesson_id ?? "");
    setFormObjectives([...item.objective_ids]);
    setFormStem(item.stem ?? "");
    setFormExplanation(item.explanation ?? "");
    setFormOptions(
      item.options?.map((o) => ({ ...o })) ?? [
        { id: "a", text: "", correct: true, rationale: "" },
        { id: "b", text: "", correct: false, rationale: "" },
      ],
    );
    setFormModelAnswer(item.model_answer ?? "");
    setFormMarkingPoints((item.marking_points ?? []).join("\n"));
    setFormTitle(item.title ?? "");
    setFormBrief(item.brief ?? "");
    setFormDeliverables((item.deliverables ?? []).join("\n"));
    setValidationError(undefined);
    setItemModal({ mode: "edit", item });
  };

  const submitItemModal = () => {
    if (!itemModal) return;
    const base: AssessmentItemCreate = {
      module_id: moduleId,
      ...(formLessonId ? { lesson_id: formLessonId } : {}),
      type: formType,
      difficulty: formDifficulty,
      objective_ids: formObjectives,
      ...(itemModal.item?.claims ? { claims: claimEdits(itemModal.item) } : {}),
    };
    if (formType === "multiple_choice" || formType === "multiple_select") {
      base.stem = formStem.trim();
      base.options = formOptions.map((o) => ({ ...o, text: o.text.trim(), rationale: o.rationale.trim() }));
      base.explanation = formExplanation.trim();
    } else if (formType === "true_false") {
      base.stem = formStem.trim();
      base.correct_answer = itemModal.item?.correct_answer ?? true;
      base.explanation = formExplanation.trim();
    } else if (formType === "short_answer") {
      base.stem = formStem.trim();
      base.model_answer = formModelAnswer.trim();
      base.marking_points = formMarkingPoints
        .split("\n")
        .map((s) => s.trim())
        .filter(Boolean);
      base.explanation = formExplanation.trim();
    } else {
      base.title = formTitle.trim();
      base.brief = formBrief.trim();
      base.deliverables = formDeliverables
        .split("\n")
        .map((s) => s.trim())
        .filter(Boolean);
      base.rubric = itemModal.item?.rubric ?? {
        levels: [
          { id: "developing", label: "Developing", points: 1 },
          { id: "proficient", label: "Proficient", points: 3 },
        ],
        criteria: [
          {
            name: "Execution quality",
            objective_ids: formObjectives,
            descriptors: {
              developing: "Basic awareness of key match cues.",
              proficient: "Consistent execution and clear reflection.",
            },
          },
        ],
      };
    }

    if (itemModal.mode === "add") {
      createMutation.mutate(base);
    } else if (itemModal.item) {
      updateMutation.mutate({
        itemId: itemModal.item.id,
        body: { ...base, base_version: itemModal.item.meta.version },
      });
    }
  };

  const handleMoveItem = (itemId: string, delta: -1 | 1) => {
    const visibleIdx = visibleItems.findIndex((i) => i.id === itemId);
    const swapIdx = visibleIdx + delta;
    if (visibleIdx < 0 || swapIdx < 0 || swapIdx >= visibleItems.length) return;
    const neighborId = visibleItems[swapIdx]?.id;
    if (!neighborId) return;
    const globalOrder = allItems.map((i) => i.id);
    const posA = globalOrder.indexOf(itemId);
    const posB = globalOrder.indexOf(neighborId);
    if (posA < 0 || posB < 0) return;
    const nextOrder = [...globalOrder];
    nextOrder[posA] = neighborId;
    nextOrder[posB] = itemId;
    reorderMutation.mutate(nextOrder);
  };

  return (
    <ShellLayout user={user} course={courseQuery.data} activeRun={activeRun}>
      <S09Assessments
        user={user}
        state={loadState}
        course={course}
        items={visibleItems}
        moduleId={moduleId}
        openItemId={openItemId ?? visibleItems[0]?.id}
        save={save}
        validationError={validationError}
        confirmDelete={confirmDeleteIndex}
        onModuleChange={(nextId) => {
          setSelectedModuleId(nextId);
          setOpenItemId(undefined);
        }}
        onOpenItem={(id) => {
          setOpenItemId((prev) => (prev === id ? undefined : id));
        }}
        onAddItem={canEdit ? openAddDialog : undefined}
        onEditItem={canEdit ? openEditDialog : undefined}
        onMoveItem={canEdit ? handleMoveItem : undefined}
        onDeleteItem={canEdit ? (id) => { setConfirmDeleteId(id); } : undefined}
        onConfirmDelete={() => {
          if (confirmDeleteId) deleteMutation.mutate(confirmDeleteId);
        }}
        onCancelDelete={() => { setConfirmDeleteId(null); }}
        onRegenerateItem={
          canEdit
            ? (id) => {
                setRegenInstructions("");
                setRegenItemId(id);
              }
            : undefined
        }
        onRetry={() => {
          void courseQuery.refetch();
          void itemsQuery.refetch();
        }}
      >
        <Dialog
          open={Boolean(itemModal)}
          size="md"
          onClose={() => { setItemModal(null); }}
          title={itemModal?.mode === "add" ? "Add assessment item" : "Edit assessment item"}
          actions={
            <>
              <Button variant="secondary" onClick={() => { setItemModal(null); }}>
                Cancel
              </Button>
              <Button
                variant="primary"
                disabled={createMutation.isPending || updateMutation.isPending}
                onClick={submitItemModal}
              >
                {itemModal?.mode === "add" ? "Create item" : "Save item"}
              </Button>
            </>
          }
        >
          <div className="screen-stack">
            {itemModal?.mode === "add" && (
              <Select
                label="Item type"
                value={formType}
                options={[
                  { value: "multiple_choice", label: "Multiple choice" },
                  { value: "short_answer", label: "Short answer" },
                  { value: "assignment", label: "Assignment" },
                ]}
                onChange={(e) => { setFormType(e.target.value as AssessmentType); }}
              />
            )}
            <Select
              label="Difficulty"
              value={formDifficulty}
              options={[
                { value: "beginner", label: "Beginner" },
                { value: "intermediate", label: "Intermediate" },
                { value: "advanced", label: "Advanced" },
                { value: "pro", label: "Pro" },
              ]}
              onChange={(e) => { setFormDifficulty(e.target.value as SkillLevel); }}
            />
            <Select
              label="Linked lesson (optional)"
              placeholder="Module-wide"
              value={formLessonId}
              options={moduleLessons.map((l) => ({ value: l.id, label: `${String(l.order)}. ${l.title}` }))}
              onChange={(e) => { setFormLessonId(e.target.value); }}
            />
            {formType === "assignment" ? (
              <>
                <TextField
                  label="Assignment title"
                  required
                  value={formTitle}
                  onChange={(e) => { setFormTitle(e.target.value); }}
                />
                <TextArea
                  label="Assignment brief"
                  required
                  rows={3}
                  value={formBrief}
                  onChange={(e) => { setFormBrief(e.target.value); }}
                />
                <TextArea
                  label="Deliverables (one per line)"
                  required
                  rows={2}
                  value={formDeliverables}
                  onChange={(e) => { setFormDeliverables(e.target.value); }}
                />
              </>
            ) : (
              <>
                <TextArea
                  label="Question stem"
                  required
                  rows={2}
                  value={formStem}
                  onChange={(e) => { setFormStem(e.target.value); }}
                />
                {(formType === "multiple_choice" || formType === "multiple_select") && (
                  <div className="screen-stack screen-stack--tight">
                    {formOptions.map((opt, idx) => (
                      <div key={opt.id} className="screen-stack screen-stack--tight">
                        <TextField
                          label={`Option ${opt.id.toUpperCase()} text`}
                          required
                          value={opt.text}
                          onChange={(e) => { setFormOptions((prev) =>
                              prev.map((o, oi) => (oi === idx ? { ...o, text: e.target.value } : o)),
                            ); }
                          }
                        />
                        <Checkbox
                          label={`Option ${opt.id.toUpperCase()} is correct`}
                          checked={opt.correct}
                          onChange={() => { setFormOptions((prev) =>
                              prev.map((o, oi) => ({
                                ...o,
                                correct: formType === "multiple_choice" ? oi === idx : oi === idx ? !o.correct : o.correct,
                              })),
                            ); }
                          }
                        />
                        <TextField
                          label={`Option ${opt.id.toUpperCase()} rationale`}
                          required
                          value={opt.rationale}
                          onChange={(e) => { setFormOptions((prev) =>
                              prev.map((o, oi) => (oi === idx ? { ...o, rationale: e.target.value } : o)),
                            ); }
                          }
                        />
                      </div>
                    ))}
                  </div>
                )}
                {formType === "short_answer" && (
                  <>
                    <TextArea
                      label="Model answer"
                      required
                      rows={2}
                      value={formModelAnswer}
                      onChange={(e) => { setFormModelAnswer(e.target.value); }}
                    />
                    <TextArea
                      label="Marking points (one per line)"
                      required
                      rows={2}
                      value={formMarkingPoints}
                      onChange={(e) => { setFormMarkingPoints(e.target.value); }}
                    />
                  </>
                )}
                <TextArea
                  label="Explanation"
                  required
                  rows={2}
                  value={formExplanation}
                  onChange={(e) => { setFormExplanation(e.target.value); }}
                />
              </>
            )}
            <div className="screen-stack screen-stack--tight">
              <span className="screen-small screen-strong">Objectives</span>
              {(course.frame?.objectives ?? []).map((obj) => (
                <Checkbox
                  key={obj.id}
                  label={`${obj.id}: ${obj.text}`}
                  checked={formObjectives.includes(obj.id)}
                  onChange={() => { setFormObjectives((prev) =>
                      prev.includes(obj.id)
                        ? prev.length > 1
                          ? prev.filter((id) => id !== obj.id)
                          : prev
                        : [...prev, obj.id],
                    ); }
                  }
                />
              ))}
            </div>
          </div>
        </Dialog>

        <Dialog
          open={regenItemId !== null}
          size="md"
          onClose={() => { setRegenItemId(null); }}
          title="Regenerate assessment item?"
          description="Only this assessment item is replaced by the Refinement agent; lessons and other items remain unchanged."
          actions={
            <>
              <Button variant="secondary" onClick={() => { setRegenItemId(null); }}>
                Cancel
              </Button>
              <Button
                variant="primary"
                icon={icons.regenerate}
                disabled={regenMutation.isPending}
                onClick={() => {
                  if (regenItemId) regenMutation.mutate(regenItemId);
                }}
              >
                Regenerate item
              </Button>
            </>
          }
        >
          <TextArea
            label="Instructions (optional)"
            rows={3}
            value={regenInstructions}
            maxLength={2000}
            onChange={(e) => { setRegenInstructions(e.target.value); }}
          />
        </Dialog>
      </S09Assessments>
    </ShellLayout>
  );
}
