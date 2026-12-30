# Validation numbers so far (candidate NEXT)

Written by hand 2026-12-30 20:45 UTC, with every job stopped at the parent's request (machine out of memory).
Each number below was produced by a script of this folder and is copied from `work/val.json` or from the log
named beside it. Nothing here touches 1-14 Dec. Sections 1-5 were written before any model was frozen; section 6
(21:45 UTC) adds the three-district numbers, after which one model was frozen and the sealed test run once
(`results.md`).

## 1. District 04, 22-30 Nov 2026: 247 collisions in range

Same split, label and measure as the base (`ev26.Ev`; a check that its two versions give identical numbers is in
`work/check_ev.txt`). Cells: share of collisions detected (false-alarm rate obtained per station-day, k) with the
threshold that gives at most 1 false alarm per station per day / week / month on these same nine days, so the
numbers are optimistic. Last columns: paired difference at the week level against the control, with a bootstrap
interval (by day and by station, the wider). No-skill line (same alarms, other weeks) at the thresholds of
`net_bal`: 6.2% / 1.2% / 0.0%.

| technique | day | week | month | week minus control (interval) | control | reading |
|---|---|---|---|---|---|---|
| **Base booster `ALL`** (fitted by the base on 04+07+12; its saved scores) | 29.6% (0.66, k2) | 19.4% (0.14, k1) | 13.8% (0.03, k1) | | | the bar |
| Rule R1: 1 - speed / usual | 26.7% (0.78, k1) | 13.8% (0.14, k1) | 4.5% (0.03, k1) | | | |
| T2 corridor conv network (7 stations x 95 min, 48,000 weights), plain label, class-balanced, fitted on 04 only `net_bal` | 26.7% (0.56, k2) | 19.0% (0.14, k2) | 12.6% (0.03, k1) | -0.4 (-5.2 to +4.8) | base `ALL` | equal to the booster within noise |
| T2 the same with focal loss, 2x negatives `net_focal` | 27.5% (0.66, k2) | 19.8% (0.14, k1) | 13.4% (0.03, k1) | +0.8 (-4.8 to +5.9) | `net_bal` | not settled |
| T5 per-station conformal rank (14 days of the station's own scores), weight 1 `cal100_bal` | 30.8% (0.83, k2) | 18.6% (0.14, k1) | 12.6% (0.03, k2) | -0.4 (-5.6 to +3.9) | `net_bal` | no gain at week; +4 points at day, not settled |
| T5 the same blended half with the global score `cal50_bal` | 27.1% (0.49, k2) | 19.0% (0.14, k2) | 13.4% (0.03, k1) | +0.0 (-4.7 to +3.8) | `net_bal` | no gain |
| T6 stack 0.25 network + 0.75 booster `stack_ALL_bal_w25` | 27.5% (0.66, k2) | 18.6% (0.09, k1) | 13.8% (0.02, k1) | -0.8 (-3.1 to +1.3) | base `ALL` | no gain |
| T6 stack 0.5 + 0.5 `stack_ALL_bal_w50` | 27.5% (0.90, k1) | 20.6% (0.14, k2) | 14.2% (0.03, k1) | +1.2 (-2.9 to +5.7) | base `ALL` | not settled |
| T6 stack 0.75 + 0.25 `stack_ALL_bal_w75` | 25.9% (0.82, k1) | 20.6% (0.13, k1) | 13.8% (0.03, k1) | +1.2 (-2.7 to +5.9) | base `ALL` | not settled |
| T6 stack with the focal network, 0.25 | 28.3% (0.57, k1) | 19.4% (0.10, k1) | 14.2% (0.03, k1) | +0.0 (-2.6 to +2.5) | base `ALL` | no gain |
| T6 stack with the focal network, 0.5 | 27.5% (0.62, k1) | 19.4% (0.14, k1) | 15.0% (0.03, k1) | +0.0 (-2.8 to +2.8) | base `ALL` | no gain |
| T6 stack with the focal network, 0.75 | 28.3% (0.77, k2) | 20.2% (0.14, k1) | 14.2% (0.03, k1) | +0.8 (-2.4 to +4.1) | base `ALL` | not settled |

Logs: `work/train1_bal.log`, `work/train2.log`, `work/base.log`, `work/stack.log`, `work/calib.log`.

**Reading.** With 247 collisions the interval of a share is about +-6 points and of a paired difference about +-4.
Nothing is separated from the booster or from its own control. The network, fitted on one district, sits at the
booster's level (the booster was fitted on three districts); the best stack is 1.2 points above the booster at
the week level, with an interval from -2.9 to +5.7. This district alone cannot settle differences of this size:
26-30 Nov only about 23% of its stations measure.

## 2. Do thresholds hold their false-alarm rate in another period? (districts 04+07+12, inside November)

`47_transfer.py`, **partial**: one detector done (rule R1, not fitted on 2026, the base's saved scores), the second
(2017 profile-free model) and the station-normalised method were not reached. Thresholds set on one of 8-14 Nov,
15-21 Nov, 22-30 Nov and applied to another: 6 ordered pairs x 3 levels = 18 cases per method.
Ratio = false-alarm rate obtained / target. Source: `work/transfer.log`, `work/transfer_partial@040712.json`.

| threshold method | mean abs ln(ratio) | lowest ratio | highest ratio | cases within 1/1.5 .. 1.5 |
|---|---|---|---|---|
| fixed threshold (the base's way) | 0.426 | 0.48 | 2.01 | 7 of 18 |
| RM-7: each day, the threshold at which the detector's own alarms of the 7 days before come at a fixed rate | 0.369 | 0.45 | 1.51 | 10 of 18 |
| RM-3: the same on the 3 days before | 0.330 | 0.38 | 1.84 | 12 of 18 |

**Reading.** Inside November a fixed threshold misses the allowed rate by more than 1.5 times in 11 of 18 cases
(both ways: 0.48 to 2.01), the same kind of miss the base saw in December. The label-free rolling threshold helps
a little (10 and 12 of 18 inside the band) but does not solve it: with one detector and 18 cases this is a
direction, not a result. Not yet applied to the booster or to any frozen model, and not tested on December.

## 3. Started but stopped before a number existed

Stopped by the two CPU / memory stops (19:57 and 20:42 UTC) or starved before finishing:

- T1 weak labels **in the network**: MIL with the bag -5..+30 min (stopped at batch 150 of 700, twice), MIL with
  the bag -30..+30 min, onset relabelling. Not run to the end. Train bags are built (`work/traindata_04.npz`):
  959 collisions with 12,506 positive steps in the base's window; a "first strong drop" exists in the bag of 498
  of the 959 (52%).
- T1 weak labels **on the booster** (onset relabel; MIL by witness = only the best out-of-fold step of each
  collision stays positive) and T5 positive-unlabelled weights (Elkan-Noto, label frequency 0.8; drop the top 1%
  negatives): script `40_gbx.py` written, launched once at idle priority, starved, stopped during its first fit.
- T2 hard-negative mining, patch transformer: not started.
- T3 self-supervised forecasting, forecast error as a score and as booster inputs: script `30_ssl.py` written, not
  started.
- T4 Chronos-Bolt tiny (amazon/chronos-bolt-tiny, model.safetensors 34,622,352 bytes, 8.65 million weights,
  packages chronos-forecasting 3.0.0 and einops 0.8.2 in `pkgs/`): loads and runs on this CPU. Observed: 10,240
  candidates (two 24-hour series each) in 77 s on one thread = about 265 series per second (`work/chronos.log`).
  Stopped after 10,240 of 25,000 train candidates; no validation number.
- Stage B (network and stack on 04+07+12, 522 validation collisions): data prepared (`work/ch_040712.dat`), no
  number.

## 4. Throughput observed so far (this CPU, shared and loaded)

- Corridor network: validation scoring of district 04 at about 175,000 station-steps per second with 3 threads
  (`work/train2.log`), 57,000 in the first run on all stations (`work/train1_bal.log`). Needed live: 33 per second.
- Network fit: about 500 s for 700 batches (3 to 4 threads).
- Chronos-Bolt tiny: about 265 series per second on one thread.

## 5. What failed, plainly

- Nothing beat the boosting baseline on validation. The network matches it; stacking and focal loss give +1
  point or less, inside the noise.
- Per-station conformal calibration did not raise detection at the week or month level.
- My first data path (memory-mapped arrays) stalled when the machine ran short of memory; replaced by plain row
  reads (`nx.RowFile`). One run died with a memory error. Three of the six planned techniques have no number yet.

## 6. Update, 21:45 UTC: stage B on districts 04+07+12 (522 collisions), after "go" for a lean chain

Written by `65_stageB.py` into `work/val.json` (log `work/stageB.log`); full tables in `results.md`.
Share at day / week / month; fixed thresholds, then RM-7 (rolling, r chosen on these days):

| detector | fixed thresholds | RM-7 |
|---|---|---|
| base booster (its frozen model) | 34.1 / 25.9 / 16.5% | 34.1 / 24.5 / 16.3% |
| corridor network (fitted on district 04) | 31.4 / 22.2 / 12.8% | 30.1 / 19.9 / 12.6% |
| stack 0.25 network + 0.75 booster | 32.4 / 25.1 / 16.3% | 31.6 / 25.3 / 17.4% |
| stack 0.5 + 0.5 | 31.8 / 26.2 / 15.9% | 30.7 / 24.7 / 16.7% |
| stack 0.75 + 0.25 | 31.0 / 24.9 / 14.8% | 29.9 / 24.1 / 14.9% |

Week level, paired against the booster under the same thresholds: network -3.6 (-7.3 to -0.2) fixed, -4.6 (-8.3 to
-1.0) RM-7: the one-district network is worse than the booster on three districts. Stack 0.25: -0.8 (-2.3 to
+0.8) fixed, +0.8 (-1.0 to +2.6) RM-7; stack 0.5: +0.4 (-2.6 to +2.9) fixed, +0.2 (-2.0 to +2.4) RM-7: not settled.
Frozen by the rule of plan.md section 12: stack 0.25 with RM-7. The sealed test was then run once: `results.md`.
