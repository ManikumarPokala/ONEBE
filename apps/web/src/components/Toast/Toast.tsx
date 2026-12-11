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
  /**
   * Called when this toast is dismissed while focus is inside it and no other toast can take
   * focus. ToastProvider returns focus to where it was before it entered the toasts.
   */
  onRestoreFocus?: () => void;
}

/**
 * One toast. Auto-dismisses after `duration` unless it has an action, and pauses while the
 * pointer is over it or focus is inside it, so it never disappears while someone reads or uses it.
 */
export function Toast({ message, tone = "success", action, onDismiss, duration = 6000, onRestoreFocus }: ToastProps) {
  const itemRef = useRef<HTMLLIElement>(null);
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

  /**
   * Removes the toast without dropping keyboard focus to the page: the next toast takes it, else
   * the provider restores it. Only for keyboard focus (:focus-visible): a mouse click also focuses
   * the button, and moving that focus into the next toast would pause it with no end.
   */
  const dismiss = () => {
    const item = itemRef.current;
    const active = document.activeElement;
    if (item && active && item.contains(active) && active.matches(":focus-visible")) {
      const sibling = item.nextElementSibling ?? item.previousElementSibling;
      const target = sibling?.querySelector<HTMLElement>("button");
      if (target) target.focus();
      else onRestoreFocus?.();
    }
    onDismiss();
  };

  return (
    // Hover and focus inside the toast pause its timer; the list item itself is not a control.
    // eslint-disable-next-line jsx-a11y/no-noninteractive-element-interactions
    <li
      ref={itemRef}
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
            dismiss();
          }}
        >
          {action.label}
        </Button>
      )}
      <IconButton icon={icons.close} label="Dismiss notification" tooltipPlacement="top" onClick={dismiss} />
    </li>
  );
}
