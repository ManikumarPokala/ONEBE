import { Link } from "react-router";

import "./Breadcrumb.css";

export interface BreadcrumbItem {
  label: string;
  /** Route of the parent. The last item is the current page and has no link. */
  to?: string;
}

export interface BreadcrumbProps {
  items: readonly BreadcrumbItem[];
}

/** Courses / course / section. The breadcrumb parent is always the way back (UI_UX_GUIDELINES §3). */
export function Breadcrumb({ items }: BreadcrumbProps) {
  return (
    <nav aria-label="Breadcrumb" className="onebe-breadcrumb">
      <ol>
        {items.map((item, index) => {
          const current = index === items.length - 1;
          return (
            <li key={`${item.label}-${String(index)}`}>
              {current || !item.to ? (
                <span aria-current={current ? "page" : undefined} className="onebe-breadcrumb__current">
                  {item.label}
                </span>
              ) : (
                <Link to={item.to}>{item.label}</Link>
              )}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
