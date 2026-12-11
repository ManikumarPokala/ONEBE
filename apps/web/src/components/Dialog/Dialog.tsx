import { useId, useRef, type ReactNode, type RefObject } from "react";

import { cx } from "../internal/cx";
import { useModalDialog } from "../internal/useModalDialog";
import "./Dialog.css";

export interface DialogProps {
  open: boolean;
  /** Called on Esc and by the dialog's own buttons. The parent sets open to false. */
  onClose: () => void;
  /** Says what the dialog is for. Destructive dialogs name the thing ("Delete assessment item 3?"). */
  title: string;
  /** Body text, linked as the dialog's description. */
  description?: ReactNode;
  children?: ReactNode;
  /** Buttons, in reading order: the primary action last, so it sits on the right. */
  actions: ReactNode;
  /** Where focus goes on open. Default: the first focusable element. For destructive dialogs pass Cancel. */
  initialFocusRef?: RefObject<HTMLElement | null>;
  size?: "sm" | "md";
}

/**
 * A modal dialog on the native <dialog> element: focus is trapped, Esc closes and focus returns
 * to the trigger (DESIGN_SYSTEM.md section 3).
 */
export function Dialog({ open, onClose, title, description, children, actions, initialFocusRef, size = "sm" }: DialogProps) {
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  const descriptionId = useId();
  const { onKeyDown, onCancel } = useModalDialog(ref, open, onClose, initialFocusRef);

  if (!open) return null;

  return (
    // Esc and the Tab trap are handled on the dialog, as the WAI-ARIA dialog pattern describes.
    // eslint-disable-next-line jsx-a11y/no-noninteractive-element-interactions
    <dialog
      ref={ref}
      className={cx("onebe-dialog", `onebe-dialog--${size}`)}
      aria-labelledby={titleId}
      aria-describedby={description ? descriptionId : undefined}
      onKeyDown={onKeyDown}
      onCancel={onCancel}
    >
      <h2 id={titleId} className="onebe-dialog__title">
        {title}
      </h2>
      {description && (
        <div id={descriptionId} className="onebe-dialog__description">
          {description}
        </div>
      )}
      {children && <div className="onebe-dialog__body">{children}</div>}
      <div className="onebe-dialog__actions">{actions}</div>
    </dialog>
  );
}
