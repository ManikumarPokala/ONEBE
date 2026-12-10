import { useMutation, useQueryClient } from "@tanstack/react-query";
import { LogIn } from "lucide-react";
import { useState, type SubmitEvent } from "react";
import { Navigate, useLocation, useNavigate } from "react-router";

import { api, type Role } from "../api";
import { SESSION_KEY, useSession } from "../session";

const ROLES: { value: Role; label: string }[] = [
  { value: "designer", label: "Course Designer" },
  { value: "reviewer", label: "Domain Reviewer" },
  { value: "admin", label: "Admin" },
  { value: "viewer", label: "Viewer" },
];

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
      <h1>Sign in to ONEBE</h1>
      <p>Local development sign-in. Google sign-in replaces this outside local and test.</p>
      <form onSubmit={onSubmit}>
        <label htmlFor="role">Role</label>
        <select id="role" value={role} onChange={(e) => { setRole(e.target.value as Role); }}>
          {ROLES.map((r) => (
            <option key={r.value} value={r.value}>
              {r.label}
            </option>
          ))}
        </select>
        <button type="submit" disabled={signIn.isPending}>
          <LogIn size={18} strokeWidth={2} aria-hidden="true" />
          {signIn.isPending ? "Signing in…" : "Sign in"}
        </button>
        {signIn.isError && (
          <p role="alert" className="error">
            Sign-in failed: {signIn.error.message}
          </p>
        )}
      </form>
    </main>
  );
}
