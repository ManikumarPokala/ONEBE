import { NavLink } from "react-router";

import { Icon } from "../internal/Icon";
import type { NavItem } from "./navTypes";

export interface NavListProps {
  /** Names the landmark: "Main" for the global navigation, "Course" for a course's sections. */
  label: string;
  /** Optional visible heading above the list, for example the course title. */
  heading?: string;
  items: readonly NavItem[];
  /** Called after a link is followed (the drawer closes itself with it). */
  onNavigate?: () => void;
}

/** Icon 20 px plus label. Active item: route tint background and route text (DESIGN_SYSTEM.md). */
export function NavList({ label, heading, items, onNavigate }: NavListProps) {
  return (
    <nav aria-label={label} className="onebe-nav">
      {heading && <p className="onebe-nav__heading">{heading}</p>}
      <ul className="onebe-nav__list">
        {items.map((item) => {
          const reasonId = item.disabledReason ? `nav-reason-${label}-${item.to}`.replace(/[^\w-]/g, "-") : undefined;
          return (
            <li key={item.to}>
              {item.disabledReason ? (
                <span className="onebe-nav__item onebe-nav__item--disabled" aria-disabled="true" aria-describedby={reasonId}>
                  <Icon icon={item.icon} />
                  <span className="onebe-nav__text">
                    <span>{item.label}</span>
                    <span id={reasonId} className="onebe-nav__reason">
                      {item.disabledReason}
                    </span>
                  </span>
                </span>
              ) : (
                <NavLink to={item.to} end={item.end} className="onebe-nav__item" onClick={onNavigate}>
                  <Icon icon={item.icon} />
                  <span className="onebe-nav__text">{item.label}</span>
                </NavLink>
              )}
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
