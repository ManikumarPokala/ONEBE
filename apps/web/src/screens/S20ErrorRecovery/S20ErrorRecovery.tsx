import { Button, icons, LinkButton, PageHeader, type BreadcrumbItem } from "../../components";
import { LoadError } from "../shared/parts";
import { RouteAwayBoard, Standalone } from "../shared/Standalone";
import "../screens.css";

export interface S20InPlaceProps {
  /** The page whose content failed: its header stays, so the way back stays. */
  breadcrumb: readonly BreadcrumbItem[];
  title: string;
  /** "We couldn't load this course." */
  message: string;
  parent: { to: string; label: string };
  onRetry?: () => void;
}

/**
 * S20 in place (WIREFRAMES §5): the region that failed says what happened and offers Try again
 * and its parent. The shell, the header and the navigation keep working.
 */
export function S20InPlace({ breadcrumb, title, message, parent, onRetry }: S20InPlaceProps) {
  return (
    <div className="screen">
      <PageHeader breadcrumb={breadcrumb} title={title} />
      <LoadError title={message} parent={parent} onRetry={onRetry} />
    </div>
  );
}

export interface S20FullPageProps {
  /** A reference people can quote to an Admin. Never a stack trace. */
  reference?: string;
  onRetry?: () => void;
}

/** S20 full page (`/error`): the same block, for failures before the shell can load. */
export function S20FullPage({ reference, onRetry }: S20FullPageProps) {
  return (
    <Standalone
      title="ONEBE didn't load"
      board={<RouteAwayBoard />}
      actions={
        <>
          <Button variant="primary" icon={icons.regenerate} onClick={onRetry}>
            Try again
          </Button>
          <LinkButton to="/" variant="secondary" icon={icons.home}>
            Go to home
          </LinkButton>
        </>
      }
    >
      <p className="screen-muted">The service didn't answer. Check your connection and try again in a minute. Your saved work is safe.</p>
      {reference && (
        <p className="screen-small screen-muted">
          If it keeps happening, give an Admin this reference: <span className="screen-strong screen-numeric">{reference}</span>
        </p>
      )}
    </Standalone>
  );
}
