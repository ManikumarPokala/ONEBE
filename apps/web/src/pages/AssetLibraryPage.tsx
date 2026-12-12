import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link } from "react-router";

import { api, assetDownloadFilename, type MediaAsset, type MediaAssetKind, type User } from "../api";
import { Alert } from "../components/Alert/Alert";
import { Button } from "../components/Button/Button";
import { buttonClassName } from "../components/Button/buttonClassName";
import { LinkButton } from "../components/Button/LinkButton";
import { Dialog } from "../components/Dialog/Dialog";
import { EmptyState } from "../components/EmptyState/EmptyState";
import { Select } from "../components/Field/Select";
import { TextField } from "../components/Field/TextField";
import { icons, type IconName } from "../components/icons";
import { Icon } from "../components/internal/Icon";
import { KeyValueList } from "../components/KeyValueList/KeyValueList";
import { PageHeader } from "../components/PageHeader/PageHeader";
import { Skeleton } from "../components/Skeleton/Skeleton";
import { Table, type TableColumn } from "../components/Table/Table";
import { LoadError } from "../screens/shared/parts";
import "../screens/screens.css";
import "../screens/S11AssetLibrary/S11AssetLibrary.css";
import "./Phase5MediaPages.css";
import { fetchAllCourseSummaries, formatGameName } from "./courseHelpers";
import { ShellLayout } from "./ShellLayout";

const KIND_LABELS: Record<MediaAssetKind, string> = {
  video_mp4: "Video (MP4)",
  subtitles_vtt: "Subtitles (VTT)",
  audio_wav: "Voiceover (WAV)",
  diagram_svg: "Diagram (SVG)",
  diagram_png: "Diagram (PNG)",
  thumbnail_course: "Course thumbnail",
  thumbnail_lesson: "Lesson thumbnail",
  slide_deck_pptx: "Slide deck (PPTX)",
  handout_pdf: "Handout (PDF)",
  telemetry_json: "Telemetry (JSON)",
};

const KIND_ICONS: Record<MediaAssetKind, IconName> = {
  video_mp4: "video",
  subtitles_vtt: "subtitles",
  audio_wav: "narration",
  diagram_svg: "diagram",
  diagram_png: "diagram",
  thumbnail_course: "assets",
  thumbnail_lesson: "assets",
  slide_deck_pptx: "slides",
  handout_pdf: "handout",
  telemetry_json: "manifest",
};

const DATE_FORMAT = new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short", year: "numeric" });
const ASSET_LIST_LIMIT = 100;
const EMPTY_WEBVTT_DATA_URI = "data:text/vtt;charset=utf-8,WEBVTT%0A";

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${String(bytes)} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function isImageKind(kind: MediaAssetKind): boolean {
  return (
    kind === "diagram_svg" ||
    kind === "diagram_png" ||
    kind === "thumbnail_course" ||
    kind === "thumbnail_lesson"
  );
}

function isTextKind(kind: MediaAssetKind): boolean {
  return kind === "subtitles_vtt" || kind === "telemetry_json";
}

/** Live S11 Asset Library wired to GET /api/v1/assets and /api/v1/assets/{id}/content preview modal. */
export function AssetLibraryPage({ user }: { user: User }) {
  const [gameFilter, setGameFilter] = useState("");
  const [courseFilter, setCourseFilter] = useState("");
  const [kindFilter, setKindFilter] = useState<MediaAssetKind | "">("");
  const [queryInput, setQueryInput] = useState("");
  const [debouncedQuery, setDebouncedQuery] = useState("");
  const [previewAsset, setPreviewAsset] = useState<MediaAsset | null>(null);

  useEffect(() => {
    const trimmed = queryInput.trim();
    const handle = window.setTimeout(() => {
      setDebouncedQuery(trimmed);
    }, trimmed ? 180 : 0);
    return () => {
      window.clearTimeout(handle);
    };
  }, [queryInput]);

  const packsQuery = useQuery({
    queryKey: ["game-packs"],
    queryFn: api.listGamePacks,
  });

  const coursesQuery = useQuery({
    queryKey: ["courses-all"],
    queryFn: fetchAllCourseSummaries,
  });

  const assetsQuery = useQuery({
    queryKey: ["assets", gameFilter, courseFilter, kindFilter, debouncedQuery],
    queryFn: () =>
      api.listAssets({
        ...(gameFilter ? { game_pack_id: gameFilter } : {}),
        ...(courseFilter ? { course_id: courseFilter } : {}),
        ...(kindFilter ? { kind: kindFilter } : {}),
        ...(debouncedQuery ? { q: debouncedQuery } : {}),
        limit: ASSET_LIST_LIMIT,
      }),
  });

  const previewTextQuery = useQuery({
    queryKey: ["asset-preview-text", previewAsset?.id, previewAsset?.sha256],
    queryFn: () => (previewAsset ? api.fetchAssetText(previewAsset) : Promise.resolve("")),
    enabled: Boolean(previewAsset && isTextKind(previewAsset.kind)),
  });

  const assets = assetsQuery.data ?? [];
  const filtered = Boolean(gameFilter || courseFilter || kindFilter || debouncedQuery);

  const inlineMatchingVtt =
    previewAsset &&
    (previewAsset.kind === "video_mp4" || previewAsset.kind === "audio_wav") &&
    previewAsset.lesson_id
      ? assets.find(
          (item) =>
            item.kind === "subtitles_vtt" &&
            item.course_id === previewAsset.course_id &&
            item.lesson_id === previewAsset.lesson_id,
        )
      : undefined;

  const previewLessonVttQuery = useQuery({
    queryKey: ["preview-lesson-vtt", previewAsset?.course_id, previewAsset?.lesson_id],
    queryFn: () =>
      previewAsset?.lesson_id
        ? api.listCourseAssets(previewAsset.course_id, {
            lesson_id: previewAsset.lesson_id,
            kind: "subtitles_vtt",
          })
        : Promise.resolve([]),
    enabled: Boolean(
      previewAsset &&
        (previewAsset.kind === "video_mp4" || previewAsset.kind === "audio_wav") &&
        previewAsset.lesson_id &&
        !inlineMatchingVtt,
    ),
  });

  const matchingVttAsset = inlineMatchingVtt ?? previewLessonVttQuery.data?.[0];
  const matchingVttUrl = matchingVttAsset ? api.resolveAssetContentUrl(matchingVttAsset) : undefined;

  const clearFilters = () => {
    setGameFilter("");
    setCourseFilter("");
    setKindFilter("");
    setQueryInput("");
    setDebouncedQuery("");
  };

  const columns: TableColumn<MediaAsset>[] = [
    {
      key: "kind",
      header: "Type",
      sortValue: (asset) => KIND_LABELS[asset.kind],
      cell: (asset) => (
        <span className="assets-kind">
          <Icon icon={icons[KIND_ICONS[asset.kind]]} size="sm" />
          {KIND_LABELS[asset.kind]}
        </span>
      ),
    },
    {
      key: "title",
      header: "Name",
      sortValue: (asset) => asset.title,
      cell: (asset) => (
        <span className="assets-name">
          <span className="screen-strong">{asset.title}</span>
          <span className="screen-caption">
            {asset.mime_type} · {formatSize(asset.size_bytes)}
          </span>
        </span>
      ),
    },
    {
      key: "game",
      header: "Game",
      sortValue: (asset) => asset.game_pack_id ?? "",
      cell: (asset) => (
        <span className="screen-small">
          {asset.game_pack_id ? formatGameName(packsQuery.data, asset.game_pack_id) : "—"}
        </span>
      ),
    },
    {
      key: "course",
      header: "Course",
      sortValue: (asset) => asset.course_title ?? asset.course_id,
      cell: (asset) => (
        <Link className="screen-link screen-small" to={`/courses/${asset.course_id}`}>
          {asset.course_title ?? asset.course_id}
        </Link>
      ),
    },
    {
      key: "used",
      header: "Used in",
      cell: (asset) => (
        <Link
          className="screen-link screen-small"
          to={
            asset.lesson_id
              ? `/courses/${asset.course_id}/lessons/${asset.lesson_id}/video`
              : `/courses/${asset.course_id}/videos`
          }
        >
          {asset.lesson_id ? "Lesson video workspace" : "Course videos"}
        </Link>
      ),
    },
    {
      key: "created",
      header: "Updated",
      sortValue: (asset) => asset.created_at,
      cell: (asset) => (
        <span className="screen-small screen-muted">
          {DATE_FORMAT.format(new Date(asset.created_at))}
        </span>
      ),
    },
    {
      key: "actions",
      header: "Actions",
      cell: (asset) => (
        <span className="p5-asset-actions">
          <Button
            variant="quiet"
            icon={icons.preview}
            onClick={() => {
              setPreviewAsset(asset);
            }}
          >
            Preview{" "}
            <span className="onebe-visually-hidden">{asset.title}</span>
          </Button>
          <a
            className={buttonClassName("quiet")}
            href={api.resolveAssetContentUrl(asset)}
            download={assetDownloadFilename(asset)}
            aria-label={`Download ${asset.title}`}
          >
            <Icon icon={icons.download} size="sm" />
          </a>
        </span>
      ),
    },
  ];

  const header = (
    <PageHeader
      title="Assets"
      meta="Videos, voiceover audio, diagrams, thumbnails, slide decks, handouts, and WebVTT subtitles generated locally."
    />
  );

  return (
    <ShellLayout user={user}>
      <div className="screen">
        {header}

        {assetsQuery.isError ? (
          <LoadError
            title="We couldn't load the asset library."
            onRetry={() => {
              void assetsQuery.refetch();
            }}
            parent={{ to: "/", label: "Back to courses" }}
          />
        ) : (
          <section className="screen-stack p5-assets-section" aria-labelledby="asset-list">
            <div className="screen-toolbar">
              <h2 id="asset-list" className="screen-section-title">
                {assetsQuery.isLoading ? "Files" : `${String(assets.length)} files`}
              </h2>
              <div className="p5-toolbar-controls">
                <Select
                  label="Game"
                  value={gameFilter}
                  placeholder="Any game"
                  options={(packsQuery.data ?? []).map((pack) => ({
                    value: pack.id,
                    label: pack.name,
                  }))}
                  onChange={(event) => {
                    setGameFilter(event.target.value);
                  }}
                />
                <Select
                  label="Course"
                  value={courseFilter}
                  placeholder="Any course"
                  options={(coursesQuery.data ?? []).map((course) => ({
                    value: course.id,
                    label: course.title ?? course.topic,
                  }))}
                  onChange={(event) => {
                    setCourseFilter(event.target.value);
                  }}
                />
                <Select
                  label="Type"
                  value={kindFilter}
                  placeholder="Any type"
                  options={(Object.keys(KIND_LABELS) as MediaAssetKind[]).map((kind) => ({
                    value: kind,
                    label: KIND_LABELS[kind],
                  }))}
                  onChange={(event) => {
                    setKindFilter(event.target.value as MediaAssetKind | "");
                  }}
                />
                <TextField
                  type="search"
                  label="Search files"
                  value={queryInput}
                  placeholder="Title, kind, or ID"
                  onChange={(event) => {
                    setQueryInput(event.target.value);
                  }}
                />
                {(filtered || queryInput.trim()) && (
                  <Button variant="quiet" onClick={clearFilters}>
                    Clear filters
                  </Button>
                )}
              </div>
            </div>

            {assets.length >= ASSET_LIST_LIMIT && (
              <Alert tone="info">
                Showing the first {String(ASSET_LIST_LIMIT)} matching assets. Filter by Game, Course, or Type to narrow results.
              </Alert>
            )}

            {assetsQuery.isSuccess && assets.length === 0 && !filtered ? (
              <div className="screen-empty">
                <EmptyState
                  illustration="assets"
                  title="No media files yet"
                  description="Open any generated course and visit its Videos workspace to produce storyboards, voiceovers, subtitles, diagrams, and 1080p MP4 videos."
                  action={
                    <LinkButton to="/" variant="secondary" icon={icons.courses}>
                      Go to courses
                    </LinkButton>
                  }
                />
              </div>
            ) : (
              <Table
                caption="Media files"
                captionHidden
                columns={columns}
                rows={assets}
                rowKey={(asset) => asset.id}
                state={assetsQuery.isLoading ? "loading" : "ready"}
                loadingRows={6}
                defaultSort={{ key: "created", direction: "descending" }}
                empty={
                  filtered ? (
                    <EmptyState
                      illustration="results"
                      headingLevel={3}
                      title="No files match these filters"
                      description="Try another game, course, or type, or clear the filters to inspect all generated assets."
                      action={
                        <Button variant="secondary" onClick={clearFilters}>
                          Clear filters
                        </Button>
                      }
                    />
                  ) : null
                }
              />
            )}
          </section>
        )}

        <Dialog
          open={Boolean(previewAsset)}
          onClose={() => {
            setPreviewAsset(null);
          }}
          size="md"
          title={previewAsset ? previewAsset.title : "Asset preview"}
          description={
            previewAsset
              ? `${KIND_LABELS[previewAsset.kind]} · ${previewAsset.mime_type} · ${formatSize(previewAsset.size_bytes)}`
              : undefined
          }
          actions={
            <>
              <Button
                variant="quiet"
                onClick={() => {
                  setPreviewAsset(null);
                }}
              >
                Close
              </Button>
              {previewAsset && (
                <a
                  className={buttonClassName("primary")}
                  href={api.resolveAssetContentUrl(previewAsset)}
                  download={assetDownloadFilename(previewAsset)}
                >
                  <Icon icon={icons.download} size="sm" />
                  Download file
                </a>
              )}
            </>
          }
        >
          {previewAsset && (
            <div className="screen-stack">
              {isImageKind(previewAsset.kind) && (
                <img
                  className="p5-asset-preview-img"
                  src={api.resolveAssetContentUrl(previewAsset)}
                  alt={previewAsset.title}
                />
              )}

              {previewAsset.kind === "video_mp4" && (
                <div className="p5-video-frame">
                  <video
                    className="p5-video-player"
                    controls
                    preload="metadata"
                    src={api.resolveAssetContentUrl(previewAsset)}
                    aria-label={previewAsset.title}
                  >
                    <track
                      kind="captions"
                      srcLang="en"
                      label={matchingVttUrl ? "English" : "English (captions pending)"}
                      src={matchingVttUrl ?? EMPTY_WEBVTT_DATA_URI}
                      default
                    />
                  </video>
                </div>
              )}

              {previewAsset.kind === "audio_wav" && (
                <audio
                  className="p5-audio-player"
                  controls
                  preload="metadata"
                  src={api.resolveAssetContentUrl(previewAsset)}
                  aria-label={previewAsset.title}
                >
                  <track
                    kind="captions"
                    srcLang="en"
                    label={matchingVttUrl ? "English" : "English (captions pending)"}
                    src={matchingVttUrl ?? EMPTY_WEBVTT_DATA_URI}
                    default
                  />
                </audio>
              )}

              {isTextKind(previewAsset.kind) && (
                previewTextQuery.isLoading ? (
                  <Skeleton shape="block" height="var(--onebe-layout-textarea-min-height)" />
                ) : previewTextQuery.isError ? (
                  <Alert tone="danger">Could not load asset text preview.</Alert>
                ) : (
                  <pre
                    className="p5-vtt-preview"
                    aria-label={`${previewAsset.title} preview`}
                  >
                    {previewTextQuery.data ?? ""}
                  </pre>
                )
              )}

              <KeyValueList
                items={[
                  { id: "asset-id", term: "Asset ID", value: previewAsset.id },
                  { id: "sha", term: "SHA-256", value: previewAsset.sha256.slice(0, 16) + "…" },
                  { id: "size", term: "Size", value: formatSize(previewAsset.size_bytes), numeric: true },
                ]}
              />
            </div>
          )}
        </Dialog>
      </div>
    </ShellLayout>
  );
}
