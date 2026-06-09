"""
Elo rating engine for international football.

Ratings follow the World Football Elo conventions:
  - Expected result from rating difference (logistic, /400 scale).
  - K-factor weighted by tournament importance and goal difference.
  - Home advantage added to the home side's rating, unless the match is on
    neutral ground.

The engine processes matches in chronological order and can emit a full
rating *history* so we can later ask "what was Brazil's rating on the day of
this match?" — essential for building an unbiased training set (no lookahead).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

import pandas as pd


# Tournament importance -> base K factor (World Football Elo index).
# Anything not listed falls back to DEFAULT_K.
TOURNAMENT_K = {
    "FIFA World Cup": 60,
    "Confederations Cup": 50,
    "UEFA Euro": 50,
    "Copa AmÃ©rica": 50,
    "Copa America": 50,
    "African Cup of Nations": 50,
    "AFC Asian Cup": 50,
    "Gold Cup": 50,
    "FIFA World Cup qualification": 40,
    "UEFA Euro qualification": 40,
    "UEFA Nations League": 40,
    "Copa AmÃ©rica qualification": 40,
    "African Cup of Nations qualification": 40,
    "AFC Asian Cup qualification": 40,
}
DEFAULT_K = 30          # other competitive tournaments
FRIENDLY_K = 20         # tournament == "Friendly"

BASE_RATING = 1500.0    # rating assigned to a team's first ever match
HOME_ADVANTAGE = 65.0   # Elo points added to the home side (0 if neutral)


def expected_score(rating_a: float, rating_b: float) -> float:
    """Probability that A beats B given their ratings (draw counted as 0.5)."""
    return 1.0 / (1.0 + 10.0 ** ((rating_b - rating_a) / 400.0))


def _goal_difference_multiplier(goal_diff: int) -> float:
    """Blow-out wins move ratings more (World Football Elo rule)."""
    g = abs(goal_diff)
    if g <= 1:
        return 1.0
    if g == 2:
        return 1.5
    if g == 3:
        return 1.75
    return 1.75 + (g - 3) / 8.0


def base_k(tournament: str) -> float:
    if tournament == "Friendly":
        return FRIENDLY_K
    return TOURNAMENT_K.get(tournament, DEFAULT_K)


@dataclass
class EloEngine:
    home_advantage: float = HOME_ADVANTAGE
    base_rating: float = BASE_RATING
    ratings: Dict[str, float] = field(default_factory=dict)

    def rating(self, team: str) -> float:
        return self.ratings.get(team, self.base_rating)

    def update_match(
        self,
        home: str,
        away: str,
        home_score: int,
        away_score: int,
        tournament: str,
        neutral: bool,
    ) -> None:
        """Apply one *played* match to the ratings in place."""
        r_home = self.rating(home)
        r_away = self.rating(away)

        adv = 0.0 if neutral else self.home_advantage
        exp_home = expected_score(r_home + adv, r_away)
        exp_away = 1.0 - exp_home

        if home_score > away_score:
            res_home, res_away = 1.0, 0.0
        elif home_score < away_score:
            res_home, res_away = 0.0, 1.0
        else:
            res_home = res_away = 0.5

        k = base_k(tournament) * _goal_difference_multiplier(home_score - away_score)

        self.ratings[home] = r_home + k * (res_home - exp_home)
        self.ratings[away] = r_away + k * (res_away - exp_away)

    def run(
        self,
        matches: pd.DataFrame,
        record_history: bool = False,
    ) -> Optional[List[dict]]:
        """
        Process all *played* matches in chronological order.

        `matches` must be sorted by date and have columns:
        home_team, away_team, home_score, away_score, tournament, neutral, date.
        Rows with missing scores (future fixtures) are skipped.

        If `record_history`, returns a list of snapshots captured *before* each
        match was applied — i.e. the ratings the two teams carried into that
        match. This is what the training-set builder consumes.
        """
        history: List[dict] = [] if record_history else None

        for row in matches.itertuples(index=False):
            # Skip unplayed fixtures (scores are NaN for future matches).
            if pd.isna(row.home_score) or pd.isna(row.away_score):
                continue

            if record_history:
                history.append(
                    {
                        "date": row.date,
                        "home_team": row.home_team,
                        "away_team": row.away_team,
                        "home_rating_pre": self.rating(row.home_team),
                        "away_rating_pre": self.rating(row.away_team),
                        "neutral": bool(row.neutral),
                        "home_score": int(row.home_score),
                        "away_score": int(row.away_score),
                        "tournament": row.tournament,
                    }
                )

            self.update_match(
                home=row.home_team,
                away=row.away_team,
                home_score=int(row.home_score),
                away_score=int(row.away_score),
                tournament=row.tournament,
                neutral=bool(row.neutral),
            )

        return history

    def top(self, n: int = 20) -> List[tuple]:
        return sorted(self.ratings.items(), key=lambda kv: kv[1], reverse=True)[:n]
