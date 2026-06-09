import { useEffect, useState } from "react";
import Background from "./components/Background";
import Segmented from "./components/Segmented";
import PreMatch from "./components/PreMatch";
import LiveReplay from "./components/LiveReplay";
import LiveMatch from "./components/LiveMatch";
import Tournament from "./components/Tournament";
import { api } from "./api";
import { paletteVars } from "./teamColors";

export default function App() {
  const [mode, setMode] = useState("live");
  const [teams, setTeams] = useState([]);
  const [matches, setMatches] = useState([]);
  const [loaded, setLoaded] = useState(false);
  const [err, setErr] = useState(null);

  // The active matchup drives the whole page's colour scheme.
  const [matchup, setMatchup] = useState({ home: "England", away: "Brazil" });

  useEffect(() => {
    Promise.all([api.teams(), api.matches()])
      .then(([t, m]) => { setTeams(t); setMatches(m); setLoaded(true); })
      .catch((e) => setErr(String(e)));
  }, []);

  const vars = paletteVars(matchup.home, matchup.away);

  return (
    <div className="app-root" style={vars}>
      <Background />
      <div className="shell">
        <header className="masthead">
          <div className="masthead__brand">
            <span className="masthead__mark">A</span>
            <div>
              <h1 className="masthead__title">Augur</h1>
              <p className="masthead__tag">Live football win probability · Elo × Poisson</p>
            </div>
          </div>
          <Segmented
            value={mode}
            onChange={setMode}
            options={[
              { value: "livematch", label: "Live" },
              { value: "live", label: "Replay" },
              { value: "predict", label: "Predictor" },
              { value: "tournament", label: "Tournament" },
            ]}
          />
        </header>

        {err && <div className="banner banner--err">Backend unreachable: {err}. Is the API running on :8000?</div>}
        {!loaded && !err && <div className="banner">Loading model & ratings…</div>}

        {loaded && (
          <main className="stage">
            {mode === "livematch" && <LiveMatch onMatchup={setMatchup} />}
            {mode === "live" && <LiveReplay matches={matches} onMatchup={setMatchup} />}
            {mode === "predict" && <PreMatch teams={teams} onMatchup={setMatchup} />}
            {mode === "tournament" && <Tournament />}
          </main>
        )}

        <footer className="footer">
          <span>336 teams · 49k matches (1872–2026) · backtested 60.3% acc / −16.6% log-loss</span>
        </footer>
      </div>
    </div>
  );
}
