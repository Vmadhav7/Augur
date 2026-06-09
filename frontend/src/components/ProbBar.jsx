import { useCountUp } from "../hooks/useCountUp";

function Segment({ label, value, tone }) {
  const v = useCountUp(value * 100);
  return (
    <div className="probbar__seg" style={{ "--tone": `var(--${tone})`, width: `${value * 100}%` }}>
      <span className="probbar__seg-inner">
        <span className="probbar__seg-label">{label}</span>
        <span className="probbar__seg-val">{v.toFixed(1)}%</span>
      </span>
    </div>
  );
}

// Three-way stacked probability bar (home / draw / away) with animated widths.
export default function ProbBar({ probs, homeLabel = "Home", awayLabel = "Away" }) {
  return (
    <div className="probbar">
      <div className="probbar__track">
        <Segment label={homeLabel} value={probs.home} tone="home" />
        <Segment label="Draw" value={probs.draw} tone="draw" />
        <Segment label={awayLabel} value={probs.away} tone="away" />
      </div>
    </div>
  );
}
