import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef } from "react";

import { api, type Course, type CourseSummary, type GamePackSummary, type Lesson } from "../api";
import type { CourseNavigation } from "../components/AppShell/AppShell";
import type { NavItem } from "../components/AppShell/navTypes";
import { icons } from "../components/icons";
import type { CourseListItem } from "../screens/fixtures";

export function formatGameName(packs: readonly GamePackSummary[] | undefined, gameId: string): string {
  return packs?.find((pack) => pack.id === gameId)?.name ?? gameId;
}

export function toCourseListItem(item: CourseSummary): CourseListItem {
  return {
    ...item,
    game_patch_version: item.game_patch_version ?? "",
  };
}

/** Collect all course summary pages (bounded to 10 pages of 100 items). */
export async function fetchAllCourseSummaries(): Promise<CourseSummary[]> {
  const items: CourseSummary[] = [];
  let cursor: string | undefined;
  for (let page = 0; page < 10; page += 1) {
    const res = await api.listCourses(cursor ? { limit: 100, cursor } : { limit: 100 });
    items.push(...res.items);
    if (!res.next_cursor) break;
    cursor = res.next_cursor;
  }
  return items;
}

export function emptyCoursePlaceholder(courseId: string): Course {
  return {
    id: courseId,
    input: {
      game: "bgmi",
      topic: "Loading course…",
      target_audience: "",
      skill_level: "intermediate",
      region: "",
      language: "en",
      learning_objectives: ["Loading objectives…"],
    },
    game_patch_version: "1.0",
    status: "draft",
  };
}

export function placeholderLesson(courseId: string, lessonId: string): Lesson {
  return {
    id: lessonId,
    course_id: courseId,
    module_id: "",
    title: "Loading lesson…",
    objective_ids: [],
    game_patch_version: "1.0",
    estimated_minutes: 10,
    explanation: "",
    examples: [],
    tactical_breakdowns: [],
    drills: [],
    training_routines: [],
    scenarios: [],
    claims: [],
    meta: {
      run_id: "run_01J00000000000000000000000",
      version: 1,
      generated_at: new Date().toISOString(),
    },
  };
}

export function buildCourseNav(course: Course): CourseNavigation {
  const base = `/courses/${course.id}`;
  const hasContent = Boolean(course.frame && course.modules && course.modules.length > 0);
  const firstLessonId = course.modules?.[0]?.lessons[0]?.id;
  const reason = hasContent ? undefined : "Available after full generation finishes";
  const sections: NavItem[] = [
    { to: base, label: "Overview", icon: icons.overview, end: true },
    { to: `${base}/plan`, label: "Plan", icon: icons.plan },
    { to: `${base}/curriculum`, label: "Curriculum", icon: icons.curriculum, disabledReason: reason },
    ...(firstLessonId
      ? [{ to: `${base}/lessons/${firstLessonId}`, label: "Lessons", icon: icons.lesson }]
      : [{ to: `${base}/lessons`, label: "Lessons", icon: icons.lesson, disabledReason: reason }]),
    { to: `${base}/assessments`, label: "Assessments", icon: icons.assessment, disabledReason: reason },
    {
      to: firstLessonId ? `${base}/lessons/${firstLessonId}/video` : `${base}/videos`,
      label: "Videos",
      icon: icons.video,
      disabledReason: reason,
    },
    { to: `${base}/review`, label: "QA & review", icon: icons.review, disabledReason: reason },
    { to: `${base}/preview`, label: "Preview", icon: icons.preview, disabledReason: reason },
    { to: `${base}/export`, label: "Export", icon: icons.download, disabledReason: reason },
    { to: `${base}/history`, label: "History", icon: icons.history },
  ];
  return {
    title: course.frame?.title ?? course.input.topic,
    sections,
  };
}

export function useCourseBase(courseId: string) {
  const queryClient = useQueryClient();
  const prevStatusRef = useRef<string | undefined>(undefined);

  const packsQuery = useQuery({
    queryKey: ["game-packs"],
    queryFn: api.listGamePacks,
  });
  const courseQuery = useQuery({
    queryKey: ["course", courseId],
    queryFn: () => api.getCourse(courseId),
    enabled: Boolean(courseId),
    refetchInterval: (q) => {
      if (q.state.status === "error") return false;
      const s = q.state.data?.status;
      return s === "planning" || s === "generating" ? 1000 : false;
    },
  });
  const runsQuery = useQuery({
    queryKey: ["course-runs", courseId],
    queryFn: () => api.listRuns(courseId),
    enabled: Boolean(courseId),
    refetchInterval: (q) => {
      if (q.state.status === "error") return false;
      const hasActive = (q.state.data ?? []).some(
        (r) => r.status === "queued" || r.status === "running",
      );
      return hasActive ? 1000 : false;
    },
  });

  const currentStatus = courseQuery.data?.status;
  useEffect(() => {
    const prev = prevStatusRef.current;
    prevStatusRef.current = currentStatus;
    if (
      (prev === "planning" || prev === "generating") &&
      currentStatus &&
      currentStatus !== "planning" &&
      currentStatus !== "generating"
    ) {
      void queryClient.invalidateQueries({ queryKey: ["course-runs", courseId] });
      void queryClient.invalidateQueries({ queryKey: ["course-qa", courseId] });
      void queryClient.invalidateQueries({ queryKey: ["course-items", courseId] });
      void queryClient.invalidateQueries({ queryKey: ["lesson", courseId] });
      void queryClient.invalidateQueries({ queryKey: ["course-versions", courseId] });
    }
  }, [currentStatus, courseId, queryClient]);

  const activeRun = (runsQuery.data ?? []).find(
    (r) => r.status === "queued" || r.status === "running",
  );
  return { packsQuery, courseQuery, runsQuery, activeRun };
}
