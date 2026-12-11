/** Thin client for the ONEBE API (contracts/openapi.yaml). Same-origin; cookies carry the session. */
import type {
  AssessmentItem,
  AssessmentItemCreate,
  AssessmentItemEdit,
  ClaimEdit,
  Course,
  CourseEdit,
  CourseInput,
  CoursePlan,
  CourseSummary,
  CourseVersionDiff,
  CourseVersionSummary,
  ExportJob,
  GamePackSummary,
  Lesson,
  LessonEdit,
  LessonOutline,
  MediaAsset,
  MediaAssetKind,
  MediaProductionResponse,
  MediaTelemetry,
  ProduceMediaRequest,
  QaReport,
  QaReview,
  RegenerationRequest,
  ReviewComment,
  ReviewDecision,
  ReviewRequest,
  Role,
  Run,
  SceneEdit,
  SceneVisual,
  StoryboardScene,
  User,
} from "./screens/types";

export type {
  AssessmentItem,
  AssessmentItemCreate,
  AssessmentItemEdit,
  ClaimEdit,
  Course,
  CourseEdit,
  CourseInput,
  CoursePlan,
  CourseSummary,
  CourseVersionDiff,
  CourseVersionSummary,
  ExportJob,
  GamePackSummary,
  Lesson,
  LessonEdit,
  LessonOutline,
  MediaAsset,
  MediaAssetKind,
  MediaProductionResponse,
  MediaTelemetry,
  ProduceMediaRequest,
  QaReport,
  QaReview,
  RegenerationRequest,
  ReviewComment,
  ReviewDecision,
  ReviewRequest,
  Role,
  Run,
  SceneEdit,
  SceneVisual,
  StoryboardScene,
  User,
};

/** Role names as people read them (docs/UI_UX_GUIDELINES.md wording rules), in display order. */
export const ROLE_LABELS: Record<Role, string> = {
  designer: "Course Designer",
  reviewer: "Domain Reviewer",
  admin: "Admin",
  viewer: "Viewer",
};

/** Paginated course summary list (OpenAPI `CoursePage`). */
export interface CoursePage {
  items: CourseSummary[];
  next_cursor?: string | null;
}

/** Game pack definition subset needed by live course pages (from GET /api/v1/game-packs/{id}). */
export interface GamePackKnowledgeEntry {
  id: string;
  title: string;
  fact?: string;
  status: "verified" | "unverified";
}

export interface GamePackDetail {
  id: string;
  name: string;
  patch_version: string;
  enabled: boolean;
  knowledge_base: GamePackKnowledgeEntry[];
}

/** RFC 9457 problem details. */
export interface Problem {
  type: string;
  title: string;
  status: number;
  detail?: string;
  errors?: { path: string; message: string }[];
}

export class ApiError extends Error {
  readonly status: number;
  readonly problem: Problem | null;

  constructor(status: number, problem: Problem | null) {
    super(problem?.detail ?? problem?.title ?? `Request failed (${String(status)})`);
    this.name = "ApiError";
    this.status = status;
    this.problem = problem;
  }
}

const CSRF_COOKIE = "onebe_csrf";

function readCookie(name: string): string | undefined {
  return document.cookie
    .split("; ")
    .find((part) => part.startsWith(`${name}=`))
    ?.slice(name.length + 1);
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json" };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (method !== "GET") {
    const token = readCookie(CSRF_COOKIE);
    if (token) headers["X-CSRF-Token"] = token;
  }
  const response = await fetch(path, {
    method,
    headers,
    credentials: "same-origin",
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!response.ok) {
    const isProblem = response.headers.get("content-type")?.includes("json") ?? false;
    throw new ApiError(response.status, isProblem ? ((await response.json()) as Problem) : null);
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

export const api = {
  /** The signed-in user, or null when not signed in. */
  getSession: async (): Promise<User | null> => {
    try {
      return await request<User>("GET", "/api/v1/auth/session");
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) return null;
      throw error;
    }
  },
  devLogin: (role: Role): Promise<User> => request<User>("POST", "/api/v1/auth/dev-login", { role }),
  logout: (): Promise<void> => request<undefined>("POST", "/api/v1/auth/logout"),

  listGamePacks: (): Promise<GamePackSummary[]> => request<GamePackSummary[]>("GET", "/api/v1/game-packs"),
  getGamePack: (packId: string): Promise<GamePackDetail> =>
    request<GamePackDetail>("GET", `/api/v1/game-packs/${encodeURIComponent(packId)}`),

  listCourses: (params?: { limit?: number; cursor?: string }): Promise<CoursePage> => {
    const query = new URLSearchParams();
    if (params?.limit) query.set("limit", String(params.limit));
    if (params?.cursor) query.set("cursor", params.cursor);
    const suffix = query.toString();
    return request<CoursePage>("GET", suffix ? `/api/v1/courses?${suffix}` : "/api/v1/courses");
  },
  createCourse: (input: CourseInput): Promise<CourseSummary> => request<CourseSummary>("POST", "/api/v1/courses", input),
  getCourse: (courseId: string): Promise<Course> => request<Course>("GET", `/api/v1/courses/${encodeURIComponent(courseId)}`),
  updateCourse: (courseId: string, edit: CourseEdit): Promise<Course> =>
    request<Course>("PUT", `/api/v1/courses/${encodeURIComponent(courseId)}`, edit),
  getCoursePlan: (courseId: string): Promise<CoursePlan> =>
    request<CoursePlan>("GET", `/api/v1/courses/${encodeURIComponent(courseId)}/plan`),
  updateCoursePlan: (courseId: string, plan: CoursePlan): Promise<CoursePlan> =>
    request<CoursePlan>("PUT", `/api/v1/courses/${encodeURIComponent(courseId)}/plan`, plan),

  startGeneration: (courseId: string, stage: "plan" | "full"): Promise<Run> =>
    request<Run>("POST", `/api/v1/courses/${encodeURIComponent(courseId)}/runs`, { stage }),
  requestRegeneration: (courseId: string, body: RegenerationRequest): Promise<Run> =>
    request<Run>("POST", `/api/v1/courses/${encodeURIComponent(courseId)}/regenerations`, body),
  getRun: (runId: string): Promise<Run> => request<Run>("GET", `/api/v1/runs/${encodeURIComponent(runId)}`),
  resumeRun: (runId: string): Promise<Run> => request<Run>("POST", `/api/v1/runs/${encodeURIComponent(runId)}/resume`),
  listRuns: (courseId: string): Promise<Run[]> => request<Run[]>("GET", `/api/v1/courses/${encodeURIComponent(courseId)}/history`),
  listVersions: (courseId: string): Promise<CourseVersionSummary[]> =>
    request<CourseVersionSummary[]>("GET", `/api/v1/courses/${encodeURIComponent(courseId)}/versions`),
  compareVersions: (courseId: string, fromVersion: number, toVersion: number): Promise<CourseVersionDiff> =>
    request<CourseVersionDiff>(
      "GET",
      `/api/v1/courses/${encodeURIComponent(courseId)}/versions/compare?from_version=${encodeURIComponent(String(fromVersion))}&to_version=${encodeURIComponent(String(toVersion))}`,
    ),

  getLesson: (courseId: string, lessonId: string): Promise<Lesson> =>
    request<Lesson>("GET", `/api/v1/courses/${encodeURIComponent(courseId)}/lessons/${encodeURIComponent(lessonId)}`),
  updateLesson: (courseId: string, lessonId: string, edit: LessonEdit): Promise<Lesson> =>
    request<Lesson>("PUT", `/api/v1/courses/${encodeURIComponent(courseId)}/lessons/${encodeURIComponent(lessonId)}`, edit),
  listAssessmentItems: (courseId: string): Promise<AssessmentItem[]> =>
    request<AssessmentItem[]>("GET", `/api/v1/courses/${encodeURIComponent(courseId)}/assessment-items`),
  createAssessmentItem: (courseId: string, body: AssessmentItemCreate): Promise<AssessmentItem> =>
    request<AssessmentItem>("POST", `/api/v1/courses/${encodeURIComponent(courseId)}/assessment-items`, body),
  updateAssessmentItem: (courseId: string, itemId: string, body: AssessmentItemEdit): Promise<AssessmentItem> =>
    request<AssessmentItem>(
      "PUT",
      `/api/v1/courses/${encodeURIComponent(courseId)}/assessment-items/${encodeURIComponent(itemId)}`,
      body,
    ),
  deleteAssessmentItem: (courseId: string, itemId: string): Promise<void> =>
    request<undefined>(
      "DELETE",
      `/api/v1/courses/${encodeURIComponent(courseId)}/assessment-items/${encodeURIComponent(itemId)}`,
    ),
  reorderAssessmentItems: (courseId: string, itemIds: string[]): Promise<AssessmentItem[]> =>
    request<AssessmentItem[]>("PUT", `/api/v1/courses/${encodeURIComponent(courseId)}/assessment-items/order`, {
      item_ids: itemIds,
    }),
  getQaReport: (courseId: string): Promise<QaReport> =>
    request<QaReport>("GET", `/api/v1/courses/${encodeURIComponent(courseId)}/qa-report`),
  submitReview: (courseId: string, body: ReviewRequest): Promise<QaReview> =>
    request<QaReview>("POST", `/api/v1/courses/${encodeURIComponent(courseId)}/reviews`, body),
  submitForReview: (courseId: string): Promise<Course> =>
    request<Course>("POST", `/api/v1/courses/${encodeURIComponent(courseId)}/submit-review`),
  startExport: (courseId: string): Promise<ExportJob> =>
    request<ExportJob>("POST", `/api/v1/courses/${encodeURIComponent(courseId)}/exports`),
  getExport: (exportId: string): Promise<ExportJob> =>
    request<ExportJob>("GET", `/api/v1/exports/${encodeURIComponent(exportId)}`),

  listLessonScenes: (courseId: string, lessonId: string): Promise<StoryboardScene[]> =>
    request<StoryboardScene[]>(
      "GET",
      `/api/v1/courses/${encodeURIComponent(courseId)}/lessons/${encodeURIComponent(lessonId)}/scenes`,
    ),
  updateScene: (courseId: string, sceneId: string, edit: SceneEdit): Promise<StoryboardScene> =>
    request<StoryboardScene>(
      "PUT",
      `/api/v1/courses/${encodeURIComponent(courseId)}/scenes/${encodeURIComponent(sceneId)}`,
      edit,
    ),
  produceMedia: (courseId: string, body?: ProduceMediaRequest): Promise<MediaProductionResponse> =>
    request<MediaProductionResponse>(
      "POST",
      `/api/v1/courses/${encodeURIComponent(courseId)}/media`,
      body ?? { reuse_clips: true },
    ),
  listCourseAssets: (
    courseId: string,
    params?: { lesson_id?: string; kind?: MediaAssetKind },
  ): Promise<MediaAsset[]> => {
    const query = new URLSearchParams();
    if (params?.lesson_id) query.set("lesson_id", params.lesson_id);
    if (params?.kind) query.set("kind", params.kind);
    const suffix = query.toString();
    const base = `/api/v1/courses/${encodeURIComponent(courseId)}/assets`;
    return request<MediaAsset[]>("GET", suffix ? `${base}?${suffix}` : base);
  },
  listAssets: (params?: {
    course_id?: string;
    game_pack_id?: string;
    kind?: MediaAssetKind;
    q?: string;
    limit?: number;
    offset?: number;
  }): Promise<MediaAsset[]> => {
    const query = new URLSearchParams();
    if (params?.course_id) query.set("course_id", params.course_id);
    if (params?.game_pack_id) query.set("game_pack_id", params.game_pack_id);
    if (params?.kind) query.set("kind", params.kind);
    if (params?.q) query.set("q", params.q);
    if (params?.limit !== undefined) query.set("limit", String(params.limit));
    if (params?.offset !== undefined) query.set("offset", String(params.offset));
    const suffix = query.toString();
    return request<MediaAsset[]>("GET", suffix ? `/api/v1/assets?${suffix}` : "/api/v1/assets");
  },
  assetContentUrl: (assetId: string): string => `/api/v1/assets/${encodeURIComponent(assetId)}/content`,
  resolveAssetContentUrl: (asset: Pick<MediaAsset, "id" | "content_url">): string =>
    /^\/api\/v1\/assets\/[A-Za-z0-9_-]+\/content$/.test(asset.content_url)
      ? asset.content_url
      : `/api/v1/assets/${encodeURIComponent(asset.id)}/content`,
  fetchAssetText: async (asset: Pick<MediaAsset, "id" | "content_url">): Promise<string> => {
    const safeUrl = /^\/api\/v1\/assets\/[A-Za-z0-9_-]+\/content$/.test(asset.content_url)
      ? asset.content_url
      : `/api/v1/assets/${encodeURIComponent(asset.id)}/content`;
    const response = await fetch(safeUrl, { credentials: "same-origin" });
    if (!response.ok) {
      throw new ApiError(response.status, null);
    }
    return response.text();
  },
};

const KIND_EXTENSIONS: Record<MediaAssetKind, string> = {
  video_mp4: "mp4",
  subtitles_vtt: "vtt",
  audio_wav: "wav",
  diagram_svg: "svg",
  diagram_png: "png",
  thumbnail_course: "png",
  thumbnail_lesson: "png",
  slide_deck_pptx: "pptx",
  handout_pdf: "pdf",
  telemetry_json: "json",
};

/** Safe download filename preserving the file extension for each MediaAssetKind. */
export function assetDownloadFilename(asset: Pick<MediaAsset, "id" | "kind" | "title">): string {
  const ext = KIND_EXTENSIONS[asset.kind];
  const cleanTitle = asset.title
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9._-]+/g, "-")
    .replace(/^-+|-+$/g, "");
  const base = cleanTitle || asset.id;
  return base.endsWith(`.${ext}`) ? base : `${base}.${ext}`;
}
