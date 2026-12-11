import type { ReactNode } from "react";

import { Breadcrumb, type BreadcrumbItem } from "../Breadcrumb/Breadcrumb";
import { cx } from "../internal/cx";
import "./PageHeader.css";

export interface PageHeaderProps {
  /** Courses / course / section. The parent is the way back (UI_UX_GUIDELINES §3). */
  breadcrumb?: readonly BreadcrumbItem[];
  /** The page's only h1. */
  title: ReactNode;
  /** A status badge, shown beside the title. */
  status?: ReactNode;
  /** One line under the title, for example "BGMI · patch 3.6 · Intermediate · India". */
  meta?: ReactNode;
  /** Quiet information on the right before the actions, for example the save state. */
  aside?: ReactNode;
  /** The page's actions: secondary first, the one primary last (it sits on the right). */
  actions?: ReactNode;
  className?: string;
}

/**
 * The top of every screen: breadcrumb, the h1 with its status and meta line, and the actions.
 * A hairline separates it from the content (docs/design/WIREFRAMES.md §0).
 */
export function PageHeader({ breadcrumb, title, status, meta, aside, actions, className }: PageHeaderProps) {
  return (
    <header className={cx("onebe-page-header", className)}>
      {breadcrumb && breadcrumb.length > 0 && <Breadcrumb items={breadcrumb} />}
      <div className="onebe-page-header__row">
        <div className="onebe-page-header__heading">
          <div className="onebe-page-header__title-line">
            <h1 className="onebe-page-header__title">{title}</h1>
            {status}
          </div>
          {meta && <p className="onebe-page-header__meta">{meta}</p>}
        </div>
        {(Boolean(aside) || Boolean(actions)) && (
          <div className="onebe-page-header__end">
            {aside && <div className="onebe-page-header__aside">{aside}</div>}
            {actions && <div className="onebe-page-header__actions">{actions}</div>}
          </div>
        )}
      </div>
    </header>
  );
}
