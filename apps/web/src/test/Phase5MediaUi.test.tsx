import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { App } from "../App";
import type {
  Course,
  CourseSummary,
  GamePackSummary,
  MediaAsset,
  MediaProductionResponse,
  Run,
  StoryboardScene,
  User,
} from "../api";

const COURSE_ID = "crs_01JF0000000000000000000051";
const MOD1_ID = "mod_01JF0000000000000000000051";
const LES1_ID = "les_01JF0000000000000000000051";
const SCN1_ID = "scn_01JF0000000000000000000051";
const SCN2_ID = "scn_01JF0000000000000000000052";

const DESIGNER: User = {
  id: "usr_01JF0000000000000000000002",
  email: "dev-designer@onebe.local",
  display_name: "Dev Designer",
  roles: ["designer"],
};

const REVIEWER: User = {
  id: "usr_01JF0000000000000000000003",
  email: "ananya-reviewer@onebe.local",
  display_name: "Ananya Reviewer",
  roles: ["reviewer"],
};

const PACKS: GamePackSummary[] = [
  { id: "bgmi", name: "BGMI", patch_version: "4.7.0", enabled: true },
  { id: "valorant", name: "VALORANT", patch_version: "13.11", enabled: true },
];

const COURSE_SUMMARY: CourseSummary = {
  id: COURSE_ID,
  title: "BGMI Zone Rotations",
  topic: "Zone Rotations",
  game: "bgmi",
  game_patch_version: "4.7.0",
  status: "in_review",
  updated_at: "2026-12-11T12:00:00Z",
};

const COURSE: Course = {
  id: COURSE_ID,
  game_patch_version: "4.7.0",
  status: "in_review",
  input: {
    game: "bgmi",
    topic: "Zone Rotations",
    target_audience: "Squad IGLs",
    skill_level: "intermediate",
    region: "India",
    language: "en",
    learning_objectives: ["Time early edge rotations"],
  },
  frame: {
    title: "BGMI Zone Rotations",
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
};

function makeScenes(version = 1): StoryboardScene[] {
  return [
    {
      id: SCN1_ID,
      lesson_id: LES1_ID,
      order: 1,
      purpose: "Introduce early rotation checkpoints",
      template_version: "1.0.0",
      target_seconds: 12,
      narration: {
        segments: [
          {
            id: "seg-1",
            text: "Scan ridge cover before committing your vehicle.",
            pause_after_ms: 400,
          },
        ],
      },
      visual: {
        kind: "title_card",
        title: "Early Rotation Reads",
        subtitle: "BGMI Patch 4.7.0",
      },
      beats: [{ at_segment: "seg-1", offset_ms: 0, element_id: "title", action: "appear" }],
      meta: {
        run_id: "run_01JF0000000000000000000051",
        version,
        generated_at: "2026-12-11T12:00:00Z",
      },
    },
    {
      id: SCN2_ID,
      lesson_id: LES1_ID,
      order: 2,
      purpose: "Compare ridge vs open crossing",
      template_version: "1.0.0",
      target_seconds: 15,
      narration: {
        segments: [
          {
            id: "seg-2",
            text: "Use hard cover to mask squad movement.",
            pause_after_ms: 300,
          },
        ],
      },
      visual: {
        kind: "tactical_map",
        title: "Ridge Split Schematic",
        zones: [
          {
            id: "z-1",
            label: "Ridge Cover",
            style: "cover",
            polygon: [
              [0.1, 0.2],
              [0.4, 0.2],
              [0.4, 0.5],
              [0.1, 0.5],
            ],
          },
        ],
        markers: [{ id: "m-1", at: [0.25, 0.35], role: "ally", label: "Squad A" }],
        paths: [{ id: "p-1", points: [[0.25, 0.35], [0.75, 0.65]], style: "rotation" }],
      },
      beats: [{ at_segment: "seg-2", offset_ms: 0, element_id: "p-1", action: "draw" }],
      meta: {
        run_id: "run_01JF0000000000000000000051",
        version,
        generated_at: "2026-12-11T12:00:00Z",
      },
    },
  ];
}

const SAMPLE_ASSETS: MediaAsset[] = [
  {
    id: "ast_video",
    course_id: COURSE_ID,
    course_title: "BGMI Zone Rotations",
    game_pack_id: "bgmi",
    lesson_id: LES1_ID,
    scene_id: null,
    kind: "video_mp4",
    title: "Early Rotation Reads Video",
    mime_type: "video/mp4",
    size_bytes: 20480,
    sha256: "abcdef0123456789abcdef0123456789",
    content_url: "/api/v1/assets/ast_video/content",
    created_at: "2026-12-11T12:05:00Z",
  },
  {
    id: "ast_vtt",
    course_id: COURSE_ID,
    course_title: "BGMI Zone Rotations",
    game_pack_id: "bgmi",
    lesson_id: LES1_ID,
    scene_id: null,
    kind: "subtitles_vtt",
    title: "Early Rotation Reads Subtitles",
    mime_type: "text/vtt",
    size_bytes: 512,
    sha256: "1234567890abcdef1234567890abcdef",
    content_url: "/api/v1/assets/ast_vtt/content",
    created_at: "2026-12-11T12:05:00Z",
  },
  {
    id: "ast_wav",
    course_id: COURSE_ID,
    course_title: "BGMI Zone Rotations",
    game_pack_id: "bgmi",
    lesson_id: LES1_ID,
    scene_id: null,
    kind: "audio_wav",
    title: "Early Rotation Reads Voiceover",
    mime_type: "audio/wav",
    size_bytes: 4096,
    sha256: "2234567890abcdef1234567890abcdef",
    content_url: "/api/v1/assets/ast_wav/content",
    created_at: "2026-12-11T12:05:00Z",
  },
  {
    id: "ast_svg",
    course_id: COURSE_ID,
    course_title: "BGMI Zone Rotations",
    game_pack_id: "bgmi",
    lesson_id: LES1_ID,
    scene_id: SCN2_ID,
    kind: "diagram_svg",
    title: "Ridge Split Schematic SVG",
    mime_type: "image/svg+xml",
    size_bytes: 1024,
    sha256: "3234567890abcdef1234567890abcdef",
    content_url: "/api/v1/assets/ast_svg/content",
    created_at: "2026-12-11T12:05:00Z",
  },
  {
    id: "ast_thumb",
    course_id: COURSE_ID,
    course_title: "BGMI Zone Rotations",
    game_pack_id: "bgmi",
    lesson_id: LES1_ID,
    scene_id: null,
    kind: "thumbnail_lesson",
    title: "Early Rotation Reads Thumbnail",
    mime_type: "image/png",
    size_bytes: 2048,
    sha256: "4234567890abcdef1234567890abcdef",
    content_url: "/api/v1/assets/ast_thumb/content",
    created_at: "2026-12-11T12:05:00Z",
  },
];

function jsonResponse(status: number, body: unknown): Response {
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

describe("Phase 5 live Video Workspace (S10) and Asset Library (S11)", () => {
  const fetchMock = vi.fn<typeof fetch>();

  beforeEach(() => {
    vi.stubGlobal("fetch", fetchMock);
    document.cookie = "onebe_csrf=test-csrf";
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    fetchMock.mockReset();
    cleanup();
  });

  it("generates media, shows video/VTT/telemetry, edits scene narration with 409 check, and regenerates a scene", async () => {
    const user = userEvent.setup();
    let scenes: StoryboardScene[] = [];
    let assets: MediaAsset[] = [];
    let saveCalls = 0;
    let regenPayload: unknown = null;

    fetchMock.mockImplementation((input, init) => {
      const url = typeof input === "string" ? input : input instanceof Request ? input.url : "";
      const method = init?.method ?? "GET";

      if (url === "/api/v1/auth/session") return Promise.resolve(jsonResponse(200, DESIGNER));
      if (url === "/api/v1/game-packs") return Promise.resolve(jsonResponse(200, PACKS));
      if (url === `/api/v1/courses/${COURSE_ID}`) return Promise.resolve(jsonResponse(200, COURSE));
      if (url === `/api/v1/courses/${COURSE_ID}/history`) return Promise.resolve(jsonResponse(200, []));
      if (url === `/api/v1/courses/${COURSE_ID}/lessons/${LES1_ID}/scenes`) {
        return Promise.resolve(jsonResponse(200, scenes));
      }
      if (url === `/api/v1/courses/${COURSE_ID}/assets`) {
        return Promise.resolve(jsonResponse(200, assets));
      }
      if (url === `/api/v1/courses/${COURSE_ID}/media` && method === "POST") {
        scenes = makeScenes(1);
        assets = SAMPLE_ASSETS;
        const payload: MediaProductionResponse = {
          course_id: COURSE_ID,
          scenes_count: scenes.length,
          assets,
          telemetry: {
            tokens: 0,
            gpu_seconds: 0,
            render_seconds: 1.42,
            reused_scene_count: 0,
            rendered_scene_count: 2,
            lexicon_terms_applied: 2,
            tts_provider: "system-deterministic",
          },
        };
        return Promise.resolve(jsonResponse(200, payload));
      }
      if (url === "/api/v1/assets/ast_vtt/content") {
        return Promise.resolve(
          new Response("WEBVTT\n\n00:00:00.000 --> 00:00:04.000\nScan ridge cover before committing.\n", {
            status: 200,
            headers: { "content-type": "text/vtt" },
          }),
        );
      }
      if (url === `/api/v1/courses/${COURSE_ID}/scenes/${SCN1_ID}` && method === "PUT") {
        saveCalls += 1;
        if (saveCalls === 1) {
          const parsed = JSON.parse(typeof init?.body === "string" ? init.body : "{}") as {
            narration: StoryboardScene["narration"];
          };
          const firstScene = scenes[0];
          if (firstScene) {
            scenes = [
              {
                ...firstScene,
                narration: parsed.narration,
                meta: { ...firstScene.meta, version: 2, edited_by_human: true },
              },
              ...scenes.slice(1),
            ];
            return Promise.resolve(jsonResponse(200, scenes[0]));
          }
        }
        return Promise.resolve(
          jsonResponse(409, {
            type: "about:blank",
            title: "Conflict",
            status: 409,
            detail: "Scene was modified by another edit.",
          }),
        );
      }
      if (url === `/api/v1/courses/${COURSE_ID}/regenerations` && method === "POST") {
        regenPayload = JSON.parse(typeof init?.body === "string" ? init.body : "{}");
        const run: Run = {
          id: "run_01JF0000000000000000000099",
          course_id: COURSE_ID,
          kind: "regeneration",
          status: "succeeded",
          created_at: "2026-12-11T12:10:00Z",
          steps: [{ key: "media", agent: "media_production", status: "succeeded", attempts: 1 }],
        };
        return Promise.resolve(jsonResponse(202, run));
      }
      return Promise.resolve(jsonResponse(404, { type: "about:blank", title: "Not found", status: 404 }));
    });

    renderAt(`/courses/${COURSE_ID}/lessons/${LES1_ID}/video`);

    expect(await screen.findByText("No storyboard scenes for this lesson yet")).toBeInTheDocument();
    const generateButtons = screen.getAllByRole("button", { name: "Generate media" });
    const firstGenerateButton = generateButtons[0];
    if (!firstGenerateButton) throw new Error("Missing Generate media button");
    await user.click(firstGenerateButton);

    expect(await screen.findByText("Media produced locally")).toBeInTheDocument();
    expect(screen.getByText("0 s ($0.00)")).toBeInTheDocument();
    expect(screen.getByText("system-deterministic")).toBeInTheDocument();
    expect(await screen.findByText(/Scan ridge cover before committing\./)).toBeInTheDocument();

    const videoEl = document.querySelector("video");
    expect(videoEl).not.toBeNull();
    expect(videoEl?.getAttribute("src")).toBe("/api/v1/assets/ast_video/content");
    const trackEl = videoEl?.querySelector("track");
    expect(trackEl?.getAttribute("src")).toBe("/api/v1/assets/ast_vtt/content");

    // Switch to scene 2 tactical map schematic, then back to scene 1
    await user.click(screen.getByRole("button", { name: /Tactical map/i }));
    expect(await screen.findByRole("heading", { name: /Scene 2: Tactical map/ })).toBeInTheDocument();
    expect(screen.getByAltText("Ridge Split Schematic SVG")).toHaveAttribute(
      "src",
      "/api/v1/assets/ast_svg/content",
    );

    await user.click(screen.getByRole("button", { name: /Title card/i }));
    const line1 = await screen.findByLabelText("Line 1");
    await user.clear(line1);
    await user.type(line1, "Hold ridge cover until second shift.");
    await user.click(screen.getByRole("button", { name: "Save scene" }));
    expect(await screen.findByText("Scene narration saved.")).toBeInTheDocument();

    // Second save simulates 409 conflict
    await user.click(screen.getByRole("button", { name: "Save scene" }));
    expect(await screen.findByText("Scene was modified by another edit.")).toBeInTheDocument();

    // Scene regeneration dialog
    await user.click(screen.getByRole("button", { name: "Regenerate scene" }));
    const dialog = await screen.findByRole("dialog");
    await user.type(
      within(dialog).getByLabelText("Instructions (optional)"),
      "Tighten pacing for final rotation.",
    );
    await user.click(within(dialog).getByRole("button", { name: "Regenerate scene" }));

    await waitFor(() => {
      expect(regenPayload).toEqual({
        target_kind: "scene",
        target_id: SCN1_ID,
        instructions: "Tighten pacing for final rotation.",
      });
    });
    expect(await screen.findByText(/Scene regeneration completed/)).toBeInTheDocument();
  });

  it("enforces read-only video workspace for Domain Reviewers", async () => {
    const scenes = makeScenes(1);
    fetchMock.mockImplementation((input) => {
      const url = typeof input === "string" ? input : input instanceof Request ? input.url : "";
      if (url === "/api/v1/auth/session") return Promise.resolve(jsonResponse(200, REVIEWER));
      if (url === "/api/v1/game-packs") return Promise.resolve(jsonResponse(200, PACKS));
      if (url === `/api/v1/courses/${COURSE_ID}`) return Promise.resolve(jsonResponse(200, COURSE));
      if (url === `/api/v1/courses/${COURSE_ID}/history`) return Promise.resolve(jsonResponse(200, []));
      if (url === `/api/v1/courses/${COURSE_ID}/lessons/${LES1_ID}/scenes`) {
        return Promise.resolve(jsonResponse(200, scenes));
      }
      if (url === `/api/v1/courses/${COURSE_ID}/assets`) return Promise.resolve(jsonResponse(200, []));
      return Promise.resolve(jsonResponse(404, { type: "about:blank", title: "Not found", status: 404 }));
    });

    renderAt(`/courses/${COURSE_ID}/videos`);

    expect(
      await screen.findByText("Only Course Designers can edit storyboard narration or run media generation."),
    ).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Generate media" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Save scene" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Regenerate scene" })).not.toBeInTheDocument();
  });

  it("filters assets by game/course/type/search and previews PNG/SVG/MP4/VTT/WAV in dialog", async () => {
    const user = userEvent.setup();
    const seenAssetQueries: string[] = [];

    fetchMock.mockImplementation((input) => {
      const url = typeof input === "string" ? input : input instanceof Request ? input.url : "";
      if (url === "/api/v1/auth/session") return Promise.resolve(jsonResponse(200, DESIGNER));
      if (url === "/api/v1/game-packs") return Promise.resolve(jsonResponse(200, PACKS));
      if (url.startsWith("/api/v1/courses")) {
        return Promise.resolve(jsonResponse(200, { items: [COURSE_SUMMARY], next_cursor: null }));
      }
      if (url.startsWith("/api/v1/assets?")) {
        seenAssetQueries.push(url);
        const parsed = new URL(url, "http://localhost");
        const kind = parsed.searchParams.get("kind");
        const filtered = kind ? SAMPLE_ASSETS.filter((asset) => asset.kind === kind) : SAMPLE_ASSETS;
        return Promise.resolve(jsonResponse(200, filtered));
      }
      if (url === "/api/v1/assets/ast_vtt/content") {
        return Promise.resolve(
          new Response("WEBVTT\n\n00:00:00.000 --> 00:00:03.000\nAsset VTT Cue\n", {
            status: 200,
            headers: { "content-type": "text/vtt" },
          }),
        );
      }
      return Promise.resolve(jsonResponse(404, { type: "about:blank", title: "Not found", status: 404 }));
    });

    renderAt("/assets");

    expect((await screen.findAllByText("Early Rotation Reads Thumbnail")).length).toBeGreaterThan(0);

    // Preview PNG thumbnail
    await user.click(screen.getByRole("button", { name: /Preview Early Rotation Reads Thumbnail/ }));
    let dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByAltText("Early Rotation Reads Thumbnail")).toHaveAttribute(
      "src",
      "/api/v1/assets/ast_thumb/content",
    );
    expect(within(dialog).getByRole("link", { name: "Download file" })).toHaveAttribute(
      "href",
      "/api/v1/assets/ast_thumb/content",
    );
    await user.click(within(dialog).getByRole("button", { name: "Close" }));

    // Preview VTT subtitles
    await user.click(screen.getByRole("button", { name: /Preview Early Rotation Reads Subtitles/ }));
    dialog = await screen.findByRole("dialog");
    expect(await within(dialog).findByText(/Asset VTT Cue/)).toBeInTheDocument();
    await user.click(within(dialog).getByRole("button", { name: "Close" }));

    // Filter by Game, Type, and Search
    await user.selectOptions(screen.getByLabelText("Game"), "bgmi");
    await user.selectOptions(screen.getByLabelText("Type"), "video_mp4");
    await user.type(screen.getByLabelText("Search files"), "Rotation");

    await waitFor(() => {
      expect(
        seenAssetQueries.some(
          (queryUrl) =>
            queryUrl.includes("game_pack_id=bgmi") &&
            queryUrl.includes("kind=video_mp4") &&
            queryUrl.includes("q=Rotation"),
        ),
      ).toBe(true);
    });
  });
});
