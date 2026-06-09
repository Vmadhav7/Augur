import { useEffect, useRef, useState } from "react";

// Smoothly animates a number toward `target` with an ease-out curve.
// Used for the probability percentages so they roll instead of snapping.
export function useCountUp(target, { duration = 600 } = {}) {
  const [value, setValue] = useState(target);
  const fromRef = useRef(target);
  const startRef = useRef(0);
  const rafRef = useRef(0);

  useEffect(() => {
    const from = fromRef.current;
    const delta = target - from;
    if (delta === 0) return;

    cancelAnimationFrame(rafRef.current);
    startRef.current = 0;

    const tick = (now) => {
      if (!startRef.current) startRef.current = now;
      const t = Math.min(1, (now - startRef.current) / duration);
      const eased = 1 - Math.pow(1 - t, 3); // easeOutCubic
      const next = from + delta * eased;
      setValue(next);
      if (t < 1) {
        rafRef.current = requestAnimationFrame(tick);
      } else {
        fromRef.current = target;
      }
    };
    rafRef.current = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(rafRef.current);
  }, [target, duration]);

  return value;
}
