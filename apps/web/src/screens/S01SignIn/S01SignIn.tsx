import { Alert, Button, icons, Select } from "../../components";
import lockup from "../../assets/onebe-lockup.svg";
import { ROLE_LABELS } from "../format";
import type { Role } from "../types";
import "../screens.css";

export interface S01SignInProps {
  /** pending: the Google round trip is under way. error: it did not finish. */
  state?: "ready" | "pending" | "error";
  onSignIn?: () => void;
  /** Local and test builds only (ADR 0008): the development sign-in with a role. */
  devSignIn?: { role: Role; onRoleChange?: (role: Role) => void; onSubmit?: () => void };
}

/**
 * S01 Sign-in (WIREFRAMES §1). Google sign-in for invited accounts; success returns to the route
 * that was asked for, or S02. No shell: the person is signed out.
 */
export function S01SignIn({ state = "ready", onSignIn, devSignIn }: S01SignInProps) {
  return (
    <div className="screen-entry">
      <main className="screen-entry__panel">
        <img className="screen-entry__logo" src={lockup} alt="ONEBE" width="167" height="40" />
        <div className="screen-entry__form">
          <div className="screen-stack screen-stack--tight">
            <h1>Sign in to ONEBE</h1>
            <p className="screen-entry__lede">Course production for esports coaching teams.</p>
          </div>
          {state === "error" && (
            <Alert tone="danger" announce title="Sign-in didn't finish">
              Google didn't confirm your account. Try again, and allow the pop-up if your browser asks.
            </Alert>
          )}
          <Button variant="primary" icon={icons.signIn} pending={state === "pending"} pendingLabel="Signing in…" onClick={onSignIn}>
            Sign in with Google
          </Button>
          <p className="screen-small screen-muted">Only invited accounts can sign in. Ask an Admin on your team for an invite.</p>
          {devSignIn && (
            <section className="screen-entry__dev" aria-labelledby="dev-sign-in-title">
              <div className="screen-stack screen-stack--tight">
                <h2 id="dev-sign-in-title" className="screen-subhead">
                  Development sign-in
                </h2>
                <p className="screen-small screen-muted">Local and test builds only. Signs in as a seeded user with this role.</p>
              </div>
              <Select
                label="Role"
                value={devSignIn.role}
                options={(Object.keys(ROLE_LABELS) as Role[]).map((role) => ({ value: role, label: ROLE_LABELS[role] }))}
                onChange={(event) => devSignIn.onRoleChange?.(event.target.value as Role)}
              />
              <Button variant="secondary" icon={icons.signIn} onClick={devSignIn.onSubmit}>
                Sign in as {ROLE_LABELS[devSignIn.role]}
              </Button>
            </section>
          )}
        </div>
      </main>
      <aside className="screen-board" aria-label="About ONEBE">
        <RouteBoard />
        <p className="screen-board__purpose">Turn coaching knowledge into reviewed, export-ready courses.</p>
      </aside>
    </div>
  );
}

/** The brand route on the board: origin node, two waypoints, the target ring. Decorative. */
function RouteBoard() {
  return (
    <svg className="screen-board__route" viewBox="0 0 560 320" aria-hidden="true" focusable="false">
      <path
        d="M60 280V200C60 177.9 77.9 160 100 160H260C282.1 160 300 142.1 300 120V100C300 88.95 308.95 80 320 80H452"
        fill="none"
        stroke="var(--onebe-color-action-primary)"
        strokeWidth="14"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path d="M100 160V60H220" fill="none" stroke="var(--onebe-color-text-muted)" strokeWidth="6" strokeLinecap="round" strokeDasharray="0 16" />
      <circle cx="60" cy="280" r="20" fill="var(--onebe-color-action-primary)" />
      <circle cx="180" cy="160" r="9" fill="var(--onebe-color-bg-surface)" stroke="var(--onebe-color-action-primary)" strokeWidth="6" />
      <circle cx="300" cy="120" r="9" fill="var(--onebe-color-bg-surface)" stroke="var(--onebe-color-action-primary)" strokeWidth="6" />
      <circle cx="492" cy="80" r="30" fill="var(--onebe-color-bg-surface)" stroke="var(--onebe-color-diagram-target)" strokeWidth="14" />
      <circle cx="492" cy="80" r="9" fill="var(--onebe-color-text-default)" />
    </svg>
  );
}
