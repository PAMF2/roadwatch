# Results on validation (22-30 Nov 2026, districts 4, 7, 12)

Written by `50_report.py` from `runs.json`, `drift.json`, `drift2.json`, `feat_time_d*.json`. No December row was read.
Share = collisions in range with an alarm on a near station in the window, at the threshold chosen on the same nine
days by the base's rule (most collisions with false-alarm rate <= target). Paired difference = candidate minus
reference per collision, each at its own threshold; interval = wider of the bootstrap by day and by station
(2000 resamples). The false-alarm rate obtained is in brackets (per station per day).

Train rows 371658 (positive 21659); 522 collisions in range.

## 1. New input groups added to the base booster

| variant | inputs | 1 per day | 1 per week | 1 per month | minus base: day | week | month | CPU microseconds per station-step |
|---|---|---|---|---|---|---|---|---|
| `BASE` base booster refit (groups A B C E F, 188 inputs) | 188 | 34.9% (0.572) | 25.5% (0.142) | 15.7% (0.031) |  |  |  |  |
| `Q` + Q fundamental diagram | 206 | 36.4% (0.892) | 25.7% (0.142) | 15.9% (0.031) | +1.5 (-2.0 to +5.0) | +0.2 (-1.7 to +2.1) | +0.2 (-1.0 to +1.5) | 0.38 |
| `H` + H change point | 208 | 35.4% (0.742) | 25.7% (0.138) | 16.9% (0.032) | +0.6 (-2.4 to +3.6) | +0.2 (-2.7 to +2.4) | +1.1 (-0.4 to +2.7) | 2.22 |
| `S` + S shock wave | 203 | 33.7% (0.476) | 24.1% (0.137) | 16.9% (0.032) | -1.1 (-3.9 to +1.9) | -1.3 (-3.6 to +0.7) | +1.1 (+0.0 to +2.3) | 0.46 |
| `R` + R recurrent part removed | 201 | 35.2% (0.571) | 23.2% (0.133) | 14.9% (0.032) | +0.4 (-2.8 to +3.6) | -2.3 (-4.8 to +0.0) | -0.8 (-2.4 to +0.8) | 2.45 |
| `ALLX` + Q H S R together | 254 | 34.7% (0.600) | 24.9% (0.134) | 16.9% (0.032) | -0.2 (-3.6 to +2.6) | -0.6 (-3.8 to +2.5) | +1.1 (-0.7 to +3.2) | 5.51 |

Station constants (once per station, from train traffic): 0.46 microseconds per station-step of the span they are fitted on.
CPU = process time of the feature code on one thread / (stations x steps), November, all three districts.

## 3. Threshold drift inside November (label-free, causal score transforms)

Thresholds chosen on the calibration span by the base's rule, applied unchanged to the other spans.
Cell = false-alarm rate obtained / target (1.00 = the budget is kept), then the share detected in brackets.
Spans: `calA` 8-14 Nov, `mid` 15-21 Nov, `hol` 22-30 Nov (Thanksgiving 26 Nov). Detectors not fitted on November.
`none` = raw score; `state_rank` = rank within traffic state over the 7 days before; `budget_tracker` = daily threshold
that flags the calibration share of steps over the 7 days before; `budget_tracker_state` = the same, matched to the
traffic-state mix of the last 24 hours.

### A. thresholds from 8-14 Nov (normal week) applied forward

| detector | transform | level | on the calibration span | on `mid` | on `hol` |
|---|---|---|---|---|---|
| R1 | none | day | 0.95 (30.3%) | 0.96 (32.1%) | 0.54 (23.9%) |
| R1 | none | week | 0.95 (16.1%) | 1.01 (14.7%) | 0.50 (11.3%) |
| R1 | none | month | 0.97 (7.8%) | 1.18 (6.1%) | 0.61 (4.0%) |
| R1 | state_rank | day | 0.98 (25.6%) | 1.03 (26.9%) | 0.66 (16.7%) |
| R1 | state_rank | week | 0.95 (12.3%) | 1.66 (12.9%) | 0.90 (6.1%) |
| R1 | state_rank | month | 0.87 (5.8%) | 1.80 (5.4%) | 1.11 (2.5%) |
| R1 | budget_tracker | day | 0.64 (29.4%) | 0.99 (31.5%) | 0.73 (24.5%) |
| R1 | budget_tracker | week | 0.58 (12.3%) | 1.11 (14.7%) | 0.60 (12.6%) |
| R1 | budget_tracker | month | 0.68 (5.8%) | 1.37 (6.7%) | 0.75 (5.4%) |
| GB17 | none | day | 0.82 (38.3%) | 0.82 (32.9%) | 0.51 (29.5%) |
| GB17 | none | week | 0.91 (19.3%) | 0.81 (16.5%) | 0.58 (12.5%) |
| GB17 | none | month | 0.97 (11.2%) | 0.82 (10.2%) | 0.67 (8.4%) |
| GB17 | state_rank | day | 0.94 (35.4%) | 0.96 (33.4%) | 0.79 (26.2%) |
| GB17 | state_rank | week | 0.97 (19.7%) | 0.93 (16.1%) | 0.81 (13.0%) |
| GB17 | state_rank | month | 0.95 (10.5%) | 0.89 (9.1%) | 0.83 (7.3%) |
| GB17 | budget_tracker | day | 0.77 (37.7%) | 0.86 (33.7%) | 0.59 (29.1%) |
| GB17 | budget_tracker | week | 0.90 (19.1%) | 0.93 (17.9%) | 0.76 (14.4%) |
| GB17 | budget_tracker | month | 0.96 (11.0%) | 1.04 (10.7%) | 0.89 (9.8%) |
| PF17 | none | day | 0.98 (36.3%) | 0.80 (33.2%) | 0.50 (30.8%) |
| PF17 | none | week | 0.99 (21.7%) | 0.76 (16.8%) | 0.50 (13.8%) |
| PF17 | none | month | 0.92 (13.5%) | 0.66 (11.2%) | 0.54 (7.5%) |
| PF17 | state_rank | day | 1.00 (36.1%) | 0.80 (31.8%) | 0.76 (28.9%) |
| PF17 | state_rank | week | 0.94 (20.9%) | 0.75 (15.7%) | 0.67 (11.5%) |
| PF17 | state_rank | month | 0.84 (12.1%) | 0.61 (9.1%) | 0.65 (6.5%) |
| PF17 | budget_tracker | day | 0.98 (36.3%) | 0.89 (33.7%) | 0.67 (32.2%) |
| PF17 | budget_tracker | week | 1.12 (22.2%) | 0.97 (18.7%) | 0.76 (16.3%) |
| PF17 | budget_tracker | month | 1.11 (13.9%) | 0.87 (12.5%) | 0.84 (8.8%) |

### B. thresholds from 22-30 Nov (holiday week) applied to normal weeks (the December failure, replayed backwards)

| detector | transform | level | on the calibration span | on `mid` | on `calA` |
|---|---|---|---|---|---|
| R1 | none | day | 0.85 (28.9%) | 1.51 (33.5%) | 1.45 (32.3%) |
| R1 | none | week | 0.95 (14.8%) | 1.72 (18.7%) | 1.72 (19.5%) |
| R1 | none | month | 0.95 (6.3%) | 2.01 (8.6%) | 1.67 (9.2%) |
| R1 | state_rank | day | 0.95 (19.3%) | 1.36 (28.4%) | 1.33 (29.1%) |
| R1 | state_rank | week | 0.98 (7.9%) | 1.79 (14.9%) | 1.03 (12.1%) |
| R1 | state_rank | month | 0.92 (2.5%) | 1.59 (4.5%) | 0.76 (5.2%) |
| R1 | budget_tracker | day | 0.59 (24.1%) | 0.84 (31.1%) | 0.52 (27.4%) |
| R1 | budget_tracker | week | 0.55 (11.7%) | 1.03 (14.5%) | 0.53 (11.9%) |
| R1 | budget_tracker | month | 0.55 (4.2%) | 1.03 (5.8%) | 0.59 (4.9%) |
| GB17 | none | day | 0.82 (32.6%) | 1.34 (37.9%) | 1.26 (36.1%) |
| GB17 | none | week | 0.94 (17.4%) | 1.38 (20.8%) | 1.46 (22.2%) |
| GB17 | none | month | 0.99 (10.0%) | 1.28 (10.9%) | 1.45 (13.0%) |
| GB17 | state_rank | day | 0.95 (28.9%) | 1.16 (36.1%) | 1.11 (35.9%) |
| GB17 | state_rank | week | 0.93 (13.4%) | 1.07 (17.4%) | 1.12 (20.2%) |
| GB17 | state_rank | month | 0.76 (7.9%) | 0.83 (9.9%) | 0.79 (9.4%) |
| GB17 | budget_tracker | day | 0.72 (30.1%) | 1.04 (34.7%) | 0.92 (37.2%) |
| GB17 | budget_tracker | week | 0.77 (14.4%) | 0.93 (17.9%) | 0.90 (19.1%) |
| GB17 | budget_tracker | month | 0.81 (9.8%) | 0.94 (10.7%) | 0.91 (10.3%) |
| PF17 | none | day | 0.74 (33.7%) | 1.11 (34.8%) | 1.31 (33.9%) |
| PF17 | none | week | 0.98 (18.6%) | 1.53 (21.9%) | 1.99 (26.7%) |
| PF17 | none | month | 0.98 (10.0%) | 1.36 (13.5%) | 1.82 (17.0%) |
| PF17 | state_rank | day | 0.99 (31.2%) | 1.05 (33.8%) | 1.27 (37.7%) |
| PF17 | state_rank | week | 0.94 (13.2%) | 1.07 (17.9%) | 1.40 (22.4%) |
| PF17 | state_rank | month | 0.96 (7.5%) | 1.01 (10.4%) | 1.37 (13.2%) |
| PF17 | budget_tracker | day | 0.60 (31.0%) | 0.81 (32.8%) | 0.89 (36.1%) |
| PF17 | budget_tracker | week | 0.77 (16.5%) | 0.97 (18.7%) | 1.12 (22.2%) |
| PF17 | budget_tracker | month | 0.84 (8.8%) | 0.87 (12.5%) | 1.11 (13.9%) |

### Summary: how far from the budget (geometric mean of max(ratio, 1/ratio) over 3 detectors x 3 levels x 2 spans; 1.00 = perfect)

| transform | A (normal -> later weeks) | B (holiday week -> normal weeks) | worst single ratio A | worst single ratio B |
|---|---|---|---|---|
| none | 1.48 | 1.50 | 0.50 | 2.01 |
| state_rank | 1.30 | 1.24 | 1.80 | 1.79 |
| budget_tracker | 1.24 | 1.20 | 0.59 | 0.52 |
| budget_tracker_state | not run | not run |  |  |

CPU: state_rank 0.758, budget_tracker 0.072 microseconds per station-step.

## Read plainly

- **No input group beat the base.** Every paired interval in section 1 spans zero (522 collisions; a
  difference under about 3 points cannot be seen). The base booster already holds 18 lags of speed, 12 of
  occupancy and flow, the usual profile and three neighbours each way; the new inputs are functions of the same
  values. The shock-wave group touches zero at the monthly level (lower bound 0.0) and is below the base at the weekly level in the mean; the recurrent-part group is lower at the weekly level (upper bound 0.0).
- The shock-wave speed inputs exist for only about 2% of rows: at 5-minute steps and stations under a mile
  apart, a 15-25 km/h wave crosses a section within one step, so the lag between neighbours is mostly 0.
- **Threshold drift was reproduced inside November** and the budget tracker corrects it for the two boosted
  2017 models (section 3, B). It lags inside a holiday week and over-corrects rule R1 on 8-14 Nov.
- **Not run**: the top-heavy loss (candidate L; `40_topheavy.py` is written, LightGBM is installed in `pkgs/`,
  no number exists), the state-matched tracker test (`31_drift2.py`, stopped before any number), label-noise
  training (left to the other agents).
- Deviation from `plan.md`: the drift calibration span is 8-14 Nov (the transforms need 7 earlier days); the
  planned 2-14 Nov span is in `drift.json` for the raw score only (`calA13`).
- Limits: one validation period of nine days that includes Thanksgiving; thresholds and shares are set on the
  same days (optimistic for base and candidates alike); the day-level base threshold landed at 0.57 false
  alarms per day, so day-level differences compare different rates; the drift test uses detectors not fitted on
  November (R1, GB17, PF17), not the 2026 booster.
- Machine: commit memory ran out several times (allocations of 1-300 MB failed); scripts retry and use
  file-backed arrays (`lean.py`). CPU times are process times on one thread on a loaded machine.

