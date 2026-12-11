/**
 * Course statuses, exactly as `course.status` in contracts/schemas/course.schema.json, with the
 * display names from UI_UX_GUIDELINES.md section 7. A contract change updates this list.
 */
export const COURSE_STATUSES = [
  "draft",
  "planning",
  "generating",
  "in_review",
  "changes_requested",
  "approved",
  "exported",
  "failed",
] as const;

export type CourseStatus = (typeof COURSE_STATUSES)[number] | "rejected";

export const COURSE_STATUS_LABELS: Record<CourseStatus, string> = {
  draft: "Draft",
  planning: "Planning",
  generating: "Generating",
  in_review: "In review",
  changes_requested: "Changes requested",
  approved: "Approved",
  rejected: "Rejected",
  exported: "Exported",
  failed: "Failed",
};
