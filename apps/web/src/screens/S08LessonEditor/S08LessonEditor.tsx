import type { ReactNode } from "react";
import {
  Alert,
  Button,
  Dialog,
  Icon,
  icons,
  LinkButton,
  PageHeader,
  Panel,
  SaveStatus,
  Skeleton,
} from "../../components";
import { gameLine } from "../format";
import { LoadError, Loading, Prose, ReadOnlyBanner } from "../shared/parts";
import type { Course, LessonOutline, Lesson, LoadState, SaveState, User } from "../types";
import "../screens.css";
import "./S08LessonEditor.css";

export interface S08LessonEditorProps {
  user: User;
  state: LoadState;
  course: Course;
  gameName: string;
  lesson: Lesson;
  /** Knowledge-base entries the claims cite. UI only: the knowledge base lands with E04. */
  sources: readonly { id: string; title: string }[];
  save?: SaveState;
  /** A block that failed schema validation: the message shows beside it; the last valid version stays. */
  invalidBlock?: { block: "tactical_breakdowns" | "drills"; message: string };
  editable?: boolean;
  validationError?: string;
  editorSlot?: ReactNode;
  children?: ReactNode;
  conflict?: { by: string; at: string };
  previous?: LessonOutline & { number: string };
  next?: LessonOutline & { number: string };
  onRetry?: () => void;
  onRetrySave?: () => void;
  onRegenerate?: () => void;
  onAddSource?: (claim: string) => void;
  onMarkOpinion?: (claim: string) => void;
  onConflictReview?: () => void;
  onConflictKeepMine?: () => void;
  onConflictDiscardMine?: () => void;
}

/**
 * S08 Lesson editor (WIREFRAMES §2): the lesson text with its sources, unverified claims flagged in
 * place (never by colour alone), autosave, and the next and previous lessons.
 */
export function S08LessonEditor({
  user,
  state,
  course,
  gameName,
  lesson,
  sources,
  save = "saved",
  invalidBlock,
  editable = true,
  validationError,
  editorSlot,
  children,
  conflict,
  previous,
  next,
  onRetry,
  onRetrySave,
  onRegenerate,
  onAddSource,
  onMarkOpinion,
  onConflictReview,
  onConflictKeepMine,
  onConflictDiscardMine,
}: S08LessonEditorProps) {
  const designer = user.roles.includes("designer") && editable;
  const base = `/courses/${course.id}`;
  const courseTitle = course.frame?.title ?? course.input.topic;
  const module = course.modules?.find((m) => m.id === lesson.module_id);
  const outline = module?.lessons.find((l) => l.id === lesson.id);
  const number = module && outline ? `${String(module.order)}.${String(outline.order)}` : "";
  const sourceNumber = (id: string) => sources.findIndex((s) => s.id === id) + 1;
  const verified = lesson.claims.filter((c) => c.verification.status === "verified");
  const unverified = lesson.claims.filter((c) => c.verification.status === "unverified");
  const objective = (id: string) => course.frame?.objectives.find((o) => o.id === id)?.text ?? "";

  const header = (
    <PageHeader
      breadcrumb={[
        { label: "Courses", to: "/" },
        { label: courseTitle, to: base },
        { label: "Curriculum", to: `${base}/curriculum` },
        { label: `${number} ${lesson.title}` },
      ]}
      title={`${number} ${lesson.title}`}
      meta={`Module ${String(module?.order ?? "")}: ${module?.title ?? ""} · ${String(lesson.estimated_minutes ?? "")} min · ${gameLine(gameName, lesson.game_patch_version)} · version ${String(lesson.meta.version)}`}
      aside={designer && state === "ready" ? <SaveStatus state={save} onRetry={onRetrySave} /> : undefined}
      actions={
        <>
          <LinkButton to={`${base}/preview/${lesson.id}`} variant="secondary" icon={icons.preview}>
            Preview lesson
          </LinkButton>
          <LinkButton to={`${base}/lessons/${lesson.id}/video`} variant="secondary" icon={icons.video}>
            Open video
          </LinkButton>
          {designer && (
            <Button variant="secondary" icon={icons.regenerate} onClick={onRegenerate}>
              Regenerate lesson
            </Button>
          )}
        </>
      }
    />
  );

  if (state === "error") {
    return (
      <div className="screen">
        {header}
        <LoadError title="We couldn't load this lesson." parent={{ to: `${base}/curriculum`, label: "Back to the curriculum" }} onRetry={onRetry} />
      </div>
    );
  }

  if (state === "loading") {
    return (
      <div className="screen">
        {header}
        <Loading label="Loading the lesson" className="screen-columns">
          <div className="lesson-skeleton">
            <Skeleton shape="heading" width="45%" />
            {[92, 88, 95, 60, 0, 90, 85, 70].map((w, i) => (w ? <Skeleton key={i} shape="text" width={`${String(w)}%`} /> : <span key={i} />))}
          </div>
          <Skeleton shape="block" height="calc(var(--onebe-space-80) + var(--onebe-space-80))" />
        </Loading>
      </div>
    );
  }

  return (
    <div className="screen">
      {header}
      {!designer && <ReadOnlyBanner />}
      {designer && validationError && (
        <Alert tone="danger" announce title="Validation error">
          {validationError}
        </Alert>
      )}

      <div className="screen-columns">
        <div className="screen-stack screen-stack--loose">
          <article className="lesson-sheet" aria-label="Lesson text">
            {editorSlot}
            <p className="lesson-objectives">
              <span className="screen-small screen-muted">Objectives</span>
              {lesson.objective_ids.map((id) => (
                <span key={id} className="lesson-objective">
                  <span className="screen-chip">{id}</span>
                  <span className="screen-small">{objective(id)}</span>
                </span>
              ))}
            </p>
            <Prose text={lesson.explanation} headingLevel={3} />

            {unverified.map((claim) => (
              <aside key={claim.text} className="lesson-claim" aria-label="Unverified claim">
                <Icon icon={icons.unverified} />
                <div className="screen-stack screen-stack--tight">
                  <p>
                    <span className="screen-strong">Unverified: </span>
                    <q>{claim.text}</q>
                  </p>
                  {claim.verification.note && <p className="screen-small screen-muted">{claim.verification.note}</p>}
                  {designer && (
                    <div className="screen-actions">
                      <Button variant="secondary" icon={icons.source} onClick={() => onAddSource?.(claim.text)}>
                        Add a source
                      </Button>
                      <Button variant="quiet" onClick={() => onMarkOpinion?.(claim.text)}>
                        Mark as opinion
                      </Button>
                    </div>
                  )}
                </div>
              </aside>
            ))}

            <section className="lesson-block" aria-labelledby="examples-title">
              <h3 id="examples-title" className="lesson-block__title">
                Example
              </h3>
              {lesson.examples.map((example) => (
                <div key={example.title} className="screen-stack screen-stack--tight">
                  <p className="screen-strong">{example.title}</p>
                  <p className="screen-measure">{example.body}</p>
                </div>
              ))}
            </section>

            <section className="lesson-block" aria-labelledby="breakdown-title">
              <h3 id="breakdown-title" className="lesson-block__title">
                Tactical breakdown
              </h3>
              {invalidBlock?.block === "tactical_breakdowns" && (
                <Alert tone="danger" announce>
                  {invalidBlock.message}
                </Alert>
              )}
              {lesson.tactical_breakdowns.map((item) => (
                <div key={item.title} className="screen-stack screen-stack--tight">
                  <p className="screen-strong">{item.title}</p>
                  <p className="screen-measure screen-muted">{item.situation}</p>
                  <ol className="screen-list">
                    {item.steps.map((stepText, index) => (
                      <li key={stepText} className={invalidBlock?.block === "tactical_breakdowns" && index === 1 ? "lesson-invalid" : undefined}>
                        {invalidBlock?.block === "tactical_breakdowns" && index === 1 ? <span className="screen-muted">(empty step)</span> : stepText}
                      </li>
                    ))}
                  </ol>
                  <p className="lesson-takeaway">
                    <span className="screen-strong">Key takeaway: </span>
                    {item.key_takeaway}
                  </p>
                </div>
              ))}
            </section>

            <section className="lesson-block" aria-labelledby="drill-title">
              <h3 id="drill-title" className="lesson-block__title">
                Drill
              </h3>
              {invalidBlock?.block === "drills" && (
                <Alert tone="danger" announce>
                  {invalidBlock.message}
                </Alert>
              )}
              {lesson.drills.map((drill) => (
                <div key={drill.title} className="screen-stack screen-stack--tight">
                  <p className="screen-strong">
                    {drill.title}{" "}
                    <span className="screen-small screen-muted">
                      · {drill.duration_minutes} min{drill.repetitions ? ` · ${String(drill.repetitions)} rounds` : ""}
                    </span>
                  </p>
                  <ol className="screen-list">
                    {drill.instructions.map((line) => (
                      <li key={line}>{line}</li>
                    ))}
                  </ol>
                  <p className="screen-small">
                    <span className="screen-strong">Done when: </span>
                    {drill.success_criteria}
                  </p>
                </div>
              ))}
            </section>
          </article>

          <nav className="screen-actions screen-actions--split" aria-label="Other lessons">
            {previous ? (
              <LinkButton to={`${base}/lessons/${previous.id}`} variant="secondary" icon={icons.previous}>
                {previous.number} {previous.title}
              </LinkButton>
            ) : (
              <span />
            )}
            {next && (
              <LinkButton to={`${base}/lessons/${next.id}`} variant="secondary" icon={icons.next} className="lesson-next">
                {next.number} {next.title}
              </LinkButton>
            )}
          </nav>
        </div>

        <div className="screen-stack screen-stack--loose">
          <Panel title="Sources" description="Game pack knowledge base">
            <ol className="lesson-sources">
              {sources.map((source, index) => (
                <li key={source.id}>
                  <span className="lesson-sources__number" aria-hidden="true">
                    {index + 1}
                  </span>
                  <span className="screen-stack screen-stack--tight">
                    <span className="screen-small screen-strong">{source.title}</span>
                    <span className="screen-caption">{source.id}</span>
                  </span>
                </li>
              ))}
            </ol>
          </Panel>
          <Panel title="Claims" description={`${String(verified.length)} verified · ${String(unverified.length)} unverified`}>
            <ul className="lesson-claims">
              {lesson.claims.map((claim) => {
                const ok = claim.verification.status === "verified";
                return (
                  <li key={claim.text} className={ok ? "lesson-claims__ok" : "lesson-claims__open"}>
                    <Icon icon={ok ? icons.success : icons.unverified} size="sm" />
                    <span className="screen-small">
                      <span className="onebe-visually-hidden">{ok ? "Verified: " : "Unverified: "}</span>
                      {claim.text}
                      {ok && claim.verification.source_ids && (
                        <span className="screen-muted"> [{claim.verification.source_ids.map(sourceNumber).join(", ")}]</span>
                      )}
                    </span>
                  </li>
                );
              })}
            </ul>
          </Panel>
        </div>
      </div>

      <Dialog
        open={Boolean(conflict)}
        size="md"
        onClose={() => onConflictReview?.()}
        title="Someone saved a newer version while you were editing"
        description={conflict ? `${conflict.by} saved this lesson at ${conflict.at}. Your last edit to the tactical breakdown isn't saved yet.` : undefined}
        actions={
          <>
            <Button variant="secondary" icon={icons.delete} onClick={onConflictDiscardMine}>
              Discard mine
            </Button>
            <Button variant="secondary" icon={icons.versionHistory} onClick={onConflictReview}>
              Review their changes
            </Button>
            <Button variant="primary" onClick={onConflictKeepMine}>
              Keep mine
            </Button>
          </>
        }
      >
        <p className="screen-small screen-muted">Keep mine saves your edit as a new version on top of theirs. Both versions stay in the history.</p>
      </Dialog>
      {children}
    </div>
  );
}
