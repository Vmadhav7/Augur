import { useEffect, useLayoutEffect, useRef, useState } from "react";

// Segmented control with a sliding active pill. The pill measures the *actual*
// active button (offsetLeft/offsetWidth) so it stays aligned even when the
// labels have different widths, fonts load late, or the layout resizes.
export default function Segmented({ options, value, onChange }) {
  const containerRef = useRef(null);
  const btnRefs = useRef({});
  const [pill, setPill] = useState({ left: 0, width: 0, ready: false });

  const measure = () => {
    const el = btnRefs.current[value];
    if (el) setPill({ left: el.offsetLeft, width: el.offsetWidth, ready: true });
  };

  useLayoutEffect(measure, [value, options]);

  // Re-measure when the container resizes or web fonts finish loading.
  useEffect(() => {
    const ro = new ResizeObserver(measure);
    if (containerRef.current) ro.observe(containerRef.current);
    if (document.fonts?.ready) document.fonts.ready.then(measure);
    return () => ro.disconnect();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value, options]);

  return (
    <div className="segmented" ref={containerRef}>
      <span
        className="segmented__pill"
        style={{ left: pill.left, width: pill.width, opacity: pill.ready ? 1 : 0 }}
      />
      {options.map((o) => (
        <button
          key={o.value}
          ref={(el) => { btnRefs.current[o.value] = el; }}
          className={`segmented__btn ${o.value === value ? "is-active" : ""}`}
          onClick={() => onChange(o.value)}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}
