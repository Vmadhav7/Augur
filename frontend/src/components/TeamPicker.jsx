import { useEffect, useMemo, useRef, useState } from "react";
import { teamAccent } from "../teamColors";

// Searchable team dropdown showing each team's Elo rating + rank.
export default function TeamPicker({ teams, value, onChange, tone = "home", placeholder = "Select team" }) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const ref = useRef(null);

  useEffect(() => {
    const onDoc = (e) => { if (ref.current && !ref.current.contains(e.target)) setOpen(false); };
    document.addEventListener("mousedown", onDoc);
    return () => document.removeEventListener("mousedown", onDoc);
  }, []);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    const list = q ? teams.filter((t) => t.team.toLowerCase().includes(q)) : teams;
    return list.slice(0, 40);
  }, [teams, query]);

  const selected = teams.find((t) => t.team === value);

  return (
    <div className={`picker ${open ? "is-open" : ""}`} style={{ "--tone": `var(--${tone})` }} ref={ref}>
      <button className="picker__control" onClick={() => setOpen((o) => !o)}>
        <span
          className="picker__dot"
          style={selected ? { background: teamAccent(selected.team) } : undefined}
        />
        <span className="picker__name">{selected ? selected.team : placeholder}</span>
        {selected && <span className="picker__rating">{selected.rating}</span>}
        <span className="picker__chev">▾</span>
      </button>

      {open && (
        <div className="picker__menu">
          <input
            autoFocus
            className="picker__search"
            placeholder="Search teams…"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          <div className="picker__list">
            {filtered.map((t) => (
              <button
                key={t.team}
                className={`picker__item ${t.team === value ? "is-selected" : ""}`}
                onClick={() => { onChange(t.team); setOpen(false); setQuery(""); }}
              >
                <span className="picker__swatch" style={{ background: teamAccent(t.team) }} />
                <span className="picker__rank">#{t.rank}</span>
                <span className="picker__item-name">{t.team}</span>
                <span className="picker__item-rating">{t.rating}</span>
              </button>
            ))}
            {filtered.length === 0 && <div className="picker__empty">No teams match “{query}”.</div>}
          </div>
        </div>
      )}
    </div>
  );
}
