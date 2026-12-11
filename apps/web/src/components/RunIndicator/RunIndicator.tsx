import { Link } from "react-router";

import { icons } from "../icons";
import { Icon } from "../internal/Icon";
import "./RunIndicator.css";

export interface RunIndicatorProps {
  /** The run's monitor (S05). */
  to: string;
  /** What is running, for example "Full generation". */
  label: string;
  /** Where it is, for example "Step 5 of 9". */
  progress: string;
}

/**
 * The top bar's running indicator (UI_UX_GUIDELINES §6): shown only while a run is active, and a
 * link to its monitor, so long work never blocks navigation.
 */
export function RunIndicator({ to, label, progress }: RunIndicatorProps) {
  return (
    <Link to={to} className="onebe-run-indicator">
      <Icon icon={icons.stepRunning} />
      <span className="onebe-run-indicator__text">
        <span className="onebe-run-indicator__label">{label}</span>
        <span className="onebe-run-indicator__progress">{progress}</span>
      </span>
    </Link>
  );
}
