import { icons, LinkButton } from "../../components";
import { GateBoard, Standalone } from "../shared/Standalone";

export interface S22AccessDeniedProps {
  /** The page that was asked for, in people's words, for example "Settings". */
  page?: string;
  /** Role names as people say them, for example ["Course Designer"]. */
  roles: string[];
}

/** S22 Access denied (WIREFRAMES §5): a 403 from the server or a page outside the person's roles. */
export function S22AccessDenied({ page, roles }: S22AccessDeniedProps) {
  return (
    <Standalone
      title="Your role can't open this page"
      board={<GateBoard />}
      actions={
        <LinkButton to="/" variant="primary" icon={icons.home}>
          Go to home
        </LinkButton>
      }
    >
      <p className="screen-muted">
        {page ? `${page} is` : "This page is"} for other roles. You're signed in as {roles.join(" and ")}. If you need access, ask
        an Admin on your team to add a role.
      </p>
    </Standalone>
  );
}
