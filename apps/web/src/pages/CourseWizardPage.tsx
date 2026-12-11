import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRef, useState } from "react";
import { useNavigate } from "react-router";

import { api, ApiError, ROLE_LABELS, type CourseInput, type User } from "../api";
import { Alert } from "../components/Alert/Alert";
import { PageHeader } from "../components/PageHeader/PageHeader";
import { Skeleton } from "../components/Skeleton/Skeleton";
import { S03CourseWizard, type CourseInputDraft } from "../screens/S03CourseWizard/S03CourseWizard";
import { S22AccessDenied } from "../screens/S22AccessDenied/S22AccessDenied";
import { LoadError, Loading } from "../screens/shared/parts";
import { LIMITS } from "../screens/types";
import { ShellLayout } from "./ShellLayout";

const INITIAL_DRAFT: CourseInputDraft = {
  game: "",
  topic: "",
  target_audience: "",
  skill_level: "",
  region: "",
  language: "en",
  learning_objectives: [""],
};

function stepForField(field: string): number {
  if (field === "game") return 0;
  if (field === "topic" || field === "target_audience") return 1;
  if (field === "skill_level" || field === "region") return 2;
  if (field.startsWith("learning_objectives")) return 3;
  return 4;
}

function validateStep(step: number, values: CourseInputDraft): Record<string, string> {
  const errors: Record<string, string> = {};
  if (step === 0 || step === 4) {
    if (!values.game) errors.game = "Pick the game this course is for.";
  }
  if (step === 1 || step === 4) {
    const topic = values.topic.trim();
    const audience = values.target_audience.trim();
    if (topic.length < 3) errors.topic = "Write a topic of at least 3 characters.";
    else if (topic.length > LIMITS.topic) errors.topic = `Keep topic under ${String(LIMITS.topic)} characters.`;
    if (audience.length < 3) errors.target_audience = "Describe the target audience (at least 3 characters).";
    else if (audience.length > LIMITS.target_audience) {
      errors.target_audience = `Keep target audience under ${String(LIMITS.target_audience)} characters.`;
    }
  }
  if (step === 2 || step === 4) {
    const region = values.region.trim();
    if (!values.skill_level) errors.skill_level = "Choose a skill level.";
    if (region.length < 2) errors.region = "Write a region of at least 2 characters (e.g. India).";
    else if (region.length > LIMITS.region) errors.region = `Keep region under ${String(LIMITS.region)} characters.`;
  }
  if (step === 3 || step === 4) {
    const seen = new Set<string>();
    values.learning_objectives.forEach((raw, idx) => {
      const obj = raw.trim();
      const key = `learning_objectives.${String(idx)}`;
      if (obj.length < 5) {
        errors[key] = "Each objective needs at least 5 characters.";
      } else if (obj.length > LIMITS.objective) {
        errors[key] = `Keep objective under ${String(LIMITS.objective)} characters.`;
      } else if (seen.has(obj.toLowerCase())) {
        errors[key] = "Each objective must be distinct.";
      } else {
        seen.add(obj.toLowerCase());
      }
    });
  }
  return errors;
}

export function CourseWizardPage({ user }: { user: User }) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [step, setStep] = useState(0);
  const [values, setValues] = useState<CourseInputDraft>(INITIAL_DRAFT);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [submitDetail, setSubmitDetail] = useState<string | null>(null);
  const [confirmCancel, setConfirmCancel] = useState(false);
  const createdCourseIdRef = useRef<string | null>(null);

  const designer = user.roles.includes("designer");

  const packsQuery = useQuery({
    queryKey: ["game-packs"],
    queryFn: api.listGamePacks,
    enabled: designer,
  });

  const createAndPlan = useMutation({
    mutationFn: async (input: CourseInput) => {
      let courseId = createdCourseIdRef.current;
      if (!courseId) {
        const course = await api.createCourse(input);
        courseId = course.id;
        createdCourseIdRef.current = courseId;
        void queryClient.invalidateQueries({ queryKey: ["courses"] });
      }
      const run = await api.startGeneration(courseId, "plan");
      return { courseId, run };
    },
    onSuccess: ({ courseId, run }) => {
      createdCourseIdRef.current = null;
      void queryClient.invalidateQueries({ queryKey: ["courses"] });
      void navigate(`/courses/${courseId}/runs/${run.id}`);
    },
    onError: (err) => {
      if (err instanceof ApiError && err.problem?.errors?.length) {
        const nextErrors: Record<string, string> = {};
        for (const item of err.problem.errors) {
          const clean = item.path.replace(/^\$\.?/, "").replaceAll("/", ".");
          if (clean) nextErrors[clean] = item.message;
        }
        if (Object.keys(nextErrors).length > 0) {
          setErrors(nextErrors);
          const earliest = Math.min(...Object.keys(nextErrors).map(stepForField));
          if (earliest < 4) setStep(earliest);
        }
      }
      setSubmitDetail(err instanceof Error ? err.message : "Could not create course");
    },
  });

  if (!designer) {
    return (
      <ShellLayout user={user} showNewCourseAction={false}>
        <S22AccessDenied page="New course" roles={user.roles.map((r) => ROLE_LABELS[r])} />
      </ShellLayout>
    );
  }

  if (packsQuery.isError) {
    return (
      <ShellLayout user={user} showNewCourseAction={false}>
        <div className="screen">
          <PageHeader
            breadcrumb={[{ label: "Courses", to: "/" }, { label: "New course" }]}
            title="New course"
          />
          <LoadError
            title="We couldn't load the game packs."
            parent={{ to: "/", label: "Back to courses" }}
            onRetry={() => {
              void packsQuery.refetch();
            }}
          >
            ONEBE needs an active game pack before creating a course. Check your connection and try again.
          </LoadError>
        </div>
      </ShellLayout>
    );
  }

  if (packsQuery.isPending) {
    return (
      <ShellLayout user={user} showNewCourseAction={false}>
        <div className="screen">
          <PageHeader
            breadcrumb={[{ label: "Courses", to: "/" }, { label: "New course" }]}
            title="New course"
          />
          <Loading label="Loading game packs">
            <Skeleton shape="block" height="var(--onebe-space-80)" />
          </Loading>
        </div>
      </ShellLayout>
    );
  }

  function handleNext() {
    const stepErrors = validateStep(step, values);
    setErrors(stepErrors);
    if (Object.keys(stepErrors).length === 0) {
      setStep((prev) => Math.min(4, prev + 1));
    }
  }

  function handleSubmit() {
    setSubmitDetail(null);
    const allErrors = validateStep(4, values);
    setErrors(allErrors);
    if (Object.keys(allErrors).length > 0 || !values.skill_level) return;
    const payload: CourseInput = {
      game: values.game,
      topic: values.topic.trim(),
      target_audience: values.target_audience.trim(),
      skill_level: values.skill_level,
      region: values.region.trim(),
      language: "en",
      learning_objectives: values.learning_objectives.map((o) => o.trim()),
    };
    createAndPlan.mutate(payload);
  }

  return (
    <ShellLayout user={user} showNewCourseAction={false}>
      {submitDetail && (
        <Alert tone="danger" announce title="Couldn't start planning">
          {submitDetail}
        </Alert>
      )}
      <S03CourseWizard
        gamePacks={packsQuery.data}
        step={step}
        values={values}
        errors={errors}
        submit={createAndPlan.isPending ? "pending" : createAndPlan.isError ? "error" : "idle"}
        confirmCancel={confirmCancel}
        onChange={(nextValues) => {
          createdCourseIdRef.current = null;
          setSubmitDetail(null);
          setValues(nextValues);
          if (Object.keys(errors).length > 0) setErrors({});
        }}
        onStepSelect={(targetStep) => {
          if (targetStep <= step) {
            setStep(targetStep);
            setErrors({});
          } else {
            const stepErrors = validateStep(step, values);
            setErrors(stepErrors);
            if (Object.keys(stepErrors).length === 0) setStep(targetStep);
          }
        }}
        onNext={handleNext}
        onBack={() => {
          setErrors({});
          setStep((prev) => Math.max(0, prev - 1));
        }}
        onSubmit={handleSubmit}
        onCancel={() => {
          setConfirmCancel(true);
        }}
        onKeepEditing={() => {
          setConfirmCancel(false);
        }}
        onDiscard={() => {
          void navigate("/");
        }}
      />
    </ShellLayout>
  );
}
