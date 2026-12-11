/**
 * Empty-state illustrations (E15-S05), drawn in the brand's visual language
 * (design/brand/README.md, "Visual language"): a gridded board, a route from an origin node to a
 * target ring, plain zones and waypoints. Original and schematic, no game imagery. Colours come
 * from tokens, so they follow the palette. Decorative: the empty state's words carry the meaning.
 */
import type { ReactNode } from "react";

const ROUTE = "var(--onebe-color-action-primary)";
const TARGET = "var(--onebe-color-diagram-target)";
const INK = "var(--onebe-color-text-default)";
const MUTED = "var(--onebe-color-text-muted)";
const GRID = "var(--onebe-color-diagram-grid)";
const BOARD = "var(--onebe-color-diagram-board)";
const SURFACE = "var(--onebe-color-bg-surface)";

function Board({ children }: { children: ReactNode }) {
  const lines = [];
  for (let x = 24; x < 240; x += 24) lines.push(<line key={`v${String(x)}`} x1={x} y1="1" x2={x} y2="143" />);
  for (let y = 24; y < 144; y += 24) lines.push(<line key={`h${String(y)}`} x1="1" y1={y} x2="239" y2={y} />);
  return (
    <svg
      className="onebe-illustration"
      viewBox="0 0 240 144"
      width="240"
      height="144"
      aria-hidden="true"
      focusable="false"
    >
      <rect x="0.5" y="0.5" width="239" height="143" rx="6" fill={BOARD} />
      <g stroke={GRID} strokeWidth="1">{lines}</g>
      <rect x="0.5" y="0.5" width="239" height="143" rx="6" fill="none" stroke={GRID} />
      {children}
    </svg>
  );
}

function TargetRing({ cx, cy, filled = true }: { cx: number; cy: number; filled?: boolean }) {
  return (
    <g>
      <circle cx={cx} cy={cy} r="12" fill={SURFACE} stroke={TARGET} strokeWidth="6" />
      {filled && <circle cx={cx} cy={cy} r="4" fill={INK} />}
    </g>
  );
}

/** No courses yet: the route is planned (dotted) but not drawn. */
export function CoursesIllustration() {
  return (
    <Board>
      <path d="M48 120V96" stroke={ROUTE} strokeWidth="6" strokeLinecap="round" fill="none" />
      <path
        d="M48 84V72C48 58.7 58.7 48 72 48H164"
        stroke={ROUTE}
        strokeWidth="6"
        strokeLinecap="round"
        strokeDasharray="0 12"
        fill="none"
      />
      <circle cx="48" cy="120" r="9" fill={ROUTE} />
      <TargetRing cx={192} cy={48} filled={false} />
    </Board>
  );
}

/** Nothing to review: the route is complete, every waypoint checked off. */
export function ReviewIllustration() {
  const tick = (x: number, y: number) => (
    <path d={`M${String(x - 4)} ${String(y)}l3 3l5.5 -6`} stroke={SURFACE} strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" fill="none" />
  );
  return (
    <Board>
      <path d="M48 120V72C48 58.7 58.7 48 72 48H180" stroke={ROUTE} strokeWidth="6" strokeLinecap="round" fill="none" />
      <circle cx="48" cy="120" r="9" fill={ROUTE} />
      <circle cx="48" cy="84" r="9" fill={ROUTE} />
      {tick(48, 84)}
      <circle cx="96" cy="48" r="9" fill={ROUTE} />
      {tick(96, 48)}
      <circle cx="144" cy="48" r="9" fill={ROUTE} />
      {tick(144, 48)}
      <TargetRing cx={192} cy={48} />
    </Board>
  );
}

/** No assets yet: two empty zones waiting for content, a cover block and a planned route. */
export function AssetsIllustration() {
  return (
    <Board>
      <rect x="24" y="24" width="72" height="48" rx="6" fill={SURFACE} stroke={MUTED} strokeWidth="1.5" strokeDasharray="4 4" />
      <rect x="144" y="72" width="72" height="48" rx="6" fill={SURFACE} stroke={MUTED} strokeWidth="1.5" strokeDasharray="4 4" />
      <rect x="108" y="72" width="24" height="36" rx="3" fill={GRID} stroke={MUTED} strokeWidth="1" />
      <path
        d="M72 48H156C169.3 48 180 58.7 180 72V84"
        stroke={ROUTE}
        strokeWidth="5"
        strokeLinecap="round"
        strokeDasharray="0 10"
        fill="none"
      />
      <circle cx="60" cy="48" r="8" fill={ROUTE} />
      <TargetRing cx={180} cy={96} filled={false} />
    </Board>
  );
}

/** No runs yet: an empty timeline with waypoints still to come. */
export function HistoryIllustration() {
  return (
    <Board>
      <path d="M48 84H72" stroke={ROUTE} strokeWidth="6" strokeLinecap="round" fill="none" />
      <path d="M84 84H170" stroke={ROUTE} strokeWidth="6" strokeLinecap="round" strokeDasharray="0 12" fill="none" />
      <circle cx="48" cy="84" r="9" fill={ROUTE} />
      {[96, 144].map((x) => (
        <g key={x}>
          <circle cx={x} cy="84" r="7" fill={SURFACE} stroke={ROUTE} strokeWidth="3" />
          <rect x={x - 16} y="48" width="32" height="8" rx="2" fill={GRID} />
        </g>
      ))}
      <rect x="32" y="48" width="32" height="8" rx="2" fill={MUTED} />
      <TargetRing cx={192} cy={84} filled={false} />
    </Board>
  );
}

/** No matches: two alternative routes stop short of the target. */
export function ResultsIllustration() {
  return (
    <Board>
      <path d="M36 72H144" stroke={ROUTE} strokeWidth="5" strokeLinecap="round" strokeDasharray="0 10" fill="none" />
      <path d="M180 132V108" stroke={ROUTE} strokeWidth="5" strokeLinecap="round" strokeDasharray="0 10" fill="none" />
      <circle cx="36" cy="72" r="8" fill={ROUTE} />
      <circle cx="180" cy="132" r="8" fill={ROUTE} />
      <rect x="152" y="44" width="56" height="56" rx="6" fill="none" stroke={MUTED} strokeWidth="1.5" strokeDasharray="4 4" />
      <TargetRing cx={180} cy={72} />
    </Board>
  );
}
