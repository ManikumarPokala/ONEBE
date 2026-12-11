import { useMutation, useQueryClient } from "@tanstack/react-query";
import { CircleAlert, LogIn } from "lucide-react";
import { useState, type SubmitEvent } from "react";
import { Navigate, useLocation, useNavigate } from "react-router";

import { api, ROLE_LABELS, type Role } from "../api";
import lockup from "../assets/onebe-lockup.svg";
import { SESSION_KEY, useSession } from "../session";

const ROLES = (Object.keys(ROLE_LABELS) as Role[]).map((value) => ({ value, label: ROLE_LABELS[value] }));

function safeReturnPath(state: unknown): string {
  const from = (state as { from?: unknown } | null)?.from;
  return typeof from === "string" && from.startsWith("/") && !from.startsWith("//") ? from : "/";
}

export function SignIn() {
  const session = useSession();
  const location = useLocation();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [role, setRole] = useState<Role>("designer");
  const returnTo = safeReturnPath(location.state);

  const signIn = useMutation({
    mutationFn: api.devLogin,
    onSuccess: (user) => {
      queryClient.setQueryData(SESSION_KEY, user);
      void navigate(returnTo, { replace: true });
    },
  });

  if (session.data) return <Navigate to={returnTo} replace />;

  function onSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    signIn.mutate(role);
  }

  return (
    <main className="sign-in">
      <section className="sign-in__board" aria-label="About ONEBE">
        <img className="sign-in__logo" src={lockup} alt="ONEBE" />
        <RouteIllustration />
        <p className="sign-in__purpose">Turn coaching knowledge into reviewed, export-ready courses.</p>
      </section>
      <section className="sign-in__panel">
        <form className="sign-in__form" onSubmit={onSubmit}>
          <header>
            <h1>Sign in to ONEBE</h1>
            <p className="hint">Local development sign-in. Google sign-in replaces this outside local and test.</p>
          </header>
          <div className="field">
            <label htmlFor="role">Role</label>
            <select
              id="role"
              value={role}
              onChange={(e) => {
                setRole(e.target.value as Role);
              }}
            >
              {ROLES.map((r) => (
                <option key={r.value} value={r.value}>
                  {r.label}
                </option>
              ))}
            </select>
          </div>
          <button
            className="button button--primary"
            type="submit"
            disabled={signIn.isPending}
            aria-busy={signIn.isPending}
          >
            <LogIn size={20} strokeWidth={2} aria-hidden="true" />
            {signIn.isPending ? "Signing in…" : "Sign in"}
          </button>
          {signIn.isError && (
            <p role="alert" className="alert alert--danger">
              <CircleAlert size={16} strokeWidth={2} aria-hidden="true" />
              Sign-in failed: {signIn.error.message}
            </p>
          )}
        </form>
      </section>
    </main>
  );
}

/** The brand route, drawn large on the board: origin node, one turn, target ring. Decorative. */
function RouteIllustration() {
  return (
    <svg className="sign-in__route" viewBox="0 0 560 320" aria-hidden="true" focusable="false">
      <path
        className="route-line"
        pathLength={1}
        d="M60 280V160C60 115.8 95.8 80 140 80H452"
        fill="none"
        stroke="var(--onebe-color-action-primary)"
        strokeWidth="14"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <circle cx="60" cy="280" r="20" fill="var(--onebe-color-action-primary)" />
      <circle cx="492" cy="80" r="30" fill="none" stroke="var(--onebe-color-diagram-target)" strokeWidth="14" />
      <circle cx="492" cy="80" r="9" fill="var(--onebe-color-text-default)" />
    </svg>
  );
}
