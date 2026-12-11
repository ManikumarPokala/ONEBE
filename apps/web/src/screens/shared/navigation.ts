import { icons, type NavItem } from "../../components";
import type { User } from "../types";
import type { CourseContext } from "./ScreenFrame";

const FIRST_RUN = "Available after the first generation run";

/** Global navigation for the user's roles (UI_UX_GUIDELINES §2.1). */
export function globalNav(user: User): NavItem[] {
  const items: NavItem[] = [{ to: "/", label: "Courses", icon: icons.courses, end: true }];
  if (user.roles.includes("reviewer")) items.push({ to: "/review", label: "Review", icon: icons.review });
  items.push({ to: "/assets", label: "Assets", icon: icons.assets });
  items.push({ to: "/history", label: "History", icon: icons.history });
  if (user.roles.includes("admin")) items.push({ to: "/settings", label: "Settings", icon: icons.settings });
  return items;
}

/** A course's sections: unavailable ones stay visible, with their reason (§2.2). */
export function courseNav(course: CourseContext): NavItem[] {
  const base = `/courses/${course.id}`;
  const content = course.hasContent ? undefined : FIRST_RUN;
  const lessonOpen = course.section === "lessons" && course.lessonId;
  const videoOpen = course.section === "videos" && course.lessonId;
  return [
    { to: base, label: "Overview", icon: icons.overview, end: true },
    {
      to: `${base}/plan`,
      label: "Plan",
      icon: icons.plan,
      disabledReason: course.status === "planning" ? "Available when the planning run finishes" : undefined,
    },
    { to: `${base}/curriculum`, label: "Curriculum", icon: icons.curriculum, disabledReason: content },
    {
      to: lessonOpen ? `${base}/lessons/${course.lessonId ?? ""}` : `${base}/lessons`,
      label: "Lessons",
      icon: icons.lesson,
      end: true,
      disabledReason: content,
    },
    { to: `${base}/assessments`, label: "Assessments", icon: icons.assessment, disabledReason: content },
    {
      to: videoOpen ? `${base}/lessons/${course.lessonId ?? ""}/video` : `${base}/videos`,
      label: "Videos",
      icon: icons.video,
      disabledReason: course.hasMedia ? undefined : "Available after media generation",
    },
    { to: `${base}/review`, label: "QA and review", icon: icons.review, disabledReason: content },
    { to: `${base}/preview`, label: "Preview", icon: icons.preview, disabledReason: content },
    { to: `${base}/export`, label: "Export", icon: icons.download },
    { to: `${base}/history`, label: "History", icon: icons.history },
  ];
}

