/** Thin client for the ONEBE API (contracts/openapi.yaml). Same-origin; cookies carry the session. */
import type {
  AssessmentItem,
  Course,
  CourseInput,
  CoursePlan,
  CourseSummary,
  GamePackSummary,
  Lesson,
  QaReport,
  Role,
  Run,
  User,
} from "./screens/types";

export type {
  AssessmentItem,
  Course,
  CourseInput,
  CoursePlan,
  CourseSummary,
  GamePackSummary,
  Lesson,
  QaReport,
  Role,
  Run,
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
  getCoursePlan: (courseId: string): Promise<CoursePlan> =>
    request<CoursePlan>("GET", `/api/v1/courses/${encodeURIComponent(courseId)}/plan`),
  updateCoursePlan: (courseId: string, plan: CoursePlan): Promise<CoursePlan> =>
    request<CoursePlan>("PUT", `/api/v1/courses/${encodeURIComponent(courseId)}/plan`, plan),

  startGeneration: (courseId: string, stage: "plan" | "full"): Promise<Run> =>
    request<Run>("POST", `/api/v1/courses/${encodeURIComponent(courseId)}/runs`, { stage }),
  getRun: (runId: string): Promise<Run> => request<Run>("GET", `/api/v1/runs/${encodeURIComponent(runId)}`),
  resumeRun: (runId: string): Promise<Run> => request<Run>("POST", `/api/v1/runs/${encodeURIComponent(runId)}/resume`),
  listRuns: (courseId: string): Promise<Run[]> => request<Run[]>("GET", `/api/v1/courses/${encodeURIComponent(courseId)}/history`),

  getLesson: (courseId: string, lessonId: string): Promise<Lesson> =>
    request<Lesson>("GET", `/api/v1/courses/${encodeURIComponent(courseId)}/lessons/${encodeURIComponent(lessonId)}`),
  listAssessmentItems: (courseId: string): Promise<AssessmentItem[]> =>
    request<AssessmentItem[]>("GET", `/api/v1/courses/${encodeURIComponent(courseId)}/assessment-items`),
  getQaReport: (courseId: string): Promise<QaReport> =>
    request<QaReport>("GET", `/api/v1/courses/${encodeURIComponent(courseId)}/qa-report`),
};
