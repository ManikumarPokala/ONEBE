import { cx } from "../internal/cx";
import "./Meter.css";

export interface MeterProps {
  /** What is measured, for example "Cost this month". */
  label: string;
  value: number;
  max: number;
  /** The numbers as words, for example "$8.40 of $250.00 budget". Always shown: never colour alone. */
  valueText: string;
  className?: string;
}

/**
 * A measured amount against a limit (S18 budget). The bar is decorative: the label, the value
 * text and the percentage carry the meaning (WCAG 1.4.1).
 */
export function Meter({ label, value, max, valueText, className }: MeterProps) {
  const share = max > 0 ? Math.min(1, Math.max(0, value / max)) : 0;
  const percent = Math.round(share * 100);
  return (
    <div className={cx("onebe-meter", className)}>
      <div className="onebe-meter__text">
        <p className="onebe-meter__label">{label}</p>
        <p className="onebe-meter__value">
          {valueText}
          <span className="onebe-meter__percent">{percent}%</span>
        </p>
      </div>
      <div className="onebe-meter__track" aria-hidden="true">
        {/* Width is data, not a design value, so it is set inline as a percentage. */}
        <span className="onebe-meter__fill" style={{ width: `${String(Math.max(share * 100, share > 0 ? 1 : 0))}%` }} />
      </div>
    </div>
  );
}
