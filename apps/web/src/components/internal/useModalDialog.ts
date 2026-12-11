import { useEffect, useRef, type KeyboardEvent, type RefObject, type SyntheticEvent } from "react";

const FOCUSABLE = [
  "a[href]",
  "button:not([disabled])",
  "input:not([disabled]):not([type='hidden'])",
  "select:not([disabled])",
  "textarea:not([disabled])",
  "[tabindex]:not([tabindex='-1'])",
].join(",");

function focusables(root: HTMLElement): HTMLElement[] {
  return Array.from(root.querySelectorAll<HTMLElement>(FOCUSABLE)).filter((el) => !el.closest("[inert]"));
}

/**
 * Modal behaviour on a native <dialog> (Dialog and the navigation drawer):
 * - opens with showModal(), so the rest of the page is inert and the dialog sits in the top layer;
 * - moves focus inside (the given element or the first selector that matches, else the first
 *   focusable one,
 *   else the dialog);
 * - keeps Tab and Shift+Tab inside the dialog (WAI-ARIA dialog pattern);
 * - Esc calls onClose (the parent decides; the dialog never closes itself);
 * - returns focus to the element that had it before opening.
 */
export function useModalDialog(
  ref: RefObject<HTMLDialogElement | null>,
  open: boolean,
  onClose: () => void,
  initialFocus?: RefObject<HTMLElement | null> | readonly string[],
) {
  const returnFocus = useRef<HTMLElement | null>(null);

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog || !open) return;
    returnFocus.current = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    if (!dialog.open) dialog.showModal();
    const preferred =
      initialFocus === undefined
        ? null
        : "current" in initialFocus
          ? initialFocus.current
          : initialFocus.map((selector) => dialog.querySelector<HTMLElement>(selector)).find(Boolean);
    const target = preferred ?? focusables(dialog)[0] ?? dialog;
    target.focus();
    return () => {
      if (dialog.open) dialog.close();
      const previous = returnFocus.current;
      returnFocus.current = null;
      if (previous?.isConnected) previous.focus();
    };
  }, [ref, open, initialFocus]);

  function onKeyDown(event: KeyboardEvent<HTMLDialogElement>) {
    if (event.key === "Escape") {
      event.preventDefault();
      event.stopPropagation();
      onClose();
      return;
    }
    if (event.key !== "Tab") return;
    const items = focusables(event.currentTarget);
    const first = items[0];
    const last = items[items.length - 1];
    if (!first || !last) {
      event.preventDefault();
      return;
    }
    const active = document.activeElement;
    if (event.shiftKey && (active === first || active === event.currentTarget)) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && active === last) {
      event.preventDefault();
      first.focus();
    }
  }

  /** The browser's own Esc (cancel event): hand it to the parent instead of closing natively. */
  function onCancel(event: SyntheticEvent<HTMLDialogElement>) {
    event.preventDefault();
    onClose();
  }

  return { onKeyDown, onCancel };
}
