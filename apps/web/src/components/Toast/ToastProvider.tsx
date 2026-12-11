import { useCallback, useMemo, useRef, useState, type ReactNode } from "react";

import { Toast } from "./Toast";
import { ToastContext, type ToastApi, type ToastOptions } from "./toastContext";

interface QueuedToast extends ToastOptions {
  id: string;
}

export interface ToastProviderProps {
  children: ReactNode;
  /** Auto-dismiss delay in ms (DESIGN_SYSTEM.md: 6 s). */
  duration?: number;
  /** Toasts to show from the start: for the catalogue and tests. */
  initialToasts?: readonly ToastOptions[];
}

/**
 * Holds the toast stack, bottom right, above everything (z.toast). The list is a polite live
 * region that exists before any toast arrives, so screen readers announce each new one.
 */
export function ToastProvider({ children, duration = 6000, initialToasts = [] }: ToastProviderProps) {
  const nextId = useRef(initialToasts.length);
  const [toasts, setToasts] = useState<QueuedToast[]>(() =>
    initialToasts.map((toast, index) => ({ ...toast, id: `toast-${String(index)}` })),
  );

  const dismiss = useCallback((id: string) => {
    setToasts((current) => current.filter((toast) => toast.id !== id));
  }, []);

  const show = useCallback((options: ToastOptions) => {
    nextId.current += 1;
    const id = `toast-${String(nextId.current)}`;
    setToasts((current) => [...current, { ...options, id }]);
    return id;
  }, []);

  const api = useMemo<ToastApi>(() => ({ show, dismiss }), [show, dismiss]);

  // Where focus was before it entered the toasts, to return it when the last focused toast goes.
  const returnFocus = useRef<HTMLElement | null>(null);
  const restoreFocus = useCallback(() => {
    const target = returnFocus.current?.isConnected ? returnFocus.current : document.getElementById("main");
    returnFocus.current = null;
    target?.focus();
  }, []);

  return (
    <ToastContext value={api}>
      {children}
      <section className="onebe-toast-viewport" aria-label="Notifications">
        {/* The list only records where focus came from; it is not a control. */}
        {/* eslint-disable-next-line jsx-a11y/no-noninteractive-element-interactions */}
        <ol
          className="onebe-toast-list"
          aria-live="polite"
          aria-relevant="additions"
          onFocus={(event) => {
            const from = event.relatedTarget;
            if (from instanceof HTMLElement && !event.currentTarget.contains(from)) returnFocus.current = from;
          }}
        >
          {toasts.map(({ id, ...toast }) => (
            <Toast
              key={id}
              {...toast}
              duration={duration}
              onRestoreFocus={restoreFocus}
              onDismiss={() => {
                dismiss(id);
              }}
            />
          ))}
        </ol>
      </section>
    </ToastContext>
  );
}
