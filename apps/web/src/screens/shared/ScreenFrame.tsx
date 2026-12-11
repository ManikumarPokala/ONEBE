import type { ReactNode } from "react";

import { AppShell, Button, icons, RunIndicator, type CourseStatus } from "../../components";
import { roleLabels } from "../format";
import { courseNav, globalNav } from "./navigation";
import type { User } from "../types";

/** The course sections in workflow order (UI_UX_GUIDELINES §2.2). */
export type CourseSection =
  | "overview"
  | "plan"
  | "curriculum"
  | "lessons"
  | "assessments"
  | "videos"
  | "review"
  | "preview"
  | "export"
  | "history"
  | "run";

/** What the frame needs to know about the open course. */
export interface CourseContext {
  id: string;
  /** `frame.title`, or the topic until the frame exists. */
  title: string;
  status: CourseStatus;
  /** A full run has succeeded, so the frame, curriculum and lessons exist. */
  hasContent: boolean;
  /** Media generation has run (Phase 5), so videos exist. */
  hasMedia: boolean;
  /** The screen's section, so the lesson and video items point at the open lesson. */
  section: CourseSection;
  /** The open lesson on S08 and S10. */
  lessonId?: string;
}

/** The run shown by the top bar's running indicator, while one is active. */
export interface ActiveRun {
  to: string;
  label: string;
  progress: string;
}

export interface ScreenFrameProps {
  user: User;
  course?: CourseContext;
  activeRun?: ActiveRun;
  onNewCourse?: () => void;
  onSignOut?: () => void;
  children: ReactNode;
}

/**
 * The signed-in frame every shell screen sits in: AppShell with the global navigation for the
 * user's roles, the open course's sections, New course for designers and the running indicator.
 * Phase 4 uses it as the layout route around the screens.
 */
export function ScreenFrame({ user, course, activeRun, onNewCourse, onSignOut, children }: ScreenFrameProps) {
  const designer = user.roles.includes("designer");
  return (
    <AppShell
      nav={globalNav(user)}
      courseNav={course ? { title: course.title, sections: courseNav(course) } : undefined}
      account={{ name: user.display_name, roles: roleLabels(user.roles) }}
      primaryAction={
        activeRun || designer ? (
          <>
            {activeRun && <RunIndicator {...activeRun} />}
            {designer && (
              <Button variant="primary" icon={icons.newCourse} onClick={onNewCourse}>
                New course
              </Button>
            )}
          </>
        ) : undefined
      }
      onSignOut={onSignOut ?? (() => undefined)}
    >
      {children}
    </AppShell>
  );
}
