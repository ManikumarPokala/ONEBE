import { useMutation, useQueryClient } from "@tanstack/react-query";
import { LogOut } from "lucide-react";
import { useNavigate } from "react-router";

import { api, type User } from "../api";
import { SESSION_KEY } from "../session";

export function Home({ user }: { user: User }) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const signOut = useMutation({
    mutationFn: api.logout,
    onSuccess: () => {
      queryClient.setQueryData(SESSION_KEY, null);
      void navigate("/sign-in", { replace: true });
    },
  });

  return (
    <div className="shell">
      <header className="topbar">
        <span className="wordmark">ONEBE</span>
        <span className="user">
          {user.display_name} · {user.roles.join(", ")}
        </span>
        <button
          type="button"
          onClick={() => {
            signOut.mutate();
          }}
          disabled={signOut.isPending}
        >
          <LogOut size={18} strokeWidth={2} aria-hidden="true" />
          Sign out
        </button>
      </header>
      <main>
        <h1>Home</h1>
        {signOut.isError && (
          <p role="alert" className="error">
            Sign-out failed: {signOut.error.message}
          </p>
        )}
      </main>
    </div>
  );
}
