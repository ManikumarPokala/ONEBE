import type { ReactNode } from "react";

import { cx } from "../internal/cx";
import "./KeyValueList.css";

export interface KeyValueItem {
  /** Unique within the list. */
  id: string;
  term: ReactNode;
  value: ReactNode;
  /** Right-aligned tabular figures, for numbers that are compared down the list. */
  numeric?: boolean;
}

export interface KeyValueListProps {
  items: readonly KeyValueItem[];
  /** rows: term and value side by side (telemetry). stacked: term above value (answers, inputs). */
  layout?: "rows" | "stacked";
  className?: string;
}

/** A description list: terms and their values, for run telemetry, inputs and settings. */
export function KeyValueList({ items, layout = "rows", className }: KeyValueListProps) {
  return (
    <dl className={cx("onebe-kv", `onebe-kv--${layout}`, className)}>
      {items.map((item) => (
        <div key={item.id} className={cx("onebe-kv__item", item.numeric && "onebe-kv__item--numeric")}>
          <dt className="onebe-kv__term">{item.term}</dt>
          <dd className="onebe-kv__value">{item.value}</dd>
        </div>
      ))}
    </dl>
  );
}
