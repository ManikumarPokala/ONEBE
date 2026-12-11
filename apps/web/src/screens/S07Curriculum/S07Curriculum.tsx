import { type ReactNode, useRef } from "react";
import { Link } from "react-router";

import {
  Alert,
  Button,
  Dialog,
  IconButton,
  icons,
  PageHeader,
  SaveStatus,
  Skeleton,
  StatusBadge,
  TextArea,
} from "../../components";
import { formatMinutes } from "../format";
import { LoadError, Loading, ReadOnlyBanner } from "../shared/parts";
import type { Course, LoadState, SaveState, User } from "../types";
import "../screens.css";
import "./S07Curriculum.css";

export interface S07CurriculumProps {
  user: User;
  state: LoadState;
  course: Course;
  save?: SaveState;
  /** A 409 on save: someone saved a newer version (UI_UX_GUIDELINES §5). */
  conflict?: { by: string; at: string; change: string };
  /** The regenerate dialog: the course, or one module by id. */
  regenerate?: { target: "course" } | { target: "module"; moduleId: string };
  regenerateInstructions?: string;
  regenerateError?: string;
  editable?: boolean;
  validationError?: string;
  onRetry?: () => void;
  onRetrySave?: () => void;
  /** Regenerate the whole curriculum, or one module when a module id is given. */
  onRegenerate?: (moduleId?: string) => void;
  onConfirmRegenerate?: () => void;
  onCancelRegenerate?: () => void;
  onInstructionsChange?: (text: string) => void;
  onConflictReview?: () => void;
  onConflictKeepMine?: () => void;
  onConflictDiscardMine?: () => void;
  onRenameModuleClick?: (moduleId: string) => void;
  onMoveModule?: (index: number, delta: -1 | 1) => void;
  onMoreModule?: (moduleId: string) => void;
  onMoveLesson?: (moduleId: string, lessonIndex: number, delta: -1 | 1) => void;
  onAddLessonClick?: (moduleId: string) => void;
  onEditLessonClick?: (moduleId: string, lessonId: string) => void;
  onAddModuleClick?: () => void;
  children?: ReactNode;
}

/**
 * S07 Curriculum editor (WIREFRAMES §2): modules and lessons in order. Titles edit in place and
 * autosave; reordering uses Move up, Move down and Move to (SC 2.5.7); regeneration states its scope.
 */
export function S07Curriculum({
  user,
  state,
  course,
  save = "saved",
  conflict,
  regenerate,
  regenerateInstructions = "",
  regenerateError,
  editable = true,
  validationError,
  onRetry,
  onRetrySave,
  onRegenerate,
  onConfirmRegenerate,
  onCancelRegenerate,
  onInstructionsChange,
  onConflictReview,
  onConflictKeepMine,
  onConflictDiscardMine,
  onRenameModuleClick,
  onMoveModule,
  onMoreModule,
  onMoveLesson,
  onAddLessonClick,
  onEditLessonClick,
  onAddModuleClick,
  children,
}: S07CurriculumProps) {
  const cancelRef = useRef<HTMLButtonElement>(null);
  const designer = user.roles.includes("designer") && editable;
  const title = course.frame?.title ?? course.input.topic;
  const base = `/courses/${course.id}`;
  const modules = course.modules ?? [];
  const objectiveText = (id: string) => course.frame?.objectives.find((o) => o.id === id)?.text ?? id;
  const target = regenerate?.target === "module" ? modules.find((m) => m.id === regenerate.moduleId) : undefined;

  const header = (
    <PageHeader
      breadcrumb={[{ label: "Courses", to: "/" }, { label: title, to: base }, { label: "Curriculum" }]}
      title="Curriculum"
      status={<StatusBadge status={course.status} />}
      meta={
        course.frame
          ? `${String(modules.length)} modules · ${String(modules.reduce((sum, m) => sum + m.lessons.length, 0))} lessons · ${formatMinutes(course.frame.duration_minutes)}`
          : undefined
      }
      aside={designer && state === "ready" ? <SaveStatus state={save} onRetry={onRetrySave} /> : undefined}
      actions={
        designer && state === "ready" ? (
          <Button variant="secondary" icon={icons.regenerate} onClick={() => onRegenerate?.()}>
            Regenerate course
          </Button>
        ) : undefined
      }
    />
  );

  if (state === "error") {
    return (
      <div className="screen">
        {header}
        <LoadError title="We couldn't load the curriculum." parent={{ to: base, label: "Back to the course" }} onRetry={onRetry} />
      </div>
    );
  }

  if (state === "loading") {
    return (
      <div className="screen">
        {header}
        <Loading label="Loading the curriculum">
          {[0, 1, 2].map((n) => (
            <div key={n} className="curriculum-module">
              <div className="curriculum-module__head">
                <Skeleton shape="heading" width="35%" />
              </div>
              <div className="curriculum-skeleton-rows">
                <Skeleton shape="text" width="70%" />
                <Skeleton shape="text" width="62%" />
                <Skeleton shape="text" width="66%" />
              </div>
            </div>
          ))}
        </Loading>
      </div>
    );
  }

  return (
    <div className="screen">
      {header}
      {!designer && <ReadOnlyBanner />}
      {designer && validationError && (
        <Alert tone="danger" announce title="Couldn't save curriculum changes">
          {validationError}
        </Alert>
      )}
      {designer && save === "error" && (
        <Alert tone="danger" announce title="Couldn't save the title of module 2">
          The connection dropped. Your edit is kept on this page; Retry sends it again.
        </Alert>
      )}

      <ol className="curriculum-modules">
        {modules.map((module, index) => (
          <li key={module.id} id={module.id} className="curriculum-module">
            <div className="curriculum-module__head">
              <div className="curriculum-module__heading">
                <span className="screen-caption">Module {module.order}</span>
                <h2 className="curriculum-module__title">
                  {module.title}
                  {designer && (
                    <IconButton
                      icon={icons.edit}
                      label={`Rename module ${String(module.order)}`}
                      className="curriculum-rename"
                      onClick={() => onRenameModuleClick?.(module.id)}
                    />
                  )}
                </h2>
                <p className="screen-small screen-muted screen-measure">{module.summary}</p>
              </div>
              {designer && (
                <div className="curriculum-module__tools">
                  <IconButton
                    icon={icons.moveUp}
                    label={`Move module ${String(module.order)} up`}
                    disabled={index === 0}
                    onClick={() => onMoveModule?.(index, -1)}
                  />
                  <IconButton
                    icon={icons.moveDown}
                    label={`Move module ${String(module.order)} down`}
                    disabled={index === modules.length - 1}
                    onClick={() => onMoveModule?.(index, 1)}
                  />
                  <IconButton
                    icon={icons.more}
                    label={`More for module ${String(module.order)}: move to, delete`}
                    onClick={() => onMoreModule?.(module.id)}
                  />
                  <Button variant="secondary" icon={icons.regenerate} onClick={() => onRegenerate?.(module.id)}>
                    Regenerate module
                  </Button>
                </div>
              )}
            </div>
            <ol className="curriculum-lessons" aria-label={`Lessons in module ${String(module.order)}`}>
              {module.lessons.map((lesson, lessonIndex) => (
                <li key={lesson.id} className="curriculum-lesson">
                  <span className="curriculum-lesson__number">
                    {module.order}.{lesson.order}
                  </span>
                  <div className="curriculum-lesson__main">
                    <Link className="screen-link" to={`${base}/lessons/${lesson.id}`}>
                      {lesson.title}
                    </Link>
                    <span className="screen-small screen-muted">{lesson.topics.join(" · ")}</span>
                  </div>
                  <ul className="screen-chips curriculum-lesson__objectives" aria-label="Objectives">
                    {lesson.objective_ids.map((id) => (
                      <li key={id} className="screen-chip" title={objectiveText(id)}>
                        {id}
                      </li>
                    ))}
                  </ul>
                  <span className="screen-small screen-numeric curriculum-lesson__minutes">
                    {lesson.estimated_minutes ? `${String(lesson.estimated_minutes)} min` : ""}
                  </span>
                  {designer && (
                    <span className="curriculum-lesson__tools">
                      {onEditLessonClick && (
                        <IconButton
                          icon={icons.edit}
                          label={`Edit lesson ${String(module.order)}.${String(lesson.order)}`}
                          onClick={() => { onEditLessonClick(module.id, lesson.id); }}
                        />
                      )}
                      <IconButton
                        icon={icons.moveUp}
                        label={`Move lesson ${String(module.order)}.${String(lesson.order)} up`}
                        disabled={lessonIndex === 0}
                        onClick={() => onMoveLesson?.(module.id, lessonIndex, -1)}
                      />
                      <IconButton
                        icon={icons.moveDown}
                        label={`Move lesson ${String(module.order)}.${String(lesson.order)} down`}
                        disabled={lessonIndex === module.lessons.length - 1}
                        onClick={() => onMoveLesson?.(module.id, lessonIndex, 1)}
                      />
                    </span>
                  )}
                </li>
              ))}
            </ol>
            {designer && (
              <div className="curriculum-module__foot">
                <Button variant="quiet" icon={icons.add} onClick={() => onAddLessonClick?.(module.id)}>
                  Add lesson to module {module.order}
                </Button>
              </div>
            )}
          </li>
        ))}
      </ol>
      {designer && onAddModuleClick && (
        <div className="screen-actions">
          <Button variant="secondary" icon={icons.add} onClick={onAddModuleClick}>
            Add module
          </Button>
        </div>
      )}
      {children}

      <Dialog
        open={Boolean(regenerate)}
        size="md"
        onClose={() => onCancelRegenerate?.()}
        title={target ? `Regenerate module ${String(target.order)}?` : "Regenerate the whole course?"}
        description={
          target
            ? `Its ${String(target.lessons.length)} lessons, slide deck and handouts are replaced. Everything else is kept, and the current version stays in the history.`
            : "Every module, lesson, assessment item and video is replaced from the same plan. The current version stays in the history."
        }
        initialFocusRef={cancelRef}
        actions={
          <>
            <Button ref={cancelRef} variant="secondary" onClick={onCancelRegenerate}>
              Cancel
            </Button>
            <Button variant="primary" icon={icons.regenerate} onClick={onConfirmRegenerate}>
              {target ? "Regenerate module" : "Regenerate course"}
            </Button>
          </>
        }
      >
        {regenerateError && (
          <Alert tone="danger" announce>
            {regenerateError}
          </Alert>
        )}
        <TextArea
          label="Instructions (optional)"
          rows={3}
          value={regenerateInstructions}
          maxLength={2000}
          hint="What should change. For example: more examples for squads that land late, and shorter lessons."
          onChange={(event) => onInstructionsChange?.(event.target.value)}
        />
      </Dialog>

      <Dialog
        open={Boolean(conflict)}
        size="md"
        onClose={() => onConflictReview?.()}
        title="Someone saved a newer version while you were editing"
        description={conflict ? `${conflict.by} saved the curriculum at ${conflict.at}. ${conflict.change}` : undefined}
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
        <p className="screen-small screen-muted">Keep mine saves your edit as a new version on top of theirs. Nothing is lost either way: both versions stay in the history.</p>
      </Dialog>
    </div>
  );
}
