# Handover: what to import from `../arxiv-inputs`

Written 2026-12-30. Everything was tested on November only (districts 4, 7, 12). No December row was read.
Tables: `results.md`. Code: `arx.py` (numpy + numba only; `import sys; sys.path.insert(0, "../arxiv-inputs"); import arx`).

## 1. Hand over: the false-alarm budget tracker (fixes threshold drift; label-free, causal)

**File** `arx.py`, **function** `budget_tracker(Sc, g0, share, hist_days=7, out=None)`

- **Inputs**: `Sc` float32 `[T, n]` scores of any detector, rows = consecutive 5-minute steps starting at a
  midnight, `T` = whole days, NaN = not scored (not measuring); `g0` unused (kept for symmetry, pass the global
  step of row 0); `share` = share of scored steps that the calibration threshold flags (see recipe);
  `hist_days` = days of history; `out` = optional preallocated NaN array (file-backed to save memory).
- **Outputs**: `(shifted, ths)`: `shifted[T, n] = Sc - ths[day]`, flag where `shifted >= 0`; `ths[days]` = the
  threshold of each day = the `(1 - share)` quantile of all scored steps of the `hist_days` days before
  (all stations pooled). The first `hist_days` days are NaN.
- **Recipe** (this is what `30_drift.py` does):
  1. On the calibration days choose `th, k` as today (`Ev.curve`, `Ev.choose`).
  2. `share = mean(Sc_cal[isfinite(Sc_cal)] >= th)` on those days. Freeze `share` and `k` instead of `th`.
  3. Later: `shifted, ths = arx.budget_tracker(Sc_all, g0, share)`; `ev.evaluate(shifted_span, 0.0, k)`.
     Live: once per day, `th_today = quantile(scores of the last 7 days, 1 - share)`.
  One `share` per false-alarm level (day, week, month), so three calls.
- **Cost**: one quantile of 7 days of scores per day and level (measured 0.07 microseconds per station-step,
  `drift.json`).
- **Why it works**: 95-99% of alarms are false, so the share of flagged steps is a label-free proxy of the
  false-alarm rate; a fixed score threshold flags fewer steps in a light week and more in a heavy one.

### Test (`drift.json`, written by `30_drift.py`): false-alarm rate obtained / target, 1.00 = budget kept

Thresholds set on the **Thanksgiving week (22-30 Nov) and applied to normal weeks** (the December failure,
replayed inside November; applied backwards in time, the transform itself stays causal):

| detector | level | raw threshold on 15-21 Nov | on 8-14 Nov | tracker on 15-21 Nov | on 8-14 Nov |
|---|---|---|---|---|---|
| 2017 profile model (GB17) | day / week / month | 1.34 / 1.38 / 1.28 | 1.26 / 1.46 / 1.45 | 1.04 / 0.93 / 0.94 | 0.92 / 0.90 / 0.91 |
| 2017 profile-free model (PF17) | day / week / month | 1.11 / 1.53 / 1.36 | 1.31 / 1.99 / 1.82 | 0.81 / 0.97 / 0.87 | 0.89 / 1.12 / 1.11 |
| rule R1 | day / week / month | 1.51 / 1.72 / 2.01 | 1.45 / 1.72 / 1.67 | 0.84 / 1.03 / 1.03 | 0.52 / 0.53 / 0.59 |

Thresholds set on a **normal week (8-14 Nov) and applied forward**:

| detector | level | raw on 15-21 Nov | raw on 22-30 Nov (holiday) | tracker on 15-21 Nov | tracker on 22-30 Nov |
|---|---|---|---|---|---|
| GB17 | day / week / month | 0.82 / 0.81 / 0.82 | 0.51 / 0.58 / 0.67 | 0.86 / 0.93 / 1.04 | 0.59 / 0.76 / 0.89 |
| PF17 | day / week / month | 0.80 / 0.76 / 0.66 | 0.50 / 0.50 / 0.54 | 0.89 / 0.97 / 0.87 | 0.67 / 0.76 / 0.84 |
| R1 | day / week / month | 0.96 / 1.01 / 1.18 | 0.54 / 0.50 / 0.61 | 0.99 / 1.11 / 1.37 | 0.73 / 0.60 / 0.75 |

Read plainly:
- For the two boosted models the tracker keeps the rate within 0.81-1.12 x target when thresholds come from the
  holiday week (raw: 1.11-1.99). **This is the case that broke the sealed test.**
- It lags: **inside** a holiday week it still under-alarms (0.59-0.89; raw 0.50-0.67), because the 7 days
  before a holiday are normal days. Safe side for the budget, but collisions are missed.
- Rule R1 from the holiday week onto 8-14 Nov: 0.52-0.59, an over-correction (8-14 Nov has Veterans Day and its
  history reaches back to 1 Nov). Not a fix for R1.
- **Not tested on the new 2026 booster**: its scores for 1-21 Nov are in-sample, and I had no out-of-sample
  scores before 22 Nov. Tested on GB17, PF17, R1 only. Shares detected on each span are in `results.md`.
- A rank-within-traffic-state transform (`arx.state_rank`) was worse and less stable (0.61-1.80): do not use.
- A second tracker matched to the traffic-state mix of the last 24 h (`arx.budget_tracker_state`) is coded
  but **untested**: its test (`31_drift2.py`) was stopped before any number, when the machine was needed elsewhere.

## 2. Input groups: none beat the base (do not import as a win)

`arx.py`: `station_constants`, `group_Q` (fundamental diagram), `group_H` (CUSUM, two-window shift, Bayesian
online change point), `group_S` (shock wave, head of queue), `group_R_recur`, `lowrank_fit`, `lowrank_online`
(recurrent part removed). All take `[T, n]` float32 grids with NaN where not measuring and return
`dict name -> [T, n]`; `10_feats.py` shows the exact calls. Validation result of each group added to the base
booster: `results.md` section 1. Every paired interval that was computed spans zero.
