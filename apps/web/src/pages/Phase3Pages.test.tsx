import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { App } from "../App";
import type { Course, CoursePlan, GamePackSummary, QaReport, Run, User } from "../api";

const DESIGNER: User = {
  id: "usr_01JF0000000000000000000002",
  email: "dev-designer@onebe.local",
  display_name: "Dev Designer",
  roles: ["designer"],
};

const REVIEWER: User = {
  id: "usr_01JF0000000000000000000003",
  email: "dev-reviewer@onebe.local",
  display_name: "Dev Reviewer",
  roles: ["reviewer"],
};

const COURSE_ID = "crs_01JFQ8ZR4K0000000000000101";
const RUN_ID = "run_01JFQ8ZR4K0000000000000001";
const PACKS: GamePackSummary[] = [
  { id: "bgmi", name: "BGMI", patch_version: "4.7.0", enabled: true },
];

const SAMPLE_PLAN: CoursePlan = {
  duration_minutes: 90,
  module_count: 3,
  lessons_per_module: 2,
  formats: ["text", "video", "slides", "handout"],
  assessment_types: ["multiple_choice", "assignment"],
  media_plan: {
    videos_per_lesson: 1,
    target_video_minutes: 3,
    slide_deck_per_module: true,
    handout_per_lesson: true,
  },
  rationale: "Initial plan rationale.",
  edited_by_designer: false,
};

const DRAFT_COURSE: Course = {
  id: COURSE_ID,
  input: {
    game: "bgmi",
    topic: "Zone Rotations",
    target_audience: "Squad IGLs",
    skill_level: "intermediate",
    region: "India",
    language: "en",
    learning_objectives: ["Read zone shifts cleanly"],
  },
  plan: SAMPLE_PLAN,
  game_patch_version: "4.7.0",
  status: "draft",
};

function json(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": status >= 400 ? "application/problem+json" : "application/json" },
  });
}

function deferred<T>() {
  let resolve!: (val: T) => void;
  let reject!: (err: unknown) => void;
  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

function renderAt(path: string) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("Phase 3 wired pages", () => {
  const fetchMock = vi.fn<typeof fetch>();

  beforeEach(() => {
    vi.stubGlobal("fetch", fetchMock);
    document.cookie = "onebe_csrf=test-csrf";
  });

  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
    fetchMock.mockReset();
  });

  it("shows courses on dashboard and filters cleanly", async () => {
    const user = userEvent.setup();
    fetchMock.mockImplementation((input) => {
      const url = typeof input === "string" ? input : input instanceof Request ? input.url : "";
      if (url === "/api/v1/auth/session") return Promise.resolve(json(200, DESIGNER));
      if (url === "/api/v1/game-packs") return Promise.resolve(json(200, PACKS));
      if (url === "/api/v1/courses") {
        return Promise.resolve(
          json(200, {
            items: [
              {
                id: COURSE_ID,
                title: "BGMI Mastery",
                topic: "Zone Rotations",
                game: "bgmi",
                game_patch_version: "4.7.0",
                status: "in_review",
                updated_at: "2026-12-11T05:00:00Z",
              },
            ],
            next_cursor: null,
          }),
        );
      }
      return Promise.resolve(json(404, { title: "Not Found", status: 404 }));
    });

    renderAt("/");
    expect(await screen.findByText("BGMI Mastery")).toBeInTheDocument();
    await user.type(screen.getByLabelText(/Search/i), "nonexistent");
    expect(await screen.findByText(/No courses match/)).toBeInTheDocument();
  });

  it("wizard shows load error on game-pack failure and reuses created draft on startGeneration retry", async () => {
    const user = userEvent.setup();
    let failPacks = true;
    let createCount = 0;
    let failRun = true;

    fetchMock.mockImplementation((input, init) => {
      const url = typeof input === "string" ? input : input instanceof Request ? input.url : "";
      const method = init?.method ?? "GET";
      if (url === "/api/v1/auth/session") return Promise.resolve(json(200, DESIGNER));
      if (url === "/api/v1/game-packs") {
        return Promise.resolve(
          failPacks ? json(503, { type: "about:blank", title: "Down", status: 503 }) : json(200, PACKS),
        );
      }
      if (url === "/api/v1/courses" && method === "POST") {
        createCount += 1;
        return Promise.resolve(
          json(201, {
            id: COURSE_ID,
            title: null,
            topic: "Rotations",
            game: "bgmi",
            game_patch_version: "4.7.0",
            status: "draft",
            updated_at: "2026-12-11T05:00:00Z",
          }),
        );
      }
      if (url === `/api/v1/courses/${COURSE_ID}/runs` && method === "POST") {
        if (failRun) {
          failRun = false;
          return Promise.resolve(json(500, { type: "about:blank", title: "Server Error", status: 500 }));
        }
        return Promise.resolve(
          json(202, {
            id: RUN_ID,
            course_id: COURSE_ID,
            kind: "plan",
            status: "queued",
            created_at: "2026-12-11T05:00:00Z",
            steps: [],
          }),
        );
      }
      if (url === `/api/v1/courses/${COURSE_ID}`) return Promise.resolve(json(200, DRAFT_COURSE));
      if (url === `/api/v1/courses/${COURSE_ID}/history`) return Promise.resolve(json(200, []));
      if (url === `/api/v1/runs/${RUN_ID}`) {
        return Promise.resolve(
          json(200, {
            id: RUN_ID,
            course_id: COURSE_ID,
            kind: "plan",
            status: "succeeded",
            created_at: "2026-12-11T05:00:00Z",
            steps: [{ key: "orchestrator", agent: "orchestrator", status: "succeeded", attempts: 1 }],
          }),
        );
      }
      return Promise.resolve(json(200, {}));
    });

    renderAt("/courses/new");
    expect(await screen.findByText("We couldn't load the game packs.")).toBeInTheDocument();

    failPacks = false;
    await user.click(screen.getByRole("button", { name: /Try again/i }));
    await user.click(await screen.findByRole("radio", { name: /BGMI/ }));
    await user.click(screen.getByRole("button", { name: /Next: Topic and audience/i }));
    await user.type(screen.getByRole("textbox", { name: /^Topic/ }), "Erangel Rotations");
    await user.type(screen.getByRole("textbox", { name: /^Target audience/ }), "Ranked IGLs");
    await user.click(screen.getByRole("button", { name: /Next: Level and region/i }));
    await user.click(screen.getByRole("radio", { name: /Intermediate/i }));
    await user.type(screen.getByRole("textbox", { name: /^Region/ }), "India");
    await user.click(screen.getByRole("button", { name: /Next: Objectives/i }));
    await user.type(screen.getByRole("textbox", { name: /^Objective 1/ }), "Track zone timings cleanly");
    await user.click(screen.getByRole("button", { name: /Next: Check/i }));

    // First submit creates draft once; startGeneration fails cleanly without duplicate draft on retry
    await user.click(screen.getByRole("button", { name: "Continue to plan" }));
    expect(await screen.findByText(/Couldn't start planning/)).toBeInTheDocument();
    expect(createCount).toBe(1);

    await user.click(screen.getByRole("button", { name: "Continue to plan" }));
    expect(await screen.findByText("The plan is ready")).toBeInTheDocument();
    expect(createCount).toBe(1);
  });

  it("PlanReviewPage ignores stale autosave responses, flushes before Start generation, and surfaces errors", async () => {
    const put1 = deferred<Response>();
    let putCount = 0;
    const savedPlans: number[] = [];

    fetchMock.mockImplementation((input, init) => {
      const url = typeof input === "string" ? input : input instanceof Request ? input.url : "";
      const method = init?.method ?? "GET";
      if (url === "/api/v1/auth/session") return Promise.resolve(json(200, DESIGNER));
      if (url === "/api/v1/game-packs") return Promise.resolve(json(200, PACKS));
      if (url === `/api/v1/courses/${COURSE_ID}`) return Promise.resolve(json(200, DRAFT_COURSE));
      if (url === `/api/v1/courses/${COURSE_ID}/history`) return Promise.resolve(json(200, []));
      if (url === `/api/v1/courses/${COURSE_ID}/plan` && method === "GET") {
        return Promise.resolve(json(200, SAMPLE_PLAN));
      }
      if (url === `/api/v1/courses/${COURSE_ID}/plan` && method === "PUT") {
        putCount += 1;
        const rawBody = typeof init?.body === "string" ? init.body : "{}";
        const body = JSON.parse(rawBody) as CoursePlan;
        savedPlans.push(body.module_count);
        if (putCount === 1) return put1.promise;
        return Promise.resolve(json(200, { ...body, edited_by_designer: true }));
      }
      if (url === `/api/v1/courses/${COURSE_ID}/runs` && method === "POST") {
        return Promise.resolve(
          json(409, { type: "about:blank", title: "Conflict", status: 409, detail: "Run conflict simulated" }),
        );
      }
      return Promise.resolve(json(404, { title: "Not Found", status: 404 }));
    });

    renderAt(`/courses/${COURSE_ID}/plan`);
    const modulesInput = await screen.findByLabelText<HTMLInputElement>("Modules");
    expect(modulesInput.value).toBe("3");

    // Edit 1 -> wait slightly past 200ms debounce so PUT #1 starts in flight with module_count=2
    fireEvent.change(modulesInput, { target: { value: "2" } });
    await waitFor(() => {
      expect(putCount).toBe(1);
    });

    // Edit 2 while PUT #1 is still in flight -> module_count becomes 4
    fireEvent.change(modulesInput, { target: { value: "4" } });
    expect(modulesInput.value).toBe("4");

    // Resolve stale PUT #1 (`module_count=2`) -> must NOT overwrite current input (`4`)!
    await act(async () => {
      put1.resolve(json(200, { ...SAMPLE_PLAN, module_count: 2, edited_by_designer: true }));
      await put1.promise;
    });
    expect(modulesInput.value).toBe("4");

    // Clicking Start generation flushes edit 2 (`4`) and surfaces 409 error from startGeneration
    fireEvent.click(screen.getByRole("button", { name: "Start generation" }));
    expect(await screen.findByText(/Run conflict simulated/)).toBeInTheDocument();
    expect(savedPlans).toEqual([2, 4]);
  });

  it("GenerationMonitorPage supports resume on failed runs", async () => {
    const user = userEvent.setup();
    let resumed = false;
    const failedRun: Run = {
      id: RUN_ID,
      course_id: COURSE_ID,
      kind: "full",
      status: "failed",
      created_at: "2026-12-11T05:00:00Z",
      steps: [
        { key: "orchestrator", agent: "orchestrator", status: "succeeded", attempts: 1 },
        { key: "curriculum", agent: "curriculum", status: "failed", attempts: 3, error: "Timeout" },
      ],
    };

    fetchMock.mockImplementation((input, init) => {
      const url = typeof input === "string" ? input : input instanceof Request ? input.url : "";
      const method = init?.method ?? "GET";
      if (url === "/api/v1/auth/session") return Promise.resolve(json(200, DESIGNER));
      if (url === `/api/v1/courses/${COURSE_ID}`) return Promise.resolve(json(200, DRAFT_COURSE));
      if (url === `/api/v1/courses/${COURSE_ID}/history`) return Promise.resolve(json(200, [failedRun]));
      if (url === `/api/v1/runs/${RUN_ID}` && method === "GET") {
        return Promise.resolve(json(200, resumed ? { ...failedRun, status: "succeeded" } : failedRun));
      }
      if (url === `/api/v1/runs/${RUN_ID}/resume` && method === "POST") {
        resumed = true;
        return Promise.resolve(json(202, { ...failedRun, status: "running" }));
      }
      return Promise.resolve(json(404, { title: "Not Found", status: 404 }));
    });

    renderAt(`/courses/${COURSE_ID}/runs/${RUN_ID}`);
    const resumeBtn = await screen.findByRole("button", { name: "Resume from failed step" });
    await user.click(resumeBtn);
    expect(await screen.findByText("The course is generated")).toBeInTheDocument();
  });

  it("PreviewPage handles drafts without hanging and ReviewPage shows Reviewer decision controls", async () => {
    const qaReport: QaReport = {
      id: "qar_01JFQ8ZR4K0000000000000001",
      course_id: COURSE_ID,
      course_version: 2,
      generated_at: "2026-12-11T05:00:00Z",
      summary: { status: "warn", passed: 4, warnings: 1, failures: 0, unverified_claims: 1 },
      objective_coverage: [{ objective_id: "obj-1", lesson_ids: [], assessment_item_ids: [], covered: true }],
      checks: [],
      review: { status: "pending" },
    };
    let courseDoc: Course = DRAFT_COURSE;

    fetchMock.mockImplementation((input) => {
      const url = typeof input === "string" ? input : input instanceof Request ? input.url : "";
      if (url === "/api/v1/auth/session") return Promise.resolve(json(200, REVIEWER));
      if (url === "/api/v1/game-packs") return Promise.resolve(json(200, PACKS));
      if (url === `/api/v1/courses/${COURSE_ID}`) return Promise.resolve(json(200, courseDoc));
      if (url === `/api/v1/courses/${COURSE_ID}/history`) return Promise.resolve(json(200, []));
      if (url === `/api/v1/courses/${COURSE_ID}/versions`) return Promise.resolve(json(200, []));
      if (url === `/api/v1/courses/${COURSE_ID}/qa-report`) return Promise.resolve(json(200, qaReport));
      return Promise.resolve(json(404, { title: "Not Found", status: 404 }));
    });

    renderAt(`/courses/${COURSE_ID}/preview`);
    expect(await screen.findByText("No lessons generated yet")).toBeInTheDocument();

    courseDoc = { ...DRAFT_COURSE, status: "in_review" };
    renderAt(`/courses/${COURSE_ID}/review`);
    expect(await screen.findByRole("button", { name: "Approve course" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Request changes" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Reject" })).toBeInTheDocument();
  });
});
