/**
 * Catalogue helpers for the screen stories (never imported by the app). Screens are presentational:
 * the stories put them in the signed-in frame they will have in the app.
 */
import type { Decorator } from "@storybook/react-vite";

import { ToastProvider, type ToastOptions } from "../components";
import { ScreenFrame, type ActiveRun, type CourseContext } from "./shared/ScreenFrame";
import type { Course, User } from "./types";

export interface FrameParameters {
  /** The signed-in person. Defaults to the story's `user` arg. */
  user?: User;
  course?: CourseContext;
  activeRun?: ActiveRun;
  /** Toasts already showing, for success states. */
  toasts?: readonly ToastOptions[];
}

/** Wraps a screen story in ScreenFrame (AppShell with the right navigation for the user). */
export const withFrame: Decorator = (Story, context) => {
  const frame = (context.parameters.frame ?? {}) as FrameParameters;
  const user = frame.user ?? (context.args as { user?: User }).user;
  if (!user) throw new Error(`Story ${context.id} needs a user: pass parameters.frame.user or a user arg.`);
  return (
    <ToastProvider initialToasts={frame.toasts}>
      <ScreenFrame user={user} course={frame.course} activeRun={frame.activeRun}>
        <Story />
      </ScreenFrame>
    </ToastProvider>
  );
};

/** Shared story parameters for screens: full-width canvas and the `screen` screenshot mode. */
export const screenParameters = { layout: "fullscreen" } as const;

/** The course navigation context for a course at its status (media exists once content does). */
export function courseFrame(
  c: Course,
  section: CourseContext["section"],
  extra: Partial<CourseContext> = {},
): CourseContext {
  return {
    id: c.id,
    title: c.frame?.title ?? c.input.topic,
    status: c.status,
    hasContent: Boolean(c.frame),
    hasMedia: Boolean(c.frame),
    section,
    ...extra,
  };
}
