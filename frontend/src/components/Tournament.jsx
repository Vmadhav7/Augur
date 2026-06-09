import { useEffect, useState } from "react";
import Segmented from "./Segmented";
import { api } from "../api";
import { teamAccent } from "../teamColors";

// Monte-Carlo World Cup odds: each team's probability of winning / reaching the
// final / reaching the semis, as a ranked, team-coloured bar chart.
const SIM_OPTIONS = [
  { value: 2000, label: "2k" },
  { value: 5000, label: "5k" },
  { value: 10000, label: "10k" },
];
const METRICS = [
  { key: "win", label: "Champion" },
  { key: "final", label: "Final" },
  { key: "semi", label: "Semi-final" },
];

export default function Tournament() {
  const [n, setN] = useState(5000);
  const [metric, setMetric] = useState("win");
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let alive = true;
    setLoading(true);
    api.tournament(n).then((d) => { if (alive) { setData(d); setLoading(false); } });
    return () => { alive = false; };
  }, [n]);

  const rows = data
    ? [...data.results].sort((a, b) => b[metric] - a[metric]).filter((r) => r[metric] > 0.001).slice(0, 20)
    : [];
  const max = rows.length ? rows[0][metric] : 1;

  return (
    <div className="panel">
      <div className="panel__row panel__row--between">
        <div>
          <div className="tourn__title">World Cup 2026 — title odds</div>
          <div className="tourn__sub">{data ? `${data.n.toLocaleString()} Monte-Carlo simulations · 12 groups · 48 teams` : "simulating…"}</div>
        </div>
        <div className="tourn__controls">
          <Segmented value={metric} onChange={setMetric} options={METRICS.map((m) => ({ value: m.key, label: m.label }))} />
          <Segmented value={n} onChange={setN} options={SIM_OPTIONS} />
        </div>
      </div>

      <div className={`tourn__list ${loading ? "is-loading" : ""}`}>
        {rows.map((r, i) => {
          const color = teamAccent(r.team);
          const pct = r[metric] * 100;
          return (
            <div className="tourn__row" key={r.team} style={{ "--c": color }}>
              <span className="tourn__rank">{i + 1}</span>
              <span className="tourn__swatch" />
              <span className="tourn__team">{r.team}</span>
              <span className="tourn__bar-wrap">
                <span className="tourn__bar" style={{ width: `${(r[metric] / max) * 100}%` }} />
              </span>
              <span className="tourn__pct">{pct < 0.1 ? "<0.1" : pct.toFixed(1)}%</span>
            </div>
          );
        })}
        {!loading && rows.length === 0 && <div className="hint">No teams clear the threshold.</div>}
      </div>

      <div className="tourn__note">
        Knockout bracket is an Elo-seeded approximation; field, groups and match
        model are real. Higher sim counts give smoother estimates.
      </div>
    </div>
  );
}
