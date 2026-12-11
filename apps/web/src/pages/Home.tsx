import { useMutation, useQueryClient } from "@tanstack/react-query";
import { CircleAlert, LogOut } from "lucide-react";
import { Link, useNavigate } from "react-router";

import { api, ApiError, ROLE_LABELS, type User } from "../api";
import lockup from "../assets/onebe-lockup.svg";
import mark from "../assets/onebe-mark.svg";
import { SESSION_KEY } from "../session";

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
    <div className="shell">
      <header className="topbar">
        <div className="topbar__inner">
          <Link to="/" className="topbar__home" aria-label="ONEBE home">
            <picture>
              {/* Below the compact breakpoint (layout.breakpoint.compact) the mark replaces the lockup. */}
              <source media="(max-width: 479px)" srcSet={mark} />
              <img src={lockup} alt="" />
            </picture>
          </Link>
          <div className="topbar__account">
            <span className="user topbar__user">
              <span>{user.display_name}</span>
              <span>{user.roles.map((role) => ROLE_LABELS[role]).join(", ")}</span>
            </span>
            <button
              type="button"
              className="button button--secondary"
              onClick={() => {
                signOut.mutate();
              }}
              disabled={signOut.isPending}
              aria-busy={signOut.isPending}
            >
              <LogOut size={20} strokeWidth={2} aria-hidden="true" />
              Sign out
            </button>
          </div>
        </div>
      </header>
      <main className="page">
        <h1>Home</h1>
        {signOut.isError && (
          <p role="alert" className="alert alert--danger">
            <CircleAlert size={16} strokeWidth={2} aria-hidden="true" />
            Sign-out failed: {signOut.error.message}
          </p>
        )}
      </main>
    </div>
  );
}
