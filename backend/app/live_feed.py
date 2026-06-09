"""
Live match feed via API-Football (https://www.api-football.com/).

Supplies the *current game state* — minute, score, red cards — for real matches.
The model turns that state into win probabilities; this module only fetches facts.

Needs a free API key in the environment as API_FOOTBALL_KEY. Everything else in
the app (predict / what-if / scripted replay) works without it.

Team names from API-Football don't always match our historical dataset
(e.g. "USA" vs "United States"); ALIASES bridges the common cases, and unknown
teams fall back to a neutral rating so the app never hard-crashes on a name.
"""

from __future__ import annotations

import os
from typing import Dict, List, Optional

import httpx

BASE = "https://v3.football.api-sports.io"
POLL_SECONDS = 20  # API-Football live data refreshes roughly every ~15s on free tiers

# API-Football name -> our dataset name (left side is what the API returns).
ALIASES = {
    "USA": "United States",
    "South-Korea": "South Korea",
    "Korea Republic": "South Korea",
    "IR Iran": "Iran",
    "Czechia": "Czech Republic",
    "Côte d'Ivoire": "Ivory Coast",
    "Cape Verde Islands": "Cape Verde",
    "Türkiye": "Turkey",
    "Turkiye": "Turkey",
}


def api_key() -> Optional[str]:
    key = os.getenv("API_FOOTBALL_KEY", "").strip()
    return key or None


def has_key() -> bool:
    return api_key() is not None


def resolve_team(name: str) -> str:
    """Map an API-Football team name to our dataset's name."""
    return ALIASES.get(name, name)


def _headers() -> Dict[str, str]:
    return {"x-apisports-key": api_key() or ""}


async def get_live_fixtures() -> List[Dict]:
    """All matches currently in play, simplified for the UI's match picker."""
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.get(f"{BASE}/fixtures", params={"live": "all"}, headers=_headers())
        r.raise_for_status()
        data = r.json().get("response", [])

    fixtures = []
    for f in data:
        fixtures.append({
            "fixture_id": f["fixture"]["id"],
            "minute": f["fixture"]["status"].get("elapsed") or 0,
            "home": f["teams"]["home"]["name"],
            "away": f["teams"]["away"]["name"],
            "score": {"home": f["goals"]["home"] or 0, "away": f["goals"]["away"] or 0},
            "league": f["league"]["name"],
        })
    return fixtures


async def get_wc_finished(season: int) -> List[Dict]:
    """Finished World Cup matches for a season (league id 1), newest first."""
    async with httpx.AsyncClient(timeout=20) as client:
        r = await client.get(
            f"{BASE}/fixtures",
            params={"league": 1, "season": season},
            headers=_headers(),
        )
        r.raise_for_status()
        data = r.json().get("response", [])

    matches = []
    for f in data:
        if f["fixture"]["status"]["short"] not in ("FT", "AET", "PEN"):
            continue
        matches.append({
            "fixture_id": f["fixture"]["id"],
            "date": f["fixture"]["date"][:10],
            "round": f["league"].get("round", ""),
            "home": f["teams"]["home"]["name"],
            "away": f["teams"]["away"]["name"],
            "score": {"home": f["goals"]["home"] or 0, "away": f["goals"]["away"] or 0},
        })
    matches.sort(key=lambda m: m["date"], reverse=True)
    return matches


async def get_fixture_timeline(fixture_id: int, home_name: str, away_name: str) -> List[tuple]:
    """
    Reconstruct a regulation-time (0–90') keyframe timeline from match events.

    Returns cumulative (minute, score_home, score_away, red_home, red_away)
    keyframes. Extra-time and shootout events (elapsed > 90) are excluded, as is
    the missed-penalty noise; own goals are credited to the opposing side.
    """
    async with httpx.AsyncClient(timeout=20) as client:
        r = await client.get(
            f"{BASE}/fixtures/events", params={"fixture": fixture_id}, headers=_headers()
        )
        r.raise_for_status()
        events = r.json().get("response", [])

    timed = []
    for e in events:
        minute = e.get("time", {}).get("elapsed")
        if minute is None or minute > 90:
            continue  # extra time / shootout
        timed.append((minute, e))
    timed.sort(key=lambda t: t[0])

    sh = sa = rh = ra = 0
    keyframes = [(0, 0, 0, 0, 0)]
    for minute, e in timed:
        team = e["team"]["name"]
        etype, detail = e.get("type"), e.get("detail", "")
        if etype == "Goal" and detail != "Missed Penalty":
            # Own goal counts for the opponent.
            scorer_is_home = (team == home_name)
            if detail == "Own Goal":
                scorer_is_home = not scorer_is_home
            if scorer_is_home:
                sh += 1
            else:
                sa += 1
        elif etype == "Card" and detail in ("Red Card", "Second Yellow card"):
            if team == home_name:
                rh += 1
            else:
                ra += 1
        else:
            continue
        keyframes.append((min(minute, 90), sh, sa, rh, ra))
    return keyframes


async def get_fixture_state(fixture_id: int) -> Dict:
    """Current minute / score / red cards for one fixture."""
    async with httpx.AsyncClient(timeout=15) as client:
        fx = await client.get(f"{BASE}/fixtures", params={"id": fixture_id}, headers=_headers())
        fx.raise_for_status()
        resp = fx.json().get("response", [])
        if not resp:
            raise ValueError(f"Fixture {fixture_id} not found")
        f = resp[0]

        ev = await client.get(f"{BASE}/fixtures/events", params={"fixture": fixture_id}, headers=_headers())
        ev.raise_for_status()
        events = ev.json().get("response", [])

    home_name = f["teams"]["home"]["name"]
    away_name = f["teams"]["away"]["name"]

    red_home = red_away = 0
    for e in events:
        if e.get("type") == "Card" and e.get("detail") in ("Red Card", "Second Yellow card"):
            if e["team"]["name"] == home_name:
                red_home += 1
            elif e["team"]["name"] == away_name:
                red_away += 1

    status = f["fixture"]["status"]
    return {
        "fixture_id": fixture_id,
        "home": resolve_team(home_name),
        "away": resolve_team(away_name),
        "home_display": home_name,
        "away_display": away_name,
        "minute": status.get("elapsed") or 0,
        "finished": status.get("short") in ("FT", "AET", "PEN"),
        "score_home": f["goals"]["home"] or 0,
        "score_away": f["goals"]["away"] or 0,
        "red_home": red_home,
        "red_away": red_away,
        # World Cup / international games are effectively neutral venues.
        "neutral": True,
    }
