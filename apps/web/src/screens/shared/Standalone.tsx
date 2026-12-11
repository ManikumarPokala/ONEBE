import type { ReactNode } from "react";

import lockup from "../../assets/onebe-lockup.svg";
import "../screens.css";

export interface StandaloneProps {
  title: string;
  children: ReactNode;
  /** A small board drawing above the words (decorative). */
  board?: ReactNode;
  actions: ReactNode;
}

/**
 * One centred panel on the gridded board, for pages that render without the shell: not found,
 * access denied, account not allowed and the full-page error (WIREFRAMES §1, §5).
 */
export function Standalone({ title, children, board, actions }: StandaloneProps) {
  return (
    <main className="screen-standalone">
      <div className="screen-standalone__panel">
        <img src={lockup} alt="ONEBE" width="117" height="28" />
        {board}
        <div className="screen-standalone__text">
          <h1>{title}</h1>
          {children}
        </div>
        <div className="screen-actions">{actions}</div>
      </div>
    </main>
  );
}

const ROUTE = "var(--onebe-color-action-primary)";
const MUTED = "var(--onebe-color-text-muted)";
const TARGET = "var(--onebe-color-diagram-target)";
const INK = "var(--onebe-color-text-default)";
const GRID = "var(--onebe-color-diagram-grid)";
const BOARD = "var(--onebe-color-diagram-board)";
const SURFACE = "var(--onebe-color-bg-surface)";

function BoardFrame({ children }: { children: ReactNode }) {
  const lines = [];
  for (let x = 24; x < 376; x += 24) lines.push(<line key={`v${String(x)}`} x1={x} y1="1" x2={x} y2="119" />);
  for (let y = 24; y < 120; y += 24) lines.push(<line key={`h${String(y)}`} x1="1" y1={y} x2="375" y2={y} />);
  return (
    <svg className="onebe-illustration" viewBox="0 0 376 120" width="376" height="120" aria-hidden="true" focusable="false">
      <rect x="0.5" y="0.5" width="375" height="119" rx="6" fill={BOARD} />
      <g stroke={GRID} strokeWidth="1">{lines}</g>
      <rect x="0.5" y="0.5" width="375" height="119" rx="6" fill="none" stroke={GRID} />
      {children}
    </svg>
  );
}

/** S21: a route that turns away and ends short of the target. */
export function RouteAwayBoard() {
  return (
    <BoardFrame>
      <path d="M48 96V72C48 58.7 58.7 48 72 48H168C181.3 48 192 37.3 192 24" fill="none" stroke={ROUTE} strokeWidth="6" strokeLinecap="round" />
      <path d="M200 48H300" fill="none" stroke={MUTED} strokeWidth="4" strokeLinecap="round" strokeDasharray="0 12" />
      <circle cx="48" cy="96" r="8" fill={ROUTE} />
      <circle cx="192" cy="24" r="5" fill={SURFACE} stroke={ROUTE} strokeWidth="4" />
      <circle cx="324" cy="48" r="12" fill={SURFACE} stroke={TARGET} strokeWidth="6" />
      <circle cx="324" cy="48" r="4" fill={INK} />
    </BoardFrame>
  );
}

/** S22 and S23: the route stops at a closed gate before the target. */
export function GateBoard() {
  return (
    <BoardFrame>
      <path d="M48 96V72C48 58.7 58.7 48 72 48H220" fill="none" stroke={ROUTE} strokeWidth="6" strokeLinecap="round" />
      <path d="M260 48H300" fill="none" stroke={MUTED} strokeWidth="4" strokeLinecap="round" strokeDasharray="0 12" />
      <circle cx="48" cy="96" r="8" fill={ROUTE} />
      <rect x="232" y="24" width="12" height="48" rx="3" fill={GRID} stroke={MUTED} strokeWidth="2" />
      <circle cx="324" cy="48" r="12" fill={SURFACE} stroke={TARGET} strokeWidth="6" />
      <circle cx="324" cy="48" r="4" fill={INK} />
    </BoardFrame>
  );
}
