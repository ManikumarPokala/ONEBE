import { type ReactNode, useRef } from "react";

import {
  Alert,
  Button,
  Dialog,
  EmptyState,
  Icon,
  IconButton,
  icons,
  PageHeader,
  SaveStatus,
  Select,
  Skeleton,
} from "../../components";
import { ASSESSMENT_TYPE_LABELS, SKILL_LEVEL_LABELS } from "../format";
import { LoadError, Loading, ReadOnlyBanner } from "../shared/parts";
import type { AssessmentItem, Course, LoadState, SaveState, User } from "../types";
import "../../components/internal/utilities.css";
import "../screens.css";
import "./S09Assessments.css";

export interface S09AssessmentsProps {
  user: User;
  state: LoadState;
  course: Course;
  /** `listAssessmentItems` for the chosen module. */
  items: readonly AssessmentItem[];
  moduleId: string;
  /** The open item; the rest are collapsed. */
  openItemId?: string;
  save?: SaveState;
  /** The delete confirmation, naming the item by its number. */
  confirmDelete?: number;
  editable?: boolean;
  validationError?: string;
  onModuleChange?: (moduleId: string) => void;
  onAddItem?: () => void;
  onEditItem?: (id: string) => void;
  onMoveItem?: (id: string, delta: -1 | 1) => void;
  onOpenItem?: (id: string) => void;
  children?: ReactNode;
  onRegenerateItem?: (id: string) => void;
  onDeleteItem?: (id: string) => void;
  onConfirmDelete?: () => void;
  onCancelDelete?: () => void;
  onRetry?: () => void;
  onRetrySave?: () => void;
}

/**
 * S09 Assessment builder (WIREFRAMES §2): each item with its type, objective and difficulty, and a
 * coverage line that flags objectives with no items.
 */
export function S09Assessments({
  user,
  state,
  course,
  items,
  moduleId,
  openItemId,
  save = "saved",
  confirmDelete,
  editable = true,
  validationError,
  onModuleChange,
  onAddItem,
  onEditItem,
  onMoveItem,
  onOpenItem,
  onRegenerateItem,
  onDeleteItem,
  onConfirmDelete,
  onCancelDelete,
  onRetry,
  onRetrySave,
  children,
}: S09AssessmentsProps) {
  const cancelRef = useRef<HTMLButtonElement>(null);
  const designer = user.roles.includes("designer") && editable;
  const base = `/courses/${course.id}`;
  const title = course.frame?.title ?? course.input.topic;
  const modules = course.modules ?? [];
  const module = modules.find((m) => m.id === moduleId);
  const objectives = course.frame?.objectives ?? [];
  const count = (objectiveId: string) => items.filter((item) => item.objective_ids.includes(objectiveId)).length;

  const header = (
    <PageHeader
      breadcrumb={[{ label: "Courses", to: "/" }, { label: title, to: base }, { label: "Assessments" }]}
      title="Assessments"
      meta={module ? `Module ${String(module.order)}: ${module.title} · ${String(items.length)} items` : undefined}
      aside={designer && state === "ready" ? <SaveStatus state={save} onRetry={onRetrySave} /> : undefined}
      actions={
        designer && state === "ready" ? (
          <Button variant="primary" icon={icons.add} onClick={onAddItem}>
            Add item
          </Button>
        ) : undefined
      }
    />
  );

  if (state === "error") {
    return (
      <div className="screen">
        {header}
        <LoadError title="We couldn't load the assessment items." parent={{ to: base, label: "Back to the course" }} onRetry={onRetry} />
      </div>
    );
  }

  const moduleSelect = (
    <div className="assess-toolbar">
      <Select
        label="Module"
        value={moduleId}
        options={modules.map((m) => ({ value: m.id, label: `Module ${String(m.order)}: ${m.title}` }))}
        onChange={(event) => onModuleChange?.(event.target.value)}
      />
    </div>
  );

  if (state === "loading") {
    return (
      <div className="screen">
        {header}
        {moduleSelect}
        <Loading label="Loading assessment items">
          {[0, 1, 2].map((n) => (
            <div key={n} className="assess-item">
              <div className="assess-item__head">
                <Skeleton shape="text" width="40%" />
              </div>
              <div className="assess-item__body">
                <Skeleton shape="text" />
                <Skeleton shape="text" width="80%" />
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
        <Alert tone="danger" announce title="Validation error">
          {validationError}
        </Alert>
      )}
      {moduleSelect}

      {items.length === 0 ? (
        <div className="assess-empty">
          <EmptyState
            illustration="results"
            title="No assessment items in this module yet"
            description={
              designer
                ? "Add an item by hand, or regenerate the module to write a new set mapped to its objectives."
                : "The Course Designer hasn't added items to this module yet."
            }
            action={
              designer ? (
                <Button variant="secondary" icon={icons.add} onClick={onAddItem}>
                  Add item
                </Button>
              ) : undefined
            }
          />
        </div>
      ) : (
        <ol className="assess-items">
          {items.map((item, index) => {
            const open = item.id === openItemId;
            const label = `${String(index + 1)} ${ASSESSMENT_TYPE_LABELS[item.type]}`;
            return (
              <li key={item.id} className={open ? "assess-item assess-item--open" : "assess-item"}>
                <div className="assess-item__head">
                  <h2 className="assess-item__title">
                    <span className="assess-item__number">{index + 1}</span>
                    {ASSESSMENT_TYPE_LABELS[item.type]}
                  </h2>
                  <ul className="screen-chips">
                    {item.objective_ids.map((id) => (
                      <li key={id} className="screen-chip">
                        {id}
                      </li>
                    ))}
                    {item.difficulty && <li className="screen-chip">{SKILL_LEVEL_LABELS[item.difficulty]}</li>}
                  </ul>
                  <div className="assess-item__tools">
                    {!open && (
                      <Button variant="quiet" icon={icons.expand} onClick={() => onOpenItem?.(item.id)} aria-label={`Open item ${label}`}>
                        Open
                      </Button>
                    )}
                    {designer && open && onMoveItem && (
                      <>
                        <IconButton
                          icon={icons.moveUp}
                          label={`Move item ${String(index + 1)} up`}
                          disabled={index === 0}
                          onClick={() => { onMoveItem(item.id, -1); }}
                        />
                        <IconButton
                          icon={icons.moveDown}
                          label={`Move item ${String(index + 1)} down`}
                          disabled={index === items.length - 1}
                          onClick={() => { onMoveItem(item.id, 1); }}
                        />
                      </>
                    )}
                    {designer && open && <IconButton icon={icons.more} label={`More for item ${String(index + 1)}: move, duplicate`} />}
                  </div>
                </div>
                {open ? (
                  <div className="assess-item__body">
                    {item.stem ? (
                      <p className="screen-measure">{item.stem}</p>
                    ) : (
                      <div className="screen-stack screen-stack--tight">
                        {item.title && <p className="screen-strong">{item.title}</p>}
                        {item.brief && <p className="screen-measure">{item.brief}</p>}
                      </div>
                    )}
                    {item.options && (
                      <ul className="assess-options" aria-label="Options">
                        {item.options.map((option) => (
                          <li key={option.id} className={option.correct ? "assess-option assess-option--correct" : "assess-option"}>
                            <span className="assess-option__letter" aria-hidden="true">
                              {option.id.toUpperCase()}
                            </span>
                            <span className="screen-stack screen-stack--tight">
                              <span>
                                <span className="onebe-visually-hidden">Option {option.id.toUpperCase()}: </span>
                                {option.text}
                              </span>
                              <span className="screen-small screen-muted">{option.rationale}</span>
                            </span>
                            {option.correct && (
                              <span className="assess-option__correct">
                                <Icon icon={icons.success} size="sm" />
                                Correct
                              </span>
                            )}
                          </li>
                        ))}
                      </ul>
                    )}
                    {item.model_answer && (
                      <div className="screen-stack screen-stack--tight">
                        <p className="screen-small screen-strong">Model answer</p>
                        <p className="screen-measure">{item.model_answer}</p>
                      </div>
                    )}
                    {item.marking_points && (
                      <div className="screen-stack screen-stack--tight">
                        <p className="screen-small screen-strong">Marking points</p>
                        <ul className="screen-list">
                          {item.marking_points.map((point) => (
                            <li key={point}>{point}</li>
                          ))}
                        </ul>
                      </div>
                    )}
                    {item.explanation && (
                      <p className="assess-explanation">
                        <span className="screen-strong">Explanation: </span>
                        {item.explanation}
                      </p>
                    )}
                    {designer && (
                      <div className="screen-actions screen-actions--end">
                        <Button variant="secondary" icon={icons.edit} onClick={() => onEditItem?.(item.id)}>
                          Edit item
                        </Button>
                        <Button variant="secondary" icon={icons.regenerate} onClick={() => onRegenerateItem?.(item.id)}>
                          Regenerate item
                        </Button>
                        <Button variant="secondary" icon={icons.delete} onClick={() => onDeleteItem?.(item.id)}>
                          Delete item
                        </Button>
                      </div>
                    )}
                  </div>
                ) : (
                  <p className="assess-item__summary screen-small">{item.stem ?? item.title}</p>
                )}
              </li>
            );
          })}
        </ol>
      )}

      <section className="assess-coverage" aria-labelledby="coverage-title">
        <h2 id="coverage-title" className="screen-subhead">
          Objective coverage in this module
        </h2>
        <ul className="assess-coverage__list">
          {objectives.map((objective) => {
            const n = count(objective.id);
            return (
              <li key={objective.id} className={n === 0 ? "assess-coverage__item assess-coverage__item--gap" : "assess-coverage__item"}>
                {n === 0 && <Icon icon={icons.warning} size="sm" />}
                <span className="screen-strong">{objective.id}</span>
                <span className="screen-numeric">{n === 0 ? "no items" : `${String(n)} ${n === 1 ? "item" : "items"}`}</span>
              </li>
            );
          })}
        </ul>
      </section>

      <Dialog
        open={confirmDelete !== undefined}
        onClose={() => onCancelDelete?.()}
        title={`Delete assessment item ${String(confirmDelete ?? "")}?`}
        description="It's removed from the module and from the export. The deleted version stays in the history."
        initialFocusRef={cancelRef}
        actions={
          <>
            <Button ref={cancelRef} variant="secondary" onClick={onCancelDelete}>
              Cancel
            </Button>
            <Button variant="danger" icon={icons.delete} onClick={onConfirmDelete}>
              Delete item {confirmDelete}
            </Button>
          </>
        }
      />
      {children}
    </div>
  );
}
