"""
FastAPI backend for the live win-probability engine.

Endpoints
  GET  /api/health                       -> liveness
  GET  /api/teams                         -> ranked teams + ratings
  GET  /api/predict?home=&away=&neutral=  -> pre-match probabilities
  GET  /api/matches                       -> available replay scripts
  WS   /ws/replay/{match_id}?step=&delay= -> streams live win-prob per minute

The WebSocket is what drives the animated chart. It needs no external API — it
replays a scripted match through the trained model. Swapping in a real live
feed (Phase 2) means pushing real (minute, score, cards) states into the same
ModelService.live() call.
"""

from __future__ import annotations

import asyncio
import json
import os

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from . import live_feed
from .model_service import get_service
from .replay import SAMPLE_MATCHES, ScriptedMatch

load_dotenv()  # pick up API_FOOTBALL_KEY from .env if present

# Which World Cup season to source real replays from. The Free API plan only
# covers 2022–2024, so 2022 by default; bump to 2026 when the plan allows it.
WC_REPLAY_SEASON = int(os.getenv("WC_REPLAY_SEASON", "2022"))
WC_CACHE_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "ml", "data", "wc_cache")


def _series_for(match: ScriptedMatch) -> list:
    """Minute-by-minute win-probability points for any ScriptedMatch."""
    svc = get_service()
    svc.ratings.setdefault(match.home, 1500.0)
    svc.ratings.setdefault(match.away, 1500.0)
    points = []
    for state in match.stream(step=1):
        r = svc.live(
            home=match.home, away=match.away,
            minute=state["minute"],
            score_home=state["score_home"], score_away=state["score_away"],
            red_home=state["red_home"], red_away=state["red_away"],
            neutral=match.neutral,
        )
        points.append({
            "minute": state["minute"],
            "score": r["score"],
            "red_cards": r["red_cards"],
            "probabilities": r["probabilities"],
        })
    return points

app = FastAPI(title="Augur — Live Win-Probability Engine", version="0.1.0")

# Dev CORS — lock this down to the deployed frontend origin in production.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/teams")
def teams() -> dict:
    return {"teams": get_service().teams()}


@app.get("/api/predict")
def predict(home: str, away: str, neutral: bool = True) -> dict:
    svc = get_service()
    try:
        return svc.prematch(home, away, neutral)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=f"Unknown team: {e}")


@app.get("/api/live")
def live(
    home: str,
    away: str,
    minute: int = 0,
    score_home: int = 0,
    score_away: int = 0,
    red_home: int = 0,
    red_away: int = 0,
    neutral: bool = True,
) -> dict:
    """What-if probabilities for an arbitrary game state (drives the slider explorer)."""
    svc = get_service()
    try:
        return svc.live(home, away, minute, score_home, score_away,
                        red_home, red_away, neutral)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=f"Unknown team: {e}")


@app.get("/api/matches")
def matches() -> dict:
    return {
        "matches": [
            {"id": mid, "home": m.home, "away": m.away, "neutral": m.neutral}
            for mid, m in SAMPLE_MATCHES.items()
        ]
    }


@app.get("/api/replay/{match_id}")
def replay_series(match_id: str) -> dict:
    """
    Full minute-by-minute win-probability curve for a scripted match, computed
    in one request. The frontend animates this client-side (smooth, no network
    stutter); the WebSocket below is reserved for genuinely live matches.
    """
    match = SAMPLE_MATCHES.get(match_id)
    if match is None:
        raise HTTPException(status_code=404, detail=f"Unknown match: {match_id}")
    return {
        "home": match.home, "away": match.away, "neutral": match.neutral,
        "points": _series_for(match),
    }


_tournament_cache: dict = {}


@app.get("/api/tournament")
def tournament(n: int = 5000) -> dict:
    """Monte-Carlo World Cup 2026 odds. Cached per `n` (deterministic seed)."""
    n = max(500, min(n, 20000))
    if n not in _tournament_cache:
        from tournament import TournamentSim  # ml/src is on path via model_service
        sim = TournamentSim(seed=0)
        _tournament_cache[n] = {
            "n": n,
            "groups": sim.groups,
            "results": sim.run(n),
        }
    return _tournament_cache[n]


def _wc_cache_path(name: str) -> str:
    os.makedirs(WC_CACHE_DIR, exist_ok=True)
    return os.path.join(WC_CACHE_DIR, name)


async def _wc_matches_cached() -> list:
    """Finished WC matches for the configured season; cached to disk forever."""
    path = _wc_cache_path(f"matches_{WC_REPLAY_SEASON}.json")
    if os.path.exists(path):
        return json.load(open(path))
    matches = await live_feed.get_wc_finished(WC_REPLAY_SEASON)
    json.dump(matches, open(path, "w"))
    return matches


@app.get("/api/wc-matches")
async def wc_matches() -> dict:
    """List real, finished World Cup matches available to replay."""
    if not live_feed.has_key():
        return {"enabled": False, "season": WC_REPLAY_SEASON, "matches": [],
                "reason": "No API_FOOTBALL_KEY configured."}
    try:
        return {"enabled": True, "season": WC_REPLAY_SEASON, "matches": await _wc_matches_cached()}
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"WC matches error: {e}")


@app.get("/api/wc-replay/{fixture_id}")
async def wc_replay(fixture_id: int) -> dict:
    """
    Real win-probability curve for a finished World Cup match, reconstructed
    from its actual goal/red-card timeline. Cached to disk (matches are
    immutable) so each fixture costs the API at most once.
    """
    if not live_feed.has_key():
        raise HTTPException(status_code=400, detail="Live feed disabled — set API_FOOTBALL_KEY.")

    path = _wc_cache_path(f"replay_{fixture_id}.json")
    if os.path.exists(path):
        return json.load(open(path))

    matches = await _wc_matches_cached()
    m = next((x for x in matches if x["fixture_id"] == fixture_id), None)
    if m is None:
        raise HTTPException(status_code=404, detail="Match not found for this season.")

    try:
        keyframes = await live_feed.get_fixture_timeline(fixture_id, m["home"], m["away"])
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Timeline error: {e}")

    # Resolve to dataset names so ratings (and frontend team colours) line up.
    home = live_feed.resolve_team(m["home"])
    away = live_feed.resolve_team(m["away"])
    match = ScriptedMatch(home=home, away=away, neutral=True, keyframes=keyframes)

    result = {
        "home": home, "away": away, "neutral": True,
        "round": m["round"], "final": m["score"], "date": m["date"],
        "points": _series_for(match),
    }
    json.dump(result, open(path, "w"))
    return result


@app.get("/api/live-fixtures")
async def live_fixtures() -> dict:
    """List matches currently in play (needs API_FOOTBALL_KEY)."""
    if not live_feed.has_key():
        return {"enabled": False, "fixtures": [], "reason": "No API_FOOTBALL_KEY configured."}
    try:
        return {"enabled": True, "fixtures": await live_feed.get_live_fixtures()}
    except Exception as e:  # network / quota / upstream errors shouldn't 500 the UI
        raise HTTPException(status_code=502, detail=f"Live feed error: {e}")


@app.websocket("/ws/live/{fixture_id}")
async def live_ws(websocket: WebSocket, fixture_id: int):
    """Poll a real fixture and stream win-probability until full time."""
    await websocket.accept()

    if not live_feed.has_key():
        await websocket.send_json({"error": "Live feed disabled — set API_FOOTBALL_KEY."})
        await websocket.close()
        return

    svc = get_service()
    try:
        while True:
            state = await live_feed.get_fixture_state(fixture_id)
            # Unknown teams fall back to a neutral rating so a name mismatch
            # never crashes a live stream.
            svc.ratings.setdefault(state["home"], 1500.0)
            svc.ratings.setdefault(state["away"], 1500.0)

            result = svc.live(
                home=state["home"], away=state["away"],
                minute=state["minute"],
                score_home=state["score_home"], score_away=state["score_away"],
                red_home=state["red_home"], red_away=state["red_away"],
                neutral=state["neutral"],
            )
            result["type"] = "tick"
            result["display"] = {"home": state["home_display"], "away": state["away_display"]}
            await websocket.send_json(result)

            if state["finished"]:
                await websocket.send_json({"type": "end"})
                await websocket.close()
                return
            await asyncio.sleep(live_feed.POLL_SECONDS)
    except WebSocketDisconnect:
        return
    except Exception as e:
        await websocket.send_json({"type": "error", "detail": str(e)})
        await websocket.close()


@app.websocket("/ws/replay/{match_id}")
async def replay_ws(websocket: WebSocket, match_id: str, step: int = 5, delay: float = 0.8):
    """Stream win-probability for each minute of a scripted match."""
    await websocket.accept()

    match = SAMPLE_MATCHES.get(match_id)
    if match is None:
        await websocket.send_json({"error": f"Unknown match: {match_id}"})
        await websocket.close()
        return

    svc = get_service()
    try:
        for state in match.stream(step=step):
            result = svc.live(
                home=match.home,
                away=match.away,
                minute=state["minute"],
                score_home=state["score_home"],
                score_away=state["score_away"],
                red_home=state["red_home"],
                red_away=state["red_away"],
                neutral=match.neutral,
            )
            result["type"] = "tick"
            await websocket.send_json(result)
            await asyncio.sleep(delay)
        await websocket.send_json({"type": "end"})
        await websocket.close()
    except WebSocketDisconnect:
        return
