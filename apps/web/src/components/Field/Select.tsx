import type { SelectHTMLAttributes } from "react";

import { icons } from "../icons";
import { Icon } from "../internal/Icon";
import { FieldFrame, type FieldCommonProps } from "./FieldFrame";

export interface SelectOption {
  value: string;
  label: string;
  disabled?: boolean;
}

export interface SelectProps
  extends FieldCommonProps,
    Omit<SelectHTMLAttributes<HTMLSelectElement>, "required" | "aria-describedby" | "aria-invalid" | "children"> {
  options: readonly SelectOption[];
  /** Shown first with an empty value, for selects that start unset. */
  placeholder?: string;
}

/** A native select (keyboard, mobile pickers and screen readers for free) in the brand frame. */
export function Select({ id, label, hint, error, required, className, options, placeholder, ...select }: SelectProps) {
  return (
    <FieldFrame id={id} label={label} hint={hint} error={error} required={required} className={className}>
      {(control) => (
        <span className="onebe-field__select">
          <select {...select} {...control} className="onebe-field__control">
            {placeholder !== undefined && <option value="">{placeholder}</option>}
            {options.map((option) => (
              <option key={option.value} value={option.value} disabled={option.disabled}>
                {option.label}
              </option>
            ))}
          </select>
          <Icon icon={icons.expand} className="onebe-field__select-icon" />
        </span>
      )}
    </FieldFrame>
  );
}
