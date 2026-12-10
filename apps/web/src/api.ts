/** Thin client for the ONEBE API (contracts/openapi.yaml). Same-origin; cookies carry the session. */

export type Role = "admin" | "designer" | "reviewer" | "viewer";

/** Role names as people read them (docs/UI_UX_GUIDELINES.md wording rules), in display order. */
export const ROLE_LABELS: Record<Role, string> = {
  designer: "Course Designer",
  reviewer: "Domain Reviewer",
  admin: "Admin",
  viewer: "Viewer",
};

export interface User {
  id: string;
  email: string;
  display_name: string;
  roles: Role[];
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
};
