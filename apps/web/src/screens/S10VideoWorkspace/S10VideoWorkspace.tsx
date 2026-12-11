import {
  Alert,
  BoardSchematic,
  Button,
  EmptyState,
  Icon,
  icons,
  KeyValueList,
  LinkButton,
  PageHeader,
  Panel,
  Skeleton,
  TextArea,
} from "../../components";
import { formatClock } from "../format";
import { LoadError, Loading, ReadOnlyBanner } from "../shared/parts";
import type { Course, LoadState, SceneVisual, StoryboardScene, User } from "../types";
import "../../components/internal/utilities.css";
import "../screens.css";
import "./S10VideoWorkspace.css";

export interface S10VideoWorkspaceProps {
  user: User;
  state: LoadState;
  course: Course;
  lesson: { id: string; number: string; title: string };
  /** `listScenes`, in storyboard order (not reorderable in the contract). */
  scenes: readonly StoryboardScene[];
  selectedSceneId?: string;
  /** Narration length per scene in seconds. UI only: from the narration audio (Phase 5). */
  narrationSeconds?: Readonly<Record<string, number>>;
  /** Media generation has run for this course (Phase 5). */
  mediaReady?: boolean;
  /** A scene whose render failed, with the plain reason. */
  renderFailure?: { sceneId: string; reason: string };
  onSelectScene?: (id: string) => void;
  onRegenerateScene?: (id: string) => void;
  onRetry?: () => void;
}

const KIND_LABELS: Record<SceneVisual["kind"], string> = {
  title_card: "Title card",
  bullet_points: "Key points",
  tactical_map: "Tactical map",
  diagram: "Diagram",
  chart: "Chart",
  comparison: "Comparison",
  callout: "Callout",
};

/**
 * S10 Video workspace (WIREFRAMES §2): the storyboard's scenes, the selected scene's preview,
 * narration with its timing against the target, and Regenerate scene (the video re-assembles after it).
 */
export function S10VideoWorkspace({
  user,
  state,
  course,
  lesson,
  scenes,
  selectedSceneId,
  narrationSeconds = {},
  mediaReady = true,
  renderFailure,
  onSelectScene,
  onRegenerateScene,
  onRetry,
}: S10VideoWorkspaceProps) {
  const designer = user.roles.includes("designer");
  const base = `/courses/${course.id}`;
  const courseTitle = course.frame?.title ?? course.input.topic;
  const scene = scenes.find((s) => s.id === selectedSceneId) ?? scenes[0];
  const total = scenes.reduce((sum, s) => sum + (narrationSeconds[s.id] ?? 0), 0);
  const target = (course.plan?.media_plan.target_video_minutes ?? 3) * 60;

  const header = (
    <PageHeader
      breadcrumb={[
        { label: "Courses", to: "/" },
        { label: courseTitle, to: base },
        { label: `${lesson.number} ${lesson.title}`, to: `${base}/lessons/${lesson.id}` },
        { label: "Video" },
      ]}
      title={`Video: ${lesson.number} ${lesson.title}`}
      meta={mediaReady && state === "ready" ? `${String(scenes.length)} scenes · narration ${formatClock(total)} of ${formatClock(target)} target` : undefined}
      actions={
        <LinkButton to={`${base}/lessons/${lesson.id}`} variant="secondary" icon={icons.lesson}>
          Lesson text
        </LinkButton>
      }
    />
  );

  if (state === "error") {
    return (
      <div className="screen">
        {header}
        <LoadError title="We couldn't load the storyboard." parent={{ to: `${base}/lessons/${lesson.id}`, label: "Back to the lesson" }} onRetry={onRetry} />
      </div>
    );
  }

  if (!mediaReady) {
    return (
      <div className="screen">
        {header}
        <div className="screen-empty">
          <EmptyState
            illustration="assets"
            title="This lesson's video isn't made yet"
            description="Videos are produced in the media stage, after the lesson text: a storyboard, narration, subtitles and the assembled video. Until then, work on the lesson text."
            action={
              <LinkButton to={`${base}/lessons/${lesson.id}`} variant="secondary" icon={icons.lesson}>
                Back to the lesson
              </LinkButton>
            }
          />
        </div>
      </div>
    );
  }

  if (state === "loading" || !scene) {
    return (
      <div className="screen">
        {header}
        <Loading label="Loading the storyboard" className="screen-columns screen-columns--rail">
          <div className="screen-stack">
            {[0, 1, 2, 3, 4].map((n) => (
              <Skeleton key={n} shape="block" height="var(--onebe-space-48)" />
            ))}
          </div>
          <Skeleton shape="block" height="calc(var(--onebe-space-80) * 4)" />
        </Loading>
      </div>
    );
  }

  const seconds = narrationSeconds[scene.id] ?? 0;
  const failure = renderFailure?.sceneId === scene.id ? renderFailure : undefined;

  return (
    <div className="screen">
      {header}
      {!designer && <ReadOnlyBanner />}
      <div className="screen-columns screen-columns--rail">
        <nav aria-label="Scenes" className="video-scenes">
          <h2 className="screen-subhead video-scenes__title">Scenes</h2>
          <ol className="video-scenes__list">
            {scenes.map((s) => {
              const current = s.id === scene.id;
              const broken = renderFailure?.sceneId === s.id;
              return (
                <li key={s.id}>
                  <button
                    type="button"
                    className={current ? "video-scene video-scene--current" : "video-scene"}
                    aria-current={current ? "true" : undefined}
                    onClick={() => onSelectScene?.(s.id)}
                  >
                    <span className="video-scene__order">{s.order}</span>
                    <span className="video-scene__text">
                      <span className="screen-strong">{KIND_LABELS[s.visual.kind]}</span>
                      {broken ? (
                        <span className="video-scene__failed">
                          <Icon icon={icons.error} size="sm" />
                          Render failed
                        </span>
                      ) : (
                        <span className="screen-small screen-muted">{s.purpose}</span>
                      )}
                    </span>
                    <span className="screen-small screen-numeric video-scene__time">{formatClock(narrationSeconds[s.id] ?? 0)}</span>
                  </button>
                </li>
              );
            })}
          </ol>
          <p className="screen-caption">Scene order comes from the storyboard.</p>
        </nav>

        <Panel
          title={`Scene ${String(scene.order)}: ${KIND_LABELS[scene.visual.kind]}`}
          description={scene.purpose}
          actions={
            designer ? (
              <Button variant="secondary" icon={icons.regenerate} onClick={() => onRegenerateScene?.(scene.id)}>
                Regenerate scene
              </Button>
            ) : undefined
          }
        >
          {failure && (
            <Alert tone="danger" title={`Scene ${String(scene.order)} didn't render`}>
              {failure.reason}
            </Alert>
          )}
          <figure className="video-preview">
            <ScenePreview visual={scene.visual} />
            <figcaption className="screen-caption">
              Schematic drawn from the scene's visual spec. The rendered frame, with captions, appears here once the scene is rendered.
            </figcaption>
          </figure>
          <div className="video-narration">
            <div className="video-narration__head">
              <h3 className="screen-subhead">Narration</h3>
              <span className={seconds > (scene.target_seconds ?? 0) ? "video-timing video-timing--over" : "video-timing"}>
                <Icon icon={icons.narration} size="sm" />
                {formatClock(seconds)} of {formatClock(scene.target_seconds ?? 0)}
              </span>
            </div>
            {designer ? (
              scene.narration.segments.map((segment, index) => (
                <TextArea
                  key={segment.id}
                  label={`Line ${String(index + 1)}`}
                  rows={2}
                  maxLength={400}
                  defaultValue={segment.text}
                  hint={segment.pause_after_ms ? `Pause ${String(segment.pause_after_ms / 1000)} s after this line` : undefined}
                />
              ))
            ) : (
              <ol className="screen-list">
                {scene.narration.segments.map((segment) => (
                  <li key={segment.id}>{segment.text}</li>
                ))}
              </ol>
            )}
          </div>
          {scene.visual.kind === "tactical_map" && (
            <KeyValueList
              items={[
                { id: "z", term: "Zones", value: scene.visual.zones?.length ?? 0, numeric: true },
                { id: "m", term: "Markers", value: scene.visual.markers?.length ?? 0, numeric: true },
                { id: "p", term: "Paths", value: scene.visual.paths?.length ?? 0, numeric: true },
              ]}
            />
          )}
        </Panel>
      </div>
    </div>
  );
}

/** A plain preview per visual kind; tactical maps use the board schematic. */
function ScenePreview({ visual }: { visual: SceneVisual }) {
  switch (visual.kind) {
    case "tactical_map":
      return (
        <BoardSchematic
          map={visual}
          description="Your squad, a teal circle on the east edge, takes the ridge path south and round into the next circle, avoiding two enemy triangles fighting in the compound on the direct line."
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
        <div className="video-card" role="img" aria-label={`${visual.heading}: ${visual.items.map((i) => i.text).join(", ")}`}>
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
        <div className="video-card video-card--split" role="img" aria-label={`${visual.left.heading} compared with ${visual.right.heading}`}>
          {[visual.left, visual.right].map((column) => (
            <div key={column.id} className="screen-stack screen-stack--tight">
              <p className="screen-strong">
                {column.tone === "dont" ? "Avoid: " : column.tone === "do" ? "Do: " : ""}
                {column.heading}
              </p>
              <ul className="screen-list">
                {column.points.map((point) => (
                  <li key={point}>{point}</li>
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
    default:
      return (
        <div className="video-card" role="img" aria-label="Diagram or chart preview">
          <p className="screen-muted">Preview appears after rendering.</p>
        </div>
      );
  }
}
