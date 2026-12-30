# Lessons of the search (final state, 22 candidates)

Search split: fit 1-14 Nov, scored 15-21 Nov, district 04, 405 collisions. Objective = mean share detected at
1 false alarm per station per day / week / month. Boosters of equal objective disagree on 25-30 collisions per
level, so a paired difference under about 2 points is noise. Every booster tried lies between 24.1 and 26.75.

## Holds
- Boosting beats every rule by 5-8 points, mostly at the week and month levels (R1 18.3, R2 18.2, California
  17.9, best label-free rule 20.8, boosters 24-27).
- 70 compact whole-array inputs (`skills.feats_v1`) equal the baseline's 253 inputs (26.3 against 26.1) at two
  thirds of the cost.
- Label-free: "new slowdown x downstream still free" (+2.5 over R1).
- The day level saturates near 38-39% whatever the booster: the last quarter of the alarm budget finds nothing.

## Small gains, all inside the noise (kept as parts in skills.py, not proven)
- Recurrence inputs: was this station slow at this clock time on the last 7 days (c_017, +0.5).
- 30 more own and neighbour inputs (c_013, +0.3). Novelty on the score (c_008, +0.2).
- Label cleaning (positive only where something is visible): +1.2 against no cleaning (c_007).

## Failed (lower than the parent, or no change)
- Per-station calibration against the station's own 14 days: worse, twice (c_006 -1.8 against R1, c_014).
- Shorter label window -5..+15 min (c_010, -1.8); onset-only labels, first 3 visible steps (c_015, -2.1).
- Station-character constants (c_030, -1.2); district-wide state (c_028, -0.6); both with recurrence (c_032).
- Positive weight 3 (c_019, 0); neighbour confirmation on the score (c_021, -0.7).
- Gate on visible steps (c_016, -1.2 at a quarter of the cost); hard negatives on gated steps (c_027).
- The baseline's inputs with cleaned labels and more negatives (c_012, -0.3).

## Why the ceiling
- Inputs of the last 2 hours at the station and its neighbours are saturated: three different input sets give
  the same score. Labels are the limit: recorded times are rounded and late, many positives are coincidences in
  daily queues, and unrecorded incidents sit among the negatives.

## Machine
- Scoring is the expensive part (200 of 270 s). The shared machine ran out of memory seven times; those runs
  are in `runs/search/failed/`. Not scored for lack of time and memory: c_009, c_011, c_022, c_024, c_026,
  c_029, c_031, c_033, c_034 (files kept in `cands/`).
