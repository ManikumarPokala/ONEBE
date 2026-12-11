import type { LucideIcon } from "lucide-react";
import type { ButtonHTMLAttributes } from "react";

import { Icon } from "../internal/Icon";
import { cx } from "../internal/cx";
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
}

/** A 40 × 40 target with a 20 px icon. Always named, always with a tooltip saying the same. */
export function IconButton({
  icon,
  label,
  variant = "quiet",
  tooltipPlacement,
  forceTooltip,
  type = "button",
  className,
  ...rest
}: IconButtonProps) {
  return (
    <Tooltip text={label} placement={tooltipPlacement} forceVisible={forceTooltip}>
      <button
        {...rest}
        type={type}
        aria-label={label}
        className={cx("onebe-icon-button", `onebe-icon-button--${variant}`, className)}
      >
        <Icon icon={icon} />
      </button>
    </Tooltip>
  );
}
