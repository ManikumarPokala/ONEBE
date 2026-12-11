import { useId, type InputHTMLAttributes, type ReactNode } from "react";

import { cx } from "../internal/cx";
import "./Choice.css";

export interface SwitchProps extends Omit<InputHTMLAttributes<HTMLInputElement>, "type" | "role" | "children"> {
  label: ReactNode;
  hint?: ReactNode;
}

/** For settings that apply immediately only. Otherwise use a checkbox and a save button. */
export function Switch({ label, hint, id, className, ...input }: SwitchProps) {
  const generated = useId();
  const inputId = id ?? `switch${generated}`;
  const hintId = hint ? `${inputId}-hint` : undefined;
  return (
    <div className={cx("onebe-choice", className)}>
      <span className="onebe-choice__control onebe-choice__control--switch">
        <input {...input} id={inputId} type="checkbox" role="switch" className="onebe-switch" aria-describedby={hintId} />
        <span className="onebe-switch__thumb" aria-hidden="true" />
      </span>
      <span className="onebe-choice__text">
        <label htmlFor={inputId} className="onebe-choice__label">
          {label}
        </label>
        {hint && (
          <span id={hintId} className="onebe-choice__hint">
            {hint}
          </span>
        )}
      </span>
    </div>
  );
}
