import { useId, type ReactNode } from "react";

import { cx } from "../internal/cx";
import "./Panel.css";

export interface PanelProps {
  /** Names the panel visibly and for assistive tech (the section is labelled by it). */
  title: ReactNode;
  /** Heading level, to fit the page outline. Panels inside a page are h2 by default. */
  headingLevel?: 2 | 3;
  /** One short line under the title. */
  description?: ReactNode;
  /** Actions at the top right of the panel, at most one primary per region. */
  actions?: ReactNode;
  /**
   * default: a surface with a hairline border. next: the "Next step" band, with the route rule on
   * the left. flush: the body has no padding, for lists and tables that draw their own rows.
   */
  tone?: "default" | "next" | "flush";
  children: ReactNode;
  className?: string;
}

/** A titled region of a screen. No shadow: only overlays have one (DESIGN_SYSTEM.md section 1). */
export function Panel({ title, headingLevel = 2, description, actions, tone = "default", children, className }: PanelProps) {
  const titleId = useId();
  const Heading = headingLevel === 2 ? "h2" : "h3";
  return (
    <section className={cx("onebe-panel", `onebe-panel--${tone}`, className)} aria-labelledby={titleId}>
      <div className="onebe-panel__header">
        <div className="onebe-panel__heading">
          <Heading id={titleId} className="onebe-panel__title">
            {title}
          </Heading>
          {description && <p className="onebe-panel__description">{description}</p>}
        </div>
        {actions && <div className="onebe-panel__actions">{actions}</div>}
      </div>
      <div className="onebe-panel__body">{children}</div>
    </section>
  );
}
