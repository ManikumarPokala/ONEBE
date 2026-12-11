import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { App } from "../App";
import type {
  Course,
  CourseVersionDiff,
  CourseVersionSummary,
  QaReport,
  Run,
  User,
} from "../api";

const COURSE_ID = "crs_01JF0000000000000000000011";
const MOD1_ID = "mod_01JF0000000000000000000011";
const LES1_ID = "les_01JF0000000000000000000011";
const LES2_ID = "les_01JF0000000000000000000012";
const EXP1_ID = "exp_01JF0000000000000000000011";

const DESIGNER: User = {
  id: "usr_01JF0000000000000000000002",
  email: "dev-designer@onebe.local",
  display_name: "Dev Designer",
  roles: ["designer"],
};

const REVIEWER: User = {
  id: "usr_01JF0000000000000000000003",
  email: "dev-reviewer@onebe.local",
  display_name: "Ananya Reviewer",
  roles: ["reviewer"],
};

function makeCourse(status: Course["status"] = "in_review", version = 3): Course {
  return {
    id: COURSE_ID,
    game_patch_version: "4.7.0",
    status,
    input: {
      game: "bgmi",
      topic: "Zone Transition Discipline",
      target_audience: "Ranked squads",
      skill_level: "intermediate",
      region: "India",
      language: "en",
      learning_objectives: ["Read circle shifts cleanly"],
    },
    frame: {
      title: "BGMI Intermediate: Zone Transition Discipline",
      description: "Master rotation timing and compound holds.",
      audience: "Ranked squads",
      prerequisites: [],
      objectives: [{ id: "obj-1", text: "Read circle shifts cleanly" }],
      outcomes: ["Rotate cleanly"],
      duration_minutes: 40,
      pathway: [{ stage: "Stage 1: Early Shifts", summary: "Early pacing", module_ids: [MOD1_ID] }],
    },
    modules: [
      {
        id: MOD1_ID,
        order: 1,
        title: "Zone Reads",
        summary: "Core timing",
        lessons: [
          {
            id: LES1_ID,
            order: 1,
            title: "First Circle Priority",
            topics: ["Timing"],
            objective_ids: ["obj-1"],
            estimated_minutes: 15,
          },
          {
            id: LES2_ID,
            order: 2,
            title: "Late Edge Utility",
            topics: ["Smokes"],
            objective_ids: ["obj-1"],
            estimated_minutes: 15,
          },
        ],
      },
    ],
    meta: { run_id: "run_01JF0000000000000000000011", version, generated_at: "2026-12-11T04:00:00Z" },
  };
}

function makeQaReport(review: QaReport["review"]): QaReport {
  return {
    id: "qar_01JF0000000000000000000011",
    course_id: COURSE_ID,
    course_version: 3,
    generated_at: "2026-12-11T04:10:00Z",
    summary: { status: "pass", passed: 10, warnings: 0, failures: 0, unverified_claims: 0 },
    objective_coverage: [
      {
        objective_id: "obj-1",
        lesson_ids: [LES1_ID, LES2_ID],
        assessment_item_ids: ["itm_01JF0000000000000000000011"],
        covered: true,
      },
    ],
    checks: [],
    review,
  };
}

const VERSIONS: CourseVersionSummary[] = [
  {
    version: 3,
    reason: "regeneration.lesson",
    actor_id: DESIGNER.id,
    actor_name: "Dev Designer",
    created_at: "2026-12-11T04:20:00Z",
    status: "in_review",
    lesson_count: 2,
    assessment_count: 2,
  },
  {
    version: 2,
    reason: "generation.full",
    actor_id: DESIGNER.id,
    actor_name: "Dev Designer",
    created_at: "2026-12-11T04:00:00Z",
    status: "in_review",
    lesson_count: 2,
    assessment_count: 2,
  },
];

const DIFF: CourseVersionDiff = {
  course_id: COURSE_ID,
  from_version: 2,
  to_version: 3,
  summary: "1 lesson updated between v2 and v3.",
  frame_changes: [],
  module_changes: [],
  lesson_changes: [
    {
      lesson_id: LES1_ID,
      title: "First Circle Priority",
      change: "modified",
      changed_fields: ["explanation", "drills"],
    },
  ],
  assessment_changes: [],
};

const RUNS: Run[] = [
  {
    id: "run_01JF0000000000000000000011",
    course_id: COURSE_ID,
    kind: "full",
    status: "succeeded",
    steps: [],
    created_at: "2026-12-11T04:00:00Z",
    telemetry: { wall_seconds: 12, gpu_seconds: 0, estimated_cost_usd: 0 },
  },
];

function json(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": status >= 400 ? "application/problem+json" : "application/json" },
  });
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

describe("Phase 4 review queue, QA workflow, export gate, and version compare", () => {
  const fetchMock = vi.fn<typeof fetch>();

  beforeEach(() => {
    vi.stubGlobal("fetch", fetchMock);
    document.cookie = "onebe_csrf=test-csrf";
  });

  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
    fetchMock.mockReset();
  });

  it("loads /review queue from paginated courses and filters to in_review", async () => {
    fetchMock.mockImplementation((input) => {
      const url = typeof input === "string" ? input : input instanceof Request ? input.url : "";
      if (url === "/api/v1/auth/session") return Promise.resolve(json(200, REVIEWER));
      if (url === "/api/v1/game-packs") {
        return Promise.resolve(json(200, [{ id: "bgmi", name: "BGMI", patch_version: "4.7.0", enabled: true }]));
      }
      if (url === "/api/v1/courses?limit=100") {
        return Promise.resolve(
          json(200, {
            items: [
              {
                id: COURSE_ID,
                game: "bgmi",
                topic: "Zone Transition Discipline",
                title: "Waiting Review Course",
                status: "in_review",
                game_patch_version: "4.7.0",
                updated_at: "2026-12-11T04:05:00Z",
              },
              {
                id: "crs_01JF0000000000000000000099",
                game: "bgmi",
                topic: "Already Approved",
                title: "Already Approved Course",
                status: "approved",
                game_patch_version: "4.7.0",
                updated_at: "2026-12-11T04:01:00Z",
              },
            ],
            next_cursor: "page2",
          }),
        );
      }
      if (url === "/api/v1/courses?limit=100&cursor=page2") {
        return Promise.resolve(json(200, { items: [], next_cursor: null }));
      }
      return Promise.resolve(json(404, { type: "about:blank", title: "Not Found", status: 404 }));
    });

    renderAt("/review");
    expect(await screen.findByText("Waiting Review Course")).toBeInTheDocument();
    expect(screen.queryByText("Already Approved Course")).not.toBeInTheDocument();
  });

  it("denies non-reviewers on /review without querying courses", async () => {
    const requestedUrls: string[] = [];
    fetchMock.mockImplementation((input) => {
      const url = typeof input === "string" ? input : input instanceof Request ? input.url : "";
      requestedUrls.push(url);
      if (url === "/api/v1/auth/session") return Promise.resolve(json(200, DESIGNER));
      return Promise.resolve(json(404, { type: "about:blank", title: "Not Found", status: 404 }));
    });

    renderAt("/review");
    expect(await screen.findByRole("heading", { name: "Your role can't open this page" })).toBeInTheDocument();
    expect(requestedUrls.some((u) => u.startsWith("/api/v1/courses"))).toBe(false);
  });

  it("enforces comment/guardrail rules, surfaces dialog errors, supports lesson comments, designer resubmit, and Round 2 prior-review diff", async () => {
    const user = userEvent.setup();
    let actor: User = REVIEWER;
    let course = makeCourse("in_review", 3);
    let report = makeQaReport({ status: "pending", round: 1, self_approval: true });
    let versions = VERSIONS;
    let failNextSubmit = true;
    const reviewBodies: Record<string, unknown>[] = [];
    const compareUrls: string[] = [];
    let resubmitCalls = 0;

    fetchMock.mockImplementation((input, init) => {
      const url = typeof input === "string" ? input : input instanceof Request ? input.url : "";
      const method = init?.method ?? "GET";
      if (url === "/api/v1/auth/session") return Promise.resolve(json(200, actor));
      if (url === "/api/v1/game-packs") {
        return Promise.resolve(json(200, [{ id: "bgmi", name: "BGMI", patch_version: "4.7.0", enabled: true }]));
      }
      if (url === `/api/v1/courses/${COURSE_ID}` && method === "GET") return Promise.resolve(json(200, course));
      if (url === `/api/v1/courses/${COURSE_ID}/history`) return Promise.resolve(json(200, RUNS));
      if (url === `/api/v1/courses/${COURSE_ID}/versions`) return Promise.resolve(json(200, versions));
      if (url.startsWith(`/api/v1/courses/${COURSE_ID}/versions/compare`)) {
        compareUrls.push(url);
        return Promise.resolve(json(200, DIFF));
      }
      if (url === `/api/v1/courses/${COURSE_ID}/qa-report`) return Promise.resolve(json(200, report));
      if (url === `/api/v1/courses/${COURSE_ID}/reviews` && method === "POST") {
        const rawBody = typeof init?.body === "string" ? init.body : "{}";
        const parsed = JSON.parse(rawBody) as Record<string, unknown>;
        if (failNextSubmit) {
          failNextSubmit = false;
          return Promise.resolve(
            json(500, { type: "about:blank", title: "Server Error", status: 500, detail: "Review storage offline" }),
          );
        }
        reviewBodies.push(parsed);
        const decision = parsed.decision as "approved" | "changes_requested" | "rejected";
        course = makeCourse(decision, 4);
        report = makeQaReport({
          status: decision,
          reviewer_id: actor.id,
          decided_at: "2026-12-11T04:30:00Z",
          round: 2,
          self_approval: false,
          comment: typeof parsed.comment === "string" ? parsed.comment : undefined,
          lesson_comments: Array.isArray(parsed.lesson_comments)
            ? (parsed.lesson_comments as { lesson_id: string; comment: string }[])
            : undefined,
        });
        return Promise.resolve(json(201, report.review));
      }
      if (url === `/api/v1/courses/${COURSE_ID}/submit-review` && method === "POST") {
        resubmitCalls += 1;
        course = makeCourse("in_review", 5);
        report = makeQaReport({ status: "pending", round: 2 });
        return Promise.resolve(json(200, course));
      }
      return Promise.resolve(json(404, { type: "about:blank", title: "Not Found", status: 404 }));
    });

    const view = renderAt(`/courses/${COURSE_ID}/review`);
    expect(await screen.findByText(/Same-account review disclosure/)).toBeInTheDocument();

    // Missing comment blocks Request changes
    await user.click(screen.getByRole("button", { name: "Request changes" }));
    expect(await screen.findByText(/Add a comment that says what to change/)).toBeInTheDocument();

    // Missing Guardrail 3 checkbox blocks Approve course
    await user.click(screen.getByRole("button", { name: "Approve course" }));
    expect(await screen.findByText(/Confirm that you checked lesson claims and spatial\/map layout callouts/)).toBeInTheDocument();

    // Add per-lesson comment and overall comment, then trigger Request changes -> error inside Dialog
    await user.type(screen.getByLabelText("Lesson comment"), "Verify smoke timing callout.");
    await user.click(screen.getByRole("button", { name: "Add lesson comment" }));
    await user.type(screen.getByLabelText("Comment"), "Tighten lesson 1.1 claim before approval.");
    await user.click(screen.getByRole("button", { name: "Request changes" }));

    const confirmBtns = await screen.findAllByRole("button", { name: "Request changes" });
    await user.click(confirmBtns[confirmBtns.length - 1] as HTMLElement);
    expect(await screen.findByText("Review storage offline")).toBeInTheDocument();

    // Retry submit cleanly inside still-open Dialog
    const retryBtns = screen.getAllByRole("button", { name: "Request changes" });
    await user.click(retryBtns[retryBtns.length - 1] as HTMLElement);

    await waitFor(() => {
      expect(reviewBodies).toHaveLength(1);
    });
    expect(reviewBodies[0]).toEqual({
      decision: "changes_requested",
      comment: "Tighten lesson 1.1 claim before approval.",
      lesson_comments: [{ lesson_id: LES1_ID, comment: "Verify smoke timing callout." }],
    });
    expect(await screen.findByText(/asked for changes/)).toBeInTheDocument();

    // Switch to Designer and resubmit for review
    view.unmount();
    actor = DESIGNER;
    const designerView = renderAt(`/courses/${COURSE_ID}/review`);
    const resubmitBtn = await screen.findByRole("button", { name: "Submit for review" });
    await user.click(resubmitBtn);
    await waitFor(() => {
      expect(resubmitCalls).toBe(1);
    });
    designerView.unmount();

    // Round 2 Reviewer: verify changedSinceLastRound compares against prior `review.changes_requested` (v4), not `lesson.edit` (v5)
    actor = REVIEWER;
    versions = [
      {
        version: 6,
        reason: "review.resubmitted",
        actor_id: DESIGNER.id,
        actor_name: "Dev Designer",
        created_at: "2026-12-11T04:45:00Z",
        status: "in_review",
        lesson_count: 2,
        assessment_count: 2,
      },
      {
        version: 5,
        reason: "lesson.edit",
        actor_id: DESIGNER.id,
        actor_name: "Dev Designer",
        created_at: "2026-12-11T04:40:00Z",
        status: "changes_requested",
        lesson_count: 2,
        assessment_count: 2,
      },
      {
        version: 4,
        reason: "review.changes_requested",
        actor_id: REVIEWER.id,
        actor_name: "Ananya Reviewer",
        created_at: "2026-12-11T04:30:00Z",
        status: "changes_requested",
        lesson_count: 2,
        assessment_count: 2,
      },
      ...VERSIONS,
    ];
    report = makeQaReport({ status: "pending", round: 1 });
    course = makeCourse("in_review", 6);
    renderAt(`/courses/${COURSE_ID}/review`);
    expect(await screen.findByText("First Circle Priority")).toBeInTheDocument();
    expect(
      compareUrls.some((u) => u.endsWith("from_version=4&to_version=6")),
    ).toBe(true);
  });

  it("enforces export approval gate (409 vs 202) without SCORM copy", async () => {
    const user = userEvent.setup();
    let approved = false;
    let exportPolled = false;

    fetchMock.mockImplementation((input, init) => {
      const url = typeof input === "string" ? input : input instanceof Request ? input.url : "";
      const method = init?.method ?? "GET";
      if (url === "/api/v1/auth/session") return Promise.resolve(json(200, DESIGNER));
      if (url === "/api/v1/game-packs") return Promise.resolve(json(200, []));
      if (url === `/api/v1/courses/${COURSE_ID}`) {
        return Promise.resolve(json(200, makeCourse(approved ? "approved" : "in_review", 3)));
      }
      if (url === `/api/v1/courses/${COURSE_ID}/history`) return Promise.resolve(json(200, RUNS));
      if (url === `/api/v1/courses/${COURSE_ID}/exports` && method === "POST") {
        if (!approved) {
          return Promise.resolve(
            json(409, {
              type: "about:blank",
              title: "Conflict",
              status: 409,
              detail: "Course must be approved by a Domain Reviewer before export (PRD §8).",
            }),
          );
        }
        return Promise.resolve(json(202, { id: EXP1_ID, course_id: COURSE_ID, status: "queued" }));
      }
      if (url === `/api/v1/exports/${EXP1_ID}`) {
        exportPolled = true;
        return Promise.resolve(json(200, { id: EXP1_ID, course_id: COURSE_ID, status: "queued" }));
      }
      return Promise.resolve(json(404, { type: "about:blank", title: "Not Found", status: 404 }));
    });

    const { container } = renderAt(`/courses/${COURSE_ID}/export`);
    expect(await screen.findByRole("heading", { name: "Export course bundle" })).toBeInTheDocument();
    expect(container.textContent).not.toMatch(/SCORM/i);

    await user.click(screen.getByRole("button", { name: "Start export" }));
    expect(
      await screen.findByText(/Course must be approved by a Domain Reviewer before export/),
    ).toBeInTheDocument();

    approved = true;
    await user.click(screen.getByRole("button", { name: "Start export" }));
    expect(await screen.findByText("Export job queued")).toBeInTheDocument();
    expect(screen.getByText(EXP1_ID)).toBeInTheDocument();
    await waitFor(() => {
      expect(exportPolled).toBe(true);
    });
  });

  it("renders version compare diffs on /courses/:id/history, global /history, and redirects /lessons", async () => {
    fetchMock.mockImplementation((input) => {
      const url = typeof input === "string" ? input : input instanceof Request ? input.url : "";
      if (url === "/api/v1/auth/session") return Promise.resolve(json(200, DESIGNER));
      if (url === "/api/v1/game-packs") {
        return Promise.resolve(json(200, [{ id: "bgmi", name: "BGMI", patch_version: "4.7.0", enabled: true }]));
      }
      if (url === `/api/v1/courses/${COURSE_ID}`) return Promise.resolve(json(200, makeCourse("in_review", 3)));
      if (url === `/api/v1/courses/${COURSE_ID}/history`) return Promise.resolve(json(200, RUNS));
      if (url === `/api/v1/courses/${COURSE_ID}/versions`) return Promise.resolve(json(200, VERSIONS));
      if (url === `/api/v1/courses/${COURSE_ID}/versions/compare?from_version=2&to_version=3`) {
        return Promise.resolve(json(200, DIFF));
      }
      if (url === "/api/v1/courses?limit=100") {
        return Promise.resolve(
          json(200, {
            items: [
              {
                id: COURSE_ID,
                game: "bgmi",
                topic: "Zone Transition Discipline",
                title: "BGMI Intermediate: Zone Transition Discipline",
                status: "in_review",
                game_patch_version: "4.7.0",
                updated_at: "2026-12-11T04:20:00Z",
              },
            ],
            next_cursor: null,
          }),
        );
      }
      if (url === `/api/v1/courses/${COURSE_ID}/lessons/${LES1_ID}`) {
        return Promise.resolve(
          json(200, {
            id: LES1_ID,
            course_id: COURSE_ID,
            module_id: MOD1_ID,
            title: "First Circle Priority",
            objective_ids: ["obj-1"],
            game_patch_version: "4.7.0",
            estimated_minutes: 15,
            explanation: "Move before shrink.",
            examples: [],
            tactical_breakdowns: [],
            drills: [],
            training_routines: [],
            scenarios: [],
            claims: [],
            meta: { run_id: "run_01JF0000000000000000000011", version: 3, generated_at: "2026-12-11T04:00:00Z" },
          }),
        );
      }
      return Promise.resolve(json(404, { type: "about:blank", title: "Not Found", status: 404 }));
    });

    const historyView = renderAt(`/courses/${COURSE_ID}/history`);
    expect(await screen.findByText("1 lesson updated between v2 and v3.")).toBeInTheDocument();
    expect(screen.getByText(/explanation, drills/)).toBeInTheDocument();
    historyView.unmount();

    const globalView = renderAt("/history");
    expect(await screen.findByText("BGMI Intermediate: Zone Transition Discipline")).toBeInTheDocument();
    globalView.unmount();

    renderAt(`/courses/${COURSE_ID}/lessons`);
    expect(await screen.findByRole("heading", { name: /First Circle Priority/ })).toBeInTheDocument();
  });
});
