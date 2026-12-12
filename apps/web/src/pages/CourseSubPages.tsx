import { useQuery } from "@tanstack/react-query";
import { useParams } from "react-router";

import { api, ApiError, type User } from "../api";
import { Alert } from "../components/Alert/Alert";
import { LinkButton } from "../components/Button/LinkButton";
import { icons } from "../components/icons";
import { PageHeader } from "../components/PageHeader/PageHeader";
import { S13CoursePreview, type S13MediaPreview } from "../screens/S13CoursePreview/S13CoursePreview";
import { emptyCoursePlaceholder, placeholderLesson, useCourseBase } from "./courseHelpers";
import "./Phase6Pages.css";
import { ShellLayout } from "./ShellLayout";

export { AssessmentsPage } from "./AssessmentsEditorPage";
export { AssetLibraryPage } from "./AssetLibraryPage";
export { CurriculumPage } from "./CurriculumEditorPage";
export { ExportPage } from "./ExportPage";
export { GlobalHistoryPage, HistoryPage, LessonPickerPage } from "./HistoryPages";
export { LessonPage } from "./LessonEditorPage";
export { ReviewListPage } from "./ReviewListPage";
export { ReviewPage } from "./ReviewPage";
export { VideoWorkspacePage } from "./VideoWorkspacePage";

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

  const assetsQuery = useQuery({
    queryKey: ["course-assets", courseId],
    queryFn: () => api.listCourseAssets(courseId),
    enabled: Boolean(courseId && resolvedLessonId),
    retry: (count, error) => !(error instanceof ApiError && error.status === 404) && count < 1,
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
  const lessonAssets = (assetsQuery.data ?? []).filter((asset) => asset.lesson_id === resolvedLessonId);
  const videoAsset = lessonAssets.find((asset) => asset.kind === "video_mp4");
  const posterAsset = lessonAssets.find((asset) => asset.kind === "thumbnail_lesson");
  const vttAsset = lessonAssets.find((asset) => asset.kind === "subtitles_vtt");
  const diagramAsset = lessonAssets.find((asset) => asset.kind === "diagram_svg");
  const mediaPreview: S13MediaPreview | undefined = resolvedLessonId
    ? {
        videoUrl: videoAsset ? api.resolveAssetContentUrl(videoAsset) : undefined,
        posterUrl: posterAsset ? api.resolveAssetContentUrl(posterAsset) : undefined,
        vttUrl: vttAsset ? api.resolveAssetContentUrl(vttAsset) : undefined,
        videoTitle: videoAsset?.title,
        diagramUrl: diagramAsset ? api.resolveAssetContentUrl(diagramAsset) : undefined,
        diagramTitle: diagramAsset?.title,
        videoWorkspaceTo: `/courses/${courseId}/lessons/${resolvedLessonId}/video`,
        exportTo: `/courses/${courseId}/export`,
      }
    : undefined;

  const waitingForLesson = Boolean(resolvedLessonId) && (lessonQuery.isPending || packDetailQuery.isPending);
  const loadState =
    courseQuery.isError || lessonQuery.isError
      ? "error"
      : courseQuery.isPending || waitingForLesson
        ? "loading"
        : "ready";

  return (
    <ShellLayout user={user} course={courseQuery.data} activeRun={activeRun}>
      <div className="p6-screen">
        <S13CoursePreview
          user={user}
          state={loadState}
          course={course}
          lesson={lessonQuery.data ?? placeholderLesson(courseId, resolvedLessonId)}
          sources={sources}
          items={lessonItems}
          mediaPreview={mediaPreview}
          onRetry={() => {
            void courseQuery.refetch();
            if (resolvedLessonId) void lessonQuery.refetch();
          }}
        />
      </div>
    </ShellLayout>
  );
}
