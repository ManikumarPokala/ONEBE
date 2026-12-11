import { createContext } from "react";

export type ToastTone = "success" | "info" | "warning" | "danger";

export interface ToastAction {
  label: string;
  onClick: () => void;
}

export interface ToastOptions {
  /** Confirms an action with the action's verb, for example "Course approved". */
  message: string;
  tone?: ToastTone;
  /** A toast with an action stays until dismissed: there must be time to use it. */
  action?: ToastAction;
}

export interface ToastApi {
  /** Shows a toast and returns its id. */
  show: (options: ToastOptions) => string;
  dismiss: (id: string) => void;
}

export const ToastContext = createContext<ToastApi | null>(null);
