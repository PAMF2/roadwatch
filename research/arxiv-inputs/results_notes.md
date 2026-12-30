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
