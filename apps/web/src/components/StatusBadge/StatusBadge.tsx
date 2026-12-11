import { cx } from "../internal/cx";
import { COURSE_STATUS_LABELS, type CourseStatus } from "./courseStatus";
import "./StatusBadge.css";

export interface StatusBadgeProps {
  status: CourseStatus;
  className?: string;
}

/** A course status: one colour per status, always with its words (never colour alone). */
export function StatusBadge({ status, className }: StatusBadgeProps) {
  return (
    <span className={cx("onebe-status-badge", `onebe-status-badge--${status}`, className)}>
      <span className="onebe-status-badge__shape" aria-hidden="true" />
      {COURSE_STATUS_LABELS[status]}
    </span>
  );
}
