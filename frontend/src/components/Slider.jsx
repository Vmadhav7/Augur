// Custom range slider with a filled track that reflects the value.
export default function Slider({ label, value, min, max, step = 1, onChange, tone = "home", suffix = "" }) {
  const pct = ((value - min) / (max - min)) * 100;
  return (
    <label className="slider" style={{ "--tone": `var(--${tone})`, "--pct": `${pct}%` }}>
      {label && (
        <span className="slider__head">
          <span className="slider__label">{label}</span>
          <span className="slider__value">{value}{suffix}</span>
        </span>
      )}
      <input
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
      />
    </label>
  );
}
