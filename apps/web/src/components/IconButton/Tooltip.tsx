import { useEffect, useState, type ReactNode } from "react";

import { cx } from "../internal/cx";
import "./Tooltip.css";

export interface TooltipProps {
  /** The words shown. For an icon button they are the same words as its accessible name. */
  text: string;
  placement?: "bottom" | "top" | "right";
  /** Shown without hover or focus: for the catalogue only. */
  forceVisible?: boolean;
  children: ReactNode;
}

/**
 * A visual tooltip on hover and keyboard focus (WCAG 1.4.13: it stays while the pointer is over
 * it and Esc dismisses it). It repeats the control's accessible name, so it is hidden from
 * assistive tech to avoid reading the name twice.
 */
export function Tooltip({ text, placement = "bottom", forceVisible = false, children }: TooltipProps) {
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    if (!visible) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") setVisible(false);
    };
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [visible]);

  return (
    // The wrapper only observes hover and focus of the control inside it; it is not a control.
    // eslint-disable-next-line jsx-a11y/no-static-element-interactions
    <span
      className="onebe-tooltip-anchor"
      onPointerEnter={() => {
        setVisible(true);
      }}
      onPointerLeave={() => {
        setVisible(false);
      }}
      onFocus={(event) => {
        // Keyboard focus only: a mouse click already showed it on hover.
        if (event.target.matches(":focus-visible")) setVisible(true);
      }}
      onBlur={() => {
        setVisible(false);
      }}
    >
      {children}
      <span
        className={cx("onebe-tooltip", `onebe-tooltip--${placement}`)}
        data-visible={visible || forceVisible || undefined}
        aria-hidden="true"
      >
        {text}
      </span>
    </span>
  );
}
