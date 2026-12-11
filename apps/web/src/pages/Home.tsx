import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router";

import { api, ApiError, ROLE_LABELS, type User } from "../api";
import { Alert } from "../components/Alert/Alert";
import { AppShell } from "../components/AppShell/AppShell";
import type { NavItem } from "../components/AppShell/navTypes";
import { icons } from "../components/icons";
import { SESSION_KEY } from "../session";

// Only screens that exist are linked: the other global items (UI_UX_GUIDELINES §2.1) join this
// list in the PR that builds their screen, so the navigation never leads to a dead end.
const NAV: NavItem[] = [{ to: "/", label: "Courses", icon: icons.courses, end: true }];

export function Home({ user }: { user: User }) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const signedOut = () => {
    queryClient.setQueryData(SESSION_KEY, null);
    void navigate("/sign-in", { replace: true });
  };
  const signOut = useMutation({
    mutationFn: api.logout,
    onSuccess: signedOut,
    onError: (error) => {
      // The server no longer knows this session (restart, expiry): the user is signed out
      // already, so finish the journey instead of leaving them on a page they cannot use.
      if (error instanceof ApiError && error.status === 401) signedOut();
    },
  });

  return (
    <AppShell
      nav={NAV}
      account={{ name: user.display_name, roles: user.roles.map((role) => ROLE_LABELS[role]) }}
      onSignOut={() => {
        signOut.mutate();
      }}
      signOutPending={signOut.isPending}
    >
      <div className="page">
        <h1>Courses</h1>
        {signOut.isError && (
          <Alert tone="danger" announce>
            Sign-out failed: {signOut.error.message}
          </Alert>
        )}
      </div>
    </AppShell>
  );
}
