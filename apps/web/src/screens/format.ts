/**
 * Words and number formats for the screens: contract enums as people read them
 * (UI_UX_GUIDELINES §7) and dates, times and money in en-IN. Pure functions, no data.
 */
import type { AssessmentType, PlanFormat, QaCategory, QaSeverity, Role, Run, RunAgent, SkillLevel } from "./types";

export const ROLE_LABELS: Record<Role, string> = {
  designer: "Course Designer",
  reviewer: "Domain Reviewer",
  admin: "Admin",
  viewer: "Viewer",
};

/** Roles in display order, as the account area lists them. */
export function roleLabels(roles: readonly Role[]): string[] {
  return (Object.keys(ROLE_LABELS) as Role[]).filter((role) => roles.includes(role)).map((role) => ROLE_LABELS[role]);
}

export const SKILL_LEVEL_LABELS: Record<SkillLevel, string> = {
  beginner: "Beginner",
  intermediate: "Intermediate",
  advanced: "Advanced",
  pro: "Pro",
};

export const FORMAT_LABELS: Record<PlanFormat, string> = {
  text: "Lesson text",
  video: "Video",
  slides: "Slides",
  handout: "Handout",
  diagram: "Diagrams",
  infographic: "Infographics",
};

export const ASSESSMENT_TYPE_LABELS: Record<AssessmentType, string> = {
  multiple_choice: "Multiple choice",
  multiple_select: "Multiple select",
  true_false: "True or false",
  short_answer: "Short answer",
  assignment: "Assignment",
};

/** What each agent step does, in people's words (S05). */
export const AGENT_LABELS: Record<RunAgent, string> = {
  orchestrator: "Plan the run",
  research: "Research the game pack",
  instructional_design: "Instructional design",
  curriculum: "Build the curriculum",
  content: "Write lessons",
  assessment: "Write assessments",
  media_production: "Produce media",
  qa: "Quality checks",
  refinement: "Refine",
};

export const RUN_KIND_LABELS: Record<Run["kind"], string> = {
  plan: "Planning",
  full: "Full generation",
  regeneration: "Regeneration",
};

export const QA_CATEGORY_LABELS: Record<QaCategory, string> = {
  structure: "Structure",
  objective_coverage: "Objective coverage",
  unverified_claims: "Unverified claim",
  content: "Content",
  assessment: "Assessment",
  media: "Media",
  accessibility: "Accessibility",
  ip_safety: "Game IP safety",
};

export const SEVERITY_LABELS: Record<QaSeverity, string> = {
  info: "Info",
  low: "Low",
  medium: "Medium",
  high: "High",
  critical: "Critical",
};

const TIME_ZONE = "Asia/Kolkata";

const dayMonth = new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short", timeZone: TIME_ZONE });
const dayMonthTime = new Intl.DateTimeFormat("en-IN", {
  day: "numeric",
  month: "short",
  hour: "2-digit",
  minute: "2-digit",
  hour12: false,
  timeZone: TIME_ZONE,
});

/** "10 Dec". */
export function formatDay(iso: string): string {
  return dayMonth.format(new Date(iso));
}

/** "10 Dec, 14:20". */
export function formatDayTime(iso: string): string {
  return dayMonthTime.format(new Date(iso));
}

/** "2 h ago", "3 d ago", relative to `now`. */
export function formatAgo(iso: string, now: string): string {
  const minutes = Math.max(0, Math.round((new Date(now).getTime() - new Date(iso).getTime()) / 60000));
  if (minutes < 1) return "just now";
  if (minutes < 60) return `${String(minutes)} min ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${String(hours)} h ago`;
  return `${String(Math.round(hours / 24))} d ago`;
}

/** "3 d", the age of a waiting item. */
export function formatAge(iso: string, now: string): string {
  const hours = Math.max(0, Math.round((new Date(now).getTime() - new Date(iso).getTime()) / 3600000));
  return hours < 24 ? `${String(Math.max(1, hours))} h` : `${String(Math.round(hours / 24))} d`;
}

const usd = new Intl.NumberFormat("en-IN", { style: "currency", currency: "USD", minimumFractionDigits: 2 });

/** "$0.41". Costs are estimates from run telemetry (ADR 0009). */
export function formatUsd(value: number): string {
  return usd.format(value);
}

const count = new Intl.NumberFormat("en-IN");

/** "48,210". */
export function formatCount(value: number): string {
  return count.format(value);
}

/** 2280 → "38 min"; 130 → "2 min 10 s"; 4500 → "1 h 15 min". */
export function formatDuration(seconds: number): string {
  const total = Math.max(0, Math.round(seconds));
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const rest = total % 60;
  if (hours > 0) return `${String(hours)} h ${String(minutes)} min`;
  if (minutes >= 10 || (minutes > 0 && rest === 0)) return `${String(minutes)} min`;
  if (minutes > 0) return `${String(minutes)} min ${String(rest)} s`;
  return `${String(rest)} s`;
}

/** 90 → "1 h 30 min"; 45 → "45 min". */
export function formatMinutes(minutes: number): string {
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  if (hours === 0) return `${String(rest)} min`;
  return rest === 0 ? `${String(hours)} h` : `${String(hours)} h ${String(rest)} min`;
}

/** 160 → "2:40". */
export function formatClock(seconds: number): string {
  const total = Math.max(0, Math.round(seconds));
  return `${String(Math.floor(total / 60))}:${String(total % 60).padStart(2, "0")}`;
}

/** The game line shown wherever game content appears: "BGMI · patch 3.6". */
export function gameLine(gameName: string, patch: string | undefined): string {
  return patch ? `${gameName} · patch ${patch}` : gameName;
}

/** "a***@coaching.example": shows which account was used without revealing it (S23). */
export function maskEmail(email: string): string {
  const [local = "", domain = ""] = email.split("@");
  return `${local.slice(0, 1)}***@${domain}`;
}
