import { useContext } from "react";

import { ToastContext, type ToastApi } from "./toastContext";

/** Shows toasts. Needs a ToastProvider above it (the app root has one). */
export function useToast(): ToastApi {
  const api = useContext(ToastContext);
  if (!api) throw new Error("useToast needs a <ToastProvider> above it");
  return api;
}
