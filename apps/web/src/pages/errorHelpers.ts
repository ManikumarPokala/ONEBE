import { ApiError } from "../api";

/** Turn an unknown error into a concise human-readable message from RFC 9457 Problem Details. */
export function extractProblemMessage(error: unknown, fallback = "Couldn't save changes."): string {
  if (error instanceof ApiError) {
    const firstField = error.problem?.errors?.[0];
    if (firstField?.message) {
      return firstField.path ? `${firstField.path}: ${firstField.message}` : firstField.message;
    }
    return error.problem?.detail ?? error.problem?.title ?? error.message;
  }
  if (error instanceof Error && error.message) return error.message;
  return fallback;
}

/** Format course editability check. */
export function isCourseEditable(status: string | undefined): boolean {
  return Boolean(status && status !== "draft" && status !== "planning" && status !== "generating" && status !== "rejected" && status !== "exported");
}
