import { useRef, useState, type ReactNode } from "react";
import { Link } from "react-router";

import { Button } from "../Button/Button";
import { IconButton } from "../IconButton/IconButton";
import { icons } from "../icons";
import { useModalDialog } from "../internal/useModalDialog";
import lockup from "../../assets/onebe-lockup.svg";
import mark from "../../assets/onebe-mark.svg";
import { NavList } from "./NavList";
import type { NavItem } from "./navTypes";
import "./AppShell.css";

export interface ShellAccount {
  name: string;
  /** Role names as people say them, for example "Course Designer". */
  roles: readonly string[];
}

export interface CourseNavigation {
  /** The course title, shown above its sections. */
  title: string;
  sections: readonly NavItem[];
}

export interface AppShellProps {
  /** Global navigation: only the items the user's roles can use (UI_UX_GUIDELINES §2.1). */
  nav: readonly NavItem[];
  /** The open course's sections, in workflow order (§2.2). */
  courseNav?: CourseNavigation;
  account: ShellAccount;
  /** The top bar's primary action, for example New course for designers. */
  primaryAction?: ReactNode;
  onSignOut?: () => void;
  signOutPending?: boolean;
  children: ReactNode;
}

/**
 * The signed-in frame: a 64 px top bar (Menu below 1024 px, the lockup as the home link, the
 * primary action, the account), a 240 px side navigation from 1024 px, and the main content.
 * Below 1024 px the same labelled navigation opens in a drawer from the Menu button.
 */
export function AppShell({ nav, courseNav, account, primaryAction, onSignOut, signOutPending, children }: AppShellProps) {
  const [menuOpen, setMenuOpen] = useState(false);

  const navigation = (onNavigate?: () => void) => (
    <>
      <NavList label="Main" items={nav} onNavigate={onNavigate} />
      {courseNav && <NavList label="Course" heading={courseNav.title} items={courseNav.sections} onNavigate={onNavigate} />}
    </>
  );

  return (
    <div className="onebe-shell">
      <a className="onebe-shell__skip" href="#main">
        Skip to main content
      </a>
      <header className="onebe-topbar">
        <span className="onebe-topbar__menu">
          <Button
            variant="quiet"
            icon={icons.menu}
            aria-haspopup="dialog"
            aria-expanded={menuOpen}
            onClick={() => {
              setMenuOpen(true);
            }}
          >
            Menu
          </Button>
        </span>
        <Link to="/" className="onebe-topbar__home" aria-label="ONEBE home">
          <picture>
            {/* Below layout.breakpoint.compact (480 px) the mark replaces the lockup. */}
            <source media="(max-width: 479px)" srcSet={mark} width="33" height="33" />
            <img src={lockup} alt="" width="117" height="28" />
          </picture>
        </Link>
        <div className="onebe-topbar__end">
          {primaryAction}
          <div className="onebe-topbar__account">
            <span className="onebe-topbar__user">
              <span className="onebe-topbar__name">{account.name}</span>
              <span className="onebe-topbar__roles">{account.roles.join(", ")}</span>
            </span>
            {onSignOut && (
              <Button variant="secondary" icon={icons.signOut} pending={signOutPending} onClick={onSignOut}>
                Sign out
              </Button>
            )}
          </div>
        </div>
      </header>
      <div className="onebe-shell__body">
        <aside className="onebe-shell__side">{navigation()}</aside>
        <main id="main" className="onebe-shell__main" tabIndex={-1}>
          {children}
        </main>
      </div>
      <NavDrawer
        open={menuOpen}
        onClose={() => {
          setMenuOpen(false);
        }}
      >
        {navigation(() => {
          setMenuOpen(false);
        })}
      </NavDrawer>
    </div>
  );
}

const DRAWER_FOCUS = ['.onebe-nav a[aria-current="page"]', ".onebe-nav a"] as const;

function NavDrawer({ open, onClose, children }: { open: boolean; onClose: () => void; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null);
  // Focus lands on the current page's link, so the drawer opens where the person is.
  const { onKeyDown, onCancel } = useModalDialog(ref, open, onClose, DRAWER_FOCUS);
  if (!open) return null;
  return (
    // Esc, the Tab trap and backdrop clicks are handled on the dialog (WAI-ARIA dialog pattern).
    // eslint-disable-next-line jsx-a11y/no-noninteractive-element-interactions
    <dialog
      ref={ref}
      className="onebe-drawer"
      aria-label="Menu"
      onKeyDown={onKeyDown}
      onCancel={onCancel}
      onClick={(event) => {
        // A click on the backdrop lands on the dialog element itself.
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <div className="onebe-drawer__header">
        <img src={lockup} alt="ONEBE" width="117" height="28" />
        <IconButton icon={icons.close} label="Close menu" onClick={onClose} />
      </div>
      {children}
    </dialog>
  );
}
