import type { LucideIcon } from "lucide-react";

export interface NavItem {
  to: string;
  label: string;
  icon: LucideIcon;
  /** Match the route exactly (for "/"). */
  end?: boolean;
  /**
   * The section exists but is not available yet. It stays visible, with this reason as helper
   * text, so people learn the whole flow (UI_UX_GUIDELINES §2.2).
   */
  disabledReason?: string;
}
