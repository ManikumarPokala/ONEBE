import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { App } from "../App";
import type {
  AuditLogPage,
  CostSummary,
  Course,
  ExportJobDetail,
  GamePackSummary,
  ModelSettings,
  User,
  UserRecord,
} from "../api";
import { ErrorBoundary } from "../components/ErrorBoundary";
import { ToastProvider } from "../components/Toast/ToastProvider";

const COURSE_ID = "crs_01JF0000000000000000000061";
const MOD1_ID = "mod_01JF0000000000000000000061";
const LES1_ID = "les_01JF0000000000000000000061";

const DESIGNER: User = {
  id: "usr_01JF0000000000000000000002",
  email: "dev-designer@onebe.local",
  display_name: "Dev Designer",
  roles: ["designer"],
};

const ADMIN: User = {
  id: "usr_01JF0000000000000000000001",
  email: "dev-admin@onebe.local",
  display_name: "Dev Admin",
  roles: ["admin"],
};

const PACKS: GamePackSummary[] = [
  { id: "bgmi", name: "BGMI", patch_version: "4.7.0", enabled: true },
  { id: "valorant", name: "VALORANT", patch_version: "13.11", enabled: false },
];

function makeCourse(status: Course["status"]): Course {
  return {
    id: COURSE_ID,
    game_patch_version: "4.7.0",
    status,
    input: {
      game: "bgmi",
      topic: "Zone Control",
      target_audience: "Squad IGLs",
      skill_level: "intermediate",
      region: "India",
      language: "en",
      learning_objectives: ["Time early edge rotations"],
    },
    frame: {
      title: "BGMI Zone Control",
      description: "Late-game timing and compound holds.",
      audience: "Squad IGLs",
      prerequisites: [],
      objectives: [{ id: "obj-1", text: "Time early edge rotations" }],
      outcomes: ["Rotate cleanly"],
      duration_minutes: 30,
      pathway: [{ stage: "Stage 1", summary: "Early shifts", module_ids: [MOD1_ID] }],
    },
    modules: [
      {
        id: MOD1_ID,
        order: 1,
        title: "Zone Timing",
        summary: "Timing fundamentals",
        lessons: [
          {
            id: LES1_ID,
            order: 1,
            title: "Early Rotation Reads",
            topics: ["Pacing"],
            objective_ids: ["obj-1"],
            estimated_minutes: 15,
          },
        ],
      },
    ],
    meta: {
      run_id: "run_01JF0000000000000000000061",
      version: 2,
      generated_at: "2026-12-11T10:00:00Z",
    },
  };
}

const EXPORT_READY: ExportJobDetail = {
  id: "exp_01JF0000000000000000000061",
  course_id: COURSE_ID,
  course_version: 2,
  status: "succeeded",
  created_at: "2026-12-11T12:00:00Z",
  expires_at: "2026-12-18T12:00:00Z",
  download_url: "/api/v1/exports/exp_01JF0000000000000000000061/download",
  size_bytes: 18432,
  sha256: "abcdef0123456789abcdef0123456789abcdef0123456789abcdef0123456789",
  manifest_summary: {
    lessons: 1,
    assessments: 2,
    handouts_pdf: 1,
    slide_decks_pptx: 1,
    slide_decks_pdf: 1,
    videos_mp4: 1,
    subtitles_vtt: 1,
    diagrams_svg: 1,
    thumbnails_png: 1,
  },
};

const USERS_LIST: UserRecord[] = [
  {
    id: ADMIN.id,
    email: ADMIN.email,
    display_name: ADMIN.display_name,
    roles: ["admin"],
    active: true,
    google_bound: false,
    created_at: "2026-12-01T09:00:00Z",
    last_login_at: "2026-12-11T11:00:00Z",
  },
  {
    id: DESIGNER.id,
    email: DESIGNER.email,
    display_name: DESIGNER.display_name,
    roles: ["designer"],
    active: true,
    google_bound: false,
    created_at: "2026-12-02T09:00:00Z",
    last_login_at: null,
  },
];

const AUDIT_PAGE_1: AuditLogPage = {
  items: [
    {
      id: "aud_01JF0000000000000000000061",
      actor_id: ADMIN.id,
      actor_email: ADMIN.email,
      action: "auth.sign_in",
      target_kind: "user",
      target_id: ADMIN.id,
      details: { role: "admin" },
      created_at: "2026-12-11T11:00:00Z",
    },
  ],
  next_cursor: "aud_cur_2",
};

const AUDIT_PAGE_2: AuditLogPage = {
  items: [
    {
      id: "aud_01JF0000000000000000000060",
      actor_id: ADMIN.id,
      actor_email: ADMIN.email,
      action: "user.invited",
      target_kind: "user",
      target_id: DESIGNER.id,
      details: { roles: ["designer"] },
      created_at: "2026-12-02T09:00:00Z",
    },
  ],
  next_cursor: null,
};

const MODEL_SETTINGS: ModelSettings = {
  model_api_style: "fake",
  model_base_url: null,
  model_id: null,
  monthly_budget_usd: 500,
  platform_monthly_usd: 42,
  gpu_rate_usd_per_hour: 0.8,
  models_in_use: [
    {
      role: "Curriculum & content LLM",
      name: "Local deterministic fake client (dev/test)",
      model_id: "fake-deterministic-v1",
      licence: "Internal test double",
    },
    {
      role: "Video & motion graphics",
      name: "Manim Community + FFmpeg",
      model_id: "manim-ce / ffmpeg",
      licence: "MIT / GPL-2.0+ (self-hosted)",
    },
  ],
};

const COST_SUMMARY: CostSummary = {
  month: "2026-12",
  budget_usd: 500,
  platform_usd: 42,
  course_total_usd: 1.25,
  total_usd: 43.25,
  rows: [
    {
      course_id: COURSE_ID,
      course: "BGMI Zone Control",
      runs: 2,
      gpu_seconds: 120.5,
      tokens_in: 4200,
      tokens_out: 1850,
      est_cost_usd: 1.25,
    },
  ],
  courses_per_pack: { bgmi: 3, valorant: 1 },
};

function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function renderApp(path: string) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[path]}>
        <ToastProvider>
          <ErrorBoundary>
            <App />
          </ErrorBoundary>
        </ToastProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("Phase 6 Export, Admin Settings, Error Boundary, and Gate Screens", () => {
  const fetchMock = vi.fn<typeof fetch>();

  beforeEach(() => {
    vi.stubGlobal("fetch", fetchMock);
    document.cookie = "onebe_csrf=test-csrf-token";
    window.HTMLDialogElement.prototype.showModal = function showModal() {
      this.setAttribute("open", "");
    };
    window.HTMLDialogElement.prototype.close = function close() {
      this.removeAttribute("open");
    };
  });

  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
    vi.clearAllMocks();
  });

  it("shows approval gate banner on ExportPage before reviewer approval", async () => {
    fetchMock.mockImplementation((input) => {
      const url = typeof input === "string" ? input : input instanceof Request ? input.url : "";
      if (url === "/api/v1/auth/session") return Promise.resolve(jsonResponse(200, DESIGNER));
      if (url === "/api/v1/game-packs") return Promise.resolve(jsonResponse(200, PACKS));
      if (url === `/api/v1/courses/${COURSE_ID}`) return Promise.resolve(jsonResponse(200, makeCourse("in_review")));
      if (url === `/api/v1/courses/${COURSE_ID}/runs`) return Promise.resolve(jsonResponse(200, []));
      if (url === `/api/v1/courses/${COURSE_ID}/exports`) return Promise.resolve(jsonResponse(200, []));
      if (url === `/api/v1/courses/${COURSE_ID}/assets`) return Promise.resolve(jsonResponse(200, []));
      return Promise.resolve(jsonResponse(404, { type: "about:blank", title: "Not Found", status: 404 }));
    });

    renderApp(`/courses/${COURSE_ID}/export`);

    expect(await screen.findByText("Export unlocks after approval")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Open QA & review" })).toHaveAttribute(
      "href",
      `/courses/${COURSE_ID}/review`,
    );
  });

  it("creates an export ZIP on approved course, shows package contents, and renders export history", async () => {
    const user = userEvent.setup();
    let exportsList: ExportJobDetail[] = [];
    let currentCourse = makeCourse("approved");

    fetchMock.mockImplementation((input, init) => {
      const url = typeof input === "string" ? input : input instanceof Request ? input.url : "";
      const method = init?.method ?? "GET";
      if (url === "/api/v1/auth/session") return Promise.resolve(jsonResponse(200, DESIGNER));
      if (url === "/api/v1/game-packs") return Promise.resolve(jsonResponse(200, PACKS));
      if (url === `/api/v1/courses/${COURSE_ID}`) return Promise.resolve(jsonResponse(200, currentCourse));
      if (url === `/api/v1/courses/${COURSE_ID}/runs`) return Promise.resolve(jsonResponse(200, []));
      if (url === `/api/v1/courses/${COURSE_ID}/assets`) return Promise.resolve(jsonResponse(200, []));
      if (url === `/api/v1/courses/${COURSE_ID}/exports` && method === "GET") {
        return Promise.resolve(jsonResponse(200, exportsList));
      }
      if (url === `/api/v1/courses/${COURSE_ID}/exports` && method === "POST") {
        exportsList = [EXPORT_READY];
        currentCourse = makeCourse("exported");
        return Promise.resolve(jsonResponse(202, EXPORT_READY));
      }
      if (url === `/api/v1/exports/${EXPORT_READY.id}`) {
        return Promise.resolve(jsonResponse(200, EXPORT_READY));
      }
      return Promise.resolve(jsonResponse(404, { type: "about:blank", title: "Not Found", status: 404 }));
    });

    renderApp(`/courses/${COURSE_ID}/export`);

    expect(await screen.findByText("Manifest & trademark notice")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Start export" }));

    expect(await screen.findByText("Course export bundle ready")).toBeInTheDocument();
    const downloadLinks = screen.getAllByRole("link", { name: "Download ZIP" });
    expect(downloadLinks[0]).toHaveAttribute("href", EXPORT_READY.download_url);
    expect(screen.getAllByText(/18\.0 KB/).length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText(/abcdef012345/).length).toBeGreaterThanOrEqual(1);
  });

  it("blocks non-admin users on /settings with S22AccessDenied without calling admin endpoints", async () => {
    fetchMock.mockImplementation((input) => {
      const url = typeof input === "string" ? input : input instanceof Request ? input.url : "";
      if (url === "/api/v1/auth/session") return Promise.resolve(jsonResponse(200, DESIGNER));
      return Promise.resolve(jsonResponse(404, { type: "about:blank", title: "Not Found", status: 404 }));
    });

    renderApp("/settings/users");

    expect(await screen.findByRole("heading", { name: "Your role can't open this page" })).toBeInTheDocument();
    expect(screen.getByText(/Settings is for other roles/i)).toBeInTheDocument();
    expect(fetchMock.mock.calls.some(([url]) => url === "/api/v1/users")).toBe(false);
    expect(fetchMock.mock.calls.some(([url]) => url === "/api/v1/audit-logs")).toBe(false);
  });

  it("manages users, audit logs, game packs, and model settings for Admins across Settings tabs", async () => {
    const user = userEvent.setup();
    let usersState = [...USERS_LIST];
    let packsState = [...PACKS];
    let modelState = { ...MODEL_SETTINGS };

    fetchMock.mockImplementation((input, init) => {
      const url = typeof input === "string" ? input : input instanceof Request ? input.url : "";
      const method = init?.method ?? "GET";
      if (url === "/api/v1/auth/session") return Promise.resolve(jsonResponse(200, ADMIN));
      if (url === "/api/v1/courses") return Promise.resolve(jsonResponse(200, { items: [], next_cursor: null }));
      if (url === "/api/v1/game-packs") return Promise.resolve(jsonResponse(200, packsState.filter((p) => p.enabled)));
      if (url === "/api/v1/game-packs?include_disabled=true") return Promise.resolve(jsonResponse(200, packsState));
      if (url === "/api/v1/game-packs/bgmi" && method === "PUT") {
        packsState = packsState.map((p) => (p.id === "bgmi" ? { ...p, enabled: false } : p));
        return Promise.resolve(jsonResponse(200, { ...PACKS[0], enabled: false }));
      }
      if (url === "/api/v1/users" && method === "GET") return Promise.resolve(jsonResponse(200, usersState));
      if (url === "/api/v1/users" && method === "POST") {
        const payload = JSON.parse(typeof init?.body === "string" ? init.body : "{}") as {
          email: string;
          display_name: string;
          roles: User["roles"];
        };
        const invited: UserRecord = {
          id: "usr_01JF0000000000000000000099",
          email: payload.email,
          display_name: payload.display_name,
          roles: payload.roles,
          active: true,
          google_bound: false,
          created_at: "2026-12-11T12:15:00Z",
          last_login_at: null,
        };
        usersState = [...usersState, invited];
        return Promise.resolve(jsonResponse(201, invited));
      }
      if (url === `/api/v1/users/${DESIGNER.id}` && method === "PUT") {
        const updated: UserRecord = {
          ...(usersState[1] as UserRecord),
          display_name: "Dev Lead Designer",
        };
        usersState = usersState.map((u) => (u.id === DESIGNER.id ? updated : u));
        return Promise.resolve(jsonResponse(200, updated));
      }
      if (url.startsWith("/api/v1/audit-logs")) {
        if (url.includes("cursor=aud_cur_2")) return Promise.resolve(jsonResponse(200, AUDIT_PAGE_2));
        return Promise.resolve(jsonResponse(200, AUDIT_PAGE_1));
      }
      if (url === "/api/v1/settings/models" && method === "GET") {
        return Promise.resolve(jsonResponse(200, modelState));
      }
      if (url === "/api/v1/settings/models" && method === "PUT") {
        const body = JSON.parse(typeof init?.body === "string" ? init.body : "{}") as ModelSettings;
        if (body.model_base_url?.includes("rejected.invalid")) {
          return Promise.resolve(
            jsonResponse(400, {
              type: "about:blank",
              title: "Bad Request",
              status: 400,
              detail: "model_base_url rejected by policy",
            }),
          );
        }
        modelState = { ...modelState, ...body };
        return Promise.resolve(jsonResponse(200, modelState));
      }
      if (url === "/api/v1/settings/cost") return Promise.resolve(jsonResponse(200, COST_SUMMARY));
      return Promise.resolve(jsonResponse(404, { type: "about:blank", title: "Not Found", status: 404 }));
    });

    renderApp("/settings/users");

    // Global Admin Settings nav + Users table + Audit cursor pagination
    expect(await screen.findByRole("link", { name: "Settings" })).toBeInTheDocument();
    expect(await screen.findByText("dev-designer@onebe.local")).toBeInTheDocument();
    const auditTable = screen.getByRole("table", { name: "Security audit log entries" });
    expect(within(auditTable).getByText("auth.sign_in")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Load more events" }));
    expect(await within(auditTable).findByText("user.invited")).toBeInTheDocument();

    // Invite a user
    await user.click(screen.getByRole("button", { name: "Invite user" }));
    const inviteDialog = screen.getByRole("dialog");
    await user.type(within(inviteDialog).getByLabelText(/Email/i), "coach@onebe.local");
    await user.type(within(inviteDialog).getByLabelText(/Display name/i), "Coach Samira");
    await user.click(within(inviteDialog).getByRole("button", { name: "Send invite" }));
    expect(await screen.findByText("coach@onebe.local")).toBeInTheDocument();

    // Edit user via Manage dialog
    const manageButtons = screen.getAllByRole("button", { name: "Manage" });
    await user.click(manageButtons[1] as HTMLElement);
    const manageDialog = screen.getByRole("dialog");
    const nameInput = within(manageDialog).getByLabelText(/Display name/i);
    await user.clear(nameInput);
    await user.type(nameInput, "Dev Lead Designer");
    await user.click(within(manageDialog).getByRole("button", { name: "Save user" }));
    expect(await screen.findByText("Dev Lead Designer")).toBeInTheDocument();

    // Switch to Game packs tab and disable BGMI
    await user.click(screen.getByRole("tab", { name: /Game packs/i }));
    expect(await screen.findByText("13.11")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Disable" }));
    await waitFor(() => {
      expect(packsState[0]?.enabled).toBe(false);
    });

    // Switch to Models & cost tab, inspect Meter + save self-hosted config
    await user.click(screen.getByRole("tab", { name: /Models & cost/i }));
    expect(await screen.findByText(/43\.25 of .*500\.00 budget/i)).toBeInTheDocument();
    expect(screen.getByText("Runtime model routing")).toBeInTheDocument();
    expect(screen.getByText("BGMI Zone Control")).toBeInTheDocument();

    const baseUrlInput = screen.getByLabelText(/Self-hosted base URL/i);
    await user.type(baseUrlInput, "https://rejected.invalid");
    await user.click(screen.getByRole("button", { name: "Save model settings" }));
    expect(await screen.findByText("model_base_url rejected by policy")).toBeInTheDocument();

    await user.clear(baseUrlInput);
    await user.type(baseUrlInput, "http://localhost:8001");
    await user.selectOptions(screen.getByLabelText(/Model API style/i), "openai");
    await user.type(screen.getByLabelText(/Model identifier/i), "Qwen/Qwen2.5-14B-Instruct");
    await user.click(screen.getByRole("button", { name: "Save model settings" }));
    await waitFor(() => {
      expect(modelState.model_api_style).toBe("openai");
      expect(modelState.model_base_url).toBe("http://localhost:8001");
    });
  });

  it("renders S20FullPage from ErrorBoundary on unexpected render crash and S23 on /account-not-allowed", async () => {
    const user = userEvent.setup();
    const consoleErrorSpy = vi.spyOn(console, "error").mockImplementation(() => undefined);

    let shouldThrow = true;
    function FlakyChild() {
      if (shouldThrow) {
        throw new Error("Simulated render crash");
      }
      return <p>Recovered cleanly</p>;
    }

    render(
      <MemoryRouter initialEntries={["/"]}>
        <ErrorBoundary>
          <FlakyChild />
        </ErrorBoundary>
      </MemoryRouter>,
    );

    expect(screen.getByRole("heading", { name: "ONEBE didn't load" })).toBeInTheDocument();
    expect(screen.getByText(/ERR-/)).toBeInTheDocument();
    shouldThrow = false;
    await user.click(screen.getByRole("button", { name: "Try again" }));
    expect(screen.getByText("Recovered cleanly")).toBeInTheDocument();

    cleanup();
    consoleErrorSpy.mockRestore();

    // /account-not-allowed and /access-denied
    fetchMock.mockImplementation((input) => {
      const url = typeof input === "string" ? input : input instanceof Request ? input.url : "";
      if (url === "/api/v1/auth/session") return Promise.resolve(jsonResponse(200, DESIGNER));
      return Promise.resolve(jsonResponse(404, { type: "about:blank", title: "Not Found", status: 404 }));
    });

    renderApp("/account-not-allowed?email=guest@coaching.example");
    expect(await screen.findByRole("heading", { name: "This account isn't invited" })).toBeInTheDocument();
    expect(screen.getByText(/g\*\*\*@coaching\.example/)).toBeInTheDocument();

    cleanup();
    renderApp("/access-denied");
    expect(await screen.findByRole("heading", { name: "Your role can't open this page" })).toBeInTheDocument();
  });

  it("renders live video and diagram previews on PreviewPage when assets exist and links Video workspace when empty", async () => {
    const lesson = {
      id: "les_01JFQ8ZR4K0000000000000001",
      course_id: COURSE_ID,
      module_id: "mod_1",
      title: "Rotation Timing",
      objective_ids: ["obj-1"],
      game_patch_version: "4.7.0",
      estimated_minutes: 10,
      explanation: "Move early with hard cover.",
      examples: [],
      tactical_breakdowns: [],
      drills: [],
      training_routines: [],
      scenarios: [],
      claims: [],
      meta: { run_id: "run_01J00000000000000000000000", version: 1, generated_at: "2026-12-11T05:00:00Z" },
    };
    const course = {
      ...makeCourse("approved"),
      frame: {
        title: "BGMI Zone Control",
        description: "Zone timings.",
        audience: "Squads",
        prerequisites: [],
        objectives: [{ id: "obj-1", text: "Rotate cleanly" }],
        outcomes: ["Rotate"],
        duration_minutes: 30,
        learning_pathway: ["Zone"],
      },
      modules: [
        {
          id: "mod_1",
          order: 1,
          title: "Rotations",
          summary: "Rotations",
          lessons: [{ id: lesson.id, order: 1, title: lesson.title, objective_ids: ["obj-1"], estimated_minutes: 10 }],
        },
      ],
    };
    let assetsList: Array<{
      id: string;
      course_id: string;
      lesson_id: string;
      kind: string;
      title: string;
      mime_type: string;
      size_bytes: number;
      sha256: string;
      created_at: string;
      content_url: string;
    }> = [];

    fetchMock.mockImplementation((input) => {
      const url = typeof input === "string" ? input : input instanceof Request ? input.url : "";
      if (url === "/api/v1/auth/session") return Promise.resolve(jsonResponse(200, DESIGNER));
      if (url === "/api/v1/game-packs") return Promise.resolve(jsonResponse(200, PACKS));
      if (url === `/api/v1/game-packs/bgmi`) {
        return Promise.resolve(jsonResponse(200, { ...PACKS[0], knowledge_base: [] }));
      }
      if (url === `/api/v1/courses/${COURSE_ID}`) return Promise.resolve(jsonResponse(200, course));
      if (url === `/api/v1/courses/${COURSE_ID}/runs`) return Promise.resolve(jsonResponse(200, []));
      if (url === `/api/v1/courses/${COURSE_ID}/lessons/${lesson.id}`) return Promise.resolve(jsonResponse(200, lesson));
      if (url === `/api/v1/courses/${COURSE_ID}/assessment-items`) return Promise.resolve(jsonResponse(200, []));
      if (url === `/api/v1/courses/${COURSE_ID}/assets`) return Promise.resolve(jsonResponse(200, assetsList));
      return Promise.resolve(jsonResponse(404, { type: "about:blank", title: "Not Found", status: 404 }));
    });

    renderApp(`/courses/${COURSE_ID}/preview/${lesson.id}`);
    expect(await screen.findByText(/Not generated yet\. Open Video workspace/)).toBeInTheDocument();
    expect(screen.getAllByRole("link", { name: "Open Video workspace" })[0]).toHaveAttribute(
      "href",
      `/courses/${COURSE_ID}/lessons/${lesson.id}/video`,
    );

    cleanup();
    assetsList = [
      {
        id: "ast_01JFQ8ZR4K0000000000000001",
        course_id: COURSE_ID,
        lesson_id: lesson.id,
        kind: "video_mp4",
        title: "Rotation Timing MP4",
        mime_type: "video/mp4",
        size_bytes: 2048,
        sha256: "a".repeat(64),
        created_at: "2026-12-12T00:00:00Z",
        content_url: "/api/v1/assets/ast_01JFQ8ZR4K0000000000000001/content",
      },
      {
        id: "ast_01JFQ8ZR4K0000000000000002",
        course_id: COURSE_ID,
        lesson_id: lesson.id,
        kind: "diagram_svg",
        title: "Rotation Timing Diagram",
        mime_type: "image/svg+xml",
        size_bytes: 512,
        sha256: "b".repeat(64),
        created_at: "2026-12-12T00:00:00Z",
        content_url: "/api/v1/assets/ast_01JFQ8ZR4K0000000000000002/content",
      },
    ];

    renderApp(`/courses/${COURSE_ID}/preview/${lesson.id}`);
    const videoEl = await screen.findByLabelText("Rotation Timing MP4");
    expect(videoEl.tagName.toLowerCase()).toBe("video");
    expect(screen.getByAltText("Rotation Timing Diagram")).toBeInTheDocument();
    expect(screen.queryByText(/Not generated yet/)).not.toBeInTheDocument();
  });
});
