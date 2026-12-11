import type { InputHTMLAttributes } from "react";

import { FieldFrame, type FieldCommonProps } from "./FieldFrame";

export interface TextFieldProps
  extends FieldCommonProps,
    Omit<InputHTMLAttributes<HTMLInputElement>, "required" | "aria-describedby" | "aria-invalid"> {
  type?: "text" | "email" | "search" | "url" | "number" | "password" | "tel";
}

export function TextField({ id, label, hint, error, required, className, type = "text", ...input }: TextFieldProps) {
  return (
    <FieldFrame id={id} label={label} hint={hint} error={error} required={required} className={className}>
      {(control) => <input {...input} {...control} type={type} className="onebe-field__control" />}
    </FieldFrame>
  );
}
