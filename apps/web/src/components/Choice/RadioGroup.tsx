import { useId, type ReactNode } from "react";

import { icons } from "../icons";
import { Icon } from "../internal/Icon";
import { cx } from "../internal/cx";
import "../Field/Field.css";
import "./Choice.css";

export interface RadioOption {
  value: string;
  label: string;
  hint?: string;
  disabled?: boolean;
}

export interface RadioGroupProps {
  /** The question, as the group's legend. */
  legend: string;
  name: string;
  options: readonly RadioOption[];
  value: string | undefined;
  onChange: (value: string) => void;
  required?: boolean;
  error?: ReactNode;
  disabled?: boolean;
  className?: string;
}

/** Native radios in a fieldset: arrow keys move between options, as browsers already do. */
export function RadioGroup({ legend, name, options, value, onChange, required, error, disabled, className }: RadioGroupProps) {
  const groupId = useId();
  const errorId = error ? `${groupId}-error` : undefined;
  return (
    <fieldset
      className={cx("onebe-radio-group", Boolean(error) && "onebe-radio-group--error", className)}
      disabled={disabled}
      aria-describedby={errorId}
    >
      <legend className="onebe-field__label">
        {legend}
        {required && " "}
        {required && <span className="onebe-field__required">(required)</span>}
      </legend>
      <div className="onebe-radio-group__options">
        {options.map((option) => {
          const id = `${groupId}-${option.value}`;
          const hintId = option.hint ? `${id}-hint` : undefined;
          return (
            <div className="onebe-choice" key={option.value}>
              <span className="onebe-choice__control">
                <input
                  id={id}
                  type="radio"
                  className="onebe-radio"
                  name={name}
                  value={option.value}
                  checked={value === option.value}
                  disabled={option.disabled}
                  required={required}
                  aria-describedby={hintId}
                  onChange={() => {
                    onChange(option.value);
                  }}
                />
              </span>
              <span className="onebe-choice__text">
                <label htmlFor={id} className="onebe-choice__label">
                  {option.label}
                </label>
                {option.hint && (
                  <span id={hintId} className="onebe-choice__hint">
                    {option.hint}
                  </span>
                )}
              </span>
            </div>
          );
        })}
      </div>
      {error && (
        <p className="onebe-field__error" id={errorId}>
          <Icon icon={icons.error} size="sm" />
          <span>{error}</span>
        </p>
      )}
    </fieldset>
  );
}
