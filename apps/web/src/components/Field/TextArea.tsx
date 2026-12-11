import type { TextareaHTMLAttributes } from "react";

import { FieldFrame, type FieldCommonProps } from "./FieldFrame";

export interface TextAreaProps
  extends FieldCommonProps,
    Omit<TextareaHTMLAttributes<HTMLTextAreaElement>, "required" | "aria-describedby" | "aria-invalid"> {}

export function TextArea({ id, label, hint, error, required, className, rows = 4, ...textarea }: TextAreaProps) {
  return (
    <FieldFrame id={id} label={label} hint={hint} error={error} required={required} className={className}>
      {(control) => (
        <textarea {...textarea} {...control} rows={rows} className="onebe-field__control onebe-field__control--multiline" />
      )}
    </FieldFrame>
  );
}
