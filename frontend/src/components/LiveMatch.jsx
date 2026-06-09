import { useEffect, useRef, useState } from "react";
import WinProbChart from "./WinProbChart";
import Scoreboard from "./Scoreboard";
import { api, liveWsUrl } from "../api";

// Real live matches via API-Football. Lists in-play fixtures; selecting one
// opens a WebSocket that streams win-probability as the backend polls the feed.
export default function LiveMatch({ onMatchup }) {
  const [fixtures, setFixtures] = useState(null);
  const [enabled, setEnabled] = useState(true);
  const [reason, setReason] = useState("");
  const [loadingList, setLoadingList] = useState(true);
  const [selected, setSelected] = useState(null);

  const [series, setSeries] = useState([]);
  const [events, setEvents] = useState([]);
  const [latest, setLatest] = useState(null);
  const [status, setStatus] = useState("idle"); // idle | live | end | error
  const [note, setNote] = useState("");

  const wsRef = useRef(null);
  const prevRef = useRef(null);

  const loadFixtures = () => {
    setLoadingList(true);
    api.liveFixtures()
      .then((d) => { setEnabled(d.enabled); setReason(d.reason || ""); setFixtures(d.fixtures || []); })
      .catch((e) => { setEnabled(false); setReason(String(e)); setFixtures([]); })
      .finally(() => setLoadingList(false));
  };

  useEffect(() => { loadFixtures(); return stop; /* eslint-disable-next-line */ }, []);

  function stop() {
    if (wsRef.current) { wsRef.current.onclose = null; wsRef.current.close(); wsRef.current = null; }
  }

  const watch = (fx) => {
    stop();
    setSelected(fx);
    setSeries([]); setEvents([]); setLatest(null); setStatus("live"); setNote("");
    prevRef.current = null;

    const ws = new WebSocket(liveWsUrl(fx.fixture_id));
    wsRef.current = ws;

    ws.onmessage = (e) => {
      const d = JSON.parse(e.data);
      if (d.error) { setStatus("error"); setNote(d.error); return; }
      if (d.type === "end") { setStatus("end"); return; }
      if (d.type === "error") { setStatus("error"); setNote(d.detail || "stream error"); return; }
      if (d.type !== "tick") return;

      // Recolour the page to the (resolved) team names.
      onMatchup?.({ home: d.home_team, away: d.away_team });

      const point = { minute: d.minute, home: d.probabilities.home, draw: d.probabilities.draw, away: d.probabilities.away };
      setSeries((s) => {
        const last = s[s.length - 1];
        if (last && last.minute === point.minute) return [...s.slice(0, -1), point];
        return [...s, point];
      });
      setLatest(d);

      const prev = prevRef.current;
      if (prev) {
        if (d.score.home > prev.score.home || d.score.away > prev.score.away)
          setEvents((ev) => [...ev, { minute: d.minute, icon: "⚽" }]);
        if (d.red_cards.home > prev.red_cards.home || d.red_cards.away > prev.red_cards.away)
          setEvents((ev) => [...ev, { minute: d.minute, icon: "🟥" }]);
      }
      prevRef.current = d;
    };
    ws.onclose = () => { if (wsRef.current === ws) wsRef.current = null; };
    ws.onerror = () => { setStatus("error"); setNote("WebSocket error"); };
  };

  // ---- Render ----
  if (!enabled) {
    return (
      <div className="panel">
        <div className="empty">
          <div className="empty__title">Live feed not enabled</div>
          <div className="empty__sub">{reason || "Set API_FOOTBALL_KEY in .env and restart the backend."}</div>
        </div>
      </div>
    );
  }

  const dispHome = latest?.display?.home || selected?.home;
  const dispAway = latest?.display?.away || selected?.away;

  return (
    <div className="panel">
      <div className="panel__row panel__row--between">
        <div>
          <div className="tourn__title">Live matches</div>
          <div className="tourn__sub">
            {loadingList ? "checking the feed…" : `${fixtures?.length || 0} in play · API-Football`}
          </div>
        </div>
        <button className="btn" onClick={loadFixtures} disabled={loadingList}>↻ Refresh</button>
      </div>

      {!loadingList && fixtures?.length === 0 && (
        <div className="empty">
          <div className="empty__title">No matches in play right now</div>
          <div className="empty__sub">
            World Cup 2026 kicks off June 11. When matches are live they appear here —
            meanwhile the <strong>Replay</strong> and <strong>Tournament</strong> tabs work fully.
          </div>
        </div>
      )}

      {fixtures && fixtures.length > 0 && (
        <div className="livelist">
          {fixtures.map((f) => (
            <button
              key={f.fixture_id}
              className={`livelist__item ${selected?.fixture_id === f.fixture_id ? "is-active" : ""}`}
              onClick={() => watch(f)}
            >
              <span className="livelist__min">{f.minute}'</span>
              <span className="livelist__teams">{f.home} <b>{f.score.home}–{f.score.away}</b> {f.away}</span>
              <span className="livelist__league">{f.league}</span>
            </button>
          ))}
        </div>
      )}

      {selected && (
        <>
          <Scoreboard
            home={dispHome}
            away={dispAway}
            score={latest ? latest.score : selected.score}
            minute={latest ? latest.minute : selected.minute}
            redCards={latest ? latest.red_cards : { home: 0, away: 0 }}
            status={status === "error" ? "idle" : status}
          />
          <WinProbChart series={series} events={events} />
          <div className="legend">
            <Legend tone="home" label={dispHome} v={latest?.probabilities.home} />
            <Legend tone="draw" label="Draw" v={latest?.probabilities.draw} />
            <Legend tone="away" label={dispAway} v={latest?.probabilities.away} />
          </div>
          {status === "error" && <div className="hint hint--warn">{note}</div>}
          {status === "live" && series.length < 1 && <div className="hint">Waiting for the first update… (polls every ~20s)</div>}
        </>
      )}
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
