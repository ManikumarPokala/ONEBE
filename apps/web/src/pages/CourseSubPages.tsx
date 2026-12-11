import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useParams } from "react-router";

import { api, ApiError, type Course, type User } from "../api";
import { Alert } from "../components/Alert/Alert";
import { LinkButton } from "../components/Button/LinkButton";
import { icons } from "../components/icons";
import { PageHeader } from "../components/PageHeader/PageHeader";
import { S07Curriculum } from "../screens/S07Curriculum/S07Curriculum";
import { S08LessonEditor } from "../screens/S08LessonEditor/S08LessonEditor";
import { S09Assessments } from "../screens/S09Assessments/S09Assessments";
import { S12QaReview } from "../screens/S12QaReview/S12QaReview";
import { S13CoursePreview } from "../screens/S13CoursePreview/S13CoursePreview";
import { S15History } from "../screens/S15History/S15History";
import type { LessonOutline } from "../screens/types";
import { emptyCoursePlaceholder, formatGameName, placeholderLesson, useCourseBase } from "./courseHelpers";
import { ShellLayout } from "./ShellLayout";

function flattenLessons(course: Course | undefined): (LessonOutline & { number: string })[] {
  if (!course?.modules) return [];
  return course.modules.flatMap((mod) =>
    mod.lessons.map((les) => ({
      ...les,
      number: `${String(mod.order)}.${String(les.order)}`,
    })),
  );
}

function Phase3InspectionNote() {
  return (
    <Alert tone="info">
      Phase 3 inspection view: generated course structure, lessons, claims, and assessments are live. Inline editing and targeted regeneration arrive in Phase 4.
    </Alert>
  );
}

export function CurriculumPage({ user }: { user: User }) {
  const { courseId = "" } = useParams();
  const { courseQuery, activeRun } = useCourseBase(courseId);
  const course = courseQuery.data ?? emptyCoursePlaceholder(courseId);
  const loadState = courseQuery.isError ? "error" : courseQuery.isPending ? "loading" : "ready";
  const designer = user.roles.includes("designer");

  return (
    <ShellLayout user={user} course={courseQuery.data} activeRun={activeRun}>
      {designer && loadState === "ready" && <Phase3InspectionNote />}
      <S07Curriculum
        user={user}
        state={loadState}
        course={course}
        onRetry={() => {
          void courseQuery.refetch();
        }}
      />
    </ShellLayout>
  );
}

export function LessonPage({ user }: { user: User }) {
  const { courseId = "", lessonId = "" } = useParams();
  const { packsQuery, courseQuery, activeRun } = useCourseBase(courseId);
  const gameId = courseQuery.data?.input.game ?? "";
  const designer = user.roles.includes("designer");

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

  const course = courseQuery.data ?? emptyCoursePlaceholder(courseId);
  const flat = flattenLessons(courseQuery.data);
  const idx = flat.findIndex((item) => item.id === lessonId);
  const previous = idx > 0 ? flat[idx - 1] : undefined;
  const next = idx >= 0 && idx + 1 < flat.length ? flat[idx + 1] : undefined;
  const sources = (packDetailQuery.data?.knowledge_base ?? []).map(({ id, title }) => ({ id, title }));

  const waitingForPack = Boolean(gameId) && packDetailQuery.isPending;
  const loadState =
    courseQuery.isError || lessonQuery.isError
      ? "error"
      : courseQuery.isPending || lessonQuery.isPending || waitingForPack
        ? "loading"
        : "ready";

  return (
    <ShellLayout user={user} course={courseQuery.data} activeRun={activeRun}>
      {designer && loadState === "ready" && <Phase3InspectionNote />}
      <S08LessonEditor
        user={user}
        state={loadState}
        course={course}
        gameName={formatGameName(packsQuery.data, course.input.game)}
        lesson={lessonQuery.data ?? placeholderLesson(courseId, lessonId)}
        sources={sources}
        previous={previous}
        next={next}
        onRetry={() => {
          void courseQuery.refetch();
          void lessonQuery.refetch();
          if (gameId) void packDetailQuery.refetch();
        }}
      />
    </ShellLayout>
  );
}

export function LessonVideoPlaceholderPage({ user }: { user: User }) {
  const { courseId = "", lessonId = "" } = useParams();
  const { courseQuery, activeRun } = useCourseBase(courseId);
  const course = courseQuery.data;
  const title = course?.frame?.title ?? course?.input.topic ?? "Course";

  return (
    <ShellLayout user={user} course={course} activeRun={activeRun}>
      <div className="screen">
        <PageHeader
          breadcrumb={[
            { label: "Courses", to: "/" },
            { label: title, to: `/courses/${courseId}` },
            { label: "Lesson", to: `/courses/${courseId}/lessons/${lessonId}` },
            { label: "Video" },
          ]}
          title="Lesson video workspace"
          meta="Video storyboarding and rendering arrive in Phase 5."
        />
        <Alert
          tone="info"
          title="Phase 3 generates text courses first"
          action={
            <LinkButton
              to={`/courses/${courseId}/lessons/${lessonId}`}
              variant="secondary"
              icon={icons.previous}
            >
              Back to lesson
            </LinkButton>
          }
        >
          Media storyboards, voiceover synthesis, slides, and Manim video renders are scheduled for Phase 5. The lesson script and claims are already ready to review.
        </Alert>
      </div>
    </ShellLayout>
  );
}

export function AssessmentsPage({ user }: { user: User }) {
  const { courseId = "" } = useParams();
  const { courseQuery, activeRun } = useCourseBase(courseId);
  const [selectedModuleId, setSelectedModuleId] = useState("");
  const [openItemId, setOpenItemId] = useState<string | undefined>(undefined);
  const designer = user.roles.includes("designer");

  const itemsQuery = useQuery({
    queryKey: ["course-items", courseId],
    queryFn: () => api.listAssessmentItems(courseId),
    enabled: Boolean(courseId),
  });

  const course = courseQuery.data ?? emptyCoursePlaceholder(courseId);
  const moduleId = selectedModuleId || course.modules?.[0]?.id || "";
  const visibleItems = (itemsQuery.data ?? []).filter(
    (item) => !moduleId || !item.module_id || item.module_id === moduleId,
  );
  const loadState =
    courseQuery.isError || itemsQuery.isError
      ? "error"
      : courseQuery.isPending || itemsQuery.isPending
        ? "loading"
        : "ready";

  return (
    <ShellLayout user={user} course={courseQuery.data} activeRun={activeRun}>
      {designer && loadState === "ready" && <Phase3InspectionNote />}
      <S09Assessments
        user={user}
        state={loadState}
        course={course}
        items={visibleItems}
        moduleId={moduleId}
        openItemId={openItemId ?? visibleItems[0]?.id}
        onModuleChange={(nextId) => {
          setSelectedModuleId(nextId);
          setOpenItemId(undefined);
        }}
        onOpenItem={(id) => {
          setOpenItemId((prev) => (prev === id ? undefined : id));
        }}
        onRetry={() => {
          void courseQuery.refetch();
          void itemsQuery.refetch();
        }}
      />
    </ShellLayout>
  );
}

export function ReviewPage({ user }: { user: User }) {
  const { courseId = "" } = useParams();
  const { packsQuery, courseQuery, activeRun } = useCourseBase(courseId);

  const qaQuery = useQuery({
    queryKey: ["course-qa", courseId],
    queryFn: () => api.getQaReport(courseId),
    enabled: Boolean(courseId),
    retry: (count, error) => !(error instanceof ApiError && error.status === 404) && count < 1,
  });

  const course = courseQuery.data ?? emptyCoursePlaceholder(courseId);
  const pack = packsQuery.data?.find((p) => p.id === course.input.game);
  const loadState =
    courseQuery.isError || qaQuery.isError
      ? "error"
      : courseQuery.isPending || qaQuery.isPending
        ? "loading"
        : "ready";

  return (
    <ShellLayout user={user} course={courseQuery.data} activeRun={activeRun}>
      <S12QaReview
        user={user}
        state={loadState}
        course={course}
        gameName={formatGameName(packsQuery.data, course.input.game)}
        report={qaQuery.data}
        context={{
          round: 1,
          designer: "Course Designer",
          currentPatch: pack?.patch_version ?? course.game_patch_version,
        }}
        decisionUnavailableReason="Domain Reviewer approvals and change requests arrive in Phase 4. Automated QA checks and unverified claims are ready to inspect above."
        onRetry={() => {
          void courseQuery.refetch();
          void qaQuery.refetch();
        }}
      />
    </ShellLayout>
  );
}

export function PreviewPage({ user }: { user: User }) {
  const { courseId = "", lessonId: paramLessonId } = useParams();
  const { courseQuery, activeRun } = useCourseBase(courseId);

  const course = courseQuery.data ?? emptyCoursePlaceholder(courseId);
  const resolvedLessonId = paramLessonId ?? courseQuery.data?.modules?.[0]?.lessons[0]?.id ?? "";
  const gameId = courseQuery.data?.input.game ?? "";

  const packDetailQuery = useQuery({
    queryKey: ["game-pack", gameId],
    queryFn: () => api.getGamePack(gameId),
    enabled: Boolean(gameId && resolvedLessonId),
  });

  const lessonQuery = useQuery({
    queryKey: ["lesson", courseId, resolvedLessonId],
    queryFn: () => api.getLesson(courseId, resolvedLessonId),
    enabled: Boolean(courseId && resolvedLessonId),
  });

  const itemsQuery = useQuery({
    queryKey: ["course-items", courseId],
    queryFn: () => api.listAssessmentItems(courseId),
    enabled: Boolean(courseId && resolvedLessonId),
  });

  if (courseQuery.isSuccess && !resolvedLessonId) {
    const title = course.frame?.title ?? course.input.topic;
    return (
      <ShellLayout user={user} course={courseQuery.data} activeRun={activeRun}>
        <div className="screen">
          <PageHeader
            breadcrumb={[{ label: "Courses", to: "/" }, { label: title, to: `/courses/${courseId}` }, { label: "Preview" }]}
            title="Preview"
            meta="Learner preview opens once lessons are generated."
          />
          <Alert
            tone="info"
            title="No lessons generated yet"
            action={
              <LinkButton to={`/courses/${courseId}`} variant="secondary" icon={icons.overview}>
                Back to the course
              </LinkButton>
            }
          >
            Run full generation first so lessons and assessments appear in the learner preview.
          </Alert>
        </div>
      </ShellLayout>
    );
  }

  const sources = (packDetailQuery.data?.knowledge_base ?? []).map(({ id, title }) => ({ id, title }));
  const lessonItems = (itemsQuery.data ?? []).filter((item) => item.lesson_id === resolvedLessonId);

  const waitingForLesson = Boolean(resolvedLessonId) && (lessonQuery.isPending || packDetailQuery.isPending);
  const loadState =
    courseQuery.isError || lessonQuery.isError
      ? "error"
      : courseQuery.isPending || waitingForLesson
        ? "loading"
        : "ready";

  return (
    <ShellLayout user={user} course={courseQuery.data} activeRun={activeRun}>
      <S13CoursePreview
        user={user}
        state={loadState}
        course={course}
        lesson={lessonQuery.data ?? placeholderLesson(courseId, resolvedLessonId)}
        sources={sources}
        items={lessonItems}
        onRetry={() => {
          void courseQuery.refetch();
          if (resolvedLessonId) void lessonQuery.refetch();
        }}
      />
    </ShellLayout>
  );
}

export function HistoryPage({ user }: { user: User }) {
  const { courseId = "" } = useParams();
  const { courseQuery, runsQuery, activeRun } = useCourseBase(courseId);
  const course = courseQuery.data ?? emptyCoursePlaceholder(courseId);
  const loadState =
    courseQuery.isError || runsQuery.isError
      ? "error"
      : courseQuery.isPending || runsQuery.isPending
        ? "loading"
        : "ready";

  return (
    <ShellLayout user={user} course={courseQuery.data} activeRun={activeRun}>
      <S15History
        scope="course"
        state={loadState}
        course={course}
        runs={runsQuery.data ?? []}
        onRetry={() => {
          void courseQuery.refetch();
          void runsQuery.refetch();
        }}
      />
    </ShellLayout>
  );
}

export function ExportPlaceholderPage({ user }: { user: User }) {
  const { courseId = "" } = useParams();
  const { courseQuery, activeRun } = useCourseBase(courseId);
  const title = courseQuery.data?.frame?.title ?? courseQuery.data?.input.topic ?? "Course";

  return (
    <ShellLayout user={user} course={courseQuery.data} activeRun={activeRun}>
      <div className="screen">
        <PageHeader
          breadcrumb={[{ label: "Courses", to: "/" }, { label: title, to: `/courses/${courseId}` }, { label: "Export" }]}
          title="Export package"
          meta="Export packaging arrives after Phase 4 review and Phase 5 media production."
        />
        <Alert
          tone="info"
          title="Export is not enabled in Phase 3"
          action={
            <LinkButton to={`/courses/${courseId}`} variant="secondary" icon={icons.overview}>
              Back to the course
            </LinkButton>
          }
        >
          Text course generation is complete. Final SCORM/ZIP export packaging requires Domain Reviewer approval (Phase 4) and rendered media assets (Phase 5).
        </Alert>
      </div>
    </ShellLayout>
  );
}

export function ReviewListPlaceholderPage({ user }: { user: User }) {
  return (
    <ShellLayout user={user}>
      <div className="screen">
        <PageHeader
          breadcrumb={[{ label: "Courses", to: "/" }, { label: "Review queue" }]}
          title="Review queue"
          meta="Domain Reviewer decision workflow arrives in Phase 4."
        />
        <Alert
          tone="info"
          title="Inspect courses from the Courses dashboard"
          action={
            <LinkButton to="/" variant="secondary" icon={icons.courses}>
              Back to courses
            </LinkButton>
          }
        >
          Open any generated course from the dashboard to inspect its automated QA report and unverified claims.
        </Alert>
      </div>
    </ShellLayout>
  );
}
