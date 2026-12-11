import { useId, type InputHTMLAttributes, type ReactNode } from "react";

import { icons } from "../icons";
import { Icon } from "../internal/Icon";
import { cx } from "../internal/cx";
import "./Choice.css";

export interface CheckboxProps extends Omit<InputHTMLAttributes<HTMLInputElement>, "type" | "children"> {
  label: ReactNode;
  /** Optional help below the label, linked by aria-describedby. */
  hint?: ReactNode;
}

/** A 20 px box inside a 24 px target, label to the right. */
export function Checkbox({ label, hint, id, className, ...input }: CheckboxProps) {
  const generated = useId();
  const inputId = id ?? `checkbox${generated}`;
  const hintId = hint ? `${inputId}-hint` : undefined;
  return (
    <div className={cx("onebe-choice", className)}>
      <span className="onebe-choice__control">
        <input {...input} id={inputId} type="checkbox" className="onebe-checkbox" aria-describedby={hintId} />
        <Icon icon={icons.checked} size="sm" className="onebe-checkbox__mark" />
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
