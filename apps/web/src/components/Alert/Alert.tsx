import type { ReactNode } from "react";

import { icons } from "../icons";
import { Icon } from "../internal/Icon";
import { cx } from "../internal/cx";
import "./Alert.css";

export type AlertTone = "info" | "success" | "warning" | "danger";

const TONE_ICON = {
  info: icons.info,
  success: icons.success,
  warning: icons.warning,
  danger: icons.error,
} as const;

export interface AlertProps {
  tone?: AlertTone;
  /** Optional short heading, for example "Generation failed". */
  title?: ReactNode;
  /** What happened and how to fix it. No apology. */
  children: ReactNode;
  /** Optional action, usually a quiet or secondary Button. */
  action?: ReactNode;
  /**
   * Set when the alert appears after the user's action (an error from a submit): it is then
   * announced with role="alert". Alerts that are part of the page on load are not announced.
   */
  announce?: boolean;
  className?: string;
}

/** An inline message: icon, words, optional action. */
export function Alert({ tone = "info", title, children, action, announce = false, className }: AlertProps) {
  return (
    <div className={cx("onebe-alert", `onebe-alert--${tone}`, className)} role={announce ? "alert" : undefined}>
      <Icon icon={TONE_ICON[tone]} className="onebe-alert__icon" />
      <div className="onebe-alert__body">
        {title && <p className="onebe-alert__title">{title}</p>}
        <div className="onebe-alert__message">{children}</div>
      </div>
      {action && <div className="onebe-alert__action">{action}</div>}
    </div>
  );
}
