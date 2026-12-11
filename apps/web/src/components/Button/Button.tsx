import type { LucideIcon } from "lucide-react";
import type { ButtonHTMLAttributes, MouseEvent, ReactNode, Ref } from "react";

import { Icon } from "../internal/Icon";
import { buttonClassName, type ButtonVariant } from "./buttonClassName";
import "./Button.css";

export type { ButtonVariant };

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  ref?: Ref<HTMLButtonElement>;
  /** primary (route, at most one per view), secondary (outlined), danger (destructive confirms only), quiet (text). */
  variant?: ButtonVariant;
  /** Optional leading icon, drawn at 20 px. Use the icon map (components/icons.ts). */
  icon?: LucideIcon;
  /**
   * The action is running. The button shows a spinner, ignores clicks and says so to assistive
   * tech, but stays focusable so keyboard users do not lose their place.
   */
  pending?: boolean;
  /** Label while pending, for example "Signing in…". Defaults to the normal label. */
  pendingLabel?: ReactNode;
}

export function Button({
  variant = "secondary",
  icon,
  pending = false,
  pendingLabel,
  type = "button",
  className,
  children,
  onClick,
  disabled,
  ...rest
}: ButtonProps) {
  function handleClick(event: MouseEvent<HTMLButtonElement>) {
    if (pending) {
      // Also stops form submission: implicit submission fires a click on the submit button.
      event.preventDefault();
      return;
    }
    onClick?.(event);
  }

  return (
    <button
      {...rest}
      type={type}
      className={buttonClassName(variant, className)}
      disabled={disabled}
      aria-disabled={pending || undefined}
      aria-busy={pending || undefined}
      onClick={handleClick}
    >
      {pending ? <Spinner /> : icon ? <Icon icon={icon} /> : null}
      <span className="onebe-button__label">{pending && pendingLabel ? pendingLabel : children}</span>
    </button>
  );
}

/** The only spinner in ONEBE: inside a pending button (DESIGN_SYSTEM.md, Skeleton row). */
function Spinner() {
  return (
    <svg className="onebe-button__spinner" viewBox="0 0 20 20" width="20" height="20" aria-hidden="true" focusable="false">
      <circle cx="10" cy="10" r="7.5" fill="none" stroke="currentColor" strokeOpacity="0.3" strokeWidth="2" />
      <path d="M10 2.5a7.5 7.5 0 0 1 7.5 7.5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
    </svg>
  );
}
