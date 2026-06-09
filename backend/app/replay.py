"""
Replay engine: turn a past/scripted match into a minute-by-minute stream of
game states, so the live win-probability curve can animate with no API key.

A match is defined by KEYFRAMES — the moments something changes (a goal, a red
card). The engine walks minute 0..90 and carries the latest score/cards forward,
emitting a state every `step` minutes. The API layer feeds each state through
ModelService.live() and pushes the result over a WebSocket.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Iterator, List, Tuple


@dataclass
class ScriptedMatch:
    home: str
    away: str
    neutral: bool = True
    # (minute, score_home, score_away, red_home, red_away)
    keyframes: List[Tuple[int, int, int, int, int]] = field(default_factory=list)

    def state_at(self, minute: int) -> Tuple[int, int, int, int]:
        """Latest score/cards at or before `minute`."""
        sh = sa = rh = ra = 0
        for m, kh, ka, krh, kra in self.keyframes:
            if m <= minute:
                sh, sa, rh, ra = kh, ka, krh, kra
            else:
                break
        return sh, sa, rh, ra

    def stream(self, step: int = 1) -> Iterator[Dict]:
        for minute in range(0, 91, step):
            sh, sa, rh, ra = self.state_at(minute)
            yield {
                "minute": minute,
                "score_home": sh,
                "score_away": sa,
                "red_home": rh,
                "red_away": ra,
            }


# A small library of demo matches (the England-Panama one matches our train.py
# sanity demo — a late equalizer is the most dramatic curve to show off).
SAMPLE_MATCHES: Dict[str, ScriptedMatch] = {
    "eng-pan-thriller": ScriptedMatch(
        home="England", away="Panama", neutral=True,
        keyframes=[(0, 0, 0, 0, 0), (55, 1, 0, 0, 0), (82, 1, 1, 0, 0)],
    ),
    "bra-arg-classic": ScriptedMatch(
        home="Brazil", away="Argentina", neutral=True,
        keyframes=[(0, 0, 0, 0, 0), (23, 0, 1, 0, 0), (40, 0, 1, 1, 0),
                   (70, 1, 1, 1, 0), (88, 1, 2, 1, 0)],
    ),
    "upset-special": ScriptedMatch(
        home="Spain", away="Morocco", neutral=True,
        keyframes=[(0, 0, 0, 0, 0), (35, 0, 1, 0, 0), (90, 0, 1, 0, 0)],
    ),
}
