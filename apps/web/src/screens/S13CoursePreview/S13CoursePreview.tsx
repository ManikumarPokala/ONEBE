import { Link } from "react-router";

import { Icon, icons, LinkButton, PageHeader, Skeleton, type IconName } from "../../components";
import { formatMinutes } from "../format";
import { LoadError, Loading, Prose } from "../shared/parts";
import type { AssessmentItem, Course, Lesson, LoadState, User } from "../types";
import "../screens.css";
import "./S13CoursePreview.css";

export interface S13MediaPreview {
  videoUrl?: string;
  posterUrl?: string;
  vttUrl?: string;
  videoTitle?: string;
  diagramUrl?: string;
  diagramTitle?: string;
  videoWorkspaceTo: string;
  exportTo: string;
}

export interface S13CoursePreviewProps {
  user: User;
  state: LoadState;
  course: Course;
  /** The lesson being previewed (`getLesson`). */
  lesson: Lesson;
  /** Knowledge-base entries the lesson cites, in citation order. */
  sources: readonly { id: string; title: string }[];
  /** This lesson's assessment items (`listAssessmentItems`, filtered by lesson). */
  items: readonly AssessmentItem[];
  /** Optional live media links resolved from GET /api/v1/courses/{id}/assets. */
  mediaPreview?: S13MediaPreview;
  onRetry?: () => void;
}

interface MediaSlot {
  icon: IconName;
  title: string;
  detail: string;
}

/**
 * S13 Course preview (WIREFRAMES §2): the course as learners see it, one lesson at a time, with the
 * contents beside it and previous and next lesson below. Until media files can be shown (gap G11),
 * each media slot is a placeholder that names what will appear and when, never a broken embed.
 */
const EMPTY_WEBVTT_DATA_URI = "data:text/vtt;charset=utf-8,WEBVTT%0A";

export function S13CoursePreview({
  user,
  state,
  course,
  lesson,
  sources,
  items,
  mediaPreview,
  onRetry,
}: S13CoursePreviewProps) {
  const designer = user.roles.includes("designer");
  const base = `/courses/${course.id}`;
  const title = course.frame?.title ?? course.input.topic;
  const flat = (course.modules ?? []).flatMap((module) =>
    module.lessons.map((l) => ({ id: l.id, number: `${String(module.order)}.${String(l.order)}`, title: l.title })),
  );
  const index = flat.findIndex((l) => l.id === lesson.id);
  const current = flat[index];
  const previous = index > 0 ? flat[index - 1] : undefined;
  const next = index >= 0 ? flat[index + 1] : undefined;
  const objective = (id: string) => course.frame?.objectives.find((o) => o.id === id)?.text ?? id;
  const sourceNumber = (id: string) => sources.findIndex((s) => s.id === id) + 1;
  const verified = lesson.claims.filter((claim) => claim.verification.status === "verified");

  const header = (
    <PageHeader
      breadcrumb={[{ label: "Courses", to: "/" }, { label: title, to: base }, { label: "Preview" }]}
      title="Preview"
      meta="The course as learners see it."
      actions={
        designer ? (
          <LinkButton to={`${base}/lessons/${lesson.id}`} variant="secondary" icon={icons.edit}>
            Back to editing
          </LinkButton>
        ) : undefined
      }
    />
  );

  if (state === "error") {
    return (
      <div className="screen">
        {header}
        <LoadError title="We couldn't load the preview." onRetry={onRetry} parent={{ to: base, label: "Back to the course" }} />
      </div>
    );
  }

  const contents = (
    <nav aria-label="Course contents" className="preview-contents">
      <h2 className="screen-subhead">Contents</h2>
      <ol className="preview-contents__modules">
        {(course.modules ?? []).map((module) => (
          <li key={module.id}>
            <span className="preview-contents__module">
              <span className="screen-numeric">{module.order}</span> {module.title}
            </span>
            <ol className="preview-contents__lessons">
              {module.lessons.map((l) => {
                const here = l.id === lesson.id;
                return (
                  <li key={l.id}>
                    <Link
                      to={`${base}/preview/${l.id}`}
                      className={here ? "preview-contents__lesson preview-contents__lesson--current" : "preview-contents__lesson"}
                      aria-current={here ? "page" : undefined}
                    >
                      <span className="screen-numeric">
                        {module.order}.{l.order}
                      </span>
                      <span>{l.title}</span>
                    </Link>
                  </li>
                );
              })}
            </ol>
          </li>
        ))}
      </ol>
    </nav>
  );

  if (state === "loading") {
    return (
      <div className="screen">
        {header}
        <Loading label="Loading the preview" className="screen-columns screen-columns--rail">
          <Skeleton shape="block" height="calc(var(--onebe-layout-form-width) - var(--onebe-space-40))" />
          <div className="preview-page">
            <Skeleton shape="heading" width="50%" />
            <Skeleton shape="block" height="calc(var(--onebe-space-80) + var(--onebe-space-80) + var(--onebe-space-80))" />
            {[94, 90, 96, 72].map((w) => (
              <Skeleton key={w} shape="text" width={`${String(w)}%`} />
            ))}
          </div>
        </Loading>
      </div>
    );
  }

  const mediaSlots: MediaSlot[] = [
    { icon: "slides", title: "Module slide deck", detail: `Module ${current?.number.split(".")[0] ?? ""} deck, opened at this lesson's slides` },
    { icon: "handout", title: "Lesson handout", detail: "A printable summary with the drill" },
    { icon: "diagram", title: "Diagrams", detail: "The rotation paths from the tactical breakdown" },
  ];

  return (
    <div className="screen">
      {header}
      <div className="screen-columns screen-columns--rail">
        {contents}
        <div className="screen-stack screen-stack--loose">
          <article className="preview-page" aria-labelledby="preview-lesson-title">
            <header className="preview-page__head">
              <p className="screen-small screen-muted">
                Lesson {current?.number ?? ""} · {formatMinutes(lesson.estimated_minutes ?? 0)}
              </p>
              <h2 id="preview-lesson-title" className="preview-page__title">
                {lesson.title}
              </h2>
              <ul className="screen-plain-list preview-page__objectives" aria-label="In this lesson you will">
                {lesson.objective_ids.map((id) => (
                  <li key={id}>
                    <Icon icon={icons.checked} size="sm" />
                    {objective(id)}
                  </li>
                ))}
              </ul>
            </header>

            {mediaPreview ? (
              mediaPreview.videoUrl ? (
                <div className="preview-video-block">
                  <div className="preview-video-frame">
                    <video
                      className="preview-video-player"
                      controls
                      preload="metadata"
                      src={mediaPreview.videoUrl}
                      poster={mediaPreview.posterUrl}
                      aria-label={mediaPreview.videoTitle ?? `${lesson.title} video`}
                    >
                      <track
                        kind="captions"
                        srcLang="en"
                        label={mediaPreview.vttUrl ? "English" : "English (captions pending)"}
                        src={mediaPreview.vttUrl ?? EMPTY_WEBVTT_DATA_URI}
                        default
                      />
                    </video>
                  </div>
                  <div className="screen-actions">
                    <LinkButton to={mediaPreview.videoWorkspaceTo} variant="secondary" icon={icons.video}>
                      Open Video workspace
                    </LinkButton>
                  </div>
                </div>
              ) : (
                <div className="preview-placeholder preview-placeholder--wide">
                  <Icon icon={icons.video} size="lg" />
                  <p className="screen-strong">Lesson video</p>
                  <p className="screen-small screen-muted">
                    Not generated yet. Open Video workspace to generate this lesson&apos;s storyboard, captions,
                    diagrams, and 1080p MP4.
                  </p>
                  <LinkButton to={mediaPreview.videoWorkspaceTo} variant="secondary" icon={icons.video}>
                    Open Video workspace
                  </LinkButton>
                </div>
              )
            ) : (
              <MediaPlaceholder
                icon="video"
                title="Lesson video"
                detail={`About ${String(course.plan?.media_plan.target_video_minutes ?? 3)} minutes, with narration and subtitles.`}
                wide
              />
            )}

            <Prose text={lesson.explanation} headingLevel={3} />

            {lesson.examples.map((example) => (
              <section key={example.title} className="preview-block" aria-label={`Example: ${example.title}`}>
                <p className="preview-block__label">Example</p>
                <p className="screen-strong">{example.title}</p>
                <p className="screen-measure">{example.body}</p>
              </section>
            ))}

            {lesson.tactical_breakdowns.map((item) => (
              <section key={item.title} className="preview-block" aria-label={`Tactical breakdown: ${item.title}`}>
                <p className="preview-block__label">Tactical breakdown</p>
                <p className="screen-strong">{item.title}</p>
                <p className="screen-measure screen-muted">{item.situation}</p>
                <ol className="screen-list">
                  {item.steps.map((stepText) => (
                    <li key={stepText}>{stepText}</li>
                  ))}
                </ol>
                <p className="preview-takeaway">{item.key_takeaway}</p>
              </section>
            ))}

            {lesson.drills.map((drill) => (
              <section key={drill.title} className="preview-block" aria-label={`Drill: ${drill.title}`}>
                <p className="preview-block__label">
                  Drill · {drill.duration_minutes} min{drill.repetitions ? ` · ${String(drill.repetitions)} rounds` : ""}
                </p>
                <p className="screen-strong">{drill.title}</p>
                <ol className="screen-list">
                  {drill.instructions.map((line) => (
                    <li key={line}>{line}</li>
                  ))}
                </ol>
                <p className="screen-small">
                  <span className="screen-strong">Done when: </span>
                  {drill.success_criteria}
                </p>
              </section>
            ))}

            <section className="preview-media" aria-labelledby="preview-media-title">
              <h3 id="preview-media-title" className="screen-subhead">
                Also with this lesson
              </h3>
              {mediaPreview ? (
                <div className="preview-media__grid">
                  <div className="preview-placeholder">
                    <Icon icon={icons.slides} size="md" />
                    <p className="screen-strong">Module slide deck</p>
                    <p className="screen-small screen-muted">
                      Packaged as PPTX and PDF inside the approved course Export ZIP.
                    </p>
                    <LinkButton to={mediaPreview.exportTo} variant="quiet" icon={icons.download}>
                      Open Export
                    </LinkButton>
                  </div>
                  <div className="preview-placeholder">
                    <Icon icon={icons.handout} size="md" />
                    <p className="screen-strong">Lesson handout</p>
                    <p className="screen-small screen-muted">
                      Packaged as a printable multi-page PDF inside the approved course Export ZIP.
                    </p>
                    <LinkButton to={mediaPreview.exportTo} variant="quiet" icon={icons.download}>
                      Open Export
                    </LinkButton>
                  </div>
                  <div className="preview-placeholder">
                    <Icon icon={icons.diagram} size="md" />
                    <p className="screen-strong">Diagrams</p>
                    {mediaPreview.diagramUrl ? (
                      <>
                        <img
                          className="preview-diagram-img"
                          src={mediaPreview.diagramUrl}
                          alt={mediaPreview.diagramTitle ?? `${lesson.title} diagram`}
                        />
                        <LinkButton to={mediaPreview.videoWorkspaceTo} variant="quiet" icon={icons.video}>
                          Open Video workspace
                        </LinkButton>
                      </>
                    ) : (
                      <>
                        <p className="screen-small screen-muted">
                          Generated alongside the lesson storyboard in Video workspace.
                        </p>
                        <LinkButton to={mediaPreview.videoWorkspaceTo} variant="quiet" icon={icons.video}>
                          Open Video workspace
                        </LinkButton>
                      </>
                    )}
                  </div>
                </div>
              ) : (
                <div className="preview-media__grid">
                  {mediaSlots.map((slot) => (
                    <MediaPlaceholder key={slot.title} {...slot} />
                  ))}
                </div>
              )}
            </section>

            {items.length > 0 && (
              <section className="preview-check" aria-labelledby="preview-check-title">
                <h3 id="preview-check-title" className="screen-subhead">
                  Check your understanding
                </h3>
                <ol className="preview-check__items">
                  {items.map((item) => (
                    <li key={item.id} className="screen-stack screen-stack--tight">
                      <p className="screen-measure">{item.stem}</p>
                      {item.options && (
                        <ul className="preview-check__options">
                          {item.options.map((option) => (
                            <li key={option.id}>
                              <span className="preview-check__box" aria-hidden="true" />
                              {option.text}
                            </li>
                          ))}
                        </ul>
                      )}
                      {item.type === "short_answer" && <p className="screen-small screen-muted">Answer in two or three sentences.</p>}
                    </li>
                  ))}
                </ol>
              </section>
            )}

            {verified.length > 0 && (
              <section className="preview-sources" aria-labelledby="preview-sources-title">
                <h3 id="preview-sources-title" className="screen-subhead">
                  Sources
                </h3>
                <ol className="screen-list">
                  {sources.map((source) => (
                    <li key={source.id} value={sourceNumber(source.id)}>
                      {source.title}
                    </li>
                  ))}
                </ol>
              </section>
            )}
          </article>

          <nav className="screen-actions screen-actions--split" aria-label="Other lessons">
            {previous ? (
              <LinkButton to={`${base}/preview/${previous.id}`} variant="secondary" icon={icons.previous}>
                Previous: {previous.number} {previous.title}
              </LinkButton>
            ) : (
              <span />
            )}
            {next && (
              <LinkButton to={`${base}/preview/${next.id}`} variant="secondary" icon={icons.next} className="preview-next">
                Next: {next.number} {next.title}
              </LinkButton>
            )}
          </nav>
        </div>
      </div>
    </div>
  );
}

/** A media slot before media files can be shown (gap G11): what will appear, and when. */
function MediaPlaceholder({ icon, title, detail, wide = false }: MediaSlot & { wide?: boolean }) {
  return (
    <div className={wide ? "preview-placeholder preview-placeholder--wide" : "preview-placeholder"}>
      <Icon icon={icons[icon]} size={wide ? "lg" : "md"} />
      <p className="screen-strong">{title}</p>
      <p className="screen-small screen-muted">{detail}</p>
      <p className="screen-caption">Shown here after media generation.</p>
    </div>
  );
}
