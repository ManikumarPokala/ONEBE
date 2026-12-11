import {
  Alert,
  Button,
  Checkbox,
  Dialog,
  icons,
  KeyValueList,
  PageHeader,
  Panel,
  SaveStatus,
  Skeleton,
  StatusBadge,
  TextField,
} from "../../components";
import { ASSESSMENT_TYPE_LABELS, FORMAT_LABELS, formatMinutes, gameLine, SKILL_LEVEL_LABELS } from "../format";
import { LoadError, Loading, ReadOnlyBanner } from "../shared/parts";
import {
  LIMITS,
  type AssessmentType,
  type Course,
  type CoursePlan,
  type LoadState,
  type PlanFormat,
  type SaveState,
  type User,
} from "../types";
import "../screens.css";
import "./S04PlanReview.css";

export interface S04PlanReviewProps {
  user: User;
  state: LoadState;
  course: Course;
  gameName: string;
  /** The plan as edited on screen (autosaved when valid). */
  plan?: CoursePlan;
  /** Field errors by plan field name. An invalid value is never sent. */
  errors?: Readonly<Record<string, string>>;
  save?: SaveState;
  /** Full generation has started: the plan is fixed and shown as plain values. */
  locked?: boolean;
  startPending?: boolean;
  /** The seven inputs dialog is open. */
  inputsOpen?: boolean;
  onPlanChange?: (plan: CoursePlan) => void;
  onRetrySave?: () => void;
  onStartGeneration?: () => void;
  onViewInputs?: () => void;
  onCloseInputs?: () => void;
  onRetry?: () => void;
}

const FIXED_FORMATS: readonly PlanFormat[] = ["text", "video", "slides", "handout"];
const OPTIONAL_FORMATS: readonly PlanFormat[] = ["diagram", "infographic"];
const TYPES = Object.keys(ASSESSMENT_TYPE_LABELS) as AssessmentType[];

/**
 * S04 Inference review (WIREFRAMES §2): what ONEBE inferred from the seven inputs, editable until
 * full generation starts (`getCoursePlan`, `updateCoursePlan`, then `startGeneration` stage full).
 */
export function S04PlanReview({
  user,
  state,
  course,
  gameName,
  plan = course.plan,
  errors = {},
  save = "saved",
  locked = false,
  startPending = false,
  inputsOpen = false,
  onPlanChange,
  onRetrySave,
  onStartGeneration,
  onViewInputs,
  onCloseInputs,
  onRetry,
}: S04PlanReviewProps) {
  const designer = user.roles.includes("designer");
  const editable = designer && !locked;
  const title = course.frame?.title ?? course.input.topic;
  const base = `/courses/${course.id}`;
  const set = (patch: Partial<CoursePlan>) => {
    if (plan) onPlanChange?.({ ...plan, ...patch });
  };

  const header = (
    <PageHeader
      breadcrumb={[{ label: "Courses", to: "/" }, { label: title, to: base }, { label: "Plan" }]}
      title="Review the plan"
      status={<StatusBadge status={course.status} />}
      meta={`${gameLine(gameName, course.game_patch_version)} · ${SKILL_LEVEL_LABELS[course.input.skill_level]} · ${course.input.region}`}
      aside={editable && state === "ready" ? <SaveStatus state={save} detail={plan?.edited_by_designer ? "edited by you" : undefined} onRetry={onRetrySave} /> : undefined}
      actions={
        <>
          <Button variant="secondary" icon={icons.lesson} onClick={onViewInputs}>
            View inputs
          </Button>
          {editable && (
            <Button
              variant="primary"
              icon={icons.generate}
              pending={startPending}
              pendingLabel="Starting…"
              disabled={state !== "ready" || Object.keys(errors).length > 0}
              onClick={onStartGeneration}
            >
              Start generation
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
        <LoadError title="We couldn't load the plan." parent={{ to: base, label: "Back to the course" }} onRetry={onRetry} />
      </div>
    );
  }

  if (state === "loading" || !plan) {
    return (
      <div className="screen">
        {header}
        <Loading label="Loading the plan" className="plan-grid">
          {[0, 1, 2, 3].map((n) => (
            <div key={n} className="plan-skeleton">
              <Skeleton shape="heading" width="40%" />
              <Skeleton shape="text" />
              <Skeleton shape="text" width="70%" />
              <Skeleton shape="text" width="55%" />
            </div>
          ))}
        </Loading>
      </div>
    );
  }

  const toggle = <T extends string>(list: readonly T[], value: T, on: boolean): T[] =>
    on ? [...list.filter((item) => item !== value), value] : list.filter((item) => item !== value);

  return (
    <div className="screen">
      {header}
      {!designer && <ReadOnlyBanner>Only Course Designers can change the plan. Generation starts when they approve it.</ReadOnlyBanner>}
      {designer && locked && (
        <Alert tone="info" title="Full generation has started, so the plan is fixed">
          These are the settings the course was generated with. To change the shape of a course, regenerate it from the curriculum.
        </Alert>
      )}
      {editable && (
        <Alert tone="info">
          ONEBE inferred these settings from your seven inputs. Change anything before full generation starts; after that the plan is
          fixed.
        </Alert>
      )}

      {editable ? (
        <div className="plan-grid">
          <Panel title="Course shape" description={`${formatMinutes(plan.duration_minutes)} in total`}>
            <div className="plan-numbers">
              <TextField
                type="number"
                label="Duration (minutes)"
                value={String(plan.duration_minutes)}
                min={LIMITS.duration.min}
                max={LIMITS.duration.max}
                error={errors.duration_minutes}
                hint="15 to 3000"
                onChange={(event) => {
                  set({ duration_minutes: Number(event.target.value) });
                }}
              />
              <TextField
                type="number"
                label="Modules"
                value={String(plan.module_count)}
                min={LIMITS.modules.min}
                max={LIMITS.modules.max}
                error={errors.module_count}
                hint="1 to 20"
                onChange={(event) => {
                  set({ module_count: Number(event.target.value) });
                }}
              />
              <TextField
                type="number"
                label="Lessons per module"
                value={String(plan.lessons_per_module)}
                min={LIMITS.lessonsPerModule.min}
                max={LIMITS.lessonsPerModule.max}
                error={errors.lessons_per_module}
                hint="1 to 12"
                onChange={(event) => {
                  set({ lessons_per_module: Number(event.target.value) });
                }}
              />
            </div>
          </Panel>
          <Panel title="Why this plan" description="ONEBE's reasoning, from your inputs">
            <p className="screen-measure">{plan.rationale}</p>
          </Panel>
          <Panel title="Formats" className="plan-wide">
            <fieldset className="plan-checks">
              <legend className="screen-small screen-muted">Every course has lesson text, a video per lesson, a slide deck per module and a handout per lesson.</legend>
              {FIXED_FORMATS.map((format) => (
                <Checkbox key={format} label={FORMAT_LABELS[format]} checked disabled hint="Always included" />
              ))}
              {OPTIONAL_FORMATS.map((format) => (
                <Checkbox
                  key={format}
                  label={FORMAT_LABELS[format]}
                  checked={plan.formats.includes(format)}
                  hint={format === "diagram" ? "Schematic boards drawn from code" : "Summary graphics per module"}
                  onChange={(event) => {
                    set({ formats: toggle(plan.formats, format, event.target.checked) });
                  }}
                />
              ))}
            </fieldset>
          </Panel>
          <Panel title="Assessment types">
            <fieldset className="plan-checks">
              <legend className="screen-small screen-muted">At least one. Items are mapped to your objectives.</legend>
              {TYPES.map((type) => (
                <Checkbox
                  key={type}
                  label={ASSESSMENT_TYPE_LABELS[type]}
                  checked={plan.assessment_types.includes(type)}
                  onChange={(event) => {
                    set({ assessment_types: toggle(plan.assessment_types, type, event.target.checked) });
                  }}
                />
              ))}
            </fieldset>
            {errors.assessment_types && <p className="plan-error">{errors.assessment_types}</p>}
          </Panel>
          <Panel title="Media plan">
            <TextField
              type="number"
              label="Target video length (minutes)"
              value={String(plan.media_plan.target_video_minutes)}
              min={LIMITS.videoMinutes.min}
              max={LIMITS.videoMinutes.max}
              step={0.5}
              error={errors.target_video_minutes}
              hint="2 to 5 minutes per lesson video"
              onChange={(event) => {
                set({ media_plan: { ...plan.media_plan, target_video_minutes: Number(event.target.value) } });
              }}
            />
            <p className="screen-small screen-muted">One video per lesson, one slide deck per module and one handout per lesson.</p>
          </Panel>
        </div>
      ) : (
        <div className="plan-grid">
          <Panel title="Course shape">
            <KeyValueList
              items={[
                { id: "d", term: "Duration", value: formatMinutes(plan.duration_minutes), numeric: true },
                { id: "m", term: "Modules", value: plan.module_count, numeric: true },
                { id: "l", term: "Lessons per module", value: plan.lessons_per_module, numeric: true },
                { id: "v", term: "Target video length", value: `${String(plan.media_plan.target_video_minutes)} min`, numeric: true },
              ]}
            />
          </Panel>
          <Panel title="Why this plan">
            <p className="screen-measure">{plan.rationale}</p>
          </Panel>
          <Panel title="Formats and assessments" className="plan-wide">
            <KeyValueList
              layout="stacked"
              items={[
                {
                  id: "f",
                  term: "Formats",
                  value: (
                    <ul className="screen-chips">
                      {plan.formats.map((format) => (
                        <li key={format} className="screen-chip">
                          {FORMAT_LABELS[format]}
                        </li>
                      ))}
                    </ul>
                  ),
                },
                {
                  id: "a",
                  term: "Assessment types",
                  value: (
                    <ul className="screen-chips">
                      {plan.assessment_types.map((type) => (
                        <li key={type} className="screen-chip">
                          {ASSESSMENT_TYPE_LABELS[type]}
                        </li>
                      ))}
                    </ul>
                  ),
                },
              ]}
            />
          </Panel>
        </div>
      )}

      <Dialog
        open={inputsOpen}
        size="md"
        onClose={() => onCloseInputs?.()}
        title="The seven inputs"
        description="What this course was planned from. Inputs can't be changed once the draft exists; to change them, start a new course."
        actions={
          <Button variant="secondary" onClick={onCloseInputs}>
            Close
          </Button>
        }
      >
        <KeyValueList
          layout="stacked"
          items={[
            { id: "game", term: "Game", value: gameLine(gameName, course.game_patch_version) },
            { id: "topic", term: "Topic", value: course.input.topic },
            { id: "audience", term: "Target audience", value: course.input.target_audience },
            { id: "level", term: "Skill level", value: SKILL_LEVEL_LABELS[course.input.skill_level] },
            { id: "region", term: "Region", value: course.input.region },
            { id: "language", term: "Language", value: "English" },
            {
              id: "objectives",
              term: "Learning objectives",
              value: (
                <ol className="screen-list">
                  {course.input.learning_objectives.map((objective) => (
                    <li key={objective}>{objective}</li>
                  ))}
                </ol>
              ),
            },
          ]}
        />
      </Dialog>
    </div>
  );
}
