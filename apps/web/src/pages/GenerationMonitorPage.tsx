import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef } from "react";
import { useParams } from "react-router";

import { api, type Run, type User } from "../api";
import { Alert } from "../components/Alert/Alert";
import { Button } from "../components/Button/Button";
import { icons } from "../components/icons";
import { S05GenerationMonitor } from "../screens/S05GenerationMonitor/S05GenerationMonitor";
import { ShellLayout } from "./ShellLayout";

function placeholderRun(courseId: string, runId: string): Run {
  return {
    id: runId,
    course_id: courseId,
    kind: "plan",
    status: "queued",
    created_at: new Date().toISOString(),
    steps: [],
  };
}

export function GenerationMonitorPage({ user }: { user: User }) {
  const { courseId = "", runId = "" } = useParams();
  const queryClient = useQueryClient();
  const invalidatedRef = useRef<string | null>(null);

  const courseQuery = useQuery({
    queryKey: ["course", courseId],
    queryFn: () => api.getCourse(courseId),
    enabled: Boolean(courseId),
  });

  const runsQuery = useQuery({
    queryKey: ["course-runs", courseId],
    queryFn: () => api.listRuns(courseId),
    enabled: Boolean(courseId),
  });

  const resolvedRunId = runId === "latest" ? runsQuery.data?.[0]?.id : runId;

  const runQuery = useQuery({
    queryKey: ["run", resolvedRunId],
    queryFn: () => api.getRun(resolvedRunId ?? ""),
    enabled: Boolean(resolvedRunId),
    refetchInterval: (q) => {
      const s = q.state.data?.status;
      return !s || s === "queued" || s === "running" ? 200 : false;
    },
  });

  const run = runQuery.data;
  const terminal = run?.status === "succeeded" || run?.status === "failed" || run?.status === "cancelled";

  useEffect(() => {
    if (run && terminal && invalidatedRef.current !== `${run.id}:${run.status}`) {
      invalidatedRef.current = `${run.id}:${run.status}`;
      void queryClient.invalidateQueries({ queryKey: ["courses"] });
      void queryClient.invalidateQueries({ queryKey: ["course", courseId] });
      void queryClient.invalidateQueries({ queryKey: ["course-plan", courseId] });
      void queryClient.invalidateQueries({ queryKey: ["course-runs", courseId] });
      void queryClient.invalidateQueries({ queryKey: ["course-qa", courseId] });
      void queryClient.invalidateQueries({ queryKey: ["course-items", courseId] });
    }
  }, [run, terminal, courseId, queryClient]);

  const resumeMutation = useMutation({
    mutationFn: () => api.resumeRun(resolvedRunId ?? ""),
    onSuccess: (resumed) => {
      invalidatedRef.current = null;
      queryClient.setQueryData(["run", resolvedRunId], resumed);
      void queryClient.invalidateQueries({ queryKey: ["course", courseId] });
      void queryClient.invalidateQueries({ queryKey: ["course-runs", courseId] });
    },
  });

  const runs = runsQuery.data ?? [];
  const indexFromNewest = run ? runs.findIndex((r) => r.id === run.id) : -1;
  const runNumber = indexFromNewest >= 0 ? runs.length - indexFromNewest : runs.length || 1;
  const courseTitle = courseQuery.data?.frame?.title ?? courseQuery.data?.input.topic ?? "Course";

  const hasError =
    runQuery.isError ||
    (runId === "latest" && runsQuery.isError) ||
    (runId === "latest" && runsQuery.isSuccess && !resolvedRunId);
  const loadState = hasError ? "error" : runQuery.isPending || !run ? "loading" : "ready";
  const activeRun =
    run && (run.status === "queued" || run.status === "running") ? run : undefined;

  return (
    <ShellLayout user={user} course={courseQuery.data} activeRun={activeRun}>
      <S05GenerationMonitor
        user={user}
        state={loadState}
        run={run ?? placeholderRun(courseId, resolvedRunId ?? runId)}
        runNumber={runNumber}
        courseTitle={courseTitle}
        onRetry={() => {
          void runsQuery.refetch();
          void runQuery.refetch();
        }}
      />
      {run?.status === "failed" && user.roles.includes("designer") && (
        <div className="screen-actions">
          <Button
            variant="primary"
            icon={icons.regenerate}
            pending={resumeMutation.isPending}
            pendingLabel="Resuming…"
            onClick={() => {
              resumeMutation.mutate();
            }}
          >
            Resume from failed step
          </Button>
          {resumeMutation.isError && (
            <Alert tone="danger" announce>
              Couldn't resume run: {resumeMutation.error.message}
            </Alert>
          )}
        </div>
      )}
    </ShellLayout>
  );
}
