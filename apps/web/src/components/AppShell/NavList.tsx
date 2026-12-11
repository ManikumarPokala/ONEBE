import { useId } from "react";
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
  // Unique per instance: the side navigation and the drawer render the same items.
  const baseId = useId();
  return (
    <nav aria-label={label} className="onebe-nav">
      {heading && <p className="onebe-nav__heading">{heading}</p>}
      <ul className="onebe-nav__list">
        {items.map((item, index) => {
          const labelId = `${baseId}-label-${String(index)}`;
          const reasonId = `${baseId}-reason-${String(index)}`;
          return (
            <li key={item.to}>
              {item.disabledReason ? (
                // A link that is not available yet: exposed as a disabled link, its reason linked
                // as the description. Reachable by screen readers, not a Tab stop.
                <span
                  role="link"
                  tabIndex={-1}
                  className="onebe-nav__item onebe-nav__item--disabled"
                  aria-disabled="true"
                  aria-labelledby={labelId}
                  aria-describedby={reasonId}
                >
                  <Icon icon={item.icon} />
                  <span className="onebe-nav__text">
                    <span id={labelId}>{item.label}</span>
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
