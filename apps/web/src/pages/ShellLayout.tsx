import { useMutation, useQueryClient } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { useNavigate } from "react-router";

import { api, ApiError, ROLE_LABELS, type Course, type Run, type User } from "../api";
import { Alert } from "../components/Alert/Alert";
import { AppShell } from "../components/AppShell/AppShell";
import type { NavItem } from "../components/AppShell/navTypes";
import { icons } from "../components/icons";
import { RunIndicator } from "../components/RunIndicator/RunIndicator";
import { SESSION_KEY } from "../session";
import { buildCourseNav } from "./courseHelpers";

function buildGlobalNav(user: User): NavItem[] {
  const items: NavItem[] = [{ to: "/", label: "Courses", icon: icons.courses, end: true }];
  if (user.roles.includes("reviewer")) {
    items.push({ to: "/review", label: "Review", icon: icons.review });
  }
  items.push({ to: "/assets", label: "Assets", icon: icons.assets });
  items.push({ to: "/history", label: "History", icon: icons.history });
  if (user.roles.includes("admin")) {
    items.push({ to: "/settings", label: "Settings", icon: icons.settings });
  }
  return items;
}

export interface ShellLayoutProps {
  user: User;
  course?: Course;
  activeRun?: Run;
  showNewCourseAction?: boolean;
  children: ReactNode;
}

/** Shared signed-in shell layout linking only live routes (Rule 2). */
export function ShellLayout({
  user,
  course,
  activeRun,
  showNewCourseAction = true,
  children,
}: ShellLayoutProps) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const designer = user.roles.includes("designer");

  const signedOut = () => {
    void navigate("/sign-in", { replace: true, state: null });
    queryClient.setQueryData(SESSION_KEY, null);
  };

  const signOut = useMutation({
    mutationFn: api.logout,
    onSuccess: signedOut,
    onError: (error) => {
      if (error instanceof ApiError && error.status === 401) signedOut();
    },
  });

  const doneCount = activeRun ? activeRun.steps.filter((s) => s.status === "succeeded").length : 0;
  const runLabel =
    activeRun?.kind === "plan"
      ? "Planning"
      : activeRun?.kind === "regeneration"
        ? "Regenerating"
        : "Generating";
  const statusNode =
    activeRun && (activeRun.status === "queued" || activeRun.status === "running") ? (
      <RunIndicator
        to={`/courses/${activeRun.course_id}/runs/${activeRun.id}`}
        label={runLabel}
        progress={`${String(doneCount)} of ${String(activeRun.steps.length)}`}
      />
    ) : undefined;

  return (
    <AppShell
      nav={buildGlobalNav(user)}
      courseNav={course ? buildCourseNav(course) : undefined}
      account={{ name: user.display_name, roles: user.roles.map((role) => ROLE_LABELS[role]) }}
      status={statusNode}
      primaryAction={
        designer && showNewCourseAction
          ? {
              label: "New course",
              icon: icons.newCourse,
              to: "/courses/new",
            }
          : undefined
      }
      onSignOut={() => {
        signOut.mutate();
      }}
      signOutPending={signOut.isPending}
    >
      <div className="page">
        {signOut.isError && (
          <Alert tone="danger" announce>
            Sign-out failed: {signOut.error.message}
          </Alert>
        )}
        {children}
      </div>
    </AppShell>
  );
}
