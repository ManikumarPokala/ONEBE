import { icons, LinkButton } from "../../components";
import { RouteAwayBoard, Standalone } from "../shared/Standalone";

export interface S21NotFoundProps {
  /** Signed out, home is the sign-in page (UI_UX_GUIDELINES §3, S21). */
  signedIn?: boolean;
}

/** S21 Not found (WIREFRAMES §5): any unknown route. Always a way home. */
export function S21NotFound({ signedIn = true }: S21NotFoundProps) {
  return (
    <Standalone
      title="This page doesn't exist"
      board={<RouteAwayBoard />}
      actions={
        signedIn ? (
          <LinkButton to="/" variant="primary" icon={icons.home}>
            Go to home
          </LinkButton>
        ) : (
          <LinkButton to="/sign-in" variant="primary" icon={icons.signIn}>
            Go to sign-in
          </LinkButton>
        )
      }
    >
      <p className="screen-muted">
        {signedIn
          ? "The address may be mistyped, or the page has moved. Check the address, or go back to your courses."
          : "The address may be mistyped, or the page has moved. Sign in to reach your courses."}
      </p>
    </Standalone>
  );
}
