import type { LucideIcon } from "lucide-react";

import { iconSize, iconStroke } from "../icons";

export interface IconProps {
  icon: LucideIcon;
  /** sm 16 (inline with small text), md 20 (controls, the default), lg 24 (empty states). */
  size?: keyof typeof iconSize;
  className?: string;
}

/** A decorative icon: always next to text that carries the meaning, so hidden from assistive tech. */
export function Icon({ icon: Glyph, size = "md", className }: IconProps) {
  return (
    <Glyph
      className={className}
      size={iconSize[size]}
      strokeWidth={iconStroke}
      aria-hidden="true"
      focusable="false"
    />
  );
}
