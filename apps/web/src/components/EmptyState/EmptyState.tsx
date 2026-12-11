import type { ReactNode } from "react";

import { cx } from "../internal/cx";
import { ILLUSTRATIONS, type IllustrationName } from "./illustrationMap";
import "./EmptyState.css";

export interface EmptyStateProps {
  /** Short headline, for example "No courses yet". */
  title: string;
  /** One sentence on what to do next. */
  description: ReactNode;
  /** One primary action, for example <Button variant="primary">New course</Button>. */
  action?: ReactNode;
  illustration?: IllustrationName;
  /** Heading level for the headline, to fit the page outline. */
  headingLevel?: 2 | 3;
  className?: string;
}

/** Says what to do next, not just that the list is empty (DESIGN_SYSTEM.md section 3). */
export function EmptyState({ title, description, action, illustration, headingLevel = 2, className }: EmptyStateProps) {
  const Illustration = illustration ? ILLUSTRATIONS[illustration] : null;
  const Heading = headingLevel === 2 ? "h2" : "h3";
  return (
    <div className={cx("onebe-empty-state", className)}>
      {Illustration && <Illustration />}
      <div className="onebe-empty-state__text">
        <Heading className="onebe-empty-state__title">{title}</Heading>
        <p className="onebe-empty-state__description">{description}</p>
      </div>
      {action && <div className="onebe-empty-state__action">{action}</div>}
    </div>
  );
}
