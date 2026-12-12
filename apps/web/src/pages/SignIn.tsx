import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState, type SubmitEvent } from "react";
import { Navigate, useLocation, useNavigate, useSearchParams } from "react-router";

import { api, ROLE_LABELS, type Role } from "../api";
import lockup from "../assets/onebe-lockup.svg";
import { Alert } from "../components/Alert/Alert";
import { Button } from "../components/Button/Button";
import { buttonClassName } from "../components/Button/buttonClassName";
import { Select } from "../components/Field/Select";
import { icons } from "../components/icons";
import { Icon } from "../components/internal/Icon";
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
  const [searchParams] = useSearchParams();
  const queryClient = useQueryClient();
  const [role, setRole] = useState<Role>("designer");
  const returnTo = safeReturnPath(location.state);
  const oauthError = searchParams.get("error");
  const showDevSignIn = import.meta.env.VITE_AUTH_MODE !== "google";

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
        <div className="sign-in__form">
          <header>
            <h1>Sign in to ONEBE</h1>
            <p className="hint">Course production for esports coaching teams.</p>
          </header>
          {oauthError && (
            <Alert tone="danger" announce title="Sign-in didn't finish">
              Google didn&apos;t confirm your account. Try again, or ask an Admin on your team for an invite.
            </Alert>
          )}
          <a className={buttonClassName("primary")} href="/api/v1/auth/google/start">
            <Icon icon={icons.signIn} />
            <span className="onebe-button__label">Sign in with Google</span>
          </a>
          <p className="hint">Only invited accounts can sign in. Ask an Admin on your team for an invite.</p>
          {showDevSignIn && (
            <form className="sign-in__dev" onSubmit={onSubmit} aria-label="Development sign-in">
              <p className="hint">Local development sign-in. Signs in as a seeded user with this role.</p>
              <Select
                id="role"
                label="Role"
                options={ROLES}
                value={role}
                onChange={(e) => {
                  setRole(e.target.value as Role);
                }}
              />
              <Button type="submit" variant="secondary" icon={icons.signIn} pending={signIn.isPending} pendingLabel="Signing in…">
                Sign in
              </Button>
              {signIn.isError && (
                <Alert tone="danger" announce>
                  Sign-in failed: {signIn.error.message}
                </Alert>
              )}
            </form>
          )}
        </div>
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
      <path d="M100 160V60H220" fill="none" stroke="var(--onebe-color-text-muted)" strokeWidth="6" strokeLinecap="round" strokeDasharray="0 16" />
      <circle cx="60" cy="280" r="20" fill="var(--onebe-color-action-primary)" />
      <circle cx="452" cy="80" r="22" fill="var(--onebe-color-bg-surface)" stroke="var(--onebe-color-action-primary)" strokeWidth="10" />
    </svg>
  );
}
