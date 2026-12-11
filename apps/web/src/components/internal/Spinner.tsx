import "./Spinner.css";

/**
 * The only spinner in ONEBE: inside a pending button or icon button (DESIGN_SYSTEM.md, Skeleton
 * row). Drawn at the 20 px icon size. Reduced motion stops it (styles.css turns animations off).
 */
export function Spinner() {
  return (
    <svg className="onebe-spinner" viewBox="0 0 20 20" width="20" height="20" aria-hidden="true" focusable="false">
      <circle cx="10" cy="10" r="7.5" fill="none" stroke="currentColor" strokeOpacity="0.3" strokeWidth="2" />
      <path d="M10 2.5a7.5 7.5 0 0 1 7.5 7.5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
    </svg>
  );
}
