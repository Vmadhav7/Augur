"""
Loads the trained model artifacts and exposes prediction helpers to the API.

Reuses the exact PoissonModel class from ml/src so the backend math is
guaranteed identical to what we trained and backtested.
"""

from __future__ import annotations

import json
import os
import sys
from functools import lru_cache
from typing import Dict, List

# Make the ML package importable without duplicating the model code.
REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
ML_SRC = os.path.join(REPO_ROOT, "ml", "src")
ML_DATA = os.path.join(REPO_ROOT, "ml", "data")
if ML_SRC not in sys.path:
    sys.path.insert(0, ML_SRC)

from poisson_model import PoissonModel  # noqa: E402  (path set above)


class ModelService:
    def __init__(self) -> None:
        self.model = PoissonModel.from_json(os.path.join(ML_DATA, "poisson_model.json"))
        with open(os.path.join(ML_DATA, "ratings_current.json")) as f:
            self.ratings: Dict[str, float] = json.load(f)

    def rating(self, team: str) -> float:
        if team not in self.ratings:
            raise KeyError(team)
        return self.ratings[team]

    def teams(self) -> List[Dict]:
        ranked = sorted(self.ratings.items(), key=lambda kv: kv[1], reverse=True)
        return [{"team": t, "rating": round(r, 1), "rank": i}
                for i, (t, r) in enumerate(ranked, 1)]

    def prematch(self, home: str, away: str, neutral: bool = True) -> Dict:
        probs = self.model.prematch_probs(self.rating(home), self.rating(away), neutral)
        return self._envelope(home, away, neutral, 0, 0, 0, 0, 0, probs)

    def live(
        self,
        home: str,
        away: str,
        minute: int,
        score_home: int,
        score_away: int,
        red_home: int = 0,
        red_away: int = 0,
        neutral: bool = True,
    ) -> Dict:
        lam_h, lam_a = self.model.prematch_lambdas(
            self.rating(home), self.rating(away), neutral
        )
        probs = self.model.live_probs(
            lam_h, lam_a, minute, score_home, score_away, red_home, red_away
        )
        return self._envelope(
            home, away, neutral, minute, score_home, score_away,
            red_home, red_away, probs
        )

    @staticmethod
    def _envelope(home, away, neutral, minute, sh, sa, rh, ra, probs) -> Dict:
        return {
            "home_team": home,
            "away_team": away,
            "neutral": neutral,
            "minute": minute,
            "score": {"home": sh, "away": sa},
            "red_cards": {"home": rh, "away": ra},
            "probabilities": {
                "home": round(probs["home"], 4),
                "draw": round(probs["draw"], 4),
                "away": round(probs["away"], 4),
            },
        }


@lru_cache(maxsize=1)
def get_service() -> ModelService:
    return ModelService()
