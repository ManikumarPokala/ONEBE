import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router";

import { api, ApiError, type CoursePlan, type User } from "../api";
import { Alert } from "../components/Alert/Alert";
import { S04PlanReview } from "../screens/S04PlanReview/S04PlanReview";
import { LIMITS, type SaveState } from "../screens/types";
import { emptyCoursePlaceholder, formatGameName } from "./courseHelpers";
import { ShellLayout } from "./ShellLayout";

function validatePlan(plan: CoursePlan): Record<string, string> {
  const errors: Record<string, string> = {};
  if (
    !Number.isInteger(plan.duration_minutes) ||
    plan.duration_minutes < LIMITS.duration.min ||
    plan.duration_minutes > LIMITS.duration.max
  ) {
    errors.duration_minutes = `Duration must be a whole number from ${String(LIMITS.duration.min)} to ${String(LIMITS.duration.max)}.`;
  }
  if (!Number.isInteger(plan.module_count) || plan.module_count < LIMITS.modules.min || plan.module_count > LIMITS.modules.max) {
    errors.module_count = `Modules must be from ${String(LIMITS.modules.min)} to ${String(LIMITS.modules.max)}.`;
  }
  if (
    !Number.isInteger(plan.lessons_per_module) ||
    plan.lessons_per_module < LIMITS.lessonsPerModule.min ||
    plan.lessons_per_module > LIMITS.lessonsPerModule.max
  ) {
    errors.lessons_per_module = `Lessons per module must be from ${String(LIMITS.lessonsPerModule.min)} to ${String(LIMITS.lessonsPerModule.max)}.`;
  }
  const vidLen = plan.media_plan.target_video_minutes;
  if (!Number.isFinite(vidLen) || vidLen < LIMITS.videoMinutes.min || vidLen > LIMITS.videoMinutes.max) {
    errors.target_video_minutes = `Target video length must be between ${String(LIMITS.videoMinutes.min)} and ${String(LIMITS.videoMinutes.max)} minutes.`;
  }
  if (plan.assessment_types.length === 0) {
    errors.assessment_types = "Pick at least one assessment type.";
  }
  return errors;
}

export function PlanReviewPage({ user }: { user: User }) {
  const { courseId = "" } = useParams();
  return <PlanReviewContent key={courseId} courseId={courseId} user={user} />;
}

function PlanReviewContent({ courseId, user }: { courseId: string; user: User }) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const [editedPlan, setEditedPlan] = useState<CoursePlan | undefined>(undefined);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [saveState, setSaveState] = useState<SaveState>("saved");
  const [inputsOpen, setInputsOpen] = useState(false);

  const editSeqRef = useRef(0);
  const dirtyRef = useRef(false);
  const debounceRef = useRef<number | undefined>(undefined);
  const inFlightSaveRef = useRef<Promise<CoursePlan> | null>(null);

  const packsQuery = useQuery({
    queryKey: ["game-packs"],
    queryFn: api.listGamePacks,
  });

  const courseQuery = useQuery({
    queryKey: ["course", courseId],
    queryFn: () => api.getCourse(courseId),
    enabled: Boolean(courseId),
    refetchInterval: (q) => {
      const s = q.state.data?.status;
      return s === "planning" || s === "generating" ? 300 : false;
    },
  });

  const runsQuery = useQuery({
    queryKey: ["course-runs", courseId],
    queryFn: () => api.listRuns(courseId),
    enabled: Boolean(courseId),
  });

  const planQuery = useQuery({
    queryKey: ["course-plan", courseId],
    queryFn: () => api.getCoursePlan(courseId),
    enabled: Boolean(courseId),
    retry: (count, error) => !(error instanceof ApiError && error.status === 404) && count < 2,
    refetchInterval: (q) => {
      if (q.state.status === "error" && !(q.state.error instanceof ApiError && q.state.error.status === 404)) {
        return false;
      }
      if (q.state.data) return false;
      const status = courseQuery.data?.status;
      return status === "planning" ? 300 : false;
    },
  });

  useEffect(() => {
    return () => {
      if (debounceRef.current !== undefined) window.clearTimeout(debounceRef.current);
    };
  }, []);

  const draftPlan = editedPlan ?? planQuery.data;

  const savePlanMutation = useMutation({
    mutationFn: ({ plan }: { plan: CoursePlan; seq: number }) => api.updateCoursePlan(courseId, plan),
    onSuccess: (saved, variables) => {
      // Never let an older in-flight PUT response overwrite newer user keystrokes.
      if (variables.seq !== editSeqRef.current) return;
      dirtyRef.current = false;
      setEditedPlan(saved);
      setSaveState("saved");
      queryClient.setQueryData(["course-plan", courseId], saved);
      void queryClient.invalidateQueries({ queryKey: ["course", courseId] });
    },
    onError: (_err, variables) => {
      if (variables.seq === editSeqRef.current) {
        setSaveState("error");
      }
    },
  });

  function dispatchSave(plan: CoursePlan, seq: number): Promise<CoursePlan> {
    const promise = savePlanMutation.mutateAsync({ plan, seq }).finally(() => {
      if (inFlightSaveRef.current === promise) {
        inFlightSaveRef.current = null;
      }
    });
    inFlightSaveRef.current = promise;
    return promise;
  }

  const startFullMutation = useMutation({
    mutationFn: async () => {
      if (debounceRef.current !== undefined) {
        window.clearTimeout(debounceRef.current);
        debounceRef.current = undefined;
      }
      if (inFlightSaveRef.current) {
        await inFlightSaveRef.current;
      }
      if (dirtyRef.current && draftPlan) {
        await dispatchSave(draftPlan, editSeqRef.current);
      }
      return api.startGeneration(courseId, "full");
    },
    onSuccess: (run) => {
      void queryClient.invalidateQueries({ queryKey: ["course", courseId] });
      void queryClient.invalidateQueries({ queryKey: ["course-runs", courseId] });
      void navigate(`/courses/${courseId}/runs/${run.id}`);
    },
  });

  const course = courseQuery.data ?? emptyCoursePlaceholder(courseId);
  const runs = runsQuery.data ?? [];
  const activeRun = runs.find((r) => r.status === "queued" || r.status === "running");
  const isWaitingForPlan =
    !planQuery.data && (course.status === "planning" || activeRun?.kind === "plan");

  const hasPlanError =
    courseQuery.isError ||
    (planQuery.isError &&
      !(planQuery.error instanceof ApiError && planQuery.error.status === 404 && isWaitingForPlan));

  const loadState = hasPlanError
    ? "error"
    : courseQuery.isPending || isWaitingForPlan || planQuery.isPending
      ? "loading"
      : "ready";

  const locked = Boolean(
    course.frame ||
      course.status === "generating" ||
      runs.some((r) => (r.kind === "full" || r.kind === "regeneration") && r.status !== "failed"),
  );

  function handlePlanChange(nextPlan: CoursePlan) {
    editSeqRef.current += 1;
    const currentSeq = editSeqRef.current;
    setEditedPlan(nextPlan);
    const nextErrors = validatePlan(nextPlan);
    setErrors(nextErrors);
    if (debounceRef.current !== undefined) {
      window.clearTimeout(debounceRef.current);
      debounceRef.current = undefined;
    }
    if (Object.keys(nextErrors).length > 0) {
      dirtyRef.current = false;
      setSaveState("saved");
      return;
    }
    dirtyRef.current = true;
    setSaveState("saving");
    debounceRef.current = window.setTimeout(() => {
      debounceRef.current = undefined;
      void dispatchSave(nextPlan, currentSeq);
    }, 200);
  }

  return (
    <ShellLayout user={user} course={courseQuery.data} activeRun={activeRun}>
      {startFullMutation.isError && (
        <Alert tone="danger" announce title="Couldn't start full generation">
          {startFullMutation.error.message}
        </Alert>
      )}
      <S04PlanReview
        user={user}
        state={loadState}
        course={course}
        gameName={formatGameName(packsQuery.data, course.input.game)}
        plan={draftPlan}
        errors={errors}
        save={saveState}
        locked={locked}
        startPending={startFullMutation.isPending}
        inputsOpen={inputsOpen}
        onPlanChange={handlePlanChange}
        onRetrySave={() => {
          if (draftPlan && Object.keys(validatePlan(draftPlan)).length === 0) {
            setSaveState("saving");
            void dispatchSave(draftPlan, editSeqRef.current);
          }
        }}
        onStartGeneration={() => {
          if (!draftPlan) return;
          const validation = validatePlan(draftPlan);
          setErrors(validation);
          if (Object.keys(validation).length > 0) return;
          startFullMutation.mutate();
        }}
        onViewInputs={() => {
          setInputsOpen(true);
        }}
        onCloseInputs={() => {
          setInputsOpen(false);
        }}
        onRetry={() => {
          void courseQuery.refetch();
          void planQuery.refetch();
        }}
      />
    </ShellLayout>
  );
}
