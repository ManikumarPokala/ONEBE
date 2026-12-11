import { icons } from "../icons";
import { Icon } from "../internal/Icon";
import { cx } from "../internal/cx";
import "../internal/utilities.css";
import "./StepIndicator.css";

export interface StepIndicatorStep {
  id: string;
  label: string;
}

export interface StepIndicatorProps {
  /** Names the list for assistive tech, for example "New course steps". */
  label: string;
  steps: readonly StepIndicatorStep[];
  /** Index of the current step. Steps before it are complete. */
  current: number;
  /** Goes back to a completed step. Inputs are kept (WCAG 3.3.7). */
  onSelect?: (id: string) => void;
}

/**
 * Wizard steps (S03): completed steps are buttons back to them, the current step is marked,
 * later steps are plain text. Numbers and words carry the state, not colour alone.
 */
export function StepIndicator({ label, steps, current, onSelect }: StepIndicatorProps) {
  return (
    <nav aria-label={label} className="onebe-steps">
      <ol className="onebe-steps__list">
        {steps.map((step, index) => {
          const state = index < current ? "done" : index === current ? "current" : "todo";
          const marker = (
            <span className="onebe-steps__marker" aria-hidden="true">
              {state === "done" ? <Icon icon={icons.checked} size="sm" /> : index + 1}
            </span>
          );
          return (
            <li key={step.id} className={cx("onebe-steps__step", `onebe-steps__step--${state}`)}>
              {state === "done" && onSelect ? (
                <button
                  type="button"
                  className="onebe-steps__item"
                  onClick={() => {
                    onSelect(step.id);
                  }}
                >
                  {marker}
                  <span>
                    {step.label}
                    <span className="onebe-visually-hidden"> (done, edit)</span>
                  </span>
                </button>
              ) : (
                <span className="onebe-steps__item" aria-current={state === "current" ? "step" : undefined}>
                  {marker}
                  <span>
                    {step.label}
                    {state === "done" && <span className="onebe-visually-hidden"> (done)</span>}
                  </span>
                </span>
              )}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
