import { useRef } from "react";

import {
  Alert,
  Button,
  Dialog,
  EmptyState,
  IconButton,
  icons,
  KeyValueList,
  LinkButton,
  PageHeader,
  Panel,
  RadioGroup,
  StepIndicator,
  TextArea,
  TextField,
} from "../../components";
import { gameLine, SKILL_LEVEL_LABELS } from "../format";
import { LIMITS, type GamePackSummary, type SkillLevel } from "../types";
import "../screens.css";
import "./S03CourseWizard.css";

/** The seven inputs while they are being written (course-input.schema.json). */
export interface CourseInputDraft {
  game: string;
  topic: string;
  target_audience: string;
  skill_level: SkillLevel | "";
  region: string;
  language: "en";
  learning_objectives: string[];
}

const WIZARD_STEPS = [
  { id: "game", label: "Game" },
  { id: "topic", label: "Topic and audience" },
  { id: "level", label: "Level and region" },
  { id: "objectives", label: "Objectives" },
  { id: "check", label: "Check" },
] as const;

export interface S03CourseWizardProps {
  /** Enabled game packs only (`listGamePacks`). */
  gamePacks: readonly GamePackSummary[];
  /** 0 to 4: Game, Topic and audience, Level and region, Objectives, Check. */
  step: number;
  values: CourseInputDraft;
  /** Field errors by input name, from `Problem.errors` (path) or the browser checks. */
  errors?: Readonly<Record<string, string>>;
  /** pending: Continue to plan is creating the draft. error: it failed; inputs are kept. */
  submit?: "idle" | "pending" | "error";
  /** The Cancel confirmation is open. */
  confirmCancel?: boolean;
  onChange?: (values: CourseInputDraft) => void;
  onStepSelect?: (step: number) => void;
  onNext?: () => void;
  onBack?: () => void;
  onSubmit?: () => void;
  onCancel?: () => void;
  onKeepEditing?: () => void;
  onDiscard?: () => void;
}

const LEVEL_HINTS: Record<SkillLevel, string> = {
  beginner: "New to ranked play; still learning the basics",
  intermediate: "Plays ranked regularly; knows the basics, loses close matches",
  advanced: "Strong in ranked; ready for team tactics in detail",
  pro: "Competitive or semi-pro squads",
};

const left = (value: string, max: number) => `${String(Math.max(0, max - value.length))} characters left`;

/**
 * S03 Course wizard (WIREFRAMES §2): the seven inputs in five short steps. Continue to plan creates
 * the draft and starts the planning run (`createCourse`, then `startGeneration` with stage plan).
 */
export function S03CourseWizard({
  gamePacks,
  step,
  values,
  errors = {},
  submit = "idle",
  confirmCancel = false,
  onChange,
  onStepSelect,
  onNext,
  onBack,
  onSubmit,
  onCancel,
  onKeepEditing,
  onDiscard,
}: S03CourseWizardProps) {
  const keepRef = useRef<HTMLButtonElement>(null);
  const enabled = gamePacks.filter((pack) => pack.enabled);
  const set = (patch: Partial<CourseInputDraft>) => onChange?.({ ...values, ...patch });
  const pack = enabled.find((p) => p.id === values.game);
  const objectives = values.learning_objectives;

  const header = (
    <PageHeader
      breadcrumb={[{ label: "Courses", to: "/" }, { label: "New course" }]}
      title="New course"
      meta="Seven inputs. ONEBE drafts a plan from them, and you check the plan before anything is generated."
      actions={
        enabled.length > 0 && (
          <Button variant="secondary" icon={icons.close} onClick={onCancel}>
            Cancel
          </Button>
        )
      }
    />
  );

  if (enabled.length === 0) {
    return (
      <div className="screen">
        {header}
        <div className="wizard-empty">
          <EmptyState
            illustration="courses"
            title="No game pack is enabled yet"
            description="An Admin enables game packs in Settings. Ask an Admin on your team, then come back to create the course."
            action={
              <LinkButton to="/" variant="secondary" icon={icons.courses}>
                Back to courses
              </LinkButton>
            }
          />
        </div>
      </div>
    );
  }

  const current = WIZARD_STEPS[step] ?? WIZARD_STEPS[0];
  const next = WIZARD_STEPS[step + 1];

  let body;
  switch (current.id) {
    case "game":
      body = (
        <>
          <RadioGroup
            legend="Game"
            name="game"
            required
            value={values.game}
            error={errors.game}
            options={enabled.map((p) => ({ value: p.id, label: p.name, hint: `Patch ${p.patch_version}` }))}
            onChange={(game) => {
              set({ game });
            }}
          />
          <p className="screen-small screen-muted">
            Only enabled game packs are listed. The course is written for the pack's current patch, and the patch stays with the course.
          </p>
        </>
      );
      break;
    case "topic":
      body = (
        <>
          <TextField
            label="Topic"
            required
            value={values.topic}
            maxLength={LIMITS.topic}
            error={errors.topic}
            hint={`What the course teaches, in a few words. ${left(values.topic, LIMITS.topic)}.`}
            onChange={(event) => {
              set({ topic: event.target.value });
            }}
          />
          <TextArea
            label="Target audience"
            required
            rows={3}
            value={values.target_audience}
            maxLength={LIMITS.target_audience}
            error={errors.target_audience}
            hint={`Who the course is for and where they are now. ${left(values.target_audience, LIMITS.target_audience)}.`}
            onChange={(event) => {
              set({ target_audience: event.target.value });
            }}
          />
        </>
      );
      break;
    case "level":
      body = (
        <>
          <RadioGroup
            legend="Skill level"
            name="skill_level"
            required
            value={values.skill_level}
            error={errors.skill_level}
            options={(Object.keys(SKILL_LEVEL_LABELS) as SkillLevel[]).map((level) => ({
              value: level,
              label: SKILL_LEVEL_LABELS[level],
              hint: LEVEL_HINTS[level],
            }))}
            onChange={(level) => {
              set({ skill_level: level as SkillLevel });
            }}
          />
          <TextField
            label="Region"
            required
            value={values.region}
            maxLength={LIMITS.region}
            error={errors.region}
            hint="Where the players are. It changes servers, the meta and the examples, for example India or South Asia."
            onChange={(event) => {
              set({ region: event.target.value });
            }}
          />
        </>
      );
      break;
    case "objectives":
      body = (
        <>
          <ol className="wizard-objectives">
            {objectives.map((objective, index) => (
              <li key={`objective-${String(index)}`} className="wizard-objective">
                <TextArea
                  rows={2}
                  label={`Objective ${String(index + 1)}`}
                  required={index === 0}
                  value={objective}
                  maxLength={LIMITS.objective}
                  error={errors[`learning_objectives.${String(index)}`]}
                  onChange={(event) => {
                    set({ learning_objectives: objectives.map((text, i) => (i === index ? event.target.value : text)) });
                  }}
                />
                <div className="wizard-objective__tools">
                  <IconButton icon={icons.moveUp} label={`Move objective ${String(index + 1)} up`} disabled={index === 0} />
                  <IconButton
                    icon={icons.moveDown}
                    label={`Move objective ${String(index + 1)} down`}
                    disabled={index === objectives.length - 1}
                  />
                  <IconButton icon={icons.delete} label={`Remove objective ${String(index + 1)}`} disabled={objectives.length === 1} />
                </div>
              </li>
            ))}
          </ol>
          <div className="screen-actions">
            <Button
              variant="secondary"
              icon={icons.add}
              disabled={objectives.length >= LIMITS.objectivesMax}
              onClick={() => {
                set({ learning_objectives: [...objectives, ""] });
              }}
            >
              Add objective
            </Button>
            <span className="screen-small screen-muted">
              {objectives.length} of {LIMITS.objectivesMax} objectives. Write each one as something a player will be able to do.
            </span>
          </div>
        </>
      );
      break;
    default:
      body = (
        <>
          <Answer
            label="Game"
            onEdit={() => onStepSelect?.(0)}
            items={[{ id: "game", term: "Game", value: pack ? gameLine(pack.name, pack.patch_version) : "Not chosen" }]}
          />
          <Answer
            label="Topic and audience"
            onEdit={() => onStepSelect?.(1)}
            items={[
              { id: "topic", term: "Topic", value: values.topic },
              { id: "audience", term: "Target audience", value: values.target_audience },
            ]}
          />
          <Answer
            label="Level and region"
            onEdit={() => onStepSelect?.(2)}
            items={[
              { id: "level", term: "Skill level", value: values.skill_level ? SKILL_LEVEL_LABELS[values.skill_level] : "Not chosen" },
              { id: "region", term: "Region", value: values.region },
              { id: "language", term: "Language", value: "English (the only language in this version)" },
            ]}
          />
          <Answer
            label="Objectives"
            onEdit={() => onStepSelect?.(3)}
            items={[
              {
                id: "objectives",
                term: `Learning objectives (${String(objectives.length)})`,
                value: (
                  <ol className="screen-list">
                    {objectives.map((objective) => (
                      <li key={objective}>{objective}</li>
                    ))}
                  </ol>
                ),
              },
            ]}
          />
        </>
      );
  }

  return (
    <div className="screen">
      {header}
      <StepIndicator label="New course steps" steps={WIZARD_STEPS} current={step} onSelect={(id) => onStepSelect?.(WIZARD_STEPS.findIndex((s) => s.id === id))} />
      <div className="wizard-layout">
        <div className="screen-stack screen-stack--loose">
          {submit === "error" && (
            <Alert tone="danger" announce title="We couldn't create the course">
              The server didn't answer. Your answers are kept here; try Continue to plan again.
            </Alert>
          )}
          <Panel title={`Step ${String(step + 1)} of ${String(WIZARD_STEPS.length)}: ${current.label}`}>
            <div className="screen-stack screen-stack--loose">{body}</div>
          </Panel>
          <div className="screen-actions screen-actions--split">
            {step > 0 ? (
              <Button variant="secondary" icon={icons.previous} onClick={onBack}>
                Back
              </Button>
            ) : (
              <span />
            )}
            {next ? (
              <Button variant="primary" onClick={onNext}>
                Next: {next.label}
              </Button>
            ) : (
              <Button variant="primary" icon={icons.generate} pending={submit === "pending"} pendingLabel="Creating the draft…" onClick={onSubmit}>
                Continue to plan
              </Button>
            )}
          </div>
        </div>
        <aside className="wizard-aside" aria-labelledby="wizard-next-title">
          <h2 id="wizard-next-title" className="screen-subhead">
            {next ? "What happens after the last step" : "What Continue to plan does"}
          </h2>
          <ol className="wizard-route">
            <li className="wizard-route__step wizard-route__step--current">
              <span className="screen-strong">Draft and planning run</span>
              <span className="screen-small screen-muted">About two minutes. You can leave the page; it keeps running.</span>
            </li>
            <li className="wizard-route__step">
              <span className="screen-strong">You check the plan</span>
              <span className="screen-small screen-muted">Duration, modules, formats and assessments, all editable.</span>
            </li>
            <li className="wizard-route__step">
              <span className="screen-strong">Full generation</span>
              <span className="screen-small screen-muted">Only when you start it.</span>
            </li>
          </ol>
        </aside>
      </div>
      <Dialog
        open={confirmCancel}
        onClose={() => onKeepEditing?.()}
        title="Discard this new course?"
        description="Nothing is saved until you continue to the plan, so your answers will be lost."
        initialFocusRef={keepRef}
        actions={
          <>
            <Button ref={keepRef} variant="secondary" onClick={onKeepEditing}>
              Keep editing
            </Button>
            <Button variant="danger" icon={icons.delete} onClick={onDiscard}>
              Discard course
            </Button>
          </>
        }
      />
    </div>
  );
}

function Answer({ label, items, onEdit }: { label: string; items: Parameters<typeof KeyValueList>[0]["items"]; onEdit: () => void }) {
  return (
    <section className="wizard-answer" aria-label={label}>
      <KeyValueList layout="stacked" items={items} />
      <Button variant="quiet" icon={icons.edit} onClick={onEdit} aria-label={`Edit ${label.toLowerCase()}`}>
        Edit
      </Button>
    </section>
  );
}
