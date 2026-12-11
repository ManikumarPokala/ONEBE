import { useQuery } from "@tanstack/react-query";
import { useParams } from "react-router";

import { api, type User } from "../api";
import { Alert } from "../components/Alert/Alert";
import { LinkButton } from "../components/Button/LinkButton";
import { icons } from "../components/icons";
import { PageHeader } from "../components/PageHeader/PageHeader";
import { S13CoursePreview } from "../screens/S13CoursePreview/S13CoursePreview";
import { emptyCoursePlaceholder, placeholderLesson, useCourseBase } from "./courseHelpers";
import { ShellLayout } from "./ShellLayout";

export { AssessmentsPage } from "./AssessmentsEditorPage";
export { CurriculumPage } from "./CurriculumEditorPage";
export { ExportPage } from "./ExportPage";
export { GlobalHistoryPage, HistoryPage, LessonPickerPage } from "./HistoryPages";
export { LessonPage } from "./LessonEditorPage";
export { ReviewListPage } from "./ReviewListPage";
export { ReviewPage } from "./ReviewPage";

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
