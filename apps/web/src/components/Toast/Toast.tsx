import { useEffect, useRef, useState } from "react";

import { Button } from "../Button/Button";
import { IconButton } from "../IconButton/IconButton";
import { icons } from "../icons";
import { Icon } from "../internal/Icon";
import { cx } from "../internal/cx";
import type { ToastOptions } from "./toastContext";
import "./Toast.css";

const TONE_ICON = {
  success: icons.success,
  info: icons.info,
  warning: icons.warning,
  danger: icons.error,
} as const;

export interface ToastProps extends ToastOptions {
  onDismiss: () => void;
  /** Auto-dismiss delay in ms. Ignored when the toast has an action. */
  duration?: number;
}

/**
 * One toast. Auto-dismisses after `duration` unless it has an action, and pauses while the
 * pointer is over it or focus is inside it, so it never disappears while someone reads or uses it.
 */
export function Toast({ message, tone = "success", action, onDismiss, duration = 6000 }: ToastProps) {
  const [paused, setPaused] = useState(false);
  const hovered = useRef(false);
  const focused = useRef(false);
  const remaining = useRef(duration);
  const dismissRef = useRef(onDismiss);

  useEffect(() => {
    dismissRef.current = onDismiss;
  }, [onDismiss]);

  useEffect(() => {
    if (action || paused) return;
    const startedAt = Date.now();
    const timer = window.setTimeout(() => {
      dismissRef.current();
    }, remaining.current);
    return () => {
      window.clearTimeout(timer);
      remaining.current = Math.max(0, remaining.current - (Date.now() - startedAt));
    };
  }, [action, paused]);

  const sync = () => {
    setPaused(hovered.current || focused.current);
  };

  return (
    // Hover and focus inside the toast pause its timer; the list item itself is not a control.
    // eslint-disable-next-line jsx-a11y/no-noninteractive-element-interactions
    <li
      className={cx("onebe-toast", `onebe-toast--${tone}`)}
      data-paused={paused || undefined}
      onPointerEnter={() => {
        hovered.current = true;
        sync();
      }}
      onPointerLeave={() => {
        hovered.current = false;
        sync();
      }}
      onFocus={() => {
        focused.current = true;
        sync();
      }}
      onBlur={(event) => {
        if (event.currentTarget.contains(event.relatedTarget)) return;
        focused.current = false;
        sync();
      }}
    >
      <Icon icon={TONE_ICON[tone]} className="onebe-toast__icon" />
      <p className="onebe-toast__message">{message}</p>
      {action && (
        <Button
          variant="quiet"
          className="onebe-toast__action"
          onClick={() => {
            action.onClick();
            onDismiss();
          }}
        >
          {action.label}
        </Button>
      )}
      <IconButton icon={icons.close} label="Dismiss notification" tooltipPlacement="top" onClick={onDismiss} />
    </li>
  );
}
