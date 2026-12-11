import type { LucideIcon } from "lucide-react";
import { Link, type LinkProps } from "react-router";

import { Icon } from "../internal/Icon";
import { buttonClassName, type ButtonVariant } from "./buttonClassName";

export interface LinkButtonProps extends LinkProps {
  variant?: ButtonVariant;
  icon?: LucideIcon;
}

/** Navigation that looks like a button (for example "Go to home"). It is still a link. */
export function LinkButton({ variant = "secondary", icon, className, children, ...rest }: LinkButtonProps) {
  return (
    <Link {...rest} className={buttonClassName(variant, typeof className === "string" ? className : undefined)}>
      {icon && <Icon icon={icon} />}
      <span className="onebe-button__label">{children}</span>
    </Link>
  );
}
