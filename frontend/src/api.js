// Thin client for the FastAPI backend. Uses same-origin relative URLs, which
// Vite proxies to :8000 in dev and which work directly when served together.

async function getJSON(url) {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}

export const api = {
  teams: () => getJSON("/api/teams").then((d) => d.teams),
  matches: () => getJSON("/api/matches").then((d) => d.matches),
  replay: (matchId) => getJSON(`/api/replay/${matchId}`),
  tournament: (n = 5000) => getJSON(`/api/tournament?n=${n}`),
  predict: (home, away, neutral = true) =>
    getJSON(`/api/predict?home=${encodeURIComponent(home)}&away=${encodeURIComponent(away)}&neutral=${neutral}`),
  live: ({ home, away, minute, score_home, score_away, red_home, red_away, neutral = true }) =>
    getJSON(
      `/api/live?home=${encodeURIComponent(home)}&away=${encodeURIComponent(away)}` +
        `&minute=${minute}&score_home=${score_home}&score_away=${score_away}` +
        `&red_home=${red_home}&red_away=${red_away}&neutral=${neutral}`
    ),
  liveFixtures: () => getJSON("/api/live-fixtures"),
  wcMatches: () => getJSON("/api/wc-matches"),
  wcReplay: (fixtureId) => getJSON(`/api/wc-replay/${fixtureId}`),
};

const wsProto = () => (location.protocol === "https:" ? "wss" : "ws");

// Build a ws:// URL for the replay stream, honoring https in production.
export function replayWsUrl(matchId, { step = 5, delay = 0.8 } = {}) {
  return `${wsProto()}://${location.host}/ws/replay/${matchId}?step=${step}&delay=${delay}`;
}

// ws:// URL for a real live fixture stream.
export function liveWsUrl(fixtureId) {
  return `${wsProto()}://${location.host}/ws/live/${fixtureId}`;
}
