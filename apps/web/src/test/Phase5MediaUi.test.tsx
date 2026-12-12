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

const SAMPLE_STYLES_CATALOG = {
  default_visual_style: "auto",
  default_export_profile: "hd_landscape",
  visual_styles: [
    {
      id: "editorial_clean",
      name: "Editorial Clean (ONEBE)",
      subject_family: "General & Professional Education",
      description: "Refined daylight editorial palette.",
      is_dark: false,
      transition_style: "dissolve",
      accent_primary: "#0D6A57",
      accent_secondary: "#D97706",
    },
    {
      id: "programming_studio",
      name: "Programming & Systems Studio",
      subject_family: "Programming & Software Engineering",
      description: "Dark IDE canvas with code panels.",
      is_dark: true,
      transition_style: "slide_left",
      accent_primary: "#38BDF8",
      accent_secondary: "#34D399",
    },
    {
      id: "gaming_tactical",
      name: "Tactical Esports HUD",
      subject_family: "Gaming & Competitive Strategy",
      description: "High-contrast tactical HUD grid.",
      is_dark: true,
      transition_style: "wipe_left",
      accent_primary: "#10B981",
      accent_secondary: "#F59E0B",
    },
  ],
  export_profiles: [
    {
      id: "hd_landscape",
      name: "Full HD 1080p (16:9)",
      description: "Standard 1920x1080 MP4.",
      width: 1920,
      height: 1080,
      aspect_ratio: "16:9",
      orientation: "landscape",
      fps: 30,
      video_codec: "libx264",
      audio_codec: "aac",
      audio_bitrate: "192k",
      tier: "standard",
    },
    {
      id: "portrait_short",
      name: "Portrait 1080x1920 (9:16)",
      description: "Vertical mobile-first layout.",
      width: 1080,
      height: 1920,
      aspect_ratio: "9:16",
      orientation: "portrait",
      fps: 30,
      video_codec: "libx264",
      audio_codec: "aac",
      audio_bitrate: "192k",
      tier: "standard",
    },
  ],
};

const SAMPLE_QUALITY_REPORT = {
  standard_version: "ONEBE-STD-VID-001@1.0.0",
  technical_status: "passed" as const,
  automated_checks: {
    video: { passed: true, issues: [] },
    audio: { passed: true, issues: [] },
    subtitles: { passed: true, issues: [] },
    visual_quality: { passed: true, issues: [] },
    educational_quality: { passed: true, issues: [] },
  },
  human_review: {
    status: "pending_human_review",
    automated_cannot_certify: true,
    note: "Automated validation checks technical integrity only. Human review is required.",
    checklist: [],
  },
};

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

  it("generates media, renders OpenAPI telemetry, recovers 409 scene edits, and handles regen errors/failures", async () => {
    const user = userEvent.setup();
    let scenes: StoryboardScene[] = [];
    let assets: MediaAsset[] = [];
    let saveCalls = 0;
    let regenCalls = 0;
    const regenPayloads: unknown[] = [];

    fetchMock.mockImplementation((input, init) => {
      const url = typeof input === "string" ? input : input instanceof Request ? input.url : "";
      const method = init?.method ?? "GET";

      if (url === "/api/v1/auth/session") return Promise.resolve(jsonResponse(200, DESIGNER));
      if (url === "/api/v1/game-packs") return Promise.resolve(jsonResponse(200, PACKS));
      if (url === "/api/v1/media/styles") {
        return Promise.resolve(jsonResponse(200, SAMPLE_STYLES_CATALOG));
      }
      if (url === "/api/v1/media/voices") {
        return Promise.resolve(
          jsonResponse(200, {
            provider: "kokoro",
            default_voice: "bf_emma",
            ready: true,
            voices: [
              {
                id: "bf_emma",
                label: "Emma (British / Neutral)",
                accent: "en-gb",
                gender: "female",
                description: "Clear instructor voice.",
              },
              {
                id: "hf_alpha",
                label: "Ananya (South Asian English)",
                accent: "en-in",
                gender: "female",
                description: "South Asian female timbre.",
              },
            ],
          }),
        );
      }
      if (url === `/api/v1/courses/${COURSE_ID}/media/preview-narration` && (init?.method ?? "GET") === "POST") {
        return Promise.resolve(
          new Response(new Uint8Array([0x52, 0x49, 0x46, 0x46]), {
            status: 200,
            headers: {
              "content-type": "audio/wav",
              "x-onebe-audio-duration": "2.400",
              "x-onebe-tts-provider": "kokoro",
              "x-onebe-voice": "hf_alpha",
            },
          }),
        );
      }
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
            lexicon_terms_applied: ["erangel", "pochinki"],
            tts_provider: "fake",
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
        const parsed = JSON.parse(typeof init?.body === "string" ? init.body : "{}") as {
          base_version: number;
          narration: StoryboardScene["narration"];
        };
        if (saveCalls === 2 && parsed.base_version === 2) {
          // Simulate concurrent server edit advancing version to 3
          const firstScene = scenes[0];
          if (firstScene) {
            scenes = [{ ...firstScene, meta: { ...firstScene.meta, version: 3 } }, ...scenes.slice(1)];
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
        const firstScene = scenes[0];
        if (firstScene) {
          scenes = [
            {
              ...firstScene,
              narration: parsed.narration,
              meta: { ...firstScene.meta, version: parsed.base_version + 1, edited_by_human: true },
            },
            ...scenes.slice(1),
          ];
          return Promise.resolve(jsonResponse(200, scenes[0]));
        }
      }
      if (url === `/api/v1/courses/${COURSE_ID}/regenerations` && method === "POST") {
        regenCalls += 1;
        regenPayloads.push(JSON.parse(typeof init?.body === "string" ? init.body : "{}"));
        if (regenCalls === 1) {
          return Promise.resolve(
            jsonResponse(400, {
              type: "about:blank",
              title: "Validation failed",
              status: 400,
              detail: "Instructions cannot be empty noise.",
            }),
          );
        }
        if (regenCalls === 2) {
          const failedRun: Run = {
            id: "run_01JF0000000000000000000098",
            course_id: COURSE_ID,
            kind: "regeneration",
            status: "failed",
            created_at: "2026-12-11T12:09:00Z",
            steps: [
              {
                key: "media",
                agent: "media_production",
                status: "failed",
                attempts: 1,
                error: "Scene output failed schema check.",
              },
            ],
          };
          return Promise.resolve(jsonResponse(202, failedRun));
        }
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
    // Single primary Generate media button when 0 scenes exist
    const generateButtons = screen.getAllByRole("button", { name: "Generate media" });
    expect(generateButtons).toHaveLength(1);
    const firstGenerateButton = generateButtons[0];
    if (!firstGenerateButton) throw new Error("Missing Generate media button");
    await user.click(firstGenerateButton);

    expect(await screen.findByText("Media produced locally")).toBeInTheDocument();
    expect(screen.getByText("0 s ($0.00)")).toBeInTheDocument();
    expect(screen.getByText("fake")).toBeInTheDocument();
    expect(screen.getByText("2 (erangel, pochinki)")).toBeInTheDocument();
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

    // Second save triggers 409 conflict; Keep mine & save resolves against latest version (3 -> 4)
    await user.click(screen.getByRole("button", { name: "Save scene" }));
    expect(await screen.findByText("Scene was modified by another edit.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Keep mine & save/i }));
    expect(await screen.findByText("Scene narration saved.")).toBeInTheDocument();

    // Regenerate scene: first request shows 400 error INSIDE dialog, second returns 202 status=failed, third succeeds
    await user.click(screen.getByRole("button", { name: "Regenerate scene" }));
    let dialog = await screen.findByRole("dialog");
    await user.type(
      within(dialog).getByLabelText("Instructions (optional)"),
      "Tighten pacing for final rotation.",
    );
    await user.click(within(dialog).getByRole("button", { name: "Regenerate scene" }));
    expect(await within(dialog).findByText("Instructions cannot be empty noise.")).toBeInTheDocument();

    await user.click(within(dialog).getByRole("button", { name: "Regenerate scene" }));
    expect(await screen.findByText(/Scene regeneration failed: Scene output failed schema check\./)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Regenerate scene" }));
    dialog = await screen.findByRole("dialog");
    await user.click(within(dialog).getByRole("button", { name: "Regenerate scene" }));

    await waitFor(() => {
      expect(regenPayloads[2]).toEqual({
        target_kind: "scene",
        target_id: SCN1_ID,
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

  it("filters assets by game/course/type/search, clears filters, and previews PNG/SVG/MP4/VTT/WAV with track", async () => {
    const user = userEvent.setup();
    const seenAssetQueries: string[] = [];

    fetchMock.mockImplementation((input) => {
      const url = typeof input === "string" ? input : input instanceof Request ? input.url : "";
      if (url === "/api/v1/auth/session") return Promise.resolve(jsonResponse(200, DESIGNER));
      if (url === "/api/v1/game-packs") return Promise.resolve(jsonResponse(200, PACKS));
      if (url.startsWith("/api/v1/courses?") && !url.includes("/assets")) {
        return Promise.resolve(jsonResponse(200, { items: [COURSE_SUMMARY], next_cursor: null }));
      }
      if (url.startsWith(`/api/v1/courses/${COURSE_ID}/assets`)) {
        return Promise.resolve(
          jsonResponse(
            200,
            SAMPLE_ASSETS.filter((item) => item.kind === "subtitles_vtt"),
          ),
        );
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

    // Preview PNG thumbnail + verify .png download filename
    await user.click(screen.getByRole("button", { name: /Preview Early Rotation Reads Thumbnail/ }));
    let dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByAltText("Early Rotation Reads Thumbnail")).toHaveAttribute(
      "src",
      "/api/v1/assets/ast_thumb/content",
    );
    expect(within(dialog).getByRole("link", { name: "Download file" })).toHaveAttribute(
      "download",
      "early-rotation-reads-thumbnail.png",
    );
    await user.click(within(dialog).getByRole("button", { name: "Close" }));

    // Preview SVG diagram
    await user.click(screen.getByRole("button", { name: /Preview Ridge Split Schematic SVG/ }));
    dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByAltText("Ridge Split Schematic SVG")).toHaveAttribute(
      "src",
      "/api/v1/assets/ast_svg/content",
    );
    await user.click(within(dialog).getByRole("button", { name: "Close" }));

    // Preview VTT subtitles
    await user.click(screen.getByRole("button", { name: /Preview Early Rotation Reads Subtitles/ }));
    dialog = await screen.findByRole("dialog");
    expect(await within(dialog).findByText(/Asset VTT Cue/)).toBeInTheDocument();
    await user.click(within(dialog).getByRole("button", { name: "Close" }));

    // Preview WAV audio with matching VTT track
    await user.click(screen.getByRole("button", { name: /Preview Early Rotation Reads Voiceover/ }));
    dialog = await screen.findByRole("dialog");
    const audioEl = dialog.querySelector("audio");
    expect(audioEl?.getAttribute("src")).toBe("/api/v1/assets/ast_wav/content");
    expect(audioEl?.querySelector("track")?.getAttribute("src")).toBe("/api/v1/assets/ast_vtt/content");
    await user.click(within(dialog).getByRole("button", { name: "Close" }));

    // Filter by Game, Course, Type=video_mp4 (drops VTT from table, triggers course-asset VTT fallback!), and Search
    await user.selectOptions(screen.getByLabelText("Game"), "bgmi");
    await user.selectOptions(screen.getByLabelText("Course"), COURSE_ID);
    await user.selectOptions(screen.getByLabelText("Type"), "video_mp4");
    await user.type(screen.getByLabelText("Search files"), "Rotation");

    await waitFor(() => {
      expect(
        seenAssetQueries.some(
          (queryUrl) =>
            queryUrl.includes("game_pack_id=bgmi") &&
            queryUrl.includes(`course_id=${COURSE_ID}`) &&
            queryUrl.includes("kind=video_mp4") &&
            queryUrl.includes("q=Rotation"),
        ),
      ).toBe(true);
    });

    // Open MP4 video preview while filtered to video_mp4 and verify matching VTT <track> attaches via fallback
    await user.click(screen.getByRole("button", { name: /Preview Early Rotation Reads Video/ }));
    dialog = await screen.findByRole("dialog");
    const videoEl = dialog.querySelector("video");
    expect(videoEl?.getAttribute("src")).toBe("/api/v1/assets/ast_video/content");
    await waitFor(() => {
      expect(videoEl?.querySelector("track")?.getAttribute("src")).toBe("/api/v1/assets/ast_vtt/content");
    });
    await user.click(within(dialog).getByRole("button", { name: "Close" }));

    // Clear filters
    await user.click(screen.getByRole("button", { name: "Clear filters" }));
    await waitFor(() => {
      expect(screen.getByLabelText("Game")).toHaveValue("");
      expect(screen.getByLabelText("Course")).toHaveValue("");
      expect(screen.getByLabelText("Type")).toHaveValue("");
      expect(screen.getByLabelText("Search files")).toHaveValue("");
    });
  });

  it("exposes functional voiceover, background music ducking, narration preview, and error states", async () => {
    const user = userEvent.setup();
    const createObjectUrlSpy = vi.spyOn(URL, "createObjectURL").mockReturnValue("blob:preview-wav");
    const revokeObjectUrlSpy = vi.spyOn(URL, "revokeObjectURL").mockImplementation(() => undefined);

    const produceBodies: Record<string, unknown>[] = [];
    let previewShouldFail = false;

    fetchMock.mockImplementation((input, init) => {
      const url = typeof input === "string" ? input : input instanceof Request ? input.url : "";
      const method = init?.method ?? "GET";

      if (url === "/api/v1/auth/session") return Promise.resolve(jsonResponse(200, DESIGNER));
      if (url === "/api/v1/game-packs") return Promise.resolve(jsonResponse(200, PACKS));
      if (url === `/api/v1/courses/${COURSE_ID}`) return Promise.resolve(jsonResponse(200, COURSE));
      if (url === `/api/v1/courses/${COURSE_ID}/history`) return Promise.resolve(jsonResponse(200, []));
      if (url === `/api/v1/courses/${COURSE_ID}/lessons/${LES1_ID}/scenes`) {
        return Promise.resolve(jsonResponse(200, makeScenes(1)));
      }
      if (url === `/api/v1/courses/${COURSE_ID}/assets`) {
        return Promise.resolve(jsonResponse(200, []));
      }
      if (url === "/api/v1/media/styles") {
        return Promise.resolve(jsonResponse(200, SAMPLE_STYLES_CATALOG));
      }
      if (url === "/api/v1/media/voices") {
        return Promise.resolve(
          jsonResponse(200, {
            provider: "kokoro",
            default_voice: "bf_emma",
            ready: true,
            voices: [
              {
                id: "bf_emma",
                label: "Emma (British / Neutral)",
                accent: "en-gb",
                gender: "female",
                description: "Clear instructor voice.",
              },
              {
                id: "hf_alpha",
                label: "Ananya (South Asian English)",
                accent: "en-in",
                gender: "female",
                description: "South Asian female timbre.",
              },
            ],
          }),
        );
      }
      if (url === `/api/v1/courses/${COURSE_ID}/media/preview-narration` && (init?.method ?? "GET") === "POST") {
        if (previewShouldFail) {
          return Promise.resolve(
            jsonResponse(503, {
              type: "about:blank",
              title: "Service Unavailable",
              status: 503,
              detail: "Kokoro-82M weights unavailable",
            }),
          );
        }
        return Promise.resolve(
          new Response(new Uint8Array([0x52, 0x49, 0x46, 0x46]), {
            status: 200,
            headers: {
              "content-type": "audio/wav",
              "x-onebe-audio-duration": "3.200",
              "x-onebe-tts-provider": "kokoro",
              "x-onebe-voice": "hf_alpha",
            },
          }),
        );
      }
      if (url === `/api/v1/courses/${COURSE_ID}/media` && method === "POST") {
        produceBodies.push(JSON.parse(typeof init?.body === "string" ? init.body : "{}") as Record<string, unknown>);
        return Promise.resolve(
          jsonResponse(200, {
            course_id: COURSE_ID,
            scenes_count: 2,
            assets: SAMPLE_ASSETS,
            telemetry: {
              tokens: 0,
              gpu_seconds: 0,
              render_seconds: 2.1,
              reused_scene_count: 0,
              rendered_scene_count: 2,
              lexicon_terms_applied: ["BGMI"],
              tts_provider: "kokoro",
              voice: "hf_alpha",
              speed: 1.0,
              narration_enabled: true,
              music_enabled: true,
              ducking_applied: true,
              visual_style: "gaming_tactical",
              visual_style_auto_detected: false,
              export_profile: "portrait_short",
              resolution: "1080x1920",
              quality_report: SAMPLE_QUALITY_REPORT,
            },
          }),
        );
      }
      return Promise.resolve(jsonResponse(404, { type: "about:blank", title: "Not found", status: 404 }));
    });

    try {
      renderAt(`/courses/${COURSE_ID}/lessons/${LES1_ID}/video`);

      const voiceSelect = await screen.findByLabelText("Approved voice");
      await waitFor(() => {
        expect(voiceSelect).toHaveValue("bf_emma");
      });
      await user.selectOptions(voiceSelect, "hf_alpha");
      expect(voiceSelect).toHaveValue("hf_alpha");

      const musicCheckbox = screen.getByLabelText("Enable background music");
      expect(screen.getByLabelText("Background music volume")).toBeDisabled();
      await user.click(musicCheckbox);
      expect(screen.getByLabelText("Background music volume")).toBeEnabled();

      // Visual style & export profile controls load from backend catalog
      const styleSelect = await screen.findByLabelText("Visual style");
      await waitFor(() => {
        expect(styleSelect).toHaveValue("auto");
      });
      await user.selectOptions(styleSelect, "gaming_tactical");
      expect(styleSelect).toHaveValue("gaming_tactical");

      const profileSelect = screen.getByLabelText("Export profile");
      await user.selectOptions(profileSelect, "portrait_short");
      expect(profileSelect).toHaveValue("portrait_short");

      // Preview narration succeeds and mounts audio element
      await user.click(screen.getByRole("button", { name: "Preview narration" }));
      const previewAudio = await screen.findByLabelText("Narration voice preview");
      expect(previewAudio).toHaveAttribute("src", "blob:preview-wav");
      expect(screen.getByText(/kokoro · hf_alpha · 3\.2 s/)).toBeInTheDocument();

      // Preview failure renders clear error alert
      previewShouldFail = true;
      await user.click(screen.getByRole("button", { name: "Preview narration" }));
      expect(await screen.findByText("Narration preview failed")).toBeInTheDocument();
      expect(screen.getByText("Kokoro-82M weights unavailable")).toBeInTheDocument();

      // Generate media forwards exact audio mix + visual style + export profile payload to backend
      await user.click(screen.getByRole("button", { name: "Generate media" }));
      await screen.findByText("Media produced locally");
      expect(produceBodies).toHaveLength(1);
      expect(produceBodies[0]).toMatchObject({
        lesson_id: LES1_ID,
        narration_enabled: true,
        voice: "hf_alpha",
        music_enabled: true,
        visual_style: "gaming_tactical",
        export_profile: "portrait_short",
      });
      expect(screen.getByText("Enabled (auto-ducked)")).toBeInTheDocument();
      expect(screen.getByLabelText("Video quality report")).toBeInTheDocument();
      expect(screen.getByText("Technical QA: Passed")).toBeInTheDocument();
      expect(screen.getByText("Human review: Pending")).toBeInTheDocument();
    } finally {
      createObjectUrlSpy.mockRestore();
      revokeObjectUrlSpy.mockRestore();
    }
  });
});
