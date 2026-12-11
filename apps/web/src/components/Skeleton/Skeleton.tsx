import type { CSSProperties } from "react";

import { cx } from "../internal/cx";
import "./Skeleton.css";

export interface SkeletonProps {
  /** text: one line of body text; heading: a title line; block: an area such as a card or preview; circle: a status icon. */
  shape?: "text" | "heading" | "block" | "circle";
  /** CSS width, for example "60%" or "12ch". */
  width?: string;
  /** CSS height, for blocks. */
  height?: string;
  className?: string;
}

/**
 * A grid-coloured placeholder in the shape of the coming content. Static: nothing loops
 * (brand motion rule). Decorative; the loading container announces itself instead.
 */
export function Skeleton({ shape = "text", width, height, className }: SkeletonProps) {
  const style: CSSProperties = { width, height };
  return <span className={cx("onebe-skeleton", `onebe-skeleton--${shape}`, className)} style={style} aria-hidden="true" />;
}
