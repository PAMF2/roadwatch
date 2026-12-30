# Plan: methods from recent arXiv work, built as inputs or score transforms and scored on validation

Written 2026-12-30 20:22 UTC, **before any score of mine was computed on any span**.
Seen before writing: the base folder's `DATA.md`, `plan.md`, `validation.md`, `results_notes.md` and code
(`c26.py`, `ev26.py`, `f26.py`, `04_cache.py`, `05_fit.py`), the scout's `techniques.md`, the plans of the
"next" and "evolve" agents, titles of arXiv search hits. Their validation and sealed numbers (base) were read.

## Fixed (taken from the base, unchanged)
- Data: the base's prepared arrays, rows of 1-30 November only. **No December row is read by any script here.**
- Districts 4, 7, 12 (the base's round-one set). TRAIN 1-21 Nov, VALIDATION 22-30 Nov.
- Measures and thresholds: `ev26.Ev("val", [4, 7, 12])`, `Ev.curve`, `Ev.choose` (most collisions found with the
  validation false-alarm rate <= 1 per station per day / week / month, k in {1, 2}). Same 522 collisions.
- **Base booster** = the base's `noD` recipe (input groups A B C E F, 188 inputs, scikit-learn
  HistGradientBoosting, 200 trees, 31 leaves, the same train rows of `work/train_dDD.npz`), **fitted again by my
  script with the same seed**, so that base and candidate differ only by the added inputs. The base's own saved
  validation scores (`scv_noD.npy`) are scored too, as a check of the refit.
- Paired difference: per collision, detected by candidate minus detected by base, each at its own validation
  threshold of the level; bootstrap interval by day and by station (`Ev.boot`, 2000 resamples), the wider one.
  "Beats the base" = interval above 0 at one level at least and no level with an interval below 0.
- Because thresholds are set on the nine validation days for both, numbers are optimistic for both alike.
- CPU cost: process time of the feature code / (stations x steps), one thread.

## Methods (each is a group of new inputs added to the base booster, unless said)
- **H change point**: one-sided CUSUM (with frozen baseline and restart) on speed (down) and occupancy (up), on
  the profile residual z; two-window mean-shift statistic (lags 1-3); Bayesian online change point (run-length
  posterior, Gaussian, truncated at 36 steps) on speed and occupancy.
- **S shock wave**: age of the slow state (speed < 0.75 x free-flow speed) at the station and its neighbours,
  implied wave speed between neighbours (km/h), head-of-queue flag (slow here, free downstream) and its age,
  "origin here" (slow here before both neighbours).
- **R recurrent part removed**: (i) share of reference days on which the station was slow / head of queue at
  this time of day (reference = the 21 days before for validation; the other train days for train rows: traffic
  only, no labels); (ii) low-rank day model per station: slot median + 3 principal day-shapes of speed and of
  flow; today's coefficients estimated online by ridge from today's steps up to 15 min ago; residual and day
  level as inputs. Day shapes are cross-fitted inside train (days 1-11 <-> 12-21) and come from 1-21 Nov for
  validation.
- **Q fundamental diagram**: station constants from train traffic (free-flow speed, critical occupancy, capacity,
  median flow and speed per occupancy bin); inputs: relative occupancy / flow / speed, flow and speed residual
  to the station's own diagram, flow drop from the 30-min maximum, the same for first neighbours.
- **ALLX**: H + S + R + Q together.
- **L top-heavy training** (if a library with custom losses can be installed in this folder): partial-AUC style
  loss that weights the highest-scored negatives; compared with the same learner under log loss.
- **T threshold drift** (score transforms, label-free and causal), tested as asked: thresholds chosen on
  1-14 Nov (days 2-14: the first day has no lead-in), applied unchanged to 15-21 Nov and to 22-30 Nov; measure =
  false-alarm rate obtained / target, and share detected. Detectors: R1 and the two frozen 2017 models (not
  fitted on November, so 1-14 Nov is a fair calibration span). Transforms: none; state-conditional rank (score
  -> -log of its exceedance share among the scores of the 7 days before, within the same traffic state: free /
  dense / congested by the station's own critical occupancy); budget tracker (threshold moved each day so that
  the share of flagged steps over the 7 days before equals the calibration share). Per-station conformal ranks
  are the "next" agent's and are not repeated.
  "Fixed drift" = rate obtained within 0.67-1.5 x target on both later spans at the weekly level, where the
  untransformed score is outside.
- Not done here (other agents): onset / multiple-instance labels, conformal per station, sequence and
  convolutional networks, Chronos, self-supervised pretraining, program search.

## Order
Cheapest first: Q, H, S, R, ALLX, then T, then L. Every run is reported in `results.md`, failures too.
