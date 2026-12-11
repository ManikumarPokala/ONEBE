import type { LucideIcon } from "lucide-react";
import type { ButtonHTMLAttributes, MouseEvent, ReactNode, Ref } from "react";

import { Icon } from "../internal/Icon";
import { Spinner } from "../internal/Spinner";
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
