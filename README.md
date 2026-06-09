# Augur — Live Football Win-Probability Engine

A real-time win-probability engine for international football, built for the
2026 World Cup. It answers, at **any minute of any match**, how likely each
outcome is — and animates that probability as the match unfolds.

Unlike a single "who will win the cup" guess, this is a calibrated probability
model with an honest backtest, a streaming-style live view, and a hand-built UI.

![status](https://img.shields.io/badge/model-backtested-15803d)
![status](https://img.shields.io/badge/accuracy-60.3%25-15803d)
![status](https://img.shields.io/badge/log--loss-−16.6%25_vs_baseline-15803d)

---

## Why this is interesting

Most "predict the winner" projects train a black-box classifier on past results.
This one is built around two ideas that make it both more accurate and more
honest:

1. **A two-layer model.** The hard part of a *live* model is that free data only
   gives final scores, not goal *minutes* — so you can't train "win prob given
   minute 70, 1–0" directly. Instead:
   - **Layer 1 (trained offline):** an Elo rating per team → a Poisson regression
     mapping the rating gap to each side's expected goal rate (λ).
   - **Layer 2 (analytic, runs live):** treat the goals *remaining* in a match as
     a Poisson process over the minutes left. Given the current minute, score,
     and red cards, sum the joint Poisson distribution over all possible
     remaining-goal combinations → P(home) / P(draw) / P(away). No minute-level
     training data required.

2. **An honest backtest.** Evaluated on 8,076 matches from 2018 onward (a strict
   time split — no lookahead), the model reaches **60.3% accuracy** and a
   **16.6% lower log-loss** than a base-rate baseline.

## Live demo behaviour

The win-probability curve reacts exactly as intuition demands:

```
 0'  0-0   Home 68%   → pre-match favourite
40'  0-0   Home 55%   → drifts toward a draw the longer it stays scoreless
55'  1-0   Home 87%   → jumps when the favourite scores
81'  1-0   Home 94%   → climbs as the clock runs down on a lead
82'  1-1   Draw 78%   → collapses on a late equaliser
90'  1-1   Draw 100%  → full time
```

---

## Architecture

```
            TRAIN (offline, no API)                 SERVE                       VIEW
  ┌───────────────────────────────┐   ┌──────────────────────────┐   ┌────────────────────┐
  │ 49k matches (1872–2026)        │   │ FastAPI                  │   │ React (Vite)        │
  │   → Elo engine                 │──▶│  /api/predict  pre-match │──▶│  pre-match predictor│
  │   → Poisson regression (λ)     │   │  /api/live     what-if   │   │  what-if sliders    │
  │   → model.json + ratings.json  │   │  /api/replay   full curve│   │  animated SVG chart │
  └───────────────────────────────┘   │  /ws/live      real match│   │  (rAF playback)     │
                                       └──────────────────────────┘   └────────────────────┘
                                                  ▲
                                      API-Football (live minute/score/cards)
```

## Tech stack

- **ML:** Python, pandas, scikit-learn (`PoissonRegressor`), NumPy. Custom Elo engine.
- **Backend:** FastAPI + Uvicorn, WebSockets, httpx (live feed).
- **Frontend:** React 18 + Vite. Hand-rolled SVG charting, no chart library.
  "Clean Light" design system, `requestAnimationFrame` playback.
- **Data:** [martj42/international_results](https://github.com/martj42/international_results)
  (free, no auth) for training; [API-Football](https://www.api-football.com/) for live state.

---

## Run it locally

```bash
# 1. Train the model (one-time; writes ml/data/*.json)
python3 -m venv .venv && source .venv/bin/activate
pip install -r ml/requirements.txt
cd ml/src && python build_ratings.py && python train.py && cd ../..

# 2. Backend
pip install -r backend/requirements.txt
uvicorn backend.app.main:app --reload --port 8000

# 3. Frontend (separate terminal)
cd frontend && npm install && npm run dev
# open http://localhost:5173
```

### Live matches (optional)
Copy `.env.example` → `.env` and add a free API-Football key to enable the
`/ws/live` real-match feed. Without it, the **Live Replay** view still works
fully (it replays scripted matches through the same engine).

---

## Model details

| Component | Choice |
|-----------|--------|
| Ratings | World-Football-style Elo: tournament-weighted K, goal-difference multiplier, home advantage (0 on neutral ground) |
| Goal model | Poisson regression: `log(λ) = a + b · (eloDiff / 400)` |
| Live update | Joint Poisson over remaining minutes, red-card rate penalty |
| Split | Train < 2018, test ≥ 2018 (time-based, no lookahead) |
| Baseline | Training-set home/draw/away base rates |

## Roadmap

- [x] Elo engine + Poisson model, backtested
- [x] FastAPI backend (predict / live / replay / WebSocket)
- [x] React frontend (predictor, what-if explorer, animated live replay)
- [ ] Live API-Football feed wired to `/ws/live`
- [ ] Monte-Carlo tournament simulator (bracket win %)
- [ ] Deploy (Render / Railway / Fly) + live URL
- [ ] xG-enriched features (StatsBomb open data)
