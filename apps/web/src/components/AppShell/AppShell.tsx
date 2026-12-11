import type { LucideIcon } from "lucide-react";
import { isValidElement, useId, useRef, useState, type ReactNode } from "react";
import { Link } from "react-router";

import { Button } from "../Button/Button";
import { LinkButton } from "../Button/LinkButton";
import { IconButton } from "../IconButton/IconButton";
import { Tooltip } from "../IconButton/Tooltip";
import { icons } from "../icons";
import { Icon } from "../internal/Icon";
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

/**
 * The top bar's primary action as data, so the shell can draw it as a labelled button on wide
 * screens and as an icon button with the same words (and a tooltip) below 768 px.
 */
export interface ShellPrimaryAction {
  label: string;
  icon: LucideIcon;
  /** A route: the action is a link (for example New course, to /courses/new). */
  to?: string;
  onClick?: () => void;
}

export interface AppShellProps {
  /** Global navigation: only the items the user's roles can use (UI_UX_GUIDELINES §2.1). */
  nav: readonly NavItem[];
  /** The open course's sections, in workflow order (§2.2). */
  courseNav?: CourseNavigation;
  account: ShellAccount;
  /** Optional status pill shown before the primary action, for example an active RunIndicator. */
  status?: ReactNode;
  /**
   * The top bar's primary action, for example New course for designers. Pass a
   * ShellPrimaryAction so it collapses to an icon button on phones; a ReactNode is drawn as it is
   * at every width.
   */
  primaryAction?: ReactNode | ShellPrimaryAction;
  onSignOut?: () => void;
  signOutPending?: boolean;
  children: ReactNode;
}

function isPrimarySpec(value: AppShellProps["primaryAction"]): value is ShellPrimaryAction {
  return typeof value === "object" && value !== null && !isValidElement(value) && "label" in value && "icon" in value;
}

/**
 * The signed-in frame: a 64 px top bar (Menu below 1024 px, the lockup as the home link, the
 * primary action, the account), a 240 px side navigation from 1024 px, and the main content.
 * Below 1024 px the same labelled navigation opens in a drawer from the Menu button, with the
 * account (full name, every role, Sign out) at its end.
 *
 * The bar keeps one row at every width down to 320 px: the name and roles truncate with an
 * ellipsis (the drawer shows them in full), the roles give way below 480 px, and below 768 px
 * Sign out and a ShellPrimaryAction become icon buttons that keep their words as name and tooltip.
 */
export function AppShell({ nav, courseNav, account, status, primaryAction, onSignOut, signOutPending, children }: AppShellProps) {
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
      <header className={status ? "onebe-topbar onebe-topbar--has-status" : "onebe-topbar"}>
        <span className="onebe-topbar__menu">
          {/* Below 480 px the word is visually hidden (still the accessible name) and the
              tooltip shows it instead, to leave room for the account name. */}
          <Tooltip text="Menu">
            <Button
              variant="quiet"
              icon={icons.menu}
              aria-haspopup="dialog"
              aria-expanded={menuOpen}
              onClick={() => {
                setMenuOpen(true);
              }}
            >
              <span className="onebe-topbar__menu-label">Menu</span>
            </Button>
          </Tooltip>
        </span>
        <Link to="/" className="onebe-topbar__home" aria-label="ONEBE home">
          <picture>
            {/* Below layout.breakpoint.compact (480 px) the mark replaces the lockup. */}
            <source media="(max-width: 479px)" srcSet={mark} width="33" height="33" />
            <img src={lockup} alt="" width="117" height="28" />
          </picture>
        </Link>
        <div className="onebe-topbar__end">
          {status}
          {isPrimarySpec(primaryAction) ? <PrimaryAction action={primaryAction} /> : primaryAction}
          <div className="onebe-topbar__account">
            <span className="onebe-topbar__user">
              <span className="onebe-topbar__name">{account.name}</span>
              <span className="onebe-topbar__roles">{account.roles.join(", ")}</span>
            </span>
            {onSignOut && (
              <>
                <span className="onebe-topbar__wide">
                  <Button variant="secondary" icon={icons.signOut} pending={signOutPending} onClick={onSignOut}>
                    Sign out
                  </Button>
                </span>
                <span className="onebe-topbar__compact">
                  <IconButton
                    variant="secondary"
                    icon={icons.signOut}
                    label="Sign out"
                    pending={signOutPending}
                    onClick={onSignOut}
                  />
                </span>
              </>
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
        <DrawerAccount account={account} onSignOut={onSignOut} signOutPending={signOutPending} />
      </NavDrawer>
    </div>
  );
}

function PrimaryAction({ action }: { action: ShellPrimaryAction }) {
  const { label, icon, to, onClick } = action;
  return (
    <>
      <span className="onebe-topbar__wide">
        {to ? (
          <LinkButton to={to} variant="primary" icon={icon} onClick={onClick}>
            {label}
          </LinkButton>
        ) : (
          <Button variant="primary" icon={icon} onClick={onClick}>
            {label}
          </Button>
        )}
      </span>
      <span className="onebe-topbar__compact">
        {to ? (
          <Tooltip text={label}>
            <Link to={to} onClick={onClick} aria-label={label} className="onebe-icon-button onebe-icon-button--primary">
              <Icon icon={icon} />
            </Link>
          </Tooltip>
        ) : (
          <IconButton variant="primary" icon={icon} label={label} onClick={onClick} />
        )}
      </span>
    </>
  );
}

/** The account at the end of the drawer: the full name and every role, which the bar may truncate. */
function DrawerAccount({
  account,
  onSignOut,
  signOutPending,
}: Pick<AppShellProps, "account" | "onSignOut" | "signOutPending">) {
  const headingId = useId();
  return (
    <section className="onebe-drawer__account" aria-labelledby={headingId}>
      <h2 id={headingId} className="onebe-drawer__account-heading">
        Signed in as
      </h2>
      <p className="onebe-drawer__account-name">{account.name}</p>
      <p className="onebe-drawer__account-roles">{account.roles.join(", ")}</p>
      {onSignOut && (
        <Button variant="secondary" icon={icons.signOut} pending={signOutPending} onClick={onSignOut}>
          Sign out
        </Button>
      )}
    </section>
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
