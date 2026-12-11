import { useCallback, useEffect, useLayoutEffect, useRef, useState, type CSSProperties, type ReactNode } from "react";

import { tokens } from "../../design/tokens";
import { cx } from "../internal/cx";
import "./Tooltip.css";

export type TooltipPlacement = "bottom" | "top" | "right" | "left";

export interface TooltipProps {
  /** The words shown. For an icon button they are the same words as its accessible name. */
  text: string;
  /** Preferred side. The tooltip flips or shifts when that side would leave the viewport. */
  placement?: TooltipPlacement;
  /** Shown without hover or focus: for the catalogue only. */
  forceVisible?: boolean;
  children: ReactNode;
}

/** Hiding waits motion.duration.fast, so a pointer on its way to the tooltip keeps it open. */
const HIDE_DELAY_MS = parseFloat(tokens.motion.duration.fast);
/** Space kept between a top or bottom tooltip and the left or right viewport edge (space.8). */
const EDGE = parseFloat(tokens.space["8"]);

/**
 * A visual tooltip on hover and keyboard focus. WCAG 1.4.13: it stays while the pointer moves
 * from the control onto the tooltip (a hover bridge covers the gap, and hiding waits 120 ms), it
 * stays until the pointer or focus leaves, and Esc dismisses it. Near a viewport edge it flips to
 * the other side, or moves sideways to stay 8 px (space.8) inside the viewport, so it is never clipped. It repeats the
 * control's accessible name, so it is hidden from assistive tech to avoid reading the name twice.
 */
export function Tooltip({ text, placement = "bottom", forceVisible = false, children }: TooltipProps) {
  const [visible, setVisible] = useState(false);
  const [position, setPosition] = useState<Position>({ side: placement, shift: 0 });
  const anchorRef = useRef<HTMLSpanElement>(null);
  const tipRef = useRef<HTMLSpanElement>(null);
  const hideTimer = useRef<number | undefined>(undefined);
  const shown = visible || forceVisible;

  const cancelHide = useCallback(() => {
    window.clearTimeout(hideTimer.current);
  }, []);

  const show = useCallback(() => {
    cancelHide();
    setVisible(true);
  }, [cancelHide]);

  const hideNow = useCallback(() => {
    cancelHide();
    setVisible(false);
  }, [cancelHide]);

  const hideSoon = useCallback(() => {
    cancelHide();
    hideTimer.current = window.setTimeout(() => {
      setVisible(false);
    }, HIDE_DELAY_MS);
  }, [cancelHide]);

  useEffect(() => cancelHide, [cancelHide]);

  useEffect(() => {
    if (!visible) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") hideNow();
    };
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [visible, hideNow]);

  // Collision handling: measure before paint and pick a side and sideways shift that fit.
  useLayoutEffect(() => {
    if (!shown || !anchorRef.current || !tipRef.current) return;
    setPosition(fit(anchorRef.current.getBoundingClientRect(), tipRef.current, placement));
  }, [shown, placement, text]);

  return (
    // The wrapper only observes hover and focus of the control inside it; it is not a control.
    // eslint-disable-next-line jsx-a11y/no-static-element-interactions
    <span
      ref={anchorRef}
      className="onebe-tooltip-anchor"
      onPointerEnter={show}
      onPointerLeave={hideSoon}
      onFocus={(event) => {
        // Keyboard focus only: a mouse click already showed it on hover.
        if (event.target.matches(":focus-visible")) show();
      }}
      onBlur={hideNow}
    >
      {children}
      <span
        ref={tipRef}
        className={cx("onebe-tooltip", `onebe-tooltip--${position.side}`)}
        // Measured at run time: how far a top or bottom tooltip moves sideways to stay EDGE
        // inside the viewport. A geometry value, not a design size.
        style={{ "--onebe-tooltip-shift": `${String(position.shift)}px` } as CSSProperties}
        data-visible={shown || undefined}
        aria-hidden="true"
      >
        {text}
      </span>
    </span>
  );
}

interface Position {
  side: TooltipPlacement;
  /** Sideways move in px for top and bottom tooltips; 0 when centred under the control fits. */
  shift: number;
}

/**
 * Chooses the side (flipping when the preferred one lacks room) and, for top and bottom, moves the
 * tooltip sideways just enough to keep EDGE between it and the viewport edge.
 */
function fit(anchor: DOMRect, tip: HTMLElement, preferred: TooltipPlacement): Position {
  const width = tip.offsetWidth;
  const height = tip.offsetHeight;
  const viewportWidth = document.documentElement.clientWidth;
  const viewportHeight = window.innerHeight;

  const room: Record<TooltipPlacement, boolean> = {
    bottom: viewportHeight - anchor.bottom - 2 * EDGE >= height,
    top: anchor.top - 2 * EDGE >= height,
    right: viewportWidth - anchor.right - 2 * EDGE >= width,
    left: anchor.left - 2 * EDGE >= width,
  };
  const opposite = { bottom: "top", top: "bottom", right: "left", left: "right" } as const;

  let side: TooltipPlacement = preferred;
  if (!room[preferred]) {
    if (room[opposite[preferred]]) side = opposite[preferred];
    else if (preferred === "left" || preferred === "right") side = room.bottom ? "bottom" : "top";
  }

  let shift = 0;
  if (side === "top" || side === "bottom") {
    const centred = anchor.left + anchor.width / 2 - width / 2;
    const clamped = Math.min(Math.max(centred, EDGE), Math.max(EDGE, viewportWidth - EDGE - width));
    shift = Math.round(clamped - centred);
  }
  return { side, shift };
}
