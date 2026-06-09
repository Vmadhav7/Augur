"""
Two-layer win-probability model.

Layer 1 (trained offline): map an Elo difference to an expected goal rate (lambda)
for each side, via a Poisson regression fit on historical results.

Layer 2 (analytic, runs live): treat the goals remaining in a match as a Poisson
process over the minutes left. Given the current minute, score, and red cards,
sum the joint Poisson distribution over all possible remaining-goal combinations
to get P(home win) / P(draw) / P(away win). No minute-level training data needed.

This module is dependency-light on purpose (numpy only) so the same code can be
imported by the FastAPI backend at request time.
"""

from __future__ import annotations

import json
import math
import os
from dataclasses import dataclass
from typing import Dict, Tuple

import numpy as np

HOME_ADVANTAGE = 65.0          # keep in sync with elo.HOME_ADVANTAGE
ELO_SCALE = 400.0              # ratings are divided by this in the feature
MAX_GOALS = 10                 # truncate the Poisson tail; P(>10 in a half) ~ 0
RED_CARD_PENALTY = 0.25        # a red card cuts the offending side's rate by 25%


def _poisson_pmf(lmbda: float, k_max: int) -> np.ndarray:
    """Vector [P(X=0), ..., P(X=k_max)] for X ~ Poisson(lmbda)."""
    ks = np.arange(k_max + 1)
    log_pmf = -lmbda + ks * math.log(lmbda + 1e-12) - np.array(
        [math.lgamma(k + 1) for k in ks]
    )
    return np.exp(log_pmf)


@dataclass
class PoissonModel:
    """Layer-1 coefficients: log(lambda) = intercept + slope * (elo_diff / scale)."""

    intercept: float
    slope: float

    # ---- Layer 1: ratings -> expected goal rates -------------------------
    def prematch_lambdas(
        self, rating_home: float, rating_away: float, neutral: bool
    ) -> Tuple[float, float]:
        adv = 0.0 if neutral else HOME_ADVANTAGE
        diff_home = (rating_home + adv - rating_away) / ELO_SCALE
        diff_away = (rating_away - rating_home - adv) / ELO_SCALE
        lam_home = math.exp(self.intercept + self.slope * diff_home)
        lam_away = math.exp(self.intercept + self.slope * diff_away)
        return lam_home, lam_away

    # ---- Layer 2: live game state -> win/draw/loss -----------------------
    def live_probs(
        self,
        lam_home: float,
        lam_away: float,
        minute: int = 0,
        score_home: int = 0,
        score_away: int = 0,
        red_home: int = 0,
        red_away: int = 0,
    ) -> Dict[str, float]:
        """
        Win/draw/loss probabilities given the *current* state.

        lam_home / lam_away are the full-match pre-match rates. We scale them by
        the fraction of the match remaining, apply red-card penalties, then
        convolve the two Poisson distributions over the remaining goals.
        """
        frac_remaining = max(0.0, (90 - minute) / 90.0)

        if frac_remaining == 0.0:
            # Match over: the current score decides it.
            return _bucket(score_home, score_away)

        # Red cards depress the short-handed team's scoring rate.
        adj_home = lam_home * (1 - RED_CARD_PENALTY) ** red_home
        adj_away = lam_away * (1 - RED_CARD_PENALTY) ** red_away

        rem_home = max(adj_home * frac_remaining, 1e-6)
        rem_away = max(adj_away * frac_remaining, 1e-6)

        pmf_home = _poisson_pmf(rem_home, MAX_GOALS)
        pmf_away = _poisson_pmf(rem_away, MAX_GOALS)

        # Joint distribution of remaining goals (independent Poissons).
        joint = np.outer(pmf_home, pmf_away)  # joint[h, a] = P(h more home, a more away)

        p_home = p_draw = p_away = 0.0
        for h in range(MAX_GOALS + 1):
            final_home = score_home + h
            for a in range(MAX_GOALS + 1):
                final_away = score_away + a
                p = joint[h, a]
                if final_home > final_away:
                    p_home += p
                elif final_home < final_away:
                    p_away += p
                else:
                    p_draw += p

        total = p_home + p_draw + p_away
        return {
            "home": p_home / total,
            "draw": p_draw / total,
            "away": p_away / total,
        }

    def prematch_probs(
        self, rating_home: float, rating_away: float, neutral: bool
    ) -> Dict[str, float]:
        lam_home, lam_away = self.prematch_lambdas(rating_home, rating_away, neutral)
        return self.live_probs(lam_home, lam_away)

    # ---- persistence -----------------------------------------------------
    def to_json(self, path: str) -> None:
        with open(path, "w") as f:
            json.dump({"intercept": self.intercept, "slope": self.slope}, f, indent=2)

    @classmethod
    def from_json(cls, path: str) -> "PoissonModel":
        with open(path) as f:
            d = json.load(f)
        return cls(intercept=d["intercept"], slope=d["slope"])


def _bucket(score_home: int, score_away: int) -> Dict[str, float]:
    if score_home > score_away:
        return {"home": 1.0, "draw": 0.0, "away": 0.0}
    if score_home < score_away:
        return {"home": 0.0, "draw": 0.0, "away": 1.0}
    return {"home": 0.0, "draw": 1.0, "away": 0.0}
