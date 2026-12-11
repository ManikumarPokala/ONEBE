import { useId, type ReactNode } from "react";

import { icons } from "../icons";
import { Icon } from "../internal/Icon";
import { cx } from "../internal/cx";
import "./Field.css";

export interface FieldCommonProps {
  /** Visible label, above the control. */
  label: string;
  /** Optional help below the label, in muted text. */
  hint?: ReactNode;
  /** Error message. Says what is wrong and how to fix it; linked by aria-describedby. */
  error?: ReactNode;
  /** Adds "(required)" to the label: never colour or an asterisk alone. */
  required?: boolean;
}

export interface ControlA11yProps {
  id: string;
  "aria-describedby": string | undefined;
  "aria-invalid": true | undefined;
  required: boolean | undefined;
}

interface FieldFrameProps extends FieldCommonProps {
  id?: string;
  className?: string;
  children: (control: ControlA11yProps) => ReactNode;
}

/** Label, hint, control and error, wired together. Shared by TextField, TextArea and Select. */
export function FieldFrame({ id, label, hint, error, required, className, children }: FieldFrameProps) {
  const generated = useId();
  const controlId = id ?? `field${generated}`;
  const hintId = hint ? `${controlId}-hint` : undefined;
  const errorId = error ? `${controlId}-error` : undefined;
  const describedBy = [hintId, errorId].filter(Boolean).join(" ") || undefined;

  return (
    <div className={cx("onebe-field", Boolean(error) && "onebe-field--error", className)}>
      <label className="onebe-field__label" htmlFor={controlId}>
        {label}
        {required && " "}
        {required && <span className="onebe-field__required">(required)</span>}
      </label>
      {hint && (
        <p className="onebe-field__hint" id={hintId}>
          {hint}
        </p>
      )}
      {children({
        id: controlId,
        "aria-describedby": describedBy,
        "aria-invalid": error ? true : undefined,
        required: required || undefined,
      })}
      {error && (
        <p className="onebe-field__error" id={errorId}>
          <Icon icon={icons.error} size="sm" />
          <span>{error}</span>
        </p>
      )}
    </div>
  );
}
