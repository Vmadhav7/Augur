import { useEffect, useState } from "react";
import TeamPicker from "./TeamPicker";
import Toggle from "./Toggle";
import Slider from "./Slider";
import ProbBar from "./ProbBar";
import { api } from "../api";

// Pre-match predictor + a slider-driven "what-if" live explorer.
export default function PreMatch({ teams, onMatchup }) {
  const [home, setHome] = useState("England");
  const [away, setAway] = useState("Brazil");
  const [neutral, setNeutral] = useState(true);

  // Report the active matchup up so the page recolours to the two teams.
  useEffect(() => { onMatchup?.({ home, away }); }, [home, away]);

  // What-if explorer state
  const [minute, setMinute] = useState(0);
  const [sh, setSh] = useState(0);
  const [sa, setSa] = useState(0);
  const [rh, setRh] = useState(0);
  const [ra, setRa] = useState(0);

  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!home || !away || home === away) { setResult(null); return; }
    let alive = true;
    api
      .live({ home, away, minute, score_home: sh, score_away: sa, red_home: rh, red_away: ra, neutral })
      .then((r) => alive && (setResult(r), setError(null)))
      .catch((e) => alive && setError(String(e)));
    return () => { alive = false; };
  }, [home, away, neutral, minute, sh, sa, rh, ra]);

  const swap = () => { setHome(away); setAway(home); };

  return (
    <div className="panel">
      <div className="matchup">
        <TeamPicker teams={teams} value={home} onChange={setHome} tone="home" />
        <button className="matchup__swap" onClick={swap} title="Swap sides">⇄</button>
        <TeamPicker teams={teams} value={away} onChange={setAway} tone="away" placeholder="Select team" />
      </div>

      <div className="panel__row">
        <Toggle checked={neutral} onChange={setNeutral} label="Neutral venue" />
        {home === away && <span className="hint hint--warn">Pick two different teams</span>}
      </div>

      {result && (
        <>
          <div className="readout">
            <Outcome label={home} tone="home" value={result.probabilities.home} />
            <Outcome label="Draw" tone="draw" value={result.probabilities.draw} />
            <Outcome label={away} tone="away" value={result.probabilities.away} />
          </div>
          <ProbBar probs={result.probabilities} homeLabel={home} awayLabel={away} />
        </>
      )}
      {error && <div className="hint hint--warn">{error}</div>}

      <div className="explorer">
        <div className="explorer__head">
          <span className="explorer__title">What-if explorer</span>
          <span className="explorer__sub">drag to simulate any game state</span>
        </div>
        <Slider label="Minute" value={minute} min={0} max={90} onChange={setMinute} suffix="'" tone="draw" />
        <div className="explorer__grid">
          <Slider label={`${home} goals`} value={sh} min={0} max={6} onChange={setSh} tone="home" />
          <Slider label={`${away} goals`} value={sa} min={0} max={6} onChange={setSa} tone="away" />
          <Slider label={`${home} red cards`} value={rh} min={0} max={3} onChange={setRh} tone="home" />
          <Slider label={`${away} red cards`} value={ra} min={0} max={3} onChange={setRa} tone="away" />
        </div>
      </div>
    </div>
  );
}

function Outcome({ label, value, tone }) {
  return (
    <div className="outcome" style={{ "--tone": `var(--${tone})` }}>
      <span className="outcome__val">{(value * 100).toFixed(1)}<small>%</small></span>
      <span className="outcome__label">{label}</span>
    </div>
  );
}
