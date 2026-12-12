import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router";

import type { User } from "./api";
import { S20FullPage } from "./screens/S20ErrorRecovery/S20ErrorRecovery";
import { useSession } from "./session";

/** Renders children only for a signed-in user; otherwise sends them to sign-in and back. */
export function RequireAuth({ children }: { children: (user: User) => ReactNode }) {
  const session = useSession();
  const location = useLocation();
  if (session.isPending) {
    return (
      <p className="status" role="status">
        Checking your session…
      </p>
    );
  }
  if (session.isError) {
    return (
      <S20FullPage
        onRetry={() => {
          void session.refetch();
        }}
      />
    );
  }
  if (!session.data) {
    return <Navigate to="/sign-in" replace state={{ from: location.pathname }} />;
  }
  return children(session.data);
}
