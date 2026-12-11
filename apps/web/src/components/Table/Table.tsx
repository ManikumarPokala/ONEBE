import { useMemo, useState, type ReactNode } from "react";

import { Alert } from "../Alert/Alert";
import { Button } from "../Button/Button";
import { Skeleton } from "../Skeleton/Skeleton";
import { icons } from "../icons";
import { Icon } from "../internal/Icon";
import { cx } from "../internal/cx";
import "../internal/utilities.css";
import "./Table.css";

export type SortDirection = "ascending" | "descending";

export interface SortState {
  key: string;
  direction: SortDirection;
}

export interface TableColumn<Row> {
  key: string;
  header: string;
  cell: (row: Row) => ReactNode;
  /** Makes the column sortable by this value. */
  sortValue?: (row: Row) => string | number;
  /** Right-aligned, tabular figures. */
  numeric?: boolean;
  /** Optional CSS width, for example "12rem". */
  width?: string;
}

export interface TableProps<Row> {
  /** Names the table for assistive tech, and visibly unless captionHidden. */
  caption: string;
  captionHidden?: boolean;
  columns: readonly TableColumn<Row>[];
  rows: readonly Row[];
  rowKey: (row: Row) => string;
  /** loading shows skeleton rows; error shows the error with a way to try again. */
  state?: "ready" | "loading" | "error";
  /** Shown when ready with no rows: an EmptyState that says what to do next. */
  empty: ReactNode;
  /** What failed, in plain words, for the error state. */
  errorMessage?: ReactNode;
  onRetry?: () => void;
  /** Starting sort (uncontrolled). */
  defaultSort?: SortState;
  /** Controlled sort: pass both. */
  sort?: SortState;
  onSortChange?: (sort: SortState) => void;
  /** Rows of skeleton while loading. */
  loadingRows?: number;
}

const collator = new Intl.Collator("en-IN", { numeric: true, sensitivity: "base" });

/** A data table: sortable columns with aria-sort, and empty, loading and error states. */
export function Table<Row>({
  caption,
  captionHidden = false,
  columns,
  rows,
  rowKey,
  state = "ready",
  empty,
  errorMessage = "The list could not be loaded.",
  onRetry,
  defaultSort,
  sort: controlledSort,
  onSortChange,
  loadingRows = 4,
}: TableProps<Row>) {
  const [internalSort, setInternalSort] = useState<SortState | undefined>(defaultSort);
  const sort = controlledSort ?? internalSort;

  const sortedRows = useMemo(() => {
    const column = sort && columns.find((c) => c.key === sort.key);
    if (!sort || !column?.sortValue) return rows;
    const value = column.sortValue;
    const factor = sort.direction === "ascending" ? 1 : -1;
    return [...rows].sort((a, b) => {
      const left = value(a);
      const right = value(b);
      const order =
        typeof left === "number" && typeof right === "number" ? left - right : collator.compare(String(left), String(right));
      return order * factor;
    });
  }, [rows, columns, sort]);

  function toggleSort(key: string) {
    const next: SortState =
      sort?.key === key && sort.direction === "ascending" ? { key, direction: "descending" } : { key, direction: "ascending" };
    if (!controlledSort) setInternalSort(next);
    onSortChange?.(next);
  }

  const colSpan = columns.length;

  return (
    <div className="onebe-table-frame">
      <table className="onebe-table" aria-busy={state === "loading" || undefined}>
        <caption className={cx("onebe-table__caption", captionHidden && "onebe-visually-hidden")}>
          {caption}
          {state === "loading" && <span className="onebe-visually-hidden"> (loading)</span>}
        </caption>
        <thead>
          <tr>
            {columns.map((column) => {
              const active = sort?.key === column.key ? sort.direction : undefined;
              return (
                <th
                  key={column.key}
                  scope="col"
                  style={{ width: column.width }}
                  className={cx(column.numeric && "onebe-table__numeric")}
                  aria-sort={column.sortValue ? (active ?? "none") : undefined}
                >
                  {column.sortValue ? (
                    <button
                      type="button"
                      className="onebe-table__sort"
                      onClick={() => {
                        toggleSort(column.key);
                      }}
                    >
                      {column.header}
                      <Icon
                        icon={
                          active === "ascending" ? icons.sortAscending : active === "descending" ? icons.sortDescending : icons.sortable
                        }
                        size="sm"
                        className={cx("onebe-table__sort-icon", Boolean(active) && "onebe-table__sort-icon--active")}
                      />
                    </button>
                  ) : (
                    column.header
                  )}
                </th>
              );
            })}
          </tr>
        </thead>
        <tbody>
          {state === "loading" &&
            Array.from({ length: loadingRows }, (_, index) => (
              <tr key={`loading-${String(index)}`} className="onebe-table__loading-row">
                {columns.map((column, columnIndex) => (
                  <td key={column.key} className={cx(column.numeric && "onebe-table__numeric")}>
                    <Skeleton width={column.numeric ? "var(--onebe-space-32)" : columnIndex === 0 ? `${String(60 + ((index * 17) % 30))}%` : "50%"} />
                  </td>
                ))}
              </tr>
            ))}
          {state === "error" && (
            <tr>
              <td colSpan={colSpan} className="onebe-table__message">
                <Alert
                  tone="danger"
                  action={
                    onRetry && (
                      <Button variant="secondary" icon={icons.regenerate} onClick={onRetry}>
                        Try again
                      </Button>
                    )
                  }
                >
                  {errorMessage}
                </Alert>
              </td>
            </tr>
          )}
          {state === "ready" && sortedRows.length === 0 && (
            <tr>
              <td colSpan={colSpan} className="onebe-table__message">
                {empty}
              </td>
            </tr>
          )}
          {state === "ready" &&
            sortedRows.map((row) => (
              <tr key={rowKey(row)}>
                {columns.map((column) => (
                  <td key={column.key} className={cx(column.numeric && "onebe-table__numeric")}>
                    {column.cell(row)}
                  </td>
                ))}
              </tr>
            ))}
        </tbody>
      </table>
    </div>
  );
}
