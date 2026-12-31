# Plan of the 2026 measurement (written before any score of a new model on December 2026 was computed)

Written 2026-12-31, before `measure.py` was run for the first time. Seen before writing: the code and result
files of `../autoresearch-loop`, `../2024-dispatch-log`, `../2026-crash-reports`, the product folder; no score of any
candidate below on any 2026 day.

## Hold-out

1 to 14 December 2026 (`../2026-crash-reports` span "test", days 30-43), labels = CCRS crash reports as prepared
there (`work/crashes.csv`, `work/pairs.npz`), definitions and code of `ev26.Ev` unchanged (found = alarm on a
measuring station within 800 m, same route, 5 minutes before to 30 minutes after; false alarm = no crash within
3 km and 90 minutes; rate per clear measuring station-day).

- The current product model was fitted on 1-21 November and its thresholds set on 22-25 and 30 November. It
  never used a December day for a fit or a threshold.
- Primary set: all nine districts (about 1,980 collisions in range). Secondary: the six districts of the
  product's own sealed test (3, 5, 6, 8, 10, 11; 839 collisions). Districts 4, 7, 12 of December were scored
  once before by the round-one model, a different model; neither model compared here used them.
- Late December (15-28) has no usable crash file; not scored.

## Candidates (fixed now)

- CUR: the product model, `model_r2_noD_030405060708101112.pkl`, scores as stored in `work/sc_NEW2.dat`.
- XT: the research booster `final_e51_days203_big_0.json` (XTraffic 2024), inputs built by the product's
  `roadwatch/features_xt.py` from the 2026 arrays: measured = % observed >= 50 and speed > 0; usual value =
  same weekday of the 6 weeks before inside the arrays (from 1 November: 4 to 6 weeks in December), at least 3;
  neighbours = next stations that measured on at least half of 1-21 November, within 3 miles (6 for the
  second). Scored on the same station-steps as CUR (measuring now and on 9 of the 12 steps before).
- XT40: the 40-day booster `final_e01_bar_0.json`, same inputs (reference only: does the loop's gain carry
  over to 2026).
- REFIT (primary candidate of option b): the product's own model type and inputs (HistGradientBoosting, groups
  A B C E F of `f26.py`), fitted on 1-30 November (30 days instead of 21), 4% of the negative steps capped in
  proportion (600,000 x 30 / 21), with the loop's "larger" setting carried over: 3 times the trees at half the
  step and twice the leaves (600 trees, learning rate 0.05, 63 leaves; the rest as before).
- REFIT_DAYS (description): the same 30 days with the old size (200 trees, 0.1, 31 leaves).
- BIG21 (description): the old 21 days with the larger size.

No setting is chosen on December. One seed (0), as before.

## Measure

For each level (day, week, month): CUR runs at its frozen product threshold and obtains a false-alarm rate on
the hold-out. A candidate runs at the highest-alarm threshold (one step over the threshold) whose false-alarm
rate on the same days does not exceed CUR's. Difference in share of collisions found, paired over collisions,
95% interval by resampling days (2,000 resamples, `ev26.Ev.boot`, the day interval; the station interval is
reported beside it). Summary M = mean of the three levels' differences, same bootstrap.

Also reported, as description: each model read at exactly 1 false alarm per station per day / week / month on
its own hold-out curve; XT at its `freeze.json` thresholds as they are; XT with the product's budget tracker
(threshold of a day = quantile of its scores of the 7 days before that flags CUR's `budget_share`).

## Rule

A candidate becomes the product default only if, on the nine districts, M is above zero with a day-bootstrap
interval above zero, no level's interval is entirely below zero, and its licence allows it (XT and XT40 cannot:
CC BY-NC training data in an Apache-2.0 repository). Otherwise the current model stays the default and a
candidate is shipped, at most, as an opt-in with these numbers.
