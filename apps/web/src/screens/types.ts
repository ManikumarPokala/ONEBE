/**
 * Data shapes for the screen designs, aligned with contracts/ (OpenAPI 0.5.0-draft and JSON Schemas).
 *
 * Field names and enums are identical to the contract, so Phase 4 can pass API responses straight
 * into the screens. Only what the screens show is typed here; a contract change updates this file.
 * Anything that is not in the contract is marked "UI only" and named in docs/design/SCREENS.md.
 */
import type { CourseStatus } from "../components";

export type { CourseStatus };

/* ---- common.schema.json ------------------------------------------------------------------ */

/** `$defs/skillLevel`. */
export type SkillLevel = "beginner" | "intermediate" | "advanced" | "pro";

/** `$defs/verification`. */
export interface Verification {
  status: "verified" | "unverified";
  source_ids?: string[];
  note?: string;
}

export interface ClaimEdit {
  text: string;
  source_ids?: string[];
}
/** `$defs/claim`. Verification is always set by the server (PRD §8). */
export interface Claim {
  text: string;
  verification: Verification;
}

/** `$defs/generationMeta`. */
export interface GenerationMeta {
  run_id: string;
  version: number;
  generated_at: string;
  model_id?: string;
  edited_by_human?: boolean;
}

/* ---- openapi.yaml components ------------------------------------------------------------- */

/** `Role`. */
export type Role = "admin" | "designer" | "reviewer" | "viewer";

/** `User`. */
export interface User {
  id: string;
  email: string;
  display_name: string;
  roles: Role[];
}

/** `GamePackSummary`. */
export interface GamePackSummary {
  id: string;
  name: string;
  patch_version: string;
  enabled: boolean;
}

/** `CourseSummary`. `title` is null until the frame exists. */
export interface CourseSummary {
  id: string;
  title: string | null;
  topic: string;
  game: string;
  game_patch_version?: string;
  status: CourseStatus;
  updated_at: string;
}

/** `Problem.errors[]`: field-level validation errors. */
export interface FieldError {
  path: string;
  message: string;
}

/** `Run.steps[].agent`. */
export type RunAgent =
  | "orchestrator"
  | "research"
  | "instructional_design"
  | "curriculum"
  | "content"
  | "assessment"
  | "media_production"
  | "qa"
  | "refinement";

/** `Run.steps[].status`. */
export type RunStepStatus = "pending" | "running" | "succeeded" | "failed" | "skipped";

/** `Run.steps[]`. */
export interface RunStep {
  key: string;
  agent: RunAgent;
  status: RunStepStatus;
  attempts: number;
  error?: string;
}

/** `Telemetry`. */
export interface Telemetry {
  tokens_in?: number;
  tokens_out?: number;
  gpu_seconds?: number;
  render_seconds?: number;
  wall_seconds?: number;
  estimated_cost_usd?: number;
}

/** `Run`. */
export interface Run {
  id: string;
  course_id: string;
  kind: "plan" | "full" | "regeneration";
  status: "queued" | "running" | "succeeded" | "failed" | "cancelled";
  created_at: string;
  steps: RunStep[];
  telemetry?: Telemetry;
}

/** `ExportJob`. */
export interface ExportJob {
  id: string;
  course_id: string;
  status: "queued" | "running" | "succeeded" | "failed";
  download_url?: string;
  expires_at?: string;
}

/** `submitReview` request `decision`. */
export type ReviewDecision = "approved" | "rejected" | "changes_requested";

/** `requestRegeneration` request `target_kind`. */
export type RegenerationTarget = "course" | "module" | "lesson" | "assessment_item" | "scene";

/* ---- course-input.schema.json, course-plan.schema.json ------------------------------------- */

/** The seven inputs (PRD §4). */
export interface CourseInput {
  game: string;
  topic: string;
  target_audience: string;
  skill_level: SkillLevel;
  region: string;
  language: "en";
  learning_objectives: string[];
}

/** `formats[]`. text, video, slides and handout are always present (PRD §5). */
export type PlanFormat = "text" | "video" | "slides" | "handout" | "diagram" | "infographic";

/** `assessment_types[]`. */
export type AssessmentType = "multiple_choice" | "multiple_select" | "true_false" | "short_answer" | "assignment";

/** The inferences shown for editing before full generation. */
export interface CoursePlan {
  duration_minutes: number;
  module_count: number;
  lessons_per_module: number;
  formats: PlanFormat[];
  assessment_types: AssessmentType[];
  media_plan: {
    videos_per_lesson: 1;
    target_video_minutes: number;
    slide_deck_per_module: true;
    handout_per_lesson: true;
  };
  rationale?: string;
  edited_by_designer?: boolean;
}

/** Limits from course-input.schema.json and course-plan.schema.json, for counters and checks. */
export const LIMITS = {
  topic: 200,
  target_audience: 300,
  region: 100,
  objective: 300,
  objectivesMax: 8,
  duration: { min: 15, max: 3000 },
  modules: { min: 1, max: 20 },
  lessonsPerModule: { min: 1, max: 12 },
  videoMinutes: { min: 2, max: 5 },
  reviewComment: 4000,
  regenerationInstructions: 2000,
  narrationSegment: 400,
} as const;

/* ---- course.schema.json ------------------------------------------------------------------ */

export interface Objective {
  id: string;
  text: string;
}

export interface PathwayStage {
  stage: string;
  summary: string;
  module_ids: string[];
}

export interface CourseFrame {
  title: string;
  description: string;
  audience: string;
  prerequisites: string[];
  objectives: Objective[];
  outcomes: string[];
  duration_minutes: number;
  pathway: PathwayStage[];
}

export interface LessonOutline {
  id: string;
  order: number;
  title: string;
  topics: string[];
  objective_ids: string[];
  estimated_minutes?: number;
}

export interface Module {
  id: string;
  order: number;
  title: string;
  summary: string;
  lessons: LessonOutline[];
}

/** `frame`, `modules` and `meta` exist from `in_review` on (and after any successful full run). */
export interface Course {
  id: string;
  input: CourseInput;
  plan?: CoursePlan;
  game_patch_version: string;
  status: CourseStatus;
  frame?: CourseFrame;
  modules?: Module[];
  meta?: GenerationMeta;
}

/* ---- lesson.schema.json ------------------------------------------------------------------ */

export interface TitledBlock {
  title: string;
  body: string;
}

export interface TacticalBreakdown {
  title: string;
  situation: string;
  steps: string[];
  key_takeaway: string;
  diagram_ref?: string;
}

export interface Drill {
  title: string;
  instructions: string[];
  duration_minutes: number;
  repetitions?: number;
  success_criteria: string;
}

export interface TrainingRoutine {
  title: string;
  frequency: string;
  blocks: { activity: string; minutes: number }[];
}

export interface Scenario {
  title: string;
  setup: string;
  decision_points: { prompt: string; recommended: string; reasoning: string }[];
}

export interface Lesson {
  id: string;
  course_id: string;
  module_id: string;
  title: string;
  objective_ids: string[];
  game_patch_version: string;
  estimated_minutes?: number;
  explanation: string;
  examples: TitledBlock[];
  tactical_breakdowns: TacticalBreakdown[];
  drills: Drill[];
  training_routines: TrainingRoutine[];
  scenarios: Scenario[];
  claims: Claim[];
  meta: GenerationMeta;
}

/* ---- assessment-item.schema.json --------------------------------------------------------- */

export interface AssessmentOption {
  id: string;
  text: string;
  correct: boolean;
  rationale: string;
}

export interface RubricLevel {
  id: string;
  label: string;
  points: number;
}

export interface RubricCriterion {
  name: string;
  objective_ids: string[];
  descriptors: Record<string, string>;
}

export interface AssignmentRubric {
  levels: RubricLevel[];
  criteria: RubricCriterion[];
}

export interface AssessmentItem {
  id: string;
  course_id: string;
  module_id?: string;
  lesson_id?: string;
  type: AssessmentType;
  objective_ids: string[];
  difficulty?: SkillLevel;
  stem?: string;
  options?: AssessmentOption[];
  explanation?: string;
  correct_answer?: boolean;
  model_answer?: string;
  marking_points?: string[];
  title?: string;
  brief?: string;
  deliverables?: string[];
  rubric?: AssignmentRubric;
  claims?: Claim[];
  meta: GenerationMeta;
}

export interface CourseEdit {
  base_version: number;
  frame: CourseFrame;
  modules: Module[];
}

export interface LessonEdit {
  base_version: number;
  title: string;
  objective_ids: string[];
  estimated_minutes?: number;
  explanation: string;
  examples: TitledBlock[];
  tactical_breakdowns: TacticalBreakdown[];
  drills: Drill[];
  training_routines: TrainingRoutine[];
  scenarios: Scenario[];
  claims: ClaimEdit[];
}

export interface AssessmentItemCreate {
  module_id?: string;
  lesson_id?: string;
  type: AssessmentType;
  objective_ids: string[];
  difficulty?: SkillLevel;
  stem?: string;
  options?: AssessmentOption[];
  explanation?: string;
  correct_answer?: boolean;
  model_answer?: string;
  marking_points?: string[];
  title?: string;
  brief?: string;
  deliverables?: string[];
  rubric?: AssignmentRubric;
  claims?: ClaimEdit[];
}

export interface AssessmentItemEdit extends AssessmentItemCreate {
  base_version: number;
}

export interface RegenerationRequest {
  target_kind: RegenerationTarget;
  target_id: string;
  instructions?: string;
}

export interface ReviewComment {
  lesson_id: string;
  comment: string;
}

export interface ReviewRequest {
  decision: ReviewDecision;
  comment?: string;
  lesson_comments?: ReviewComment[];
}

export interface CourseVersionSummary {
  version: number;
  reason: string;
  actor_id?: string | null;
  actor_name?: string | null;
  created_at: string;
  status?: CourseStatus;
  lesson_count?: number;
  assessment_count?: number;
}

export interface CourseVersionDiff {
  course_id: string;
  from_version: number;
  to_version: number;
  summary: string;
  frame_changes: { field: string; before: string | null; after: string | null }[];
  module_changes: {
    module_id: string;
    title: string;
    change: "added" | "removed" | "modified";
    detail: string;
  }[];
  lesson_changes: {
    lesson_id: string;
    title: string;
    change: "added" | "removed" | "modified";
    changed_fields: string[];
  }[];
  assessment_changes: {
    item_id: string;
    label: string;
    change: "added" | "removed" | "modified";
    detail: string;
  }[];
}

/* ---- qa-report.schema.json --------------------------------------------------------------- */

export type QaStatus = "pass" | "warn" | "fail";
export type QaSeverity = "info" | "low" | "medium" | "high" | "critical";
export type QaCategory =
  | "structure"
  | "objective_coverage"
  | "unverified_claims"
  | "content"
  | "assessment"
  | "media"
  | "accessibility"
  | "ip_safety";
export type QaTargetKind = "course" | "module" | "lesson" | "assessment_item" | "scene" | "asset";

export interface QaCheck {
  check_id: string;
  category: QaCategory;
  status: QaStatus;
  severity: QaSeverity;
  message: string;
  target?: { kind: QaTargetKind; id: string };
  measured?: number | string | boolean;
}

export interface QaReview {
  status: "not_requested" | "pending" | "approved" | "rejected" | "changes_requested";
  reviewer_id?: string;
  decided_at?: string;
  comment?: string;
  round?: number;
  self_approval?: boolean;
  lesson_comments?: ReviewComment[];
}

export interface QaReport {
  id: string;
  course_id: string;
  course_version: number;
  generated_at: string;
  summary: { status: QaStatus; passed: number; warnings: number; failures: number; unverified_claims: number };
  objective_coverage: { objective_id: string; lesson_ids: string[]; assessment_item_ids: string[]; covered: boolean }[];
  checks: QaCheck[];
  review: QaReview;
}

/* ---- storyboard-scene.schema.json -------------------------------------------------------- */

/** `$defs/point`: x and y from 0 to 1 across the board. */
export type BoardPoint = [number, number];

export interface TacticalMapVisual {
  kind: "tactical_map";
  title?: string;
  zones?: { id: string; label?: string; polygon: BoardPoint[]; style: "ground" | "building" | "cover" | "objective" | "danger" | "safe" | "water" }[];
  markers?: { id: string; at: BoardPoint; role: "ally" | "enemy" | "objective" | "item" | "point_of_interest"; label?: string }[];
  paths?: { id: string; points: BoardPoint[]; style: "movement" | "rotation" | "line_of_sight" | "throwable" | "retreat"; label?: string }[];
}

export type SceneVisual =
  | { kind: "title_card"; title: string; subtitle?: string }
  | { kind: "bullet_points"; heading: string; items: { id: string; text: string; icon?: string }[] }
  | TacticalMapVisual
  | { kind: "diagram"; title?: string; layout: "flow_lr" | "flow_tb" | "cycle" | "tree" | "radial"; nodes: { id: string; label: string }[]; edges?: { id: string; from: string; to: string; label?: string }[] }
  | { kind: "chart"; chart_type: "bar" | "line" | "stacked_bar"; title: string; categories?: string[]; series: { id: string; name: string; values: number[] }[] }
  | {
      kind: "comparison";
      title?: string;
      left: { id: string; heading: string; tone?: "neutral" | "do" | "dont"; points: string[] };
      right: { id: string; heading: string; tone?: "neutral" | "do" | "dont"; points: string[] };
    }
  | { kind: "callout"; text: string; tone?: "tip" | "warning" | "key_point" };

export interface StoryboardScene {
  id: string;
  lesson_id: string;
  order: number;
  purpose?: string;
  template_version: string;
  target_seconds?: number;
  narration: { segments: { id: string; text: string; pause_after_ms?: number }[] };
  visual: SceneVisual;
  beats: { at_segment: string; offset_ms?: number; element_id: string; action: "appear" | "highlight" | "draw" | "move" | "fade_out" }[];
  meta: GenerationMeta;
}

export interface SceneEdit {
  base_version: number;
  purpose?: string;
  target_seconds?: number;
  narration: StoryboardScene["narration"];
  visual: SceneVisual;
  beats: StoryboardScene["beats"];
}

/* ---- media assets & production (openapi.yaml 0.6.0-draft) -------------------------------- */

export type MediaAssetKind =
  | "video_mp4"
  | "subtitles_vtt"
  | "audio_wav"
  | "diagram_svg"
  | "diagram_png"
  | "thumbnail_course"
  | "thumbnail_lesson"
  | "slide_deck_pptx"
  | "handout_pdf"
  | "telemetry_json";

export interface MediaAsset {
  id: string;
  course_id: string;
  course_title?: string | null;
  game_pack_id?: string | null;
  lesson_id?: string | null;
  scene_id?: string | null;
  kind: MediaAssetKind;
  title: string;
  mime_type: string;
  size_bytes: number;
  sha256: string;
  content_url: string;
  metadata?: Record<string, unknown>;
  created_at: string;
}

export interface VoiceProfile {
  id: string;
  label: string;
  accent: string;
  gender: "female" | "male" | "neutral";
  description: string;
}

export interface VoiceCatalogResponse {
  provider: "fake" | "kokoro" | "piper";
  default_voice: string;
  ready: boolean;
  voices: VoiceProfile[];
}

export interface PreviewNarrationRequest {
  lesson_id?: string;
  scene_id?: string;
  text?: string;
  voice?: string;
  speed?: number;
}

export interface VisualStyleOption {
  id: string;
  name: string;
  subject_family: string;
  description: string;
  is_dark: boolean;
  transition_style: "dissolve" | "slide_left" | "wipe_left";
  accent_primary: string;
  accent_secondary: string;
}

export interface ExportProfileOption {
  id: string;
  name: string;
  description: string;
  width: number;
  height: number;
  aspect_ratio: string;
  orientation: "landscape" | "portrait" | "square";
  fps: number;
  video_codec: string;
  audio_codec: string;
  audio_bitrate: string;
  tier: "web_fast" | "standard" | "archival";
}

export interface VisualCatalogResponse {
  default_visual_style: string;
  default_export_profile: string;
  visual_styles: VisualStyleOption[];
  export_profiles: ExportProfileOption[];
}

export interface VideoQualityCheckSection {
  passed: boolean;
  issues: string[];
  [key: string]: unknown;
}

export interface VideoQualityReport {
  standard_version: string;
  technical_status: "passed" | "failed";
  automated_checks: {
    video: VideoQualityCheckSection;
    audio: VideoQualityCheckSection;
    subtitles: VideoQualityCheckSection;
    visual_quality: VideoQualityCheckSection;
    educational_quality: VideoQualityCheckSection;
  };
  human_review: {
    status: string;
    automated_cannot_certify: boolean;
    note: string;
    checklist: { id: string; label: string; status: string }[];
  };
}

export interface MediaTelemetry {
  tokens: number;
  gpu_seconds: number;
  render_seconds: number;
  reused_scene_count: number;
  rendered_scene_count: number;
  lexicon_terms_applied?: string[];
  tts_provider?: "fake" | "kokoro" | "piper";
  voice?: string;
  speed?: number;
  narration_enabled?: boolean;
  music_enabled?: boolean;
  ducking_applied?: boolean;
  visual_style?: string;
  visual_style_auto_detected?: boolean;
  export_profile?: string;
  resolution?: string;
  quality_report?: VideoQualityReport | null;
}

export interface ProduceMediaRequest {
  lesson_id?: string;
  scene_ids?: string[];
  reuse_clips?: boolean;
  narration_enabled?: boolean;
  voice?: string;
  speed?: number;
  narration_volume?: number;
  music_enabled?: boolean;
  music_volume?: number;
  visual_style?: string;
  export_profile?: string;
}

export interface MediaProductionResponse {
  course_id: string;
  scenes_count: number;
  assets: MediaAsset[];
  telemetry: MediaTelemetry;
}

/* ---- UI only ----------------------------------------------------------------------------- */

/** Where a screen's data is: the four states (UI_UX_GUIDELINES §5). */
export type LoadState = "loading" | "ready" | "error";

/** Editor save state (UI_UX_GUIDELINES §6, save model). */
export type SaveState = "saved" | "saving" | "error";
