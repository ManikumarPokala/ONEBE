import type { ReactNode } from "react";

import { Button } from "../Button/Button";
import { icons } from "../icons";
import { Icon } from "../internal/Icon";
import { cx } from "../internal/cx";
import "./SaveStatus.css";

export interface SaveStatusProps {
  /** saving: a save is in flight; saved: everything is stored; error: the last save failed. */
  state: "saving" | "saved" | "error";
  /** Extra words after "Saved", for example "edited by you". */
  detail?: ReactNode;
  /** Retries the failed save. The edit itself is kept in the editor. */
  onRetry?: () => void;
  className?: string;
}

const WORDS = { saving: "Saving…", saved: "Saved", error: "Couldn't save" } as const;

/**
 * The editor save state (UI_UX_GUIDELINES §6): "Saving…", "Saved", or "Couldn't save" with Retry.
 * The words sit in a polite live region, so a change is announced without moving focus.
 */
export function SaveStatus({ state, detail, onRetry, className }: SaveStatusProps) {
  return (
    <div className={cx("onebe-save-status", `onebe-save-status--${state}`, className)}>
      <p className="onebe-save-status__text" role="status">
        {state === "saved" && <Icon icon={icons.checked} size="sm" />}
        {state === "error" && <Icon icon={icons.error} size="sm" />}
        <span>
          {WORDS[state]}
          {state === "saved" && detail && <span className="onebe-save-status__detail"> · {detail}</span>}
        </span>
      </p>
      {state === "error" && onRetry && (
        <Button variant="secondary" icon={icons.resume} onClick={onRetry}>
          Retry
        </Button>
      )}
    </div>
  );
}
