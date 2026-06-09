// Hand-rolled SVG stacked-area chart of win probability over match minutes.
// Bands (bottom→top): home (teal) · draw (slate) · away (amber).
// No chart library — full control over the aesthetic.

const W = 1000;
const H = 340;
const PAD = { t: 18, r: 18, b: 28, l: 18 };
const PLOT_W = W - PAD.l - PAD.r;
const PLOT_H = H - PAD.t - PAD.b;

const x = (minute) => PAD.l + (Math.min(minute, 90) / 90) * PLOT_W;
const y = (frac) => PAD.t + (1 - frac) * PLOT_H;

// Build a closed band polygon between two cumulative-fraction accessors.
function bandPath(series, lower, upper) {
  if (series.length === 0) return "";
  const top = series.map((p) => `${x(p.minute).toFixed(1)},${y(upper(p)).toFixed(1)}`);
  const bottom = [...series].reverse().map((p) => `${x(p.minute).toFixed(1)},${y(lower(p)).toFixed(1)}`);
  return `M${top.join(" L")} L${bottom.join(" L")} Z`;
}

function linePath(series, accessor) {
  return series.map((p, i) => `${i ? "L" : "M"}${x(p.minute).toFixed(1)},${y(accessor(p)).toFixed(1)}`).join(" ");
}

export default function WinProbChart({ series, events = [], current }) {
  const home = (p) => p.home;
  const homeDraw = (p) => p.home + p.draw;

  const last = series[series.length - 1];
  const playheadX = last ? x(last.minute) : PAD.l;

  return (
    <div className="chart">
      <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" className="chart__svg">
        <defs>
          <linearGradient id="gHome" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="var(--home)" stopOpacity="0.42" />
            <stop offset="100%" stopColor="var(--home)" stopOpacity="0.06" />
          </linearGradient>
          <linearGradient id="gAway" x1="0" y1="1" x2="0" y2="0">
            <stop offset="0%" stopColor="var(--away)" stopOpacity="0.42" />
            <stop offset="100%" stopColor="var(--away)" stopOpacity="0.06" />
          </linearGradient>
        </defs>

        {/* horizontal guide lines at 25 / 50 / 75% */}
        {[0.25, 0.5, 0.75].map((g) => (
          <line key={g} className="chart__guide" x1={PAD.l} x2={W - PAD.r} y1={y(g)} y2={y(g)} />
        ))}

        {series.length > 1 && (
          <>
            <path d={bandPath(series, () => 0, home)} fill="url(#gHome)" />
            <path d={bandPath(series, home, homeDraw)} fill="var(--draw-soft)" />
            <path d={bandPath(series, homeDraw, () => 1)} fill="url(#gAway)" />

            {/* crisp dividing strokes */}
            <path d={linePath(series, home)} className="chart__line chart__line--home" />
            <path d={linePath(series, homeDraw)} className="chart__line chart__line--away" />
          </>
        )}

        {/* event guide lines (icons are overlaid as crisp HTML below) */}
        {events.map((ev, i) => (
          <line
            key={i}
            className="chart__event-line"
            x1={x(ev.minute)} x2={x(ev.minute)}
            y1={PAD.t} y2={H - PAD.b}
          />
        ))}

        {/* live playhead */}
        {last && (
          <g transform={`translate(${playheadX},0)`}>
            <line className="chart__playhead" y1={PAD.t} y2={H - PAD.b} />
            <circle className="chart__playhead-dot" cy={y(last.home)} r="4.5" />
          </g>
        )}

        {/* minute axis ticks */}
        {[0, 15, 30, 45, 60, 75, 90].map((m) => (
          <text key={m} className="chart__tick" x={x(m)} y={H - 8} textAnchor="middle">{m}'</text>
        ))}
      </svg>

      {/* Event icons sit on the timeline, rendered as HTML so they stay crisp
          and undistorted regardless of the SVG's non-uniform scaling. */}
      <div className="chart__overlay">
        {events.map((ev, i) => (
          <span
            key={i}
            className={`chart__ev ${ev.icon === "🟥" ? "chart__ev--card" : ""}`}
            style={{ left: `${(x(ev.minute) / W) * 100}%` }}
            title={`${ev.minute}'`}
          >
            {ev.icon}
          </span>
        ))}
      </div>
    </div>
  );
}
