import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { App } from "../App";
import type { AssessmentItem, Course, GamePackDetail, Lesson, User } from "../api";

const COURSE_ID = "crs_01JF0000000000000000000001";
const MOD1_ID = "mod_01JF0000000000000000000001";
const MOD2_ID = "mod_01JF0000000000000000000002";
const LES1_ID = "les_01JF0000000000000000000001";
const LES2_ID = "les_01JF0000000000000000000002";
const LES3_ID = "les_01JF0000000000000000000003";
const ITM1_ID = "itm_01JF0000000000000000000001";
const ITM2_ID = "itm_01JF0000000000000000000002";
const ITM3_ID = "itm_01JF0000000000000000000003";

const DESIGNER: User = {
  id: "usr_01JF0000000000000000000002",
  email: "dev-designer@onebe.local",
  display_name: "Dev Designer",
  roles: ["designer"],
};

const VIEWER: User = {
  id: "usr_01JF0000000000000000000004",
  email: "dev-viewer@onebe.local",
  display_name: "Dev Viewer",
  roles: ["viewer"],
};

function makeCourse(version = 3): Course {
  return {
    id: COURSE_ID,
    game_patch_version: "4.7.0",
    status: "in_review",
    input: {
      game: "bgmi",
      topic: "Squad Rotations Phase 4",
      target_audience: "Competitive squads",
      skill_level: "intermediate",
      region: "India",
      language: "en",
      learning_objectives: [
        "Execute early zone rotations cleanly",
        "Manage utility under late circle pressure",
      ],
    },
    frame: {
      title: "BGMI Intermediate: Squad Rotations Phase 4",
      description: "Master BGMI zone transitions and compound holds.",
      audience: "Competitive squads",
      prerequisites: ["Basic BGMI controls"],
      objectives: [
        { id: "obj-1", text: "Execute early zone rotations cleanly" },
        { id: "obj-2", text: "Manage utility under late circle pressure" },
      ],
      outcomes: ["Rotate early cleanly"],
      duration_minutes: 90,
      pathway: [
        { stage: "Stage 1: Early Drop", summary: "Early pacing", module_ids: [MOD1_ID] },
        { stage: "Stage 2: Late Zone", summary: "Closing circles", module_ids: [MOD2_ID] },
      ],
    },
    modules: [
      {
        id: MOD1_ID,
        order: 1,
        title: "Early Drop",
        summary: "Loot cadence and first rotation timing.",
        lessons: [
          {
            id: LES1_ID,
            order: 1,
            title: "Drop Priority & First Vehicle",
            topics: ["Loot speed", "Vehicles"],
            objective_ids: ["obj-1"],
            estimated_minutes: 20,
          },
          {
            id: LES2_ID,
            order: 2,
            title: "Compound Scouting",
            topics: ["Info gather"],
            objective_ids: ["obj-2"],
            estimated_minutes: 25,
          },
        ],
      },
      {
        id: MOD2_ID,
        order: 2,
        title: "Late Zone",
        summary: "Closing circle utility discipline.",
        lessons: [
          {
            id: LES3_ID,
            order: 1,
            title: "Smoke Wall Spacing",
            topics: ["Smokes"],
            objective_ids: ["obj-2"],
            estimated_minutes: 20,
          },
        ],
      },
    ],
    meta: {
      run_id: "run_01JF0000000000000000000001",
      version,
      generated_at: "2026-12-11T10:00:00Z",
    },
  };
}

function makeLesson(version = 2): Lesson {
  return {
    id: LES1_ID,
    course_id: COURSE_ID,
    module_id: MOD1_ID,
    title: "Drop Priority & First Vehicle",
    objective_ids: ["obj-1"],
    game_patch_version: "4.7.0",
    estimated_minutes: 20,
    explanation: "Secure one vehicle before second circle shrinks.",
    examples: [{ title: "Vehicle Anchor", body: "Assign one player to park under hard cover." }],
    tactical_breakdowns: [
      {
        title: "Compound Approach",
        situation: "Two squads contesting a hillside cluster.",
        steps: ["Scout ridge angles", "Stage smoke line", "Push staggered"],
        key_takeaway: "Trade spacing beats rushed pushes.",
      },
    ],
    drills: [
      {
        title: "Timed Loot Drill",
        instructions: ["Finish primary loadout in 90 seconds"],
        duration_minutes: 10,
        repetitions: 3,
        success_criteria: "Meet timing target cleanly",
      },
    ],
    training_routines: [],
    scenarios: [],
    claims: [
      {
        text: "Unverified smoke cooldown estimate awaits review.",
        verification: { status: "unverified" },
      },
    ],
    meta: {
      run_id: "run_01JF0000000000000000000001",
      version,
      generated_at: "2026-12-11T10:00:00Z",
    },
  };
}

function makeItems(): AssessmentItem[] {
  return [
    {
      id: ITM1_ID,
      course_id: COURSE_ID,
      module_id: MOD1_ID,
      lesson_id: LES1_ID,
      type: "multiple_choice",
      difficulty: "intermediate",
      objective_ids: ["obj-1"],
      stem: "When should squads secure a rotation vehicle?",
      options: [
        { id: "a", text: "During initial compound loot", correct: true, rationale: "Preserves options." },
        { id: "b", text: "Only after zone damage ticks", correct: false, rationale: "Too late." },
      ],
      explanation: "Early vehicle possession prevents forced open-field foot rotations.",
      meta: { run_id: "run_01JF0000000000000000000001", version: 2, generated_at: "2026-12-11T10:00:00Z" },
    },
    {
      id: ITM2_ID,
      course_id: COURSE_ID,
      module_id: MOD1_ID,
      lesson_id: LES2_ID,
      type: "short_answer",
      difficulty: "intermediate",
      objective_ids: ["obj-2"],
      stem: "List two compound scouting cues.",
      model_answer: "Parked vehicles and broken windows.",
      marking_points: ["Vehicle cues", "Sound cues"],
      explanation: "Audio and vehicle checks prevent ambush entries.",
      meta: { run_id: "run_01JF0000000000000000000001", version: 2, generated_at: "2026-12-11T10:00:00Z" },
    },
    {
      id: ITM3_ID,
      course_id: COURSE_ID,
      module_id: MOD2_ID,
      lesson_id: LES3_ID,
      type: "short_answer",
      difficulty: "advanced",
      objective_ids: ["obj-2"],
      stem: "Why space smoke grenades cleanly?",
      model_answer: "Eliminate gaps in crossfire cover.",
      marking_points: ["Overlap spacing"],
      explanation: "Staggered smoke spacing blocks defender optics.",
      meta: { run_id: "run_01JF0000000000000000000001", version: 2, generated_at: "2026-12-11T10:00:00Z" },
    },
  ];
}

const BGMI_PACK: GamePackDetail = {
  id: "bgmi",
  name: "BGMI",
  patch_version: "4.7.0",
  enabled: true,
  knowledge_base: [
    {
      id: "kb-bgmi-47",
      title: "BGMI 4.7.0 Utility Patch Note",
      fact: "Verified official 4.7.0 patch update.",
      status: "verified",
    },
  ],
};

function json(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": status >= 400 ? "application/problem+json" : "application/json" },
  });
}

function renderApp(path: string) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

function parseBody(init?: RequestInit): Record<string, unknown> {
  return (typeof init?.body === "string" ? JSON.parse(init.body) : {}) as Record<string, unknown>;
}

describe("Phase 4 interactive editors and regeneration UI (S07/S08/S09)", () => {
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

  it("edits curriculum, handles 409 Keep mine, and requests module regeneration", async () => {
    const user = userEvent.setup();
    let course = makeCourse(3);
    let conflictOnce = true;
    const regenBodies: unknown[] = [];

    fetchMock.mockImplementation((input, init) => {
      const url = typeof input === "string" ? input : input instanceof Request ? input.url : "";
      const method = init?.method ?? "GET";
      if (url === "/api/v1/auth/session") return Promise.resolve(json(200, DESIGNER));
      if (url === "/api/v1/game-packs") {
        return Promise.resolve(json(200, [{ id: "bgmi", name: "BGMI", patch_version: "4.7.0", enabled: true }]));
      }
      if (url === `/api/v1/courses/${COURSE_ID}` && method === "GET") return Promise.resolve(json(200, course));
      if (url === `/api/v1/courses/${COURSE_ID}/history`) return Promise.resolve(json(200, []));
      if (url === `/api/v1/courses/${COURSE_ID}` && method === "PUT") {
        const payload = parseBody(init) as { frame: Course["frame"]; modules: Course["modules"]; base_version: number };
        if (conflictOnce && payload.base_version === 3) {
          conflictOnce = false;
          course = makeCourse(4);
          return Promise.resolve(json(409, { type: "about:blank", title: "Conflict", status: 409, detail: "Version mismatch" }));
        }
        course = {
          ...course,
          frame: payload.frame,
          modules: payload.modules,
          meta: { run_id: course.meta?.run_id ?? "run_1", generated_at: course.meta?.generated_at ?? "", version: payload.base_version + 1 },
        };
        return Promise.resolve(json(200, course));
      }
      if (url === `/api/v1/courses/${COURSE_ID}/regenerations` && method === "POST") {
        regenBodies.push(parseBody(init));
        return Promise.resolve(
          json(202, {
            id: "run_01JF0000000000000000000099",
            course_id: COURSE_ID,
            kind: "regeneration",
            status: "queued",
            created_at: "2026-12-11T10:05:00Z",
            steps: [],
          }),
        );
      }
      return Promise.resolve(json(404, { type: "about:blank", title: "Not Found", status: 404 }));
    });

    renderApp(`/courses/${COURSE_ID}/curriculum`);
    expect(await screen.findByText("Drop Priority & First Vehicle")).toBeInTheDocument();

    // Rename module 1: blank title shows validation alert INSIDE the open modal dialog
    await user.click(screen.getByRole("button", { name: "Rename module 1" }));
    const titleInput = screen.getByLabelText(/^Module title/);
    await user.clear(titleInput);
    await user.click(screen.getByRole("button", { name: "Save module" }));
    const moduleDialog = screen.getByRole("dialog", { name: "Rename module" });
    expect(moduleDialog).toHaveTextContent("Module title (at least 3 characters) and summary are required.");

    // Rename module 1 -> triggers 409 first -> Keep mine saves on top of v4 -> v5
    await user.type(titleInput, "Early Drop Refined");
    await user.click(screen.getByRole("button", { name: "Save module" }));

    expect(
      await screen.findByText("Someone saved a newer version while you were editing"),
    ).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Keep mine" }));
    expect(await screen.findByText("Early Drop Refined")).toBeInTheDocument();

    // Add module -> updates course to 3 modules
    await user.click(screen.getByRole("button", { name: "Add module" }));
    await user.click(screen.getByRole("button", { name: "Save module" }));
    expect(await screen.findByText(/Module 3: New Module/)).toBeInTheDocument();

    // Add lesson to module 1
    await user.click(screen.getByRole("button", { name: "Add lesson to module 1" }));
    await user.type(screen.getByLabelText(/^Lesson title/), "Added Drop Timing Lesson");
    await user.click(screen.getByRole("button", { name: "Add lesson" }));
    expect(await screen.findByText("Added Drop Timing Lesson")).toBeInTheDocument();

    // Trigger module regeneration with instructions
    const regenBtns = screen.getAllByRole("button", { name: "Regenerate module" });
    const firstRegen = regenBtns[0];
    if (firstRegen) await user.click(firstRegen);
    await user.type(screen.getByLabelText("Instructions (optional)"), "Add faster landing drills");
    const confirmRegen = screen.getAllByRole("button", { name: "Regenerate module" }).at(-1);
    if (confirmRegen) await user.click(confirmRegen);

    await waitFor(() => {
      expect(regenBodies).toEqual([
        {
          target_kind: "module",
          target_id: MOD1_ID,
          instructions: "Add faster landing drills",
        },
      ]);
    });
  });

  it("autosaves lesson edits <= 2s, flags inline breakdown errors, and verifies claims", async () => {
    let lesson = makeLesson(2);
    const savedExplanations: string[] = [];
    const regenRequests: unknown[] = [];

    fetchMock.mockImplementation((input, init) => {
      const url = typeof input === "string" ? input : input instanceof Request ? input.url : "";
      const method = init?.method ?? "GET";
      if (url === "/api/v1/auth/session") return Promise.resolve(json(200, DESIGNER));
      if (url === "/api/v1/game-packs") {
        return Promise.resolve(json(200, [{ id: "bgmi", name: "BGMI", patch_version: "4.7.0", enabled: true }]));
      }
      if (url === "/api/v1/game-packs/bgmi") return Promise.resolve(json(200, BGMI_PACK));
      if (url === `/api/v1/courses/${COURSE_ID}`) return Promise.resolve(json(200, makeCourse()));
      if (url === `/api/v1/courses/${COURSE_ID}/history`) return Promise.resolve(json(200, []));
      if (url === `/api/v1/courses/${COURSE_ID}/lessons/${LES1_ID}` && method === "GET") {
        return Promise.resolve(json(200, lesson));
      }
      if (url === `/api/v1/courses/${COURSE_ID}/lessons/${LES1_ID}` && method === "PUT") {
        const body = parseBody(init) as {
          explanation: string;
          claims: { text: string; source_ids?: string[] }[];
          base_version: number;
        };
        savedExplanations.push(body.explanation);
        lesson = {
          ...lesson,
          explanation: body.explanation,
          claims: body.claims.map((c) => ({
            text: c.text,
            verification: c.source_ids?.length
              ? { status: "verified", source_ids: c.source_ids }
              : { status: "unverified" },
          })),
          meta: { ...lesson.meta, version: body.base_version + 1 },
        };
        return Promise.resolve(json(200, lesson));
      }
      if (url === `/api/v1/courses/${COURSE_ID}/regenerations` && method === "POST") {
        regenRequests.push(parseBody(init));
        return Promise.resolve(
          json(202, {
            id: "run_01JF0000000000000000000098",
            course_id: COURSE_ID,
            kind: "regeneration",
            status: "queued",
            created_at: "2026-12-11T10:05:00Z",
            steps: [],
          }),
        );
      }
      return Promise.resolve(json(404, { type: "about:blank", title: "Not Found", status: 404 }));
    });

    renderApp(`/courses/${COURSE_ID}/lessons/${LES1_ID}`);
    const editBtn = await screen.findByRole("button", { name: "Edit lesson content" });
    fireEvent.click(editBtn);

    // Inline invalid tactical breakdown step blocks save & displays alert beside block
    const step2Input = screen.getByLabelText("Tactical step 2");
    fireEvent.change(step2Input, { target: { value: "   " } });
    expect(
      await screen.findByText("Every tactical breakdown title, situation, step, and takeaway must be non-blank."),
    ).toBeInTheDocument();
    expect(savedExplanations).toHaveLength(0);

    // Fix tactical step and edit explanation -> autosaves within 1.0s (<= 2s)
    fireEvent.change(step2Input, { target: { value: "Stage two smoke walls" } });
    fireEvent.change(screen.getByLabelText(/^Explanation/), {
      target: { value: "Autosaved updated rotation explanation." },
    });

    await waitFor(
      () => {
        expect(savedExplanations).toContain("Autosaved updated rotation explanation.");
      },
      { timeout: 2000 },
    );

    // Attach verified KB source to unverified claim -> updates to verified!
    act(() => {
      fireEvent.click(screen.getByRole("button", { name: "Add a source" }));
    });
    fireEvent.click(await screen.findByLabelText(/BGMI 4\.7\.0 Utility Patch Note/));
    fireEvent.click(screen.getByRole("button", { name: "Verify sources" }));
    await waitFor(() => {
      expect(screen.getByText("1 verified · 0 unverified")).toBeInTheDocument();
    });

    // Trigger lesson regeneration
    fireEvent.click(screen.getByRole("button", { name: "Regenerate lesson" }));
    fireEvent.change(screen.getByLabelText("Instructions (optional)"), {
      target: { value: "Tighten opening drill cues" },
    });
    const dialogRegenBtns = screen.getAllByRole("button", { name: "Regenerate lesson" });
    const confirmLesRegen = dialogRegenBtns.at(-1);
    if (confirmLesRegen) fireEvent.click(confirmLesRegen);
    await waitFor(() => {
      expect(regenRequests).toEqual([
        {
          target_kind: "lesson",
          target_id: LES1_ID,
          instructions: "Tighten opening drill cues",
        },
      ]);
    });
  });

  it("handles in-flight autosave queue, drills error, opinion, and cross-lesson reset", async () => {
    let lesson1 = makeLesson(2);
    const lesson2: Lesson = {
      ...makeLesson(2),
      id: LES2_ID,
      title: "Compound Scouting",
      explanation: "Separate Lesson 2 content.",
    };
    const putHistory: { base_version: number; explanation: string }[] = [];
    let deferFirstPut = true;
    let triggerConflictOnNextPut = false;
    let resolveFirstPut: ((res: Response) => void) | null = null;

    fetchMock.mockImplementation((input, init) => {
      const url = typeof input === "string" ? input : input instanceof Request ? input.url : "";
      const method = init?.method ?? "GET";
      if (url === "/api/v1/auth/session") return Promise.resolve(json(200, DESIGNER));
      if (url === "/api/v1/game-packs") {
        return Promise.resolve(json(200, [{ id: "bgmi", name: "BGMI", patch_version: "4.7.0", enabled: true }]));
      }
      if (url === "/api/v1/game-packs/bgmi") return Promise.resolve(json(200, BGMI_PACK));
      if (url === `/api/v1/courses/${COURSE_ID}`) return Promise.resolve(json(200, makeCourse()));
      if (url === `/api/v1/courses/${COURSE_ID}/history`) return Promise.resolve(json(200, []));
      if (url === `/api/v1/courses/${COURSE_ID}/lessons/${LES1_ID}` && method === "GET") {
        return Promise.resolve(json(200, lesson1));
      }
      if (url === `/api/v1/courses/${COURSE_ID}/lessons/${LES2_ID}` && method === "GET") {
        return Promise.resolve(json(200, lesson2));
      }
      if (url === `/api/v1/courses/${COURSE_ID}/lessons/${LES1_ID}` && method === "PUT") {
        const body = parseBody(init) as {
          explanation: string;
          claims: { text: string; source_ids?: string[] }[];
          base_version: number;
        };
        if (triggerConflictOnNextPut) {
          triggerConflictOnNextPut = false;
          return Promise.resolve(json(409, { type: "about:blank", title: "Conflict", status: 409 }));
        }
        putHistory.push({ base_version: body.base_version, explanation: body.explanation });
        const buildResp = () => {
          lesson1 = {
            ...lesson1,
            explanation: body.explanation,
            claims: body.claims.map((c) => ({
              text: c.text,
              verification: c.source_ids?.length
                ? { status: "verified", source_ids: c.source_ids }
                : { status: "unverified" },
            })),
            meta: { ...lesson1.meta, version: body.base_version + 1 },
          };
          return json(200, lesson1);
        };
        if (deferFirstPut) {
          deferFirstPut = false;
          return new Promise<Response>((resolve) => {
            resolveFirstPut = () => {
              resolve(buildResp());
            };
          });
        }
        return Promise.resolve(buildResp());
      }
      return Promise.resolve(json(404, { type: "about:blank", title: "Not Found", status: 404 }));
    });

    renderApp(`/courses/${COURSE_ID}/lessons/${LES1_ID}`);
    fireEvent.click(await screen.findByRole("button", { name: "Edit lesson content" }));

    // Clear Primary drill title -> renders invalidBlock alert for drills right under Drill section
    const drillInput = screen.getByLabelText("Primary drill title");
    fireEvent.change(drillInput, { target: { value: "   " } });
    expect(
      await screen.findByText("Every drill title, instruction step, duration, and success criterion must be valid."),
    ).toBeInTheDocument();
    fireEvent.change(drillInput, { target: { value: "Timed Loot Drill" } });

    // Trigger first save via Save now -> holds in-flight while user types newer text
    const expInput = screen.getByLabelText(/^Explanation/);
    fireEvent.change(expInput, { target: { value: "First in-flight edit." } });
    fireEvent.click(screen.getByRole("button", { name: "Save now" }));
    await waitFor(() => {
      expect(resolveFirstPut).not.toBeNull();
    });

    // User keeps typing while PUT #1 is still in flight
    fireEvent.change(expInput, { target: { value: "Second queued edit after in-flight." } });
    fireEvent.click(screen.getByRole("button", { name: "Save now" }));

    // Resolve PUT #1 -> must preserve newer keystrokes & immediately dispatch PUT #2 with base_version=3
    act(() => {
      resolveFirstPut?.(new Response(null));
    });
    await waitFor(() => {
      expect(putHistory).toEqual([
        { base_version: 2, explanation: "First in-flight edit." },
        { base_version: 3, explanation: "Second queued edit after in-flight." },
      ]);
    });
    expect(screen.getByLabelText(/^Explanation/)).toHaveValue("Second queued edit after in-flight.");

    // Mark claim as opinion removes unverified claim immediately
    fireEvent.click(screen.getByRole("button", { name: "Mark as opinion" }));
    await waitFor(() => {
      expect(screen.getByText("0 verified · 0 unverified")).toBeInTheDocument();
    });

    // Trigger 409 on Lesson 1 -> navigate to Lesson 2 -> conflict dialog MUST reset & not leak
    triggerConflictOnNextPut = true;
    fireEvent.change(screen.getByLabelText(/^Explanation/), { target: { value: "Conflicting text." } });
    fireEvent.click(screen.getByRole("button", { name: "Save now" }));
    expect(
      await screen.findByText("Someone saved a newer version while you were editing"),
    ).toBeInTheDocument();

    fireEvent.click(screen.getByRole("link", { name: /1\.2 Compound Scouting/ }));
    expect(await screen.findByText("Separate Lesson 2 content.")).toBeInTheDocument();
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("supports assessment add, edit, reorder, delete, regenerate, and non-editable status gates", async () => {
    const user = userEvent.setup();
    let items = makeItems();
    const reorderedPayloads: string[][] = [];
    const deletedIds: string[] = [];
    const regenIds: string[] = [];
    let currentCourse = makeCourse();

    fetchMock.mockImplementation((input, init) => {
      const url = typeof input === "string" ? input : input instanceof Request ? input.url : "";
      const method = init?.method ?? "GET";
      if (url === "/api/v1/auth/session") return Promise.resolve(json(200, DESIGNER));
      if (url === "/api/v1/game-packs") {
        return Promise.resolve(json(200, [{ id: "bgmi", name: "BGMI", patch_version: "4.7.0", enabled: true }]));
      }
      if (url === `/api/v1/courses/${COURSE_ID}`) return Promise.resolve(json(200, currentCourse));
      if (url === `/api/v1/courses/${COURSE_ID}/history`) return Promise.resolve(json(200, []));
      if (url === `/api/v1/courses/${COURSE_ID}/assessment-items` && method === "GET") {
        return Promise.resolve(json(200, items));
      }
      if (url === `/api/v1/courses/${COURSE_ID}/assessment-items` && method === "POST") {
        const body = parseBody(init) as Omit<AssessmentItem, "id" | "course_id" | "meta">;
        const created: AssessmentItem = {
          ...body,
          id: "itm_01JF0000000000000000000099",
          course_id: COURSE_ID,
          meta: { run_id: "run_01JF0000000000000000000001", version: 1, generated_at: "2026-12-11T10:10:00Z" },
        };
        items = [...items, created];
        return Promise.resolve(json(201, created));
      }
      if (url.startsWith(`/api/v1/courses/${COURSE_ID}/assessment-items/`) && method === "PUT" && !url.endsWith("/order")) {
        const body = parseBody(init) as Partial<AssessmentItem> & { base_version: number };
        const id = url.split("/").pop() ?? "";
        items = items.map((x) =>
          x.id === id ? { ...x, ...body, meta: { ...x.meta, version: body.base_version + 1 } } : x,
        );
        const updated = items.find((x) => x.id === id);
        return Promise.resolve(json(200, updated));
      }
      if (url === `/api/v1/courses/${COURSE_ID}/assessment-items/order` && method === "PUT") {
        const { item_ids } = parseBody(init) as { item_ids: string[] };
        reorderedPayloads.push(item_ids);
        items = item_ids
          .map((id) => items.find((x) => x.id === id))
          .filter((item): item is AssessmentItem => Boolean(item));
        return Promise.resolve(json(200, items));
      }
      if (url === `/api/v1/courses/${COURSE_ID}/assessment-items/${ITM2_ID}` && method === "DELETE") {
        deletedIds.push(ITM2_ID);
        items = items.filter((x) => x.id !== ITM2_ID);
        return Promise.resolve(new Response(null, { status: 204 }));
      }
      if (url === `/api/v1/courses/${COURSE_ID}/regenerations` && method === "POST") {
        const body = parseBody(init) as { target_id: string };
        regenIds.push(body.target_id);
        return Promise.resolve(
          json(202, {
            id: "run_01JF0000000000000000000077",
            course_id: COURSE_ID,
            kind: "regeneration",
            status: "queued",
            created_at: "2026-12-11T10:12:00Z",
            steps: [],
          }),
        );
      }
      return Promise.resolve(json(404, { type: "about:blank", title: "Not Found", status: 404 }));
    });

    renderApp(`/courses/${COURSE_ID}/assessments`);
    expect(await screen.findByText("When should squads secure a rotation vehicle?")).toBeInTheDocument();

    // Reorder ITM1 down -> swaps ITM1 & ITM2 while preserving ITM3 at index 2 across full course order
    await user.click(screen.getByRole("button", { name: "Move item 1 down" }));
    await waitFor(() => {
      expect(reorderedPayloads).toEqual([[ITM2_ID, ITM1_ID, ITM3_ID]]);
    });

    // Edit open item (ITM2)
    await user.click(screen.getByRole("button", { name: "Edit item" }));
    const stemInput = screen.getByLabelText(/^Question stem/);
    await user.clear(stemInput);
    await user.type(stemInput, "Edited scouting cues stem.");
    await user.click(screen.getByRole("button", { name: "Save item" }));
    expect(await screen.findByText("Edited scouting cues stem.")).toBeInTheDocument();

    // Regenerate ITM2
    await user.click(screen.getByRole("button", { name: "Regenerate item" }));
    const confirmItemRegen = screen.getAllByRole("button", { name: "Regenerate item" }).at(-1);
    if (confirmItemRegen) await user.click(confirmItemRegen);
    await waitFor(() => {
      expect(regenIds).toEqual([ITM2_ID]);
    });

    // Delete ITM2 via confirmation dialog
    await user.click(screen.getByRole("button", { name: "Delete item" }));
    await user.click(screen.getByRole("button", { name: "Delete item 1" }));
    await waitFor(() => {
      expect(deletedIds).toEqual([ITM2_ID]);
    });

    // Add a true_false item
    await user.click(screen.getByRole("button", { name: "Add item" }));
    await user.selectOptions(screen.getByLabelText("Item type"), "true_false");
    await user.type(screen.getByLabelText(/^Question stem/), "Vehicles preserve rotation options.");
    await user.type(screen.getByLabelText(/^Explanation/), "Vehicles reduce late zone damage.");
    await user.click(screen.getByRole("button", { name: "Create item" }));
    expect(await screen.findByText("Vehicles preserve rotation options.")).toBeInTheDocument();

    // Non-editable rejected course hides Add/Edit/Delete buttons even for Designer
    cleanup();
    currentCourse = { ...makeCourse(), status: "rejected" };
    renderApp(`/courses/${COURSE_ID}/assessments`);
    expect(await screen.findByText("When should squads secure a rotation vehicle?")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Add item" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Edit item" })).not.toBeInTheDocument();

    // Viewer read-only enforcement on editable course
    cleanup();
    currentCourse = makeCourse();
    fetchMock.mockImplementation((input) => {
      const url = typeof input === "string" ? input : input instanceof Request ? input.url : "";
      if (url === "/api/v1/auth/session") return Promise.resolve(json(200, VIEWER));
      if (url === "/api/v1/game-packs") return Promise.resolve(json(200, []));
      if (url === `/api/v1/courses/${COURSE_ID}`) return Promise.resolve(json(200, makeCourse()));
      if (url === `/api/v1/courses/${COURSE_ID}/history`) return Promise.resolve(json(200, []));
      if (url === `/api/v1/courses/${COURSE_ID}/assessment-items`) return Promise.resolve(json(200, items));
      return Promise.resolve(json(404, { type: "about:blank", title: "Not Found", status: 404 }));
    });
    renderApp(`/courses/${COURSE_ID}/assessments`);
    expect(await screen.findByText(/viewing this course read-only/i)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Add item" })).not.toBeInTheDocument();
  });
});
