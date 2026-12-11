import { useEffect, useState } from "react";

/**
 * True once `active` has stayed true for `delayMs` (300 ms by default). Skeletons wait this long
 * so fast responses never flash a placeholder (DESIGN_SYSTEM.md, Skeleton row).
 */
export function useDelayedFlag(active: boolean, delayMs = 300): boolean {
  const [waited, setWaited] = useState(false);
  useEffect(() => {
    if (!active) return;
    const timer = window.setTimeout(() => {
      setWaited(true);
    }, delayMs);
    return () => {
      window.clearTimeout(timer);
      setWaited(false);
    };
  }, [active, delayMs]);
  return active && waited;
}
