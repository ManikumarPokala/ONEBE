import { useQuery } from "@tanstack/react-query";

import { api, type Course, type GamePackSummary, type Lesson } from "../api";
import type { CourseNavigation } from "../components/AppShell/AppShell";
import type { NavItem } from "../components/AppShell/navTypes";
import { icons } from "../components/icons";

export function formatGameName(packs: readonly GamePackSummary[] | undefined, gameId: string): string {
  return packs?.find((pack) => pack.id === gameId)?.name ?? gameId;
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
  const sections: NavItem[] = [
    { to: base, label: "Overview", icon: icons.overview, end: true },
    { to: `${base}/plan`, label: "Plan", icon: icons.plan },
  ];
  if (hasContent) {
    sections.push({ to: `${base}/curriculum`, label: "Curriculum", icon: icons.curriculum });
    if (firstLessonId) {
      sections.push({
        to: `${base}/lessons/${firstLessonId}`,
        label: "Lessons",
        icon: icons.lesson,
      });
    }
    sections.push(
      { to: `${base}/assessments`, label: "Assessments", icon: icons.assessment },
      { to: `${base}/review`, label: "QA & review", icon: icons.review },
      { to: `${base}/preview`, label: "Preview", icon: icons.preview },
    );
  }
  sections.push({ to: `${base}/history`, label: "History", icon: icons.history });
  return {
    title: course.frame?.title ?? course.input.topic,
    sections,
  };
}

export function useCourseBase(courseId: string) {
  const packsQuery = useQuery({
    queryKey: ["game-packs"],
    queryFn: api.listGamePacks,
  });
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
  const activeRun = (runsQuery.data ?? []).find(
    (r) => r.status === "queued" || r.status === "running",
  );
  return { packsQuery, courseQuery, runsQuery, activeRun };
}
