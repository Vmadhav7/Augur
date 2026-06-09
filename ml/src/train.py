"""
Fit Layer 1 (Elo difference -> expected goal rate) and backtest the full
pre-match model against a naive base-rate baseline.

Training data: ml/data/match_history.csv (produced by build_ratings.py), which
holds each match's PRE-match ratings + actual result — no lookahead.

We fit a single Poisson regression on a *stacked* dataset: every match becomes
two rows (each team's attacking perspective), so the same coefficients describe
both home and away scoring. The model form matches PoissonModel exactly:

    log(lambda) = intercept + slope * (elo_diff / ELO_SCALE)

Evaluation uses a time-based split (train < 2018, test >= 2018) and reports
multi-class log-loss vs. a baseline that always predicts the training-set
home/draw/away frequencies. Lower is better; beating the baseline is the point.
"""

import os

import numpy as np
import pandas as pd
from sklearn.linear_model import PoissonRegressor
from sklearn.metrics import log_loss

from poisson_model import ELO_SCALE, HOME_ADVANTAGE, PoissonModel

HERE = os.path.dirname(__file__)
DATA = os.path.join(HERE, "..", "data")
SPLIT_DATE = pd.Timestamp("2018-01-01")


def load_history() -> pd.DataFrame:
    df = pd.read_csv(os.path.join(DATA, "match_history.csv"), parse_dates=["date"])
    return df


def stacked_training_rows(df: pd.DataFrame):
    """Two rows per match (home & away attacking perspectives)."""
    adv = np.where(df["neutral"], 0.0, HOME_ADVANTAGE)

    diff_home = (df["home_rating_pre"] + adv - df["away_rating_pre"]) / ELO_SCALE
    diff_away = (df["away_rating_pre"] - df["home_rating_pre"] - adv) / ELO_SCALE

    X = np.concatenate([diff_home.values, diff_away.values]).reshape(-1, 1)
    y = np.concatenate([df["home_score"].values, df["away_score"].values])
    return X, y


def outcome_label(home_score, away_score) -> int:
    """0 = home win, 1 = draw, 2 = away win."""
    if home_score > away_score:
        return 0
    if home_score == away_score:
        return 1
    return 2


def main() -> None:
    df = load_history()
    train_df = df[df["date"] < SPLIT_DATE]
    test_df = df[df["date"] >= SPLIT_DATE]
    print(f"Train: {len(train_df):,} matches (<2018) | Test: {len(test_df):,} (>=2018)")

    # ---- Fit Layer 1 on the training matches only ------------------------
    X_train, y_train = stacked_training_rows(train_df)
    # alpha near zero -> plain Poisson MLE (no shrinkage).
    reg = PoissonRegressor(alpha=1e-6, max_iter=1000)
    reg.fit(X_train, y_train)

    model = PoissonModel(intercept=float(reg.intercept_), slope=float(reg.coef_[0]))
    print(f"Fitted: log(lambda) = {model.intercept:.4f} + {model.slope:.4f} * (elo_diff/{int(ELO_SCALE)})")
    # Sanity: an evenly matched home side should expect a bit over 1 goal.
    lh, la = model.prematch_lambdas(1800, 1800, neutral=False)
    print(f"  Even match (home adv): expected goals home={lh:.2f}, away={la:.2f}")

    # ---- Backtest on the held-out test matches ---------------------------
    y_true, p_model = [], []
    for r in test_df.itertuples(index=False):
        probs = model.prematch_probs(r.home_rating_pre, r.away_rating_pre, bool(r.neutral))
        p_model.append([probs["home"], probs["draw"], probs["away"]])
        y_true.append(outcome_label(r.home_score, r.away_score))

    y_true = np.array(y_true)
    p_model = np.array(p_model)

    # Baseline: predict training-set outcome frequencies for every match.
    base_labels = np.array([outcome_label(r.home_score, r.away_score)
                            for r in train_df.itertuples(index=False)])
    base_rates = np.bincount(base_labels, minlength=3) / len(base_labels)
    p_base = np.tile(base_rates, (len(y_true), 1))

    ll_model = log_loss(y_true, p_model, labels=[0, 1, 2])
    ll_base = log_loss(y_true, p_base, labels=[0, 1, 2])
    acc = (p_model.argmax(axis=1) == y_true).mean()
    base_acc = (base_rates.argmax() == y_true).mean()

    print("\n=== Backtest (2018+ held out) ===")
    print(f"Baseline log-loss (base rates): {ll_base:.4f}  | accuracy {base_acc:.3f}")
    print(f"Model    log-loss (Elo+Poisson): {ll_model:.4f}  | accuracy {acc:.3f}")
    improvement = (ll_base - ll_model) / ll_base * 100
    print(f"--> {improvement:.1f}% lower log-loss than baseline "
          f"({'beats' if ll_model < ll_base else 'WORSE than'} baseline)")

    # ---- Persist -----------------------------------------------------------
    out = os.path.join(DATA, "poisson_model.json")
    model.to_json(out)
    print(f"\nSaved model -> {out}")

    # ---- A concrete World Cup 2026 example --------------------------------
    demo_live_curve(model)


def demo_live_curve(model: PoissonModel) -> None:
    """Show the live engine reacting to a hypothetical match script."""
    import json
    ratings = json.load(open(os.path.join(DATA, "ratings_current.json")))
    eng, pan = ratings.get("England", 2081), ratings.get("Panama", 1700)
    print(f"\n=== Live demo: England ({eng:.0f}) vs Panama ({pan:.0f}), neutral ===")
    lam_h, lam_a = model.prematch_lambdas(eng, pan, neutral=True)
    script = [
        (0, 0, 0), (30, 0, 0), (55, 1, 0), (75, 1, 0), (82, 1, 1), (90, 1, 1),
    ]
    print(f"  pre-match lambdas: England {lam_h:.2f}, Panama {lam_a:.2f}")
    for minute, sh, sa in script:
        p = model.live_probs(lam_h, lam_a, minute=minute, score_home=sh, score_away=sa)
        print(f"  {minute:>2}'  {sh}-{sa}   "
              f"ENG {p['home']*100:5.1f}%  Draw {p['draw']*100:5.1f}%  PAN {p['away']*100:5.1f}%")


if __name__ == "__main__":
    main()
