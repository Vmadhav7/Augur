import { useEffect, useMemo, useRef, useState } from "react";
import WinProbChart from "./WinProbChart";
import Scoreboard from "./Scoreboard";
import Slider from "./Slider";
import { api } from "../api";

// Playback speed in *match-minutes per real second*. Instant fills immediately.
const SPEEDS = { Slow: 6, Normal: 16, Fast: 34, Instant: Infinity };
const SPEED_KEYS = Object.keys(SPEEDS);
const lerp = (a, b, t) => a + (b - a) * t;

export default function LiveReplay({ matches, onMatchup }) {
  const [wc, setWc] = useState([]);                      // real WC matches
  const [sel, setSel] = useState(null);
  const [full, setFull] = useState(null);               // { home, away, points }
  const [playMinute, setPlayMinute] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [speedKey, setSpeedKey] = useState("Normal");

  const rafRef = useRef(0);
  const lastRef = useRef(0);
  const playRef = useRef(0);
  const mpsRef = useRef(SPEEDS.Normal);

  useEffect(() => { mpsRef.current = SPEEDS[speedKey]; }, [speedKey]);

  // Load the real World Cup match list once, then default to the most recent
  // match (the final) so something plays immediately.
  useEffect(() => {
    api.wcMatches()
      .then((d) => {
        const list = d.enabled ? d.matches : [];
        setWc(list);
        setSel((cur) => cur || (list[0] ? { id: list[0].fixture_id, source: "wc" } : null));
      })
      .catch(() => setWc([]));
  }, []);

  const tick = (ts) => {
    if (!lastRef.current) lastRef.current = ts;
    const dt = (ts - lastRef.current) / 1000;
    lastRef.current = ts;
    const mps = mpsRef.current;
    let next = playRef.current + (mps === Infinity ? 90 : mps * dt);
    if (next >= 90) { playRef.current = 90; setPlayMinute(90); setPlaying(false); return; }
    playRef.current = next;
    setPlayMinute(next);
    rafRef.current = requestAnimationFrame(tick);
  };

  const play = () => {
    cancelAnimationFrame(rafRef.current);
    playRef.current = 0; lastRef.current = 0;
    setPlayMinute(0); setPlaying(true);
    rafRef.current = requestAnimationFrame(tick);
  };

  // Load the selected match's curve (demo or real), then auto-play.
  useEffect(() => {
    if (!sel) return;
    let alive = true;
    cancelAnimationFrame(rafRef.current);
    setFull(null); setPlaying(false); playRef.current = 0; setPlayMinute(0);

    const req = sel.source === "demo" ? api.replay(sel.id) : api.wcReplay(sel.id);
    req.then((d) => {
      if (!alive) return;
      setFull(d);
      onMatchup?.({ home: d.home, away: d.away });
      rafRef.current = requestAnimationFrame((ts) => {
        lastRef.current = ts; setPlaying(true); rafRef.current = requestAnimationFrame(tick);
      });
    });
    return () => { alive = false; cancelAnimationFrame(rafRef.current); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sel]);

  const events = useMemo(() => {
    if (!full) return [];
    const evs = [];
    let prev = null;
    for (const p of full.points) {
      if (prev) {
        if (p.score.home > prev.score.home || p.score.away > prev.score.away)
          evs.push({ minute: p.minute, icon: "⚽" });
        if (p.red_cards.home > prev.red_cards.home || p.red_cards.away > prev.red_cards.away)
          evs.push({ minute: p.minute, icon: "🟥" });
      }
      prev = p;
    }
    return evs;
  }, [full]);

  // Group the WC matches by round for the dropdown.
  const wcGroups = useMemo(() => {
    const order = [];
    const by = {};
    for (const m of wc) {
      if (!by[m.round]) { by[m.round] = []; order.push(m.round); }
      by[m.round].push(m);
    }
    return order.map((r) => ({ round: r, items: by[r] }));
  }, [wc]);

  const points = full?.points ?? [];
  const idx = points.length ? Math.min(points.length - 1, Math.floor(playMinute)) : 0;
  const frac = playMinute - Math.floor(playMinute);

  const series = [];
  for (let i = 0; i <= idx && points.length; i++) {
    const p = points[i];
    series.push({ minute: p.minute, ...p.probabilities });
  }
  if (points.length && idx < points.length - 1 && frac > 0) {
    const a = points[idx].probabilities, b = points[idx + 1].probabilities;
    series.push({ minute: playMinute, home: lerp(a.home, b.home, frac), draw: lerp(a.draw, b.draw, frac), away: lerp(a.away, b.away, frac) });
  }

  const cur = points[idx];
  const curProb = series[series.length - 1];
  const status = !full ? "idle" : playing ? "live" : playMinute >= 90 ? "end" : "idle";
  const visibleEvents = events.filter((e) => e.minute <= playMinute + 0.001);

  const onSelectWc = (e) => {
    const id = Number(e.target.value);
    if (id) setSel({ id, source: "wc" });
  };
  const wcActiveId = sel?.source === "wc" ? sel.id : "";

  return (
    <div className="panel">
      <div className="replay-pick">
        <span className="replay-pick__label">World Cup {/* season */}match</span>
        {wc.length > 0 ? (
          <select className="matchselect matchselect--wide" value={wcActiveId} onChange={onSelectWc}>
            <option value="" disabled hidden>Select a match…</option>
            {wcGroups.map((g) => (
              <optgroup key={g.round} label={g.round}>
                {g.items.map((m) => (
                  <option key={m.fixture_id} value={m.fixture_id}>
                    {m.home} {m.score.home}–{m.score.away} {m.away}
                  </option>
                ))}
              </optgroup>
            ))}
          </select>
        ) : (
          <span className="hint">Loading World Cup matches…</span>
        )}
      </div>

      <Scoreboard
        home={full?.home || "—"}
        away={full?.away || "—"}
        score={cur ? cur.score : { home: 0, away: 0 }}
        minute={Math.floor(playMinute)}
        redCards={cur ? cur.red_cards : { home: 0, away: 0 }}
        status={status}
      />

      <WinProbChart series={series} events={visibleEvents} />

      <div className="legend">
        <Legend tone="home" label={full?.home} v={curProb?.home} />
        <Legend tone="draw" label="Draw" v={curProb?.draw} />
        <Legend tone="away" label={full?.away} v={curProb?.away} />
      </div>

      <div className="panel__row panel__row--between controls">
        <div className="controls__btns">
          <button className="btn btn--accent" onClick={play}>
            {status === "live" ? "↻ Restart" : "▶ Replay"}
          </button>
        </div>
        <div className="controls__speed">
          <Slider label="Speed" value={SPEED_KEYS.indexOf(speedKey)} min={0} max={SPEED_KEYS.length - 1}
                  onChange={(i) => setSpeedKey(SPEED_KEYS[i])} tone="home" />
          <span className="controls__speed-tag">{speedKey}</span>
        </div>
      </div>
    </div>
  );
}

function Legend({ tone, label, v }) {
  return (
    <div className="legend__item" style={{ "--tone": `var(--${tone})` }}>
      <span className="legend__swatch" />
      <span className="legend__label">{label}</span>
      {v != null && <span className="legend__val">{(v * 100).toFixed(0)}%</span>}
    </div>
  );
}
