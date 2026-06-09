"""
Monte-Carlo World Cup 2026 simulator.

Simulates the whole tournament thousands of times and reports each team's
probability of reaching each stage — an honest distribution, not a single guess.

How it stays grounded in reality:
  - The 48 teams and the 72 group fixtures come straight from the dataset.
  - The 12 groups are *derived* from those fixtures (teams that play each other
    in the group stage form a group) — no hand-entered bracket.
  - Every match is sampled from the trained Poisson model: expected goals from
    the Elo gap, goals drawn from independent Poissons.

The knockout bracket (which qualifier meets which) is an Elo-seeded
single-elimination approximation of the official bracket — the exact slot
mapping isn't in the data, but the field and relative strengths are real.
"""

from __future__ import annotations

import json
import os
from collections import defaultdict
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd

from poisson_model import PoissonModel

HERE = os.path.dirname(__file__)
DATA = os.path.join(HERE, "..", "data")

# 2026 format: top 2 of each group + 8 best third-placed teams advance to a
# 32-team knockout.
THIRDS_ADVANCING = 8


def load_groups_and_ratings() -> Tuple[List[List[str]], Dict[str, float], List[Tuple[str, str]]]:
    df = pd.read_csv(os.path.join(DATA, "results.csv"))
    wc = df[(df["tournament"] == "FIFA World Cup") & (df["home_score"].isna())]
    fixtures = list(zip(wc["home_team"], wc["away_team"]))

    # Derive groups as connected components over the group-stage fixtures.
    adj = defaultdict(set)
    for h, a in fixtures:
        adj[h].add(a)
        adj[a].add(h)

    seen, groups = set(), []
    for team in adj:
        if team in seen:
            continue
        stack, comp = [team], []
        while stack:
            t = stack.pop()
            if t in seen:
                continue
            seen.add(t)
            comp.append(t)
            stack.extend(adj[t] - seen)
        groups.append(sorted(comp))

    ratings = json.load(open(os.path.join(DATA, "ratings_current.json")))
    return groups, ratings, fixtures


class TournamentSim:
    def __init__(self, seed: int = 0):
        self.groups, self.ratings, self.group_fixtures = load_groups_and_ratings()
        self.model = PoissonModel.from_json(os.path.join(DATA, "poisson_model.json"))
        self.rng = np.random.default_rng(seed)
        self.teams = [t for g in self.groups for t in g]

        # Precompute expected goal rates for every team vs every team (neutral).
        self.lam: Dict[Tuple[str, str], Tuple[float, float]] = {}
        for a in self.teams:
            for b in self.teams:
                if a != b:
                    self.lam[(a, b)] = self.model.prematch_lambdas(
                        self.ratings.get(a, 1500.0), self.ratings.get(b, 1500.0), neutral=True
                    )

    def _rating(self, t: str) -> float:
        return self.ratings.get(t, 1500.0)

    def _sample_score(self, a: str, b: str) -> Tuple[int, int]:
        la, lb = self.lam[(a, b)]
        return int(self.rng.poisson(la)), int(self.rng.poisson(lb))

    def _knockout_winner(self, a: str, b: str) -> str:
        """Single match; a draw is resolved ~ by relative strength (penalties)."""
        ga, gb = self._sample_score(a, b)
        if ga > gb:
            return a
        if gb > ga:
            return b
        # Level after 90' -> ET/penalties, weighted slightly by Elo.
        la, lb = self.lam[(a, b)]
        p_a = la / (la + lb)
        return a if self.rng.random() < p_a else b

    def _simulate_group(self, group: List[str]) -> List[dict]:
        pts = {t: 0 for t in group}
        gf = {t: 0 for t in group}
        ga = {t: 0 for t in group}
        for i in range(len(group)):
            for j in range(i + 1, len(group)):
                a, b = group[i], group[j]
                sa, sb = self._sample_score(a, b)
                gf[a] += sa; ga[a] += sb; gf[b] += sb; ga[b] += sa
                if sa > sb:
                    pts[a] += 3
                elif sb > sa:
                    pts[b] += 3
                else:
                    pts[a] += 1; pts[b] += 1
        # Rank: points, goal difference, goals for, then Elo as final tiebreak.
        table = sorted(
            group,
            key=lambda t: (pts[t], gf[t] - ga[t], gf[t], self._rating(t)),
            reverse=True,
        )
        return [{"team": t, "pts": pts[t], "gd": gf[t] - ga[t], "gf": gf[t]} for t in table]

    @staticmethod
    def _seed_order(n: int) -> List[int]:
        order = [0]
        while len(order) < n:
            m = len(order) * 2
            order = [x for o in order for x in (o, m - 1 - o)]
        return order

    def simulate_once(self) -> Dict[str, str]:
        """Run one full tournament; return how far each team got."""
        reached = {t: "group" for t in self.teams}

        winners, runners, thirds = [], [], []
        for g in self.groups:
            table = self._simulate_group(g)
            winners.append(table[0]["team"])
            runners.append(table[1]["team"])
            thirds.append(table[2])

        thirds.sort(key=lambda r: (r["pts"], r["gd"], r["gf"]), reverse=True)
        best_thirds = [r["team"] for r in thirds[:THIRDS_ADVANCING]]

        qualifiers = winners + runners + best_thirds
        for t in qualifiers:
            reached[t] = "r32"

        # Elo-seed the 32 qualifiers into a single-elimination bracket.
        seeded = sorted(qualifiers, key=self._rating, reverse=True)
        bracket = [seeded[i] for i in self._seed_order(len(seeded))]

        round_names = {32: "r32", 16: "r16", 8: "qf", 4: "sf", 2: "final"}
        while len(bracket) > 1:
            nxt = []
            for i in range(0, len(bracket), 2):
                w = self._knockout_winner(bracket[i], bracket[i + 1])
                loser = bracket[i + 1] if w == bracket[i] else bracket[i]
                # Loser's furthest stage is the round they were knocked out in.
                reached[loser] = round_names.get(len(bracket), reached[loser])
                nxt.append(w)
            bracket = nxt
        reached[bracket[0]] = "champion"
        return reached

    def run(self, n: int = 5000) -> List[dict]:
        stage_rank = {"group": 0, "r32": 1, "r16": 2, "qf": 3, "sf": 4, "final": 5, "champion": 6}
        champ = defaultdict(int)
        final = defaultdict(int)
        semi = defaultdict(int)

        for _ in range(n):
            reached = self.simulate_once()
            for t, stage in reached.items():
                r = stage_rank[stage]
                if r >= stage_rank["champion"]:
                    champ[t] += 1
                if r >= stage_rank["final"]:
                    final[t] += 1
                if r >= stage_rank["sf"]:
                    semi[t] += 1

        out = []
        for t in self.teams:
            out.append({
                "team": t,
                "rating": round(self._rating(t), 1),
                "win": champ[t] / n,
                "final": final[t] / n,
                "semi": semi[t] / n,
            })
        out.sort(key=lambda r: r["win"], reverse=True)
        return out


if __name__ == "__main__":
    import sys
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 5000
    sim = TournamentSim(seed=0)
    print(f"Derived {len(sim.groups)} groups of {len(sim.groups[0])}; {len(sim.teams)} teams.")
    rows = sim.run(n)
    print(f"\n=== World Cup 2026 — {n:,} simulations ===")
    print(f"{'Team':<18}{'Win':>7}{'Final':>8}{'Semi':>8}")
    for r in rows[:16]:
        print(f"{r['team']:<18}{r['win']*100:6.1f}%{r['final']*100:7.1f}%{r['semi']*100:7.1f}%")
