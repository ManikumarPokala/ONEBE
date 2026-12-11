import { useId, useRef, useState, type KeyboardEvent, type ReactNode } from "react";

import type { LucideIcon } from "lucide-react";

import { Icon } from "../internal/Icon";
import { cx } from "../internal/cx";
import "./Tabs.css";

export interface TabItem {
  id: string;
  label: string;
  icon?: LucideIcon;
  content: ReactNode;
  disabled?: boolean;
}

export interface TabsProps {
  /** Names the tab list for assistive tech, for example "Settings sections". */
  label: string;
  tabs: readonly TabItem[];
  /** Uncontrolled starting tab. Defaults to the first enabled tab. */
  defaultSelectedId?: string;
  /** Controlled selection: pass both. */
  selectedId?: string;
  onSelectedChange?: (id: string) => void;
}

/**
 * Tabs following the WAI-ARIA tabs pattern with automatic activation: one tab stop for the list,
 * Left and Right move and select (wrapping), Home and End jump to the ends, disabled tabs are skipped.
 */
export function Tabs({ label, tabs, defaultSelectedId, selectedId: controlledId, onSelectedChange }: TabsProps) {
  const baseId = useId();
  const firstEnabled = tabs.find((tab) => !tab.disabled)?.id;
  const [internalId, setInternalId] = useState(defaultSelectedId ?? firstEnabled);
  const selectedId = controlledId ?? internalId;
  const tabRefs = useRef(new Map<string, HTMLButtonElement>());

  function select(id: string, focus: boolean) {
    if (controlledId === undefined) setInternalId(id);
    onSelectedChange?.(id);
    if (focus) tabRefs.current.get(id)?.focus();
  }

  function onKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    const enabled = tabs.filter((tab) => !tab.disabled);
    const index = enabled.findIndex((tab) => tab.id === selectedId);
    let next: TabItem | undefined;
    if (event.key === "ArrowRight") next = enabled[(index + 1) % enabled.length];
    else if (event.key === "ArrowLeft") next = enabled[(index - 1 + enabled.length) % enabled.length];
    else if (event.key === "Home") next = enabled[0];
    else if (event.key === "End") next = enabled[enabled.length - 1];
    if (!next) return;
    event.preventDefault();
    select(next.id, true);
  }

  return (
    <div className="onebe-tabs">
      {/* Arrow keys are delegated from the tabs, which are the focusable elements (roving tabindex). */}
      {/* eslint-disable-next-line jsx-a11y/interactive-supports-focus */}
      <div role="tablist" aria-label={label} className="onebe-tabs__list" onKeyDown={onKeyDown}>
        {tabs.map((tab) => {
          const selected = tab.id === selectedId;
          return (
            <button
              key={tab.id}
              ref={(element) => {
                if (element) tabRefs.current.set(tab.id, element);
                else tabRefs.current.delete(tab.id);
              }}
              type="button"
              role="tab"
              id={`${baseId}-tab-${tab.id}`}
              aria-selected={selected}
              aria-controls={`${baseId}-panel-${tab.id}`}
              tabIndex={selected ? 0 : -1}
              disabled={tab.disabled}
              className={cx("onebe-tabs__tab", selected && "onebe-tabs__tab--selected")}
              onClick={() => {
                select(tab.id, false);
              }}
            >
              {tab.icon && <Icon icon={tab.icon} />}
              {tab.label}
            </button>
          );
        })}
      </div>
      {tabs.map((tab) => (
        <div
          key={tab.id}
          role="tabpanel"
          id={`${baseId}-panel-${tab.id}`}
          aria-labelledby={`${baseId}-tab-${tab.id}`}
          hidden={tab.id !== selectedId}
          // WAI-ARIA tabs pattern: the panel is focusable so its content is reachable without controls.
          // eslint-disable-next-line jsx-a11y/no-noninteractive-tabindex
          tabIndex={0}
          className="onebe-tabs__panel"
        >
          {tab.id === selectedId && tab.content}
        </div>
      ))}
    </div>
  );
}
