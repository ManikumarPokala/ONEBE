import type { LucideIcon } from "lucide-react";
import type { ButtonHTMLAttributes, MouseEvent } from "react";

import { Icon } from "../internal/Icon";
import { cx } from "../internal/cx";
import { Spinner } from "../internal/Spinner";
import { Tooltip, type TooltipProps } from "./Tooltip";
import "./IconButton.css";

export interface IconButtonProps extends Omit<ButtonHTMLAttributes<HTMLButtonElement>, "aria-label" | "children"> {
  icon: LucideIcon;
  /** Accessible name and tooltip text: the same words (DESIGN_SYSTEM.md section 3). */
  label: string;
  /** quiet (default), secondary (outlined) or primary (route; the compact form of a primary action). */
  variant?: "quiet" | "secondary" | "primary";
  tooltipPlacement?: TooltipProps["placement"];
  /** Catalogue only: show the tooltip without hover or focus. */
  forceTooltip?: boolean;
  /**
   * The action is running. Same rule as Button: a spinner replaces the icon, clicks are ignored,
   * and it stays focusable (aria-disabled and aria-busy, not disabled), so keyboard users keep
   * their place.
   */
  pending?: boolean;
}

/** A 40 × 40 target with a 20 px icon. Always named, always with a tooltip saying the same. */
export function IconButton({
  icon,
  label,
  variant = "quiet",
  tooltipPlacement,
  forceTooltip,
  pending = false,
  type = "button",
  className,
  onClick,
  ...rest
}: IconButtonProps) {
  function handleClick(event: MouseEvent<HTMLButtonElement>) {
    if (pending) {
      event.preventDefault();
      return;
    }
    onClick?.(event);
  }

  return (
    <Tooltip text={label} placement={tooltipPlacement} forceVisible={forceTooltip}>
      <button
        {...rest}
        type={type}
        aria-label={label}
        aria-disabled={pending || undefined}
        aria-busy={pending || undefined}
        className={cx("onebe-icon-button", `onebe-icon-button--${variant}`, className)}
        onClick={handleClick}
      >
        {pending ? <Spinner /> : <Icon icon={icon} />}
      </button>
    </Tooltip>
  );
}
