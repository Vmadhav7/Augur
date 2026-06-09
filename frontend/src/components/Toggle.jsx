// Custom switch — accent follows the `tone` (teal by default).
export default function Toggle({ checked, onChange, label, tone = "home" }) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      className={`toggle ${checked ? "is-on" : ""}`}
      style={{ "--tone": `var(--${tone})` }}
      onClick={() => onChange(!checked)}
    >
      <span className="toggle__track">
        <span className="toggle__thumb" />
      </span>
      {label && <span className="toggle__label">{label}</span>}
    </button>
  );
}
