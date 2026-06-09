// Broadcast-style scoreboard: teams, live score, clock, red cards.
export default function Scoreboard({ home, away, score, minute, redCards, status }) {
  return (
    <div className="scoreboard">
      <div className="scoreboard__side scoreboard__side--home">
        <span className="scoreboard__team">{home}</span>
        {redCards?.home > 0 && <span className="scoreboard__red" title="Red card">🟥{redCards.home > 1 ? `×${redCards.home}` : ""}</span>}
      </div>

      <div className="scoreboard__center">
        <div className="scoreboard__score">
          <span>{score.home}</span>
          <span className="scoreboard__dash">–</span>
          <span>{score.away}</span>
        </div>
        <div className={`scoreboard__clock ${status === "live" ? "is-live" : ""}`}>
          {status === "live" && <span className="scoreboard__pulse" />}
          {status === "end" ? "FT" : `${minute}'`}
        </div>
      </div>

      <div className="scoreboard__side scoreboard__side--away">
        {redCards?.away > 0 && <span className="scoreboard__red" title="Red card">🟥{redCards.away > 1 ? `×${redCards.away}` : ""}</span>}
        <span className="scoreboard__team">{away}</span>
      </div>
    </div>
  );
}
