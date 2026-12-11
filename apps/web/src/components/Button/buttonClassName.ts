import { cx } from "../internal/cx";

export type ButtonVariant = "primary" | "secondary" | "danger" | "quiet";

/** Class names for a button look, shared by Button and LinkButton. */
export function buttonClassName(variant: ButtonVariant = "secondary", className?: string): string {
  return cx("onebe-button", `onebe-button--${variant}`, className);
}
