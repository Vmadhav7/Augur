"""
Run the Elo engine over the full match history.

Outputs:
  - ml/data/ratings_current.json : every team's latest rating (for live use)
  - ml/data/match_history.parquet: per-match pre-match ratings + result,
    the training set for the pre-match goal/outcome model.

Also prints the current top 20 as a sanity check — it should resemble a real
world ranking if the engine is behaving.
"""

import json
import os

import pandas as pd

from elo import EloEngine

HERE = os.path.dirname(__file__)
DATA = os.path.join(HERE, "..", "data")
RESULTS_CSV = os.path.join(DATA, "results.csv")


def load_matches() -> pd.DataFrame:
    df = pd.read_csv(RESULTS_CSV, parse_dates=["date"])
    # neutral is read as bool-ish strings; normalise.
    df["neutral"] = df["neutral"].astype(str).str.upper().eq("TRUE")
    df = df.sort_values("date").reset_index(drop=True)
    return df


def main() -> None:
    df = load_matches()
    played = df[df["home_score"].notna() & df["away_score"].notna()]
    print(f"Loaded {len(df):,} matches ({len(played):,} played, "
          f"{len(df) - len(played):,} future fixtures).")

    engine = EloEngine()
    history = engine.run(df, record_history=True)

    hist_df = pd.DataFrame(history)
    hist_path = os.path.join(DATA, "match_history.csv")
    hist_df.to_csv(hist_path, index=False)
    print(f"Wrote {len(hist_df):,} training rows -> {hist_path}")

    ratings_path = os.path.join(DATA, "ratings_current.json")
    with open(ratings_path, "w") as f:
        json.dump(engine.ratings, f, indent=2, sort_keys=True)
    print(f"Wrote {len(engine.ratings):,} team ratings -> {ratings_path}")

    print("\n=== Current top 20 (Elo) ===")
    for i, (team, rating) in enumerate(engine.top(20), 1):
        print(f"{i:>2}. {team:<20} {rating:7.1f}")


if __name__ == "__main__":
    main()
