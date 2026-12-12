import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router";

import {
  api,
  ApiError,
  assetDownloadFilename,
  type LessonOutline,
  type MediaAsset,
  type MediaProductionResponse,
  type MediaTelemetry,
  type SceneVisual,
  type StoryboardScene,
  type User,
  type VideoQualityReport,
} from "../api";
import { Alert } from "../components/Alert/Alert";
import { BoardSchematic } from "../components/BoardSchematic/BoardSchematic";
import { Button } from "../components/Button/Button";
import { buttonClassName } from "../components/Button/buttonClassName";
import { LinkButton } from "../components/Button/LinkButton";
import { Checkbox } from "../components/Choice/Checkbox";
import { Dialog } from "../components/Dialog/Dialog";
import { EmptyState } from "../components/EmptyState/EmptyState";
import { Select } from "../components/Field/Select";
import { TextArea } from "../components/Field/TextArea";
import { TextField } from "../components/Field/TextField";
import { icons } from "../components/icons";
import { Icon } from "../components/internal/Icon";
import { KeyValueList } from "../components/KeyValueList/KeyValueList";
import { PageHeader } from "../components/PageHeader/PageHeader";
import { Panel } from "../components/Panel/Panel";
import { Skeleton } from "../components/Skeleton/Skeleton";
import { LoadError, Loading, ReadOnlyBanner } from "../screens/shared/parts";
import { LIMITS } from "../screens/types";
import "../screens/screens.css";
import "../screens/S10VideoWorkspace/S10VideoWorkspace.css";
import "./Phase5MediaPages.css";
import { emptyCoursePlaceholder, useCourseBase } from "./courseHelpers";
import { extractProblemMessage, isCourseEditable } from "./errorHelpers";
import { ShellLayout } from "./ShellLayout";

const EMPTY_WEBVTT_DATA_URI = "data:text/vtt;charset=utf-8,WEBVTT%0A";

const SCENE_KIND_LABELS: Record<SceneVisual["kind"], string> = {
  title_card: "Title card",
  bullet_points: "Key points",
  tactical_map: "Tactical map",
  diagram: "Diagram",
  chart: "Chart",
  comparison: "Do and avoid",
  callout: "Key point",
};

interface EditableSegment {
  id: string;
  text: string;
  pause_after_ms: number;
}

function formatClock(totalSeconds: number): string {
  const safe = Math.max(0, Math.round(totalSeconds));
  const m = Math.floor(safe / 60);
  const s = safe % 60;
  return `${String(m)}:${String(s).padStart(2, "0")}`;
}

function estimateSceneSeconds(scene: StoryboardScene): number {
  const words = scene.narration.segments.reduce(
    (sum, seg) => sum + seg.text.trim().split(/\s+/).filter(Boolean).length,
    0,
  );
  const pausesSec = scene.narration.segments.reduce((sum, seg) => sum + (seg.pause_after_ms ?? 0) / 1000, 0);
  const speechSec = Math.max(words / 2.4, 2);
  return Math.max(scene.target_seconds ?? 0, Math.round(speechSec + pausesSec));
}

function isValidQualitySection(val: unknown): boolean {
  if (typeof val !== "object" || val === null || Array.isArray(val)) return false;
  const r = val as Record<string, unknown>;
  return typeof r.passed === "boolean" && Array.isArray(r.issues);
}

function isValidVideoQualityReport(val: unknown): val is VideoQualityReport {
  if (typeof val !== "object" || val === null || Array.isArray(val)) return false;
  const rec = val as Record<string, unknown>;
  if (typeof rec.standard_version !== "string") return false;
  if (rec.technical_status !== "passed" && rec.technical_status !== "failed") return false;
  const checks = rec.automated_checks;
  if (typeof checks !== "object" || checks === null || Array.isArray(checks)) return false;
  const c = checks as Record<string, unknown>;
  if (
    !isValidQualitySection(c.video) ||
    !isValidQualitySection(c.audio) ||
    !isValidQualitySection(c.subtitles) ||
    !isValidQualitySection(c.visual_quality) ||
    !isValidQualitySection(c.educational_quality)
  ) {
    return false;
  }
  const hr = rec.human_review;
  if (typeof hr !== "object" || hr === null || Array.isArray(hr)) return false;
  const hRec = hr as Record<string, unknown>;
  return typeof hRec.status === "string" && typeof hRec.note === "string" && Array.isArray(hRec.checklist);
}

function parseTelemetryJson(raw: string): Partial<MediaTelemetry> {
  const parsed: unknown = JSON.parse(raw);
  if (typeof parsed !== "object" || parsed === null || Array.isArray(parsed)) {
    throw new Error("Telemetry payload must be a JSON object.");
  }
  const rec = parsed as Record<string, unknown>;
  const provider = rec.tts_provider;
  const ttsProvider =
    provider === "fake" || provider === "kokoro" || provider === "piper" ? provider : undefined;
  const lexiconTerms = Array.isArray(rec.lexicon_terms_applied)
    ? rec.lexicon_terms_applied.filter((item): item is string => typeof item === "string")
    : undefined;
  return {
    ...(typeof rec.tokens === "number" ? { tokens: rec.tokens } : {}),
    ...(typeof rec.gpu_seconds === "number" ? { gpu_seconds: rec.gpu_seconds } : {}),
    ...(typeof rec.render_seconds === "number" ? { render_seconds: rec.render_seconds } : {}),
    ...(typeof rec.reused_scene_count === "number"
      ? { reused_scene_count: rec.reused_scene_count }
      : {}),
    ...(typeof rec.rendered_scene_count === "number"
      ? { rendered_scene_count: rec.rendered_scene_count }
      : {}),
    ...(lexiconTerms ? { lexicon_terms_applied: lexiconTerms } : {}),
    ...(ttsProvider ? { tts_provider: ttsProvider } : {}),
    ...(typeof rec.voice === "string" ? { voice: rec.voice } : {}),
    ...(typeof rec.speed === "number" ? { speed: rec.speed } : {}),
    ...(typeof rec.narration_enabled === "boolean"
      ? { narration_enabled: rec.narration_enabled }
      : {}),
    ...(typeof rec.music_enabled === "boolean" ? { music_enabled: rec.music_enabled } : {}),
    ...(typeof rec.ducking_applied === "boolean" ? { ducking_applied: rec.ducking_applied } : {}),
    ...(typeof rec.visual_style === "string" ? { visual_style: rec.visual_style } : {}),
    ...(typeof rec.visual_style_auto_detected === "boolean"
      ? { visual_style_auto_detected: rec.visual_style_auto_detected }
      : {}),
    ...(typeof rec.export_profile === "string" ? { export_profile: rec.export_profile } : {}),
    ...(typeof rec.resolution === "string" ? { resolution: rec.resolution } : {}),
    ...(isValidVideoQualityReport(rec.quality_report)
      ? { quality_report: rec.quality_report }
      : {}),
  };
}

function SceneVisualPreview({ visual }: { visual: SceneVisual }) {
  switch (visual.kind) {
    case "tactical_map":
      return (
        <BoardSchematic
          map={visual}
          description={
            visual.title
              ? `Tactical schematic for ${visual.title} showing original board zones, routes, and position markers.`
              : "Original tactical board schematic drawn from the scene visual spec."
          }
        />
      );
    case "title_card":
      return (
        <div className="video-card video-card--title" role="img" aria-label={`Title card: ${visual.title}`}>
          <p className="video-card__title">{visual.title}</p>
          {visual.subtitle && <p className="screen-muted">{visual.subtitle}</p>}
        </div>
      );
    case "bullet_points":
      return (
        <div
          className="video-card"
          role="img"
          aria-label={`${visual.heading}: ${visual.items.map((item) => item.text).join(", ")}`}
        >
          <p className="video-card__title">{visual.heading}</p>
          <ul className="screen-list">
            {visual.items.map((item) => (
              <li key={item.id}>{item.text}</li>
            ))}
          </ul>
        </div>
      );
    case "comparison":
      return (
        <div
          className="video-card video-card--split"
          role="img"
          aria-label={`${visual.left.heading} compared with ${visual.right.heading}`}
        >
          {[visual.left, visual.right].map((column) => (
            <div key={column.id} className="screen-stack screen-stack--tight">
              <p className="screen-strong">
                {column.tone === "dont" ? "Avoid: " : column.tone === "do" ? "Do: " : ""}
                {column.heading}
              </p>
              <ul className="screen-list">
                {column.points.map((point, idx) => (
                  <li key={`${column.id}-${String(idx)}`}>{point}</li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      );
    case "callout":
      return (
        <div className="video-card video-card--callout" role="img" aria-label={`Key point: ${visual.text}`}>
          <p className="video-card__title">{visual.text}</p>
        </div>
      );
    case "diagram":
      return (
        <div
          className="video-card"
          role="img"
          aria-label={`${visual.title ?? "Diagram"} (${String(visual.nodes.length)} nodes)`}
        >
          <p className="video-card__title">{visual.title ?? "Flow diagram"}</p>
          <ul className="screen-list">
            {visual.nodes.map((node) => (
              <li key={node.id}>{node.label}</li>
            ))}
          </ul>
        </div>
      );
    case "chart":
      return (
        <div className="video-card" role="img" aria-label={`Chart: ${visual.title}`}>
          <p className="video-card__title">{visual.title}</p>
          <p className="screen-small screen-muted">
            {visual.series.map((series) => `${series.name} (${series.values.map(String).join(", ")})`).join(" | ")}
          </p>
        </div>
      );
  }
}

function SceneNarrationEditor({
  courseId,
  lessonId,
  scene,
  canEdit,
  sceneStatus,
  onSceneStatusChange,
}: {
  courseId: string;
  lessonId: string;
  scene: StoryboardScene;
  canEdit: boolean;
  sceneStatus: { tone: "success" | "danger" | "warning"; message: string; isConflict?: boolean } | null;
  onSceneStatusChange: (
    status: { tone: "success" | "danger" | "warning"; message: string; isConflict?: boolean } | null,
  ) => void;
}) {
  const queryClient = useQueryClient();
  const [draftSegments, setDraftSegments] = useState<EditableSegment[]>(() =>
    scene.narration.segments.map((seg) => ({
      id: seg.id,
      text: seg.text,
      pause_after_ms: seg.pause_after_ms ?? 0,
    })),
  );

  const buildPayload = (baseVersion: number) => ({
    base_version: baseVersion,
    ...(scene.purpose !== undefined ? { purpose: scene.purpose } : {}),
    ...(scene.target_seconds !== undefined ? { target_seconds: scene.target_seconds } : {}),
    narration: {
      segments: draftSegments.map((seg) => ({
        id: seg.id,
        text: seg.text,
        ...(seg.pause_after_ms > 0 ? { pause_after_ms: seg.pause_after_ms } : {}),
      })),
    },
    visual: scene.visual,
    beats: scene.beats,
  });

  const saveSceneMutation = useMutation({
    mutationFn: (overrideVersion?: number) =>
      api.updateScene(courseId, scene.id, buildPayload(overrideVersion ?? scene.meta.version)),
    onSuccess: () => {
      onSceneStatusChange({ tone: "success", message: "Scene narration saved." });
      void queryClient.invalidateQueries({ queryKey: ["lesson-scenes", courseId, lessonId] });
      void queryClient.invalidateQueries({ queryKey: ["course-assets", courseId] });
      void queryClient.invalidateQueries({ queryKey: ["course-qa", courseId] });
    },
    onError: (error) => {
      const isConflict = error instanceof ApiError && error.status === 409;
      onSceneStatusChange({
        tone: isConflict ? "warning" : "danger",
        isConflict,
        message: extractProblemMessage(error, "Could not save scene edits."),
      });
    },
  });

  const overwriteMutation = useMutation({
    mutationFn: async () => {
      const latestScenes = await api.listLessonScenes(courseId, lessonId);
      const latest = latestScenes.find((item) => item.id === scene.id);
      if (!latest) throw new Error("Scene no longer exists.");
      return api.updateScene(courseId, scene.id, buildPayload(latest.meta.version));
    },
    onSuccess: () => {
      onSceneStatusChange({ tone: "success", message: "Scene narration saved." });
      void queryClient.invalidateQueries({ queryKey: ["lesson-scenes", courseId, lessonId] });
      void queryClient.invalidateQueries({ queryKey: ["course-assets", courseId] });
      void queryClient.invalidateQueries({ queryKey: ["course-qa", courseId] });
    },
    onError: (error) => {
      onSceneStatusChange({
        tone: "danger",
        message: extractProblemMessage(error, "Could not overwrite scene edits."),
      });
    },
  });

  const busy = saveSceneMutation.isPending || overwriteMutation.isPending;

  return (
    <div className="video-narration">
      <div className="video-narration__head">
        <h3 className="screen-subhead">Narration</h3>
        <span className="video-timing">
          <Icon icon={icons.narration} size="sm" />
          {formatClock(estimateSceneSeconds(scene))}
          {scene.target_seconds ? ` / target ${formatClock(scene.target_seconds)}` : ""}
        </span>
      </div>

      {sceneStatus && (
        <Alert
          tone={sceneStatus.tone}
          announce
          action={
            sceneStatus.isConflict ? (
              <span className="screen-actions">
                <Button
                  variant="secondary"
                  disabled={busy}
                  onClick={() => {
                    onSceneStatusChange(null);
                    void queryClient.invalidateQueries({ queryKey: ["lesson-scenes", courseId, lessonId] });
                  }}
                >
                  Reload latest
                </Button>
                <Button
                  variant="primary"
                  disabled={busy}
                  onClick={() => {
                    overwriteMutation.mutate();
                  }}
                >
                  Keep mine &amp; save
                </Button>
              </span>
            ) : undefined
          }
        >
          {sceneStatus.message}
        </Alert>
      )}

      {canEdit ? (
        <div className="screen-stack">
          {draftSegments.map((segment, index) => (
            <div key={segment.id} className="p5-segment-card">
              <div className="p5-segment-card__grid">
                <TextArea
                  label={`Line ${String(index + 1)}`}
                  rows={2}
                  maxLength={LIMITS.narrationSegment}
                  value={segment.text}
                  onChange={(event) => {
                    const value = event.target.value;
                    setDraftSegments((prev) =>
                      prev.map((item) => (item.id === segment.id ? { ...item, text: value } : item)),
                    );
                  }}
                />
                <TextField
                  label={`Pause ${String(index + 1)} (ms)`}
                  type="number"
                  min={0}
                  max={3000}
                  step={50}
                  value={String(segment.pause_after_ms)}
                  onChange={(event) => {
                    const parsed = Number.parseInt(event.target.value || "0", 10);
                    const safe = Number.isNaN(parsed) ? 0 : Math.min(3000, Math.max(0, parsed));
                    setDraftSegments((prev) =>
                      prev.map((item) =>
                        item.id === segment.id ? { ...item, pause_after_ms: safe } : item,
                      ),
                    );
                  }}
                />
              </div>
            </div>
          ))}
          <div className="screen-actions">
            <Button
              variant="primary"
              disabled={busy}
              onClick={() => {
                saveSceneMutation.mutate(undefined);
              }}
            >
              {busy ? "Saving scene…" : "Save scene"}
            </Button>
          </div>
        </div>
      ) : (
        <ol className="screen-list">
          {scene.narration.segments.map((segment) => (
            <li key={segment.id}>
              {segment.text}
              {segment.pause_after_ms ? ` (pause ${String(segment.pause_after_ms)} ms)` : ""}
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}

function VideoWorkspaceInner({
  courseId,
  paramLessonId,
  user,
}: {
  courseId: string;
  paramLessonId?: string;
  user: User;
}) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { courseQuery, activeRun } = useCourseBase(courseId);

  const course = courseQuery.data ?? emptyCoursePlaceholder(courseId);
  const courseTitle = course.frame?.title ?? course.input.topic;
  const designer = user.roles.includes("designer");
  const canEdit =
    designer &&
    isCourseEditable(courseQuery.data?.status) &&
    courseQuery.data?.status !== "failed";

  const lessons = useMemo<(LessonOutline & { number: string })[]>(() => {
    if (!courseQuery.data?.modules) return [];
    return courseQuery.data.modules.flatMap((mod) =>
      mod.lessons.map((lesson) => ({
        ...lesson,
        number: `${String(mod.order)}.${String(lesson.order)}`,
      })),
    );
  }, [courseQuery.data]);

  const resolvedLessonId = paramLessonId || lessons[0]?.id || "";
  const activeLesson = lessons.find((lesson) => lesson.id === resolvedLessonId) ?? lessons[0];

  const scenesQuery = useQuery({
    queryKey: ["lesson-scenes", courseId, resolvedLessonId],
    queryFn: () => api.listLessonScenes(courseId, resolvedLessonId),
    enabled: Boolean(courseId && resolvedLessonId),
  });

  const courseAssetsQuery = useQuery({
    queryKey: ["course-assets", courseId],
    queryFn: () => api.listCourseAssets(courseId),
    enabled: Boolean(courseId),
  });

  const voicesQuery = useQuery({
    queryKey: ["media-voices"],
    queryFn: () => api.listMediaVoices(),
  });

  const stylesQuery = useQuery({
    queryKey: ["media-styles"],
    queryFn: () => api.listMediaStyles(),
  });

  const [selectedSceneId, setSelectedSceneId] = useState("");
  const [narrationEnabled, setNarrationEnabled] = useState(true);
  const [selectedVoice, setSelectedVoice] = useState("");
  const [narrationSpeed, setNarrationSpeed] = useState(1.0);
  const [narrationVolume, setNarrationVolume] = useState(1.0);
  const [musicEnabled, setMusicEnabled] = useState(false);
  const [musicVolume, setMusicVolume] = useState(0.18);
  const [selectedVisualStyle, setSelectedVisualStyle] = useState("auto");
  const [selectedExportProfile, setSelectedExportProfile] = useState("hd_landscape");
  const [failedPreviewSrc, setFailedPreviewSrc] = useState<string | null>(null);
  const [previewAudio, setPreviewAudio] = useState<{
    url: string;
    durationSeconds: number;
    provider: string;
    voice: string;
  } | null>(null);

  const mountedRef = useRef(true);
  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  useEffect(() => {
    const url = previewAudio?.url;
    return () => {
      if (url) {
        URL.revokeObjectURL(url);
      }
    };
  }, [previewAudio?.url]);

  const effectiveVoice =
    selectedVoice || voicesQuery.data?.default_voice || voicesQuery.data?.voices[0]?.id || "bf_emma";
  const selectedVoiceProfile = voicesQuery.data?.voices.find((v) => v.id === effectiveVoice);
  const [sceneStatus, setSceneStatus] = useState<{
    tone: "success" | "danger" | "warning";
    message: string;
    isConflict?: boolean;
  } | null>(null);
  const [regenOpen, setRegenOpen] = useState(false);
  const [regenInstructions, setRegenInstructions] = useState("");
  const [regenDialogError, setRegenDialogError] = useState<string | null>(null);
  const [regenBanner, setRegenBanner] = useState<{ tone: "success" | "danger"; message: string } | null>(null);
  const [lastProduction, setLastProduction] = useState<MediaProductionResponse | null>(null);

  const scenes = scenesQuery.data ?? [];
  const selectedScene = scenes.find((s) => s.id === selectedSceneId) ?? scenes[0];

  const allCourseAssets: MediaAsset[] = courseAssetsQuery.data ?? [];
  const lessonAssets = allCourseAssets.filter((asset) => asset.lesson_id === resolvedLessonId);
  const videoAsset = lessonAssets.find((asset) => asset.kind === "video_mp4");
  const vttAsset = lessonAssets.find((asset) => asset.kind === "subtitles_vtt");
  const wavAsset = lessonAssets.find((asset) => asset.kind === "audio_wav");
  const lessonThumbAsset = lessonAssets.find((asset) => asset.kind === "thumbnail_lesson");
  const telemetryAsset =
    lessonAssets.find((asset) => asset.kind === "telemetry_json") ??
    allCourseAssets.find((asset) => asset.kind === "telemetry_json" && !asset.lesson_id);
  const deckAsset = allCourseAssets.find((asset) => asset.kind === "slide_deck_pptx");
  const handoutAsset = allCourseAssets.find((asset) => asset.kind === "handout_pdf");
  const sceneDiagramAsset = selectedScene
    ? lessonAssets.find(
        (asset) =>
          asset.scene_id === selectedScene.id &&
          (asset.kind === "diagram_svg" || asset.kind === "diagram_png"),
      )
    : undefined;

  const vttTextQuery = useQuery({
    queryKey: ["asset-text", vttAsset?.id, vttAsset?.sha256],
    queryFn: () => (vttAsset ? api.fetchAssetText(vttAsset) : Promise.resolve("")),
    enabled: Boolean(vttAsset),
  });

  const telemetryTextQuery = useQuery({
    queryKey: ["asset-telemetry", telemetryAsset?.id, telemetryAsset?.sha256],
    queryFn: async () => {
      if (!telemetryAsset) return {};
      const raw = await api.fetchAssetText(telemetryAsset);
      return parseTelemetryJson(raw);
    },
    enabled: Boolean(telemetryAsset && !lastProduction),
  });

  const produceMediaMutation = useMutation({
    mutationFn: (reuseClips: boolean) =>
      api.produceMedia(courseId, {
        ...(resolvedLessonId ? { lesson_id: resolvedLessonId } : {}),
        reuse_clips: reuseClips,
        narration_enabled: narrationEnabled,
        voice: effectiveVoice,
        speed: narrationSpeed,
        narration_volume: narrationVolume,
        music_enabled: musicEnabled,
        music_volume: musicVolume,
        visual_style: selectedVisualStyle,
        export_profile: selectedExportProfile,
      }),
    onSuccess: (response) => {
      setLastProduction(response);
      setRegenBanner(null);
      void queryClient.invalidateQueries({ queryKey: ["lesson-scenes", courseId, resolvedLessonId] });
      void queryClient.invalidateQueries({ queryKey: ["course-assets", courseId] });
      void queryClient.invalidateQueries({ queryKey: ["assets"] });
      void queryClient.invalidateQueries({ queryKey: ["course-qa", courseId] });
    },
  });

  const previewNarrationMutation = useMutation({
    mutationFn: () =>
      api.previewNarration(courseId, {
        ...(resolvedLessonId ? { lesson_id: resolvedLessonId } : {}),
        ...(selectedScene ? { scene_id: selectedScene.id } : {}),
        voice: effectiveVoice,
        speed: narrationSpeed,
      }),
    onSuccess: (result) => {
      if (!mountedRef.current) return;
      const nextUrl = URL.createObjectURL(result.blob);
      setPreviewAudio({
        url: nextUrl,
        durationSeconds: result.durationSeconds,
        provider: result.provider,
        voice: result.voice,
      });
    },
  });

  const regenerateSceneMutation = useMutation({
    mutationFn: (sceneId: string) =>
      api.requestRegeneration(courseId, {
        target_kind: "scene",
        target_id: sceneId,
        ...(regenInstructions.trim() ? { instructions: regenInstructions.trim() } : {}),
      }),
    onSuccess: (run) => {
      setRegenOpen(false);
      setRegenInstructions("");
      setRegenDialogError(null);
      setLastProduction(null);
      if (run.status === "failed") {
        const failedStepError = run.steps.find((step) => step.status === "failed")?.error;
        setRegenBanner({
          tone: "danger",
          message: failedStepError
            ? `Scene regeneration failed: ${failedStepError}`
            : "Scene regeneration failed.",
        });
      } else {
        setRegenBanner({
          tone: "success",
          message: `Scene regeneration completed (${run.status}). Re-render media to assemble an updated MP4.`,
        });
      }
      void queryClient.invalidateQueries({ queryKey: ["lesson-scenes", courseId, resolvedLessonId] });
      void queryClient.invalidateQueries({ queryKey: ["course-runs", courseId] });
      void queryClient.invalidateQueries({ queryKey: ["course-assets", courseId] });
      void queryClient.invalidateQueries({ queryKey: ["assets"] });
      void queryClient.invalidateQueries({ queryKey: ["course-qa", courseId] });
    },
    onError: (error) => {
      setRegenDialogError(extractProblemMessage(error, "Could not regenerate scene."));
    },
  });

  const activeTelemetry: Partial<MediaTelemetry> | undefined =
    lastProduction?.telemetry ?? telemetryTextQuery.data;

  const selectedProfileMeta = stylesQuery.data?.export_profiles.find(
    (p) => p.id === selectedExportProfile,
  );
  const selectedProfileLabel = selectedProfileMeta?.name ?? "MP4";
  const effectivePreviewStyle = canEdit
    ? selectedVisualStyle
    : (activeTelemetry?.visual_style ?? "auto");
  const effectivePreviewProfile = canEdit
    ? selectedExportProfile
    : (activeTelemetry?.export_profile ?? "hd_landscape");

  const vttContentUrl = vttAsset ? api.resolveAssetContentUrl(vttAsset) : undefined;

  const header = (
    <PageHeader
      breadcrumb={[
        { label: "Courses", to: "/" },
        { label: courseTitle, to: `/courses/${courseId}` },
        { label: "Video workspace" },
      ]}
      title={activeLesson ? `Video workspace: ${activeLesson.number} ${activeLesson.title}` : "Video workspace"}
      meta="Storyboard scenes, voiceover, WebVTT subtitles, quality reports, and configurable MP4 export."
      actions={
        <div className="p5-toolbar-controls">
          {lessons.length > 0 && (
            <Select
              label="Lesson"
              value={resolvedLessonId}
              options={lessons.map((lesson) => ({
                value: lesson.id,
                label: `${lesson.number} ${lesson.title}`,
              }))}
              onChange={(event) => {
                setSelectedSceneId("");
                setSceneStatus(null);
                void navigate(`/courses/${courseId}/lessons/${event.target.value}/video`);
              }}
            />
          )}
          {resolvedLessonId && (
            <LinkButton
              to={`/courses/${courseId}/lessons/${resolvedLessonId}`}
              variant="secondary"
              icon={icons.lesson}
            >
              Lesson text
            </LinkButton>
          )}
          {canEdit && resolvedLessonId && scenes.length > 0 && (
            <Button
              variant="primary"
              icon={videoAsset ? icons.regenerate : icons.video}
              disabled={produceMediaMutation.isPending}
              onClick={() => {
                produceMediaMutation.mutate(true);
              }}
            >
              {produceMediaMutation.isPending
                ? "Rendering media…"
                : videoAsset
                  ? "Re-render video"
                  : "Generate media"}
            </Button>
          )}
          {canEdit && resolvedLessonId && videoAsset && (
            <Button
              variant="secondary"
              icon={icons.regenerate}
              disabled={produceMediaMutation.isPending}
              onClick={() => {
                produceMediaMutation.mutate(false);
              }}
            >
              Re-render all scenes
            </Button>
          )}
        </div>
      }
    />
  );

  if (courseQuery.isError) {
    return (
      <ShellLayout user={user} course={course} activeRun={activeRun}>
        <div className="screen">
          {header}
          <LoadError
            title="We couldn't load the course for this video workspace."
            parent={{ to: "/", label: "Back to courses" }}
            onRetry={() => {
              void courseQuery.refetch();
            }}
          />
        </div>
      </ShellLayout>
    );
  }

  if (courseQuery.isSuccess && !resolvedLessonId) {
    return (
      <ShellLayout user={user} course={courseQuery.data} activeRun={activeRun}>
        <div className="screen">
          {header}
          <div className="screen-empty">
            <EmptyState
              illustration="assets"
              title="Video workspace opens after lessons are generated"
              description="Generate the course curriculum and lesson scripts first, then return here to produce storyboard scenes, narration, subtitles, and MP4 video."
              action={
                <LinkButton to={`/courses/${courseId}`} variant="secondary" icon={icons.overview}>
                  Back to course overview
                </LinkButton>
              }
            />
          </div>
        </div>
      </ShellLayout>
    );
  }

  if (scenesQuery.isError) {
    return (
      <ShellLayout user={user} course={courseQuery.data} activeRun={activeRun}>
        <div className="screen">
          {header}
          <LoadError
            title="We couldn't load the storyboard scenes."
            parent={{ to: `/courses/${courseId}/lessons/${resolvedLessonId}`, label: "Back to lesson" }}
            onRetry={() => {
              void scenesQuery.refetch();
            }}
          />
        </div>
      </ShellLayout>
    );
  }

  return (
    <ShellLayout user={user} course={courseQuery.data} activeRun={activeRun}>
      <div className="screen">
        {header}

        {!canEdit && (
          <ReadOnlyBanner>
            {!designer
              ? "Only Course Designers can edit storyboard narration or run media generation."
              : "This course cannot be edited in its current status."}
          </ReadOnlyBanner>
        )}

        {produceMediaMutation.isPending && (
          <Alert tone="info" title="Generating narration and video" announce>
            {narrationEnabled
              ? `Synthesizing ${voicesQuery.data?.provider === "kokoro" ? "Kokoro-82M neural" : "local"} voiceover (${selectedVoiceProfile?.label ?? effectiveVoice} at ${narrationSpeed.toFixed(2)}x)${musicEnabled ? " with automatic background music ducking" : ""}, synchronizing WebVTT subtitles, and assembling ${selectedProfileLabel} MP4…`
              : `Mastering ${musicEnabled ? "background music" : "silent"} audio track, timing WebVTT subtitles, and assembling ${selectedProfileLabel} MP4…`}
          </Alert>
        )}

        {produceMediaMutation.isError && (
          <Alert tone="danger" title="Media production failed" announce>
            {extractProblemMessage(produceMediaMutation.error, "Could not produce lesson media.")}
          </Alert>
        )}

        {lastProduction && (
          <Alert tone="success" title="Media produced locally" announce>
            Produced {String(lastProduction.scenes_count)} storyboard scenes and {String(lastProduction.assets.length)} assets using local open-source tools ($0.00 GPU cost).
          </Alert>
        )}

        {regenBanner && (
          <Alert tone={regenBanner.tone} announce>
            {regenBanner.message}
          </Alert>
        )}

        {canEdit && resolvedLessonId && (
          <Panel
            title="Voiceover & audio mix"
            description="Configure self-hosted neural voice narration, background music ducking, and preview audio before rendering the final MP4."
            actions={
              <Button
                variant="secondary"
                icon={icons.narration}
                disabled={
                  !narrationEnabled ||
                  previewNarrationMutation.isPending ||
                  produceMediaMutation.isPending ||
                  (voicesQuery.data !== undefined && !voicesQuery.data.ready)
                }
                pending={previewNarrationMutation.isPending}
                pendingLabel="Synthesizing preview"
                onClick={() => {
                  previewNarrationMutation.mutate();
                }}
              >
                Preview narration
              </Button>
            }
          >
            <div className="screen-stack">
              {voicesQuery.data && !voicesQuery.data.ready && (
                <Alert tone="warning" title="TTS model weights not installed">
                  Kokoro-82M ONNX weights were not found on the API server. Run{" "}
                  <code>python3 scripts/download_kokoro_models.py</code> to enable neural narration.
                </Alert>
              )}

              {previewNarrationMutation.isError && (
                <Alert tone="danger" title="Narration preview failed" announce>
                  {extractProblemMessage(
                    previewNarrationMutation.error,
                    "Could not synthesize narration preview.",
                  )}
                </Alert>
              )}

              <div className="p5-audio-controls-grid">
                <Checkbox
                  id="audio-narration-enabled"
                  label="Enable voice narration"
                  hint="Synthesize spoken narration from the full lesson storyboard with game-pack pronunciation."
                  checked={narrationEnabled}
                  onChange={(event) => {
                    setNarrationEnabled(event.target.checked);
                  }}
                />

                <Select
                  id="audio-voice-select"
                  label="Approved voice"
                  disabled={!narrationEnabled || !voicesQuery.data?.voices.length}
                  value={effectiveVoice}
                  hint={
                    selectedVoiceProfile?.description ??
                    "Loaded from approved self-hosted TTS catalog."
                  }
                  options={(voicesQuery.data?.voices ?? []).map((v) => ({
                    value: v.id,
                    label: v.label,
                  }))}
                  onChange={(event) => {
                    setSelectedVoice(event.target.value);
                  }}
                />

                <div className="p5-range-field">
                  <div className="p5-range-field__head">
                    <label className="p5-range-field__label" htmlFor="audio-narration-speed">
                      Narration speed
                    </label>
                    <span className="screen-small screen-numeric">{narrationSpeed.toFixed(2)}x</span>
                  </div>
                  <input
                    id="audio-narration-speed"
                    className="p5-range-field__input"
                    type="range"
                    min={0.75}
                    max={1.35}
                    step={0.05}
                    disabled={!narrationEnabled}
                    value={narrationSpeed}
                    onChange={(event) => {
                      setNarrationSpeed(Number(event.target.value));
                    }}
                  />
                </div>

                <div className="p5-range-field">
                  <div className="p5-range-field__head">
                    <label className="p5-range-field__label" htmlFor="audio-narration-volume">
                      Narration volume
                    </label>
                    <span className="screen-small screen-numeric">
                      {Math.round(narrationVolume * 100)}%
                    </span>
                  </div>
                  <input
                    id="audio-narration-volume"
                    className="p5-range-field__input"
                    type="range"
                    min={0.25}
                    max={1.5}
                    step={0.05}
                    disabled={!narrationEnabled}
                    value={narrationVolume}
                    onChange={(event) => {
                      setNarrationVolume(Number(event.target.value));
                    }}
                  />
                </div>

                <Checkbox
                  id="audio-music-enabled"
                  label="Enable background music"
                  hint="Adds a procedural royalty-free ambient bed, automatically ducked whenever speech is active."
                  checked={musicEnabled}
                  onChange={(event) => {
                    setMusicEnabled(event.target.checked);
                  }}
                />

                <div className="p5-range-field">
                  <div className="p5-range-field__head">
                    <label className="p5-range-field__label" htmlFor="audio-music-volume">
                      Background music volume
                    </label>
                    <span className="screen-small screen-numeric">
                      {Math.round(musicVolume * 100)}%
                    </span>
                  </div>
                  <input
                    id="audio-music-volume"
                    className="p5-range-field__input"
                    type="range"
                    min={0.05}
                    max={0.5}
                    step={0.01}
                    disabled={!musicEnabled}
                    value={musicVolume}
                    onChange={(event) => {
                      setMusicVolume(Number(event.target.value));
                    }}
                  />
                </div>

                <Select
                  id="video-visual-style-select"
                  label="Visual style"
                  value={selectedVisualStyle}
                  hint={
                    stylesQuery.data?.visual_styles.find((s) => s.id === selectedVisualStyle)
                      ?.description ??
                    "Automatically selects a subject-appropriate theme and motion treatment."
                  }
                  options={[
                    { value: "auto", label: "Auto (subject-aware)" },
                    ...(stylesQuery.data?.visual_styles ?? []).map((styleOption) => ({
                      value: styleOption.id,
                      label: `${styleOption.name} — ${styleOption.subject_family}`,
                    })),
                  ]}
                  onChange={(event) => {
                    setSelectedVisualStyle(event.target.value);
                  }}
                />

                <Select
                  id="video-export-profile-select"
                  label="Export profile"
                  value={selectedExportProfile}
                  hint={
                    stylesQuery.data?.export_profiles.find((p) => p.id === selectedExportProfile)
                      ?.description ??
                    "Configurable resolution, aspect ratio, frame rate, and bitrate."
                  }
                  options={(stylesQuery.data?.export_profiles ?? [
                    {
                      id: "hd_landscape",
                      name: "Full HD 1080p (16:9)",
                    },
                  ]).map((prof) => ({
                    value: prof.id,
                    label: prof.name,
                  }))}
                  onChange={(event) => {
                    setSelectedExportProfile(event.target.value);
                  }}
                />
              </div>

              {previewAudio && (
                <div className="p5-audio-preview-box">
                  <div className="p5-range-field__head">
                    <span className="screen-strong">Narration preview</span>
                    <span className="screen-small screen-muted">
                      {previewAudio.provider} · {previewAudio.voice} ·{" "}
                      {previewAudio.durationSeconds.toFixed(1)} s
                    </span>
                  </div>
                  <audio
                    className="p5-audio-player"
                    controls
                    src={previewAudio.url}
                    aria-label="Narration voice preview"
                  >
                    <track
                      kind="captions"
                      srcLang="en"
                      label="English"
                      src={EMPTY_WEBVTT_DATA_URI}
                    />
                  </audio>
                </div>
              )}
            </div>
          </Panel>
        )}

        {(videoAsset || vttAsset || wavAsset || activeTelemetry || telemetryTextQuery.isError) && (
          <Panel
            title="Rendered video and subtitles"
            description="Multi-scene H.264/AAC (48 kHz stereo) assembly with subject-aware motion graphics, Kokoro-82M neural narration, two-pass EBU R128 loudness normalization, optional sidechain-ducked background music, and speech-synchronized WebVTT captions."
            actions={
              <div className="screen-actions">
                {videoAsset && (
                  <a
                    className={buttonClassName("secondary")}
                    href={api.resolveAssetContentUrl(videoAsset)}
                    download={assetDownloadFilename(videoAsset)}
                  >
                    <Icon icon={icons.download} size="sm" />
                    Download MP4
                  </a>
                )}
                {vttAsset && vttContentUrl && (
                  <a
                    className={buttonClassName("secondary")}
                    href={vttContentUrl}
                    download={assetDownloadFilename(vttAsset)}
                  >
                    <Icon icon={icons.subtitles} size="sm" />
                    Download VTT
                  </a>
                )}
                {deckAsset && (
                  <a
                    className={buttonClassName("quiet")}
                    href={api.resolveAssetContentUrl(deckAsset)}
                    download={assetDownloadFilename(deckAsset)}
                  >
                    <Icon icon={icons.slides} size="sm" />
                    Slides (PPTX)
                  </a>
                )}
                {handoutAsset && (
                  <a
                    className={buttonClassName("quiet")}
                    href={api.resolveAssetContentUrl(handoutAsset)}
                    download={assetDownloadFilename(handoutAsset)}
                  >
                    <Icon icon={icons.handout} size="sm" />
                    Handout (PDF)
                  </a>
                )}
              </div>
            }
          >
            <div className="screen-stack">
              {videoAsset ? (
                <div className="p5-video-frame">
                  <video
                    className="p5-video-player"
                    controls
                    preload="metadata"
                    src={api.resolveAssetContentUrl(videoAsset)}
                    poster={lessonThumbAsset ? api.resolveAssetContentUrl(lessonThumbAsset) : undefined}
                    aria-label={videoAsset.title}
                  >
                    <track
                      kind="captions"
                      srcLang="en"
                      label={vttContentUrl ? "English" : "English (captions pending)"}
                      src={vttContentUrl ?? EMPTY_WEBVTT_DATA_URI}
                      default
                    />
                  </video>
                </div>
              ) : (
                <Alert tone="info">
                  Storyboard scenes are ready. Select Generate media to assemble the 1080p MP4, audio track, and WebVTT subtitles.
                </Alert>
              )}

              {wavAsset && (
                <div className="screen-stack screen-stack--tight">
                  <h3 className="screen-section-title">Voiceover track</h3>
                  <audio
                    className="p5-audio-player"
                    controls
                    preload="metadata"
                    src={api.resolveAssetContentUrl(wavAsset)}
                    aria-label={wavAsset.title}
                  >
                    <track
                      kind="captions"
                      srcLang="en"
                      label={vttContentUrl ? "English" : "English (captions pending)"}
                      src={vttContentUrl ?? EMPTY_WEBVTT_DATA_URI}
                      default
                    />
                  </audio>
                </div>
              )}

              {telemetryTextQuery.isError && !lastProduction && (
                <Alert tone="warning">
                  Could not load saved render telemetry JSON. Re-render media to refresh metrics.
                </Alert>
              )}

              {activeTelemetry && (
                <KeyValueList
                  items={[
                    { id: "tokens", term: "Tokens used", value: String(activeTelemetry.tokens ?? 0), numeric: true },
                    {
                      id: "gpu",
                      term: "GPU seconds",
                      value: `${String(activeTelemetry.gpu_seconds ?? 0)} s ($0.00)`,
                      numeric: true,
                    },
                    {
                      id: "render",
                      term: "Render duration",
                      value: `${String(activeTelemetry.render_seconds ?? 0)} s`,
                      numeric: true,
                    },
                    {
                      id: "reused",
                      term: "Clip reuse",
                      value: `${String(activeTelemetry.reused_scene_count ?? 0)} reused / ${String(activeTelemetry.rendered_scene_count ?? 0)} rendered`,
                    },
                    ...(activeTelemetry.tts_provider
                      ? [{ id: "tts", term: "Voice synthesizer", value: activeTelemetry.tts_provider }]
                      : []),
                    ...(activeTelemetry.voice
                      ? [{ id: "voice", term: "Voice", value: activeTelemetry.voice }]
                      : []),
                    ...(activeTelemetry.music_enabled !== undefined
                      ? [
                          {
                            id: "music",
                            term: "Background music",
                            value: activeTelemetry.music_enabled
                              ? activeTelemetry.ducking_applied
                                ? "Enabled (auto-ducked)"
                                : "Enabled"
                              : "Off",
                          },
                        ]
                      : []),
                    ...(activeTelemetry.visual_style
                      ? [
                          {
                            id: "visual-style",
                            term: "Visual style",
                            value: activeTelemetry.visual_style_auto_detected
                              ? `${activeTelemetry.visual_style} (auto)`
                              : activeTelemetry.visual_style,
                          },
                        ]
                      : []),
                    ...(activeTelemetry.export_profile
                      ? [
                          {
                            id: "export-profile",
                            term: "Export profile",
                            value: activeTelemetry.resolution
                              ? `${activeTelemetry.export_profile} (${activeTelemetry.resolution})`
                              : activeTelemetry.export_profile,
                          },
                        ]
                      : []),
                    ...(activeTelemetry.lexicon_terms_applied !== undefined
                      ? [
                          {
                            id: "lexicon",
                            term: "Lexicon terms applied",
                            value:
                              activeTelemetry.lexicon_terms_applied.length > 0
                                ? `${String(activeTelemetry.lexicon_terms_applied.length)} (${activeTelemetry.lexicon_terms_applied.join(", ")})`
                                : "0",
                          },
                        ]
                      : []),
                  ]}
                />
              )}

              {activeTelemetry?.quality_report && (
                <section className="screen-stack screen-stack--tight" aria-label="Video quality report">
                  <div className="p5-qa-card__head">
                    <h3 className="screen-section-title">
                      Video quality report ({activeTelemetry.quality_report.standard_version})
                    </h3>
                    <div className="screen-actions">
                      <span
                        className={`p5-qa-badge ${
                          activeTelemetry.quality_report.technical_status === "passed"
                            ? "p5-qa-badge--pass"
                            : "p5-qa-badge--fail"
                        }`}
                      >
                        Technical QA:{" "}
                        {activeTelemetry.quality_report.technical_status === "passed"
                          ? "Passed"
                          : "Attention needed"}
                      </span>
                      <span className="p5-qa-badge p5-qa-badge--pending">
                        Human review: Pending
                      </span>
                      <LinkButton
                        to={`/courses/${courseId}/review`}
                        variant="secondary"
                        icon={icons.review}
                      >
                        Review & approve
                      </LinkButton>
                    </div>
                  </div>
                  <div className="p5-qa-grid">
                    {(
                      [
                        ["Video", activeTelemetry.quality_report.automated_checks.video],
                        ["Audio", activeTelemetry.quality_report.automated_checks.audio],
                        ["Subtitles", activeTelemetry.quality_report.automated_checks.subtitles],
                        [
                          "Visual layout",
                          activeTelemetry.quality_report.automated_checks.visual_quality,
                        ],
                        [
                          "Educational structure",
                          activeTelemetry.quality_report.automated_checks.educational_quality,
                        ],
                      ] as const
                    ).map(([label, section]) => (
                      <div key={label} className="p5-qa-card">
                        <div className="p5-qa-card__head">
                          <span className="screen-strong">{label}</span>
                          <span
                            className={`p5-qa-badge ${
                              section.passed ? "p5-qa-badge--pass" : "p5-qa-badge--fail"
                            }`}
                          >
                            {section.passed ? "Pass" : "Fail"}
                          </span>
                        </div>
                        {section.issues.length > 0 ? (
                          <ul className="screen-list screen-small">
                            {section.issues.map((issue) => (
                              <li key={issue}>{issue}</li>
                            ))}
                          </ul>
                        ) : (
                          <p className="screen-small screen-muted">No automated issues detected.</p>
                        )}
                      </div>
                    ))}
                  </div>
                  <p className="screen-caption">
                    {activeTelemetry.quality_report.human_review.note}
                  </p>
                  {activeTelemetry.quality_report.human_review.checklist.length > 0 && (
                    <ul className="screen-list screen-small">
                      {activeTelemetry.quality_report.human_review.checklist.map((item) => (
                        <li key={item.id}>{item.label}</li>
                      ))}
                    </ul>
                  )}
                </section>
              )}

              {vttAsset && (
                <div className="screen-stack screen-stack--tight">
                  <h3 className="screen-section-title">WebVTT subtitles preview</h3>
                  {vttTextQuery.isLoading ? (
                    <Skeleton shape="block" height="var(--onebe-layout-textarea-min-height)" />
                  ) : vttTextQuery.isError ? (
                    <Alert tone="danger">Could not load WebVTT subtitles preview.</Alert>
                  ) : (
                    <pre className="p5-vtt-preview" aria-label="WebVTT subtitles">
                      {vttTextQuery.data ?? "Subtitles file generated."}
                    </pre>
                  )}
                </div>
              )}
            </div>
          </Panel>
        )}

        {scenesQuery.isLoading ? (
          <Loading label="Loading storyboard" className="screen-columns screen-columns--rail">
            <div className="screen-stack">
              {[0, 1, 2, 3].map((item) => (
                <Skeleton key={item} shape="block" height="var(--onebe-space-48)" />
              ))}
            </div>
            <Skeleton shape="block" height="calc(var(--onebe-layout-form-width) - var(--onebe-space-40))" />
          </Loading>
        ) : scenes.length === 0 ? (
          <div className="screen-empty">
            <EmptyState
              illustration="assets"
              title="No storyboard scenes for this lesson yet"
              description="Generate media to create schema-validated storyboard scenes, tactical schematics, narration, WebVTT subtitles, and an assembled 1080p MP4."
              action={
                canEdit ? (
                  <Button
                    variant="primary"
                    icon={icons.video}
                    disabled={produceMediaMutation.isPending}
                    onClick={() => {
                      produceMediaMutation.mutate(false);
                    }}
                  >
                    {produceMediaMutation.isPending ? "Generating media…" : "Generate media"}
                  </Button>
                ) : (
                  <LinkButton
                    to={`/courses/${courseId}/lessons/${resolvedLessonId}`}
                    variant="secondary"
                    icon={icons.lesson}
                  >
                    Back to lesson
                  </LinkButton>
                )
              }
            />
          </div>
        ) : selectedScene ? (
          <div className="screen-columns screen-columns--rail">
            <nav aria-label="Scenes" className="video-scenes">
              <h2 className="screen-subhead video-scenes__title">Scenes ({String(scenes.length)})</h2>
              <ol className="video-scenes__list">
                {scenes.map((scene) => {
                  const current = scene.id === selectedScene.id;
                  return (
                    <li key={scene.id}>
                      <button
                        type="button"
                        className={current ? "video-scene video-scene--current" : "video-scene"}
                        aria-current={current ? "true" : undefined}
                        onClick={() => {
                          setSelectedSceneId(scene.id);
                          setSceneStatus(null);
                        }}
                      >
                        <span className="video-scene__order">{scene.order}</span>
                        <span className="video-scene__text">
                          <span className="screen-strong">{SCENE_KIND_LABELS[scene.visual.kind]}</span>
                          <span className="screen-small screen-muted">{scene.purpose ?? "Lesson scene"}</span>
                        </span>
                        <span className="screen-small screen-numeric video-scene__time">
                          {formatClock(estimateSceneSeconds(scene))}
                        </span>
                      </button>
                    </li>
                  );
                })}
              </ol>
              <p className="screen-caption">Version {String(selectedScene.meta.version)} · {selectedScene.template_version}</p>
            </nav>

            <Panel
              title={`Scene ${String(selectedScene.order)}: ${SCENE_KIND_LABELS[selectedScene.visual.kind]}`}
              description={selectedScene.purpose}
              actions={
                canEdit ? (
                  <Button
                    variant="secondary"
                    icon={icons.regenerate}
                    onClick={() => {
                      setRegenDialogError(null);
                      setRegenOpen(true);
                    }}
                  >
                    Regenerate scene
                  </Button>
                ) : undefined
              }
            >
              <div className="screen-stack">
                {(() => {
                  const previewUrl = api.scenePreviewUrl(courseId, selectedScene.id, {
                    visual_style: effectivePreviewStyle,
                    export_profile: effectivePreviewProfile,
                    version: selectedScene.meta.version,
                  });
                  return (
                    <div className="p5-scene-rendered">
                      <h3 className="screen-section-title">Live rendered scene preview</h3>
                      {failedPreviewSrc === previewUrl ? (
                        <Alert tone="warning">
                          Could not load rendered scene preview. Save or regenerate media to refresh.
                        </Alert>
                      ) : (
                        <img
                          className="p5-scene-live-frame"
                          src={previewUrl}
                          alt={`Rendered preview of Scene ${String(selectedScene.order)} (${effectivePreviewStyle})`}
                          onError={() => {
                            setFailedPreviewSrc(previewUrl);
                          }}
                        />
                      )}
                    </div>
                  );
                })()}

                <figure className="video-preview p5-scene-preview">
                  <SceneVisualPreview visual={selectedScene.visual} />
                  <figcaption className="screen-caption">
                    Schema-validated schematic preview from the storyboard spec (Guardrail 3 compliant, zero extracted game assets).
                  </figcaption>
                </figure>

                {sceneDiagramAsset && (
                  <div className="p5-scene-rendered">
                    <h3 className="screen-section-title">Rendered scene schematic</h3>
                    <img
                      className="p5-scene-rendered__img"
                      src={api.resolveAssetContentUrl(sceneDiagramAsset)}
                      alt={sceneDiagramAsset.title}
                    />
                  </div>
                )}

                <SceneNarrationEditor
                  key={`${selectedScene.id}-${String(selectedScene.meta.version)}`}
                  courseId={courseId}
                  lessonId={resolvedLessonId}
                  scene={selectedScene}
                  canEdit={canEdit}
                  sceneStatus={sceneStatus}
                  onSceneStatusChange={setSceneStatus}
                />
              </div>
            </Panel>
          </div>
        ) : null}

        <Dialog
          open={regenOpen && Boolean(selectedScene)}
          onClose={() => {
            setRegenDialogError(null);
            setRegenOpen(false);
          }}
          title={selectedScene ? `Regenerate scene ${String(selectedScene.order)}?` : "Regenerate scene?"}
          description="Rewrites only this storyboard scene without altering the lesson script or other scenes."
          actions={
            <>
              <Button
                variant="quiet"
                onClick={() => {
                  setRegenDialogError(null);
                  setRegenOpen(false);
                }}
              >
                Cancel
              </Button>
              <Button
                variant="primary"
                disabled={regenerateSceneMutation.isPending || !selectedScene}
                onClick={() => {
                  if (selectedScene) {
                    regenerateSceneMutation.mutate(selectedScene.id);
                  }
                }}
              >
                {regenerateSceneMutation.isPending ? "Regenerating…" : "Regenerate scene"}
              </Button>
            </>
          }
        >
          {regenDialogError && (
            <Alert tone="danger" announce>
              {regenDialogError}
            </Alert>
          )}
          <TextArea
            label="Instructions (optional)"
            rows={3}
            maxLength={LIMITS.regenerationInstructions}
            value={regenInstructions}
            onChange={(event) => {
              setRegenInstructions(event.target.value);
            }}
            placeholder="Describe what to clarify or highlight in this scene"
          />
        </Dialog>
      </div>
    </ShellLayout>
  );
}

/** Live S10 video workspace wired to scenes, scene editing, media production, and scene regeneration. */
export function VideoWorkspacePage({ user }: { user: User }) {
  const { courseId = "", lessonId } = useParams();
  return <VideoWorkspaceInner key={`${courseId}-${lessonId ?? "default"}`} courseId={courseId} paramLessonId={lessonId} user={user} />;
}
