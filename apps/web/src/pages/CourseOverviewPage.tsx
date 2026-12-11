import { useQuery } from "@tanstack/react-query";
import { useParams } from "react-router";

import { api, ApiError, type User } from "../api";
import { S06CourseOverview } from "../screens/S06CourseOverview/S06CourseOverview";
import { emptyCoursePlaceholder, formatGameName } from "./courseHelpers";
import { ShellLayout } from "./ShellLayout";

export function CourseOverviewPage({ user }: { user: User }) {
  const { courseId = "" } = useParams();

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
      return s === "planning" || s === "generating" ? 1000 : false;
    },
  });

  const runsQuery = useQuery({
    queryKey: ["course-runs", courseId],
    queryFn: () => api.listRuns(courseId),
    enabled: Boolean(courseId),
  });

  const hasContent = Boolean(courseQuery.data?.frame && courseQuery.data.modules);

  const qaQuery = useQuery({
    queryKey: ["course-qa", courseId],
    queryFn: () => api.getQaReport(courseId),
    enabled: Boolean(courseId) && hasContent,
    retry: (count, error) => !(error instanceof ApiError && error.status === 404) && count < 1,
  });

  const course = courseQuery.data ?? emptyCoursePlaceholder(courseId);
  const runs = runsQuery.data ?? [];
  const activeRun = runs.find((r) => r.status === "queued" || r.status === "running");
  const doneCount = activeRun ? activeRun.steps.filter((s) => s.status === "succeeded").length : 0;
  const progress = activeRun
    ? `${String(doneCount)} of ${String(activeRun.steps.length)} steps complete`
    : undefined;

  const loadState = courseQuery.isError ? "error" : courseQuery.isPending ? "loading" : "ready";

  return (
    <ShellLayout user={user} course={courseQuery.data} activeRun={activeRun}>
      <S06CourseOverview
        user={user}
        state={loadState}
        course={course}
        gameName={formatGameName(packsQuery.data, course.input.game)}
        qa={qaQuery.data}
        runs={runs}
        progress={progress}
        onRetry={() => {
          void courseQuery.refetch();
          void runsQuery.refetch();
          if (hasContent) void qaQuery.refetch();
        }}
      />
    </ShellLayout>
  );
}
