# Recent techniques against the boosting baseline: results (candidate NEXT)

Candidate NEXT, built beside the boosting baseline of `../2026-crash-reports` on its arrays, split, label and measures (`ev26.Ev`, a copy of its code taken at 19:40 UTC is in `base_code/`). Plan with five dated addenda: `plan.md`. **What NEXT is** (frozen on validation, `frozen.json`): score = 0.25 x a small corridor convolutional network (7 stations x 95 minutes of speed, flow, occupancy as deviations from the usual profile; fitted on district 04 only) + 0.75 x the base's frozen booster (both standardised); thresholds = RM-7, a label-free rolling rule: each day the threshold is the value at which the detector's own alarms of the 7 days before come at a fixed rate. **What NEXT is not**: of the six planned techniques only three have numbers. The machine ran out of memory twice and the parent stopped my jobs twice (19:57 and 20:42 UTC); MIL / onset labels, hard negatives, self-supervised pretraining, positive-unlabelled weights and the Chronos-Bolt second stage were **not run to a number** (see the last section). So this is a test of 'stack + thresholds that follow the period', not of the whole list.

## Verdict (sealed test, plan.md section 5)

**Detection: worse than the boosting baseline at: day** (same threshold method on both).

**Thresholds: NEXT's false-alarm rate stayed within 1.5 x the target at 1 of 3 levels (day)** (obtained / target: day 1.21, week 1.69, month 1.73); the base booster with its fixed thresholds: 2 of 3 levels (day 1.37, week 1.66, month 1.48).

Read with care: (1) the comparison of detection is made with the same threshold method on both sides, so that both obtain about the same false-alarm rate; (2) the decision to work on thresholds was taken after the base's December false-alarm rates were known (plan.md section 11), so the December result is a single run of one frozen procedure, not a blind confirmation of the idea.

## Sealed test, 1-14 Dec 2026, districts [4, 7, 12]: 1142 collisions in range (2478 near a station), 23913 clear measuring station-days

Opened 2026-12-30 21:27:35 UTC (starts of the scoring: 1; a start that died before saving its scores produced no number); model and thresholds frozen 2026-12-30 21:23:09 UTC (`frozen.json`). Settings are the validation ones. Intervals: bootstrap by day and by station, the wider one (base's `Ev.boot`).

**1 false alarm per station per day** (target 1.000 per station-day)

| detector | thresholds | detected | share (interval) | no skill, other weeks | false alarms per station-day (interval) | obtained / target | median delay, min | validation share (rate) | NEXT minus it (interval) |
|---|---|---|---|---|---|---|---|---|---|
| **NEXT (frozen)** | RM7 | 417 of 1142 | 36.5% (33.5% to 39.6%) | 14.3% | 1.208 (0.902 to 1.566) | 1.21 | 10 | 31.6% (0.797) |  |
| Base booster score, same threshold method as NEXT | RM7 | 446 of 1142 | 39.1% (36.1% to 42.2%) | 14.4% | 1.176 (0.897 to 1.501) | 1.18 | 10 | 34.1% (0.787) | -2.5 (-4.3 to -0.9) |
| Base booster, its own frozen thresholds (reproduces the base's sealed run) | fixed | 457 of 1142 | 40.0% (36.9% to 43.2%) | 15.8% | 1.368 (1.136 to 1.608) | 1.37 | 10 | 34.1% (0.817) | -3.5 (-6.0 to -1.1) |
| NEXT's score with fixed validation thresholds | fixed | 431 of 1142 | 37.7% (34.4% to 41.1%) | 10.4% | 0.727 (0.590 to 0.850) | 0.73 | 10 | 32.4% (0.376) | -1.2 (-3.5 to +1.1) |
| Corridor network alone, same method | RM7 | 384 of 1142 | 33.6% (30.7% to 36.8%) | 9.6% | 0.850 (0.634 to 1.090) | 0.85 | 11 | 30.1% (0.486) | +2.9 (+0.0 to +5.7) |
| Rule R1, fixed validation thresholds | fixed | 346 of 1142 | 30.3% (27.5% to 33.4%) | 13.8% | 1.652 (1.319 to 1.987) | 1.65 | 10 | 28.9% (0.852) | +6.2 (+3.6 to +8.9) |

**1 false alarm per station per week** (target 0.143 per station-day)

| detector | thresholds | detected | share (interval) | no skill, other weeks | false alarms per station-day (interval) | obtained / target | median delay, min | validation share (rate) | NEXT minus it (interval) |
|---|---|---|---|---|---|---|---|---|---|
| **NEXT (frozen)** | RM7 | 323 of 1142 | 28.3% (25.5% to 31.1%) | 3.4% | 0.241 (0.181 to 0.313) | 1.69 | 10 | 25.3% (0.131) |  |
| Base booster score, same threshold method as NEXT | RM7 | 322 of 1142 | 28.2% (25.4% to 31.0%) | 3.2% | 0.235 (0.175 to 0.311) | 1.64 | 10 | 24.5% (0.134) | +0.1 (-0.7 to +0.9) |
| Base booster, its own frozen thresholds (reproduces the base's sealed run) | fixed | 327 of 1142 | 28.6% (25.9% to 31.5%) | 3.3% | 0.238 (0.193 to 0.278) | 1.66 | 10 | 25.9% (0.138) | -0.4 (-1.9 to +1.3) |
| NEXT's score with fixed validation thresholds | fixed | 325 of 1142 | 28.5% (25.6% to 31.3%) | 2.5% | 0.220 (0.180 to 0.253) | 1.54 | 10 | 25.1% (0.126) | -0.2 (-1.4 to +1.2) |
| Corridor network alone, same method | RM7 | 259 of 1142 | 22.7% (20.0% to 25.4%) | 3.1% | 0.214 (0.163 to 0.265) | 1.50 | 20 | 19.9% (0.112) | +5.6 (+3.2 to +8.0) |
| Rule R1, fixed validation thresholds | fixed | 220 of 1142 | 19.3% (16.7% to 21.6%) | 4.9% | 0.320 (0.247 to 0.393) | 2.24 | 15 | 14.8% (0.136) | +9.0 (+5.4 to +12.8) |

**1 false alarm per station per month** (target 0.033 per station-day)

| detector | thresholds | detected | share (interval) | no skill, other weeks | false alarms per station-day (interval) | obtained / target | median delay, min | validation share (rate) | NEXT minus it (interval) |
|---|---|---|---|---|---|---|---|---|---|
| **NEXT (frozen)** | RM7 | 215 of 1142 | 18.8% (16.4% to 21.5%) | 0.8% | 0.057 (0.045 to 0.071) | 1.73 | 15 | 17.4% (0.031) |  |
| Base booster score, same threshold method as NEXT | RM7 | 209 of 1142 | 18.3% (15.4% to 21.4%) | 1.0% | 0.056 (0.043 to 0.071) | 1.69 | 15 | 16.3% (0.031) | +0.5 (-0.4 to +1.5) |
| Base booster, its own frozen thresholds (reproduces the base's sealed run) | fixed | 197 of 1142 | 17.3% (14.6% to 19.9%) | 1.0% | 0.049 (0.040 to 0.057) | 1.48 | 15 | 16.5% (0.033) | +1.6 (+0.5 to +2.7) |
| NEXT's score with fixed validation thresholds | fixed | 202 of 1142 | 17.7% (15.3% to 20.2%) | 0.8% | 0.047 (0.040 to 0.054) | 1.43 | 15 | 16.3% (0.029) | +1.1 (+0.3 to +2.0) |
| Corridor network alone, same method | RM7 | 171 of 1142 | 15.0% (12.7% to 17.3%) | 0.7% | 0.054 (0.046 to 0.063) | 1.65 | 15 | 12.6% (0.029) | +3.9 (+2.2 to +5.6) |
| Rule R1, fixed validation thresholds | fixed | 98 of 1142 | 8.6% (6.6% to 10.4%) | 1.7% | 0.084 (0.065 to 0.105) | 2.57 | 20 | 6.3% (0.031) | +10.2 (+7.6 to +13.4) |

Reading. (1) Detection: NEXT is not better than the base's booster. With the same threshold method on both, the stack loses 2.5 points at the day level (interval below 0) and is level at week and month. Against the base's own frozen run it finds fewer collisions at the day level (at a lower false-alarm rate), the same at the week level, and 1.6 points more at the month level at a higher false-alarm rate (0.057 against 0.049), so that gain is not at equal cost. (2) The base's row here reproduces its published sealed numbers (40.0 / 28.6 / 17.3% at 1.368 / 0.238 / 0.049), which checks that both runs score the same collisions the same way. (3) The network alone, fitted on one district, is 3 to 6 points below the stack. (4) All detectors stay far above no-skill.

### Why the rolling thresholds did not hold (`97_mechanism.py`, measured without labels)

RM-7 aims at a fixed rate r of the detector's own alarms per scored station-day, read on the 7 days before. The table gives the rate it actually produced on the days it was applied to, divided by r.

| score | span | day level: all-alarm rate obtained / r aimed (r) | week level | month level |
|---|---|---|---|---|
| NEXT | validation 22-30 Nov | 0.78 (1.250) | 0.69 (0.279) | 0.68 (0.080) |
| NEXT | test 1-14 Dec | 1.15 (1.250) | 1.22 (0.279) | 1.18 (0.080) |
| base booster score | validation 22-30 Nov | 0.77 (1.250) | 0.70 (0.279) | 0.66 (0.080) |
| base booster score | test 1-14 Dec | 1.13 (1.250) | 1.20 (0.279) | 1.18 (0.080) |

Observed: on the validation days the rule delivered only about 0.7 of the rate it aimed at; r was chosen on those days, so it came out about 1.4 times too high. In December the rule delivered about 1.2 times its aim. The product (about 1.5 to 1.8) is the overrun seen. Likely reason for the 0.7, not measured separately: the validation days are the Thanksgiving week (and few stations measure 26-30 Nov), quieter than the 7 days before them. Per day at the week level (`results.json`): 4.1 times the target on 1 Dec (its 7 days before are the holiday week), then 1.4 to 2.5 on working days and 0.4 to 1.3 on weekend days; the daily threshold rose during the first week and then stayed flat. So this rolling rule removed neither the bias of a holiday tuning span nor the weekday / weekend swing. Not tested (would need a new sealed span): setting r from the target and a fixed ratio instead of tuning it on a holiday week; a same-weekday history.

## Validation, 22-30 Nov 2026, district 04: screening of every technique

247 collisions in range. Cells: share detected (false-alarm rate obtained per station-day, k). Thresholds are set on the same nine days, so these numbers are optimistic. 'kept' follows plan.md section 3 (week level, against the technique's own control); 'not settled' = the paired interval contains 0.

| technique | day | week | month | mean | week minus control (interval) | control | verdict |
|---|---|---|---|---|---|---|---|
| Base booster `ALL` (fitted by the base agent on districts 04+07+12; its saved scores) `base_ALL` | 29.6% (0.66, k2) | 19.4% (0.14, k1) | 13.8% (0.03, k1) | 20.9% |  |  |  |
| Rule R1: 1 - speed / usual `base_R1` | 26.7% (0.78, k1) | 13.8% (0.14, k1) | 4.5% (0.03, k1) | 15.0% |  |  |  |
| T2a corridor conv network, plain label, class-balanced `net_bal` | 26.7% (0.56, k2) | 19.0% (0.14, k2) | 12.6% (0.03, k1) | 19.4% | -0.4 (-5.2 to +4.8) | `base_ALL` | not kept (not settled) |
| T2b focal loss (gamma 2), 2x negatives `net_focal` | 27.5% (0.66, k2) | 19.8% (0.14, k1) | 13.4% (0.03, k1) | 20.2% | +0.8 (-4.8 to +5.9) | `net_bal` | kept, not settled |
| T5c per-station conformal rank, weight 1 `cal100_bal` | 30.8% (0.83, k2) | 18.6% (0.14, k1) | 12.6% (0.03, k2) | 20.6% | -0.4 (-5.6 to +3.9) | `net_bal` | not kept (not settled) |
| T5c per-station conformal rank, weight 0.5 `cal50_bal` | 27.1% (0.49, k2) | 19.0% (0.14, k2) | 13.4% (0.03, k1) | 19.8% | +0.0 (-4.7 to +3.8) | `net_bal` | kept, not settled |
| T6 stack: 0.25 x network `bal` + 0.75 x base booster `stack_ALL_bal_w25` | 27.5% (0.66, k2) | 18.6% (0.09, k1) | 13.8% (0.02, k1) | 20.0% | -0.8 (-3.1 to +1.3) | `base_ALL` | not kept (not settled) |
| T6 stack: 0.5 x network `bal` + 0.5 x base booster `stack_ALL_bal_w50` | 27.5% (0.90, k1) | 20.6% (0.14, k2) | 14.2% (0.03, k1) | 20.8% | +1.2 (-2.9 to +5.7) | `base_ALL` | kept, not settled |
| T6 stack: 0.75 x network `bal` + 0.25 x base booster `stack_ALL_bal_w75` | 25.9% (0.82, k1) | 20.6% (0.13, k1) | 13.8% (0.03, k1) | 20.1% | +1.2 (-2.7 to +5.9) | `base_ALL` | kept, not settled |
| T6 stack: 0.25 x network `focal` + 0.75 x base booster `stack_ALL_focal_w25` | 28.3% (0.57, k1) | 19.4% (0.10, k1) | 14.2% (0.03, k1) | 20.6% | +0.0 (-2.6 to +2.5) | `base_ALL` | not kept (not settled) |
| T6 stack: 0.5 x network `focal` + 0.5 x base booster `stack_ALL_focal_w50` | 27.5% (0.62, k1) | 19.4% (0.14, k1) | 15.0% (0.03, k1) | 20.6% | +0.0 (-2.8 to +2.8) | `base_ALL` | not kept (not settled) |
| T6 stack: 0.75 x network `focal` + 0.25 x base booster `stack_ALL_focal_w75` | 28.3% (0.77, k2) | 20.2% (0.14, k1) | 14.2% (0.03, k1) | 20.9% | +0.8 (-2.4 to +4.1) | `base_ALL` | kept, not settled |

Reading of the district 04 screening: with 247 collisions the interval of a share is about +-6 points and of a paired difference about +-4; no variant is separated from the booster or from its own control there. 26-30 Nov only about 23% of district 04 stations measure, and 9 Nov none.

## Validation, 22-30 Nov 2026, districts 04+07+12 (stage B)

522 collisions in range. `gb` = the base's frozen booster; thresholds 'fixed' = one threshold chosen on these days; RM / SN = period-following (plan.md section 11), r chosen on these days.

| detector | thresholds | day | week | month |
|---|---|---|---|---|
| `B_gb@040712` | fixed | 34.1% (0.82, k1) | 25.9% (0.14, k1) | 16.5% (0.03, k1) |
| `B_net_bal04@040712` | fixed | 31.4% (0.57, k2) | 22.2% (0.14, k1) | 12.8% (0.03, k1) |
| `B_stack_bal04_w25@040712` | fixed | 32.4% (0.38, k1) | 25.1% (0.13, k1) | 16.3% (0.03, k1) |
| `B_stack_bal04_w50@040712` | fixed | 31.8% (0.96, k2) | 26.2% (0.14, k1) | 15.9% (0.03, k1) |
| `B_stack_bal04_w75@040712` | fixed | 31.0% (0.41, k1) | 24.9% (0.14, k1) | 14.8% (0.03, k1) |
| `B_gb~RM7@040712` | RM7 | 34.1% (0.79, k1) | 24.5% (0.13, k1) | 16.3% (0.03, k1) |
| `B_net_bal04~RM7@040712` | RM7 | 30.1% (0.49, k1) | 19.9% (0.11, k2) | 12.6% (0.03, k1) |
| `B_stack_bal04_w25~RM7@040712` | RM7 | 31.6% (0.80, k1) | 25.3% (0.13, k1) | 17.4% (0.03, k1) |
| `B_stack_bal04_w50~RM7@040712` | RM7 | 30.7% (0.78, k2) | 24.7% (0.13, k1) | 16.7% (0.03, k1) |
| `B_stack_bal04_w75~RM7@040712` | RM7 | 29.9% (0.95, k2) | 24.1% (0.14, k1) | 14.9% (0.03, k1) |

Choice (plan.md sections 11-12): threshold method RM-7 from the November study below (one detector finished); among booster, network and the three stacks, the largest week-level share under RM-7 is the stack with weight 0.25 (+0.8 points over the booster under the same method, interval -1.0 to +2.6: **not settled**). The network alone, fitted on one district and applied to three, is below the booster (week: -4.6, interval -8.3 to -1.0 under RM-7).


## Do thresholds hold in another period of November? (T5c, `47_transfer.py`)

Detectors not fitted on 2026 (the base's saved scores), districts 04+07+12. Thresholds (or the rate r) set on one of 8-14 Nov, 15-21 Nov, 22-30 Nov and applied to another: 6 ordered pairs x 3 levels = 18 cases per detector and method. Ratio = false-alarm rate obtained / target. A method 'holds' inside 1/1.5 .. 1.5.

| detector | threshold method | cases | mean abs ln(ratio) | by level: day / week / month | lowest ratio | highest ratio | within 1/1.5..1.5 | over 1.5 | under 1/1.5 | mean share detected |
|---|---|---|---|---|---|---|---|---|---|---|
| R1 | fixed threshold (the base's way) | 18 | 0.426 | 0.38 / 0.43 / 0.46 | 0.48 | 2.01 | 7 | 5 | 6 | 17.0% |
| R1 | RM-7: rate-matched on the 7 days before | 18 | 0.369 | 0.28 / 0.43 / 0.40 | 0.45 | 1.51 | 10 | 2 | 6 | 16.0% |
| R1 | RM-3: rate-matched on the 3 days before | 18 | 0.330 | 0.12 / 0.35 / 0.52 | 0.38 | 1.84 | 12 | 2 | 4 | 16.0% |

Partial: the study was cut by the second stop; only rule R1 was finished, the 2017 model and the station-normalised method SN-7 were not reached. On R1 the fixed threshold misses the band in 11 of 18 cases, RM-7 in 8, RM-3 in 6. A direction, not a settled result.


## Throughput on this CPU

| what | value |
|---|---|
| threads | 2 |
| stations | 2291 |
| network live mode station steps per s | 10410 |
| network batch mode station steps per s | 99040 |
| base booster scored steps per s | 19321 |
| base booster station steps per s | 35385 |
| needed live | 10,000 stations per 5 minutes = 33 station-steps per s |

## What was not run, and what failed

Not run to a number (CPU and memory were withdrawn twice; these could not enter the frozen model):
- T1 weak labels: MIL in the network (stopped at batch 150 of 700, twice), MIL with the 60-minute bag, onset relabelling in the network; onset and MIL-by-witness on the booster (`40_gbx.py` written, stopped in its first fit). Prepared and observed: 959 train collisions of district 04 with 12,506 positive steps; a first strong drop exists in the bag of 498 of them (52%).
- T2 hard-negative mining and the patch transformer.
- T3 self-supervised forecasting, forecast error as a score and as booster inputs (`30_ssl.py` written).
- T4 Chronos-Bolt tiny second stage: the model (amazon/chronos-bolt-tiny from huggingface.co, model.safetensors 34,622,352 bytes, 8.65 million weights; packages chronos-forecasting 3.0.0 and einops 0.8.2 in `pkgs/`) loads and runs on this CPU at about 265 series per second on one thread (10,240 candidates, two 24-hour series each, in 77 s; `work/chronos.log`); stopped after 10,240 of 25,000 train candidates, no validation number.
- T5 positive-unlabelled weights.
- The second detector and the station-normalised method of the threshold study.

Run and failed (numbers in the tables above):
- The corridor network does not beat the booster: equal on district 04 (247 collisions), 3.6 to 4.6 points below at the week level on three districts when fitted on one district only.
- Focal loss, per-station conformal ranks: no settled gain.
- Stacking: +0.8 points at the week level on validation (not settled), +0.1 on the sealed test, -2.5 at the day level.
- Rolling rate-matched thresholds: better than fixed ones inside November on one detector, but they did not hold in December (1.2 / 1.7 / 1.7 times the target against 1.4 / 1.7 / 1.5 for fixed thresholds).
- Engineering: memory-mapped reads stalled when memory ran out (replaced by plain row reads); one run died with a memory error.

## Live run (not evaluated)

`python score_live.py` on the collector's files of 30 Dec 2026 (`work/live.log`): 510 files of 9 districts read, 193,171 station-steps scored, 1006 alarms written to `alarms.jsonl` (strictest level reached: day 755, week 171, month 80; alarm times 09:35 to 13:35 local), 119 s in all for this first catch-up run including the usual profiles of all districts (2,234 station-steps per second end to end). Each line says 'unusual slowdown', never 'collision'.

## Limits

- Three districts (04, 07, 12), 9 validation days with Thanksgiving, 14 test days. District 04 measures on about 23% of its stations 26-30 Nov and on none on 9 Nov.
- The network was fitted on district 04 only (no time to refit on three districts); a refit could change its rows.
- The threshold method was chosen after the base's December false-alarm rates were known (plan.md section 11).
- Crash times are late or rounded and the crash file is about 80% complete: some 'false' alarms are real collisions, so the rates are upper bounds.
- A model that fires earlier than 5 minutes before the recorded time counts as a miss in this measure.
- Validation numbers share their nine days with the choice of thresholds and weights: optimistic.
- `score_live.py` runs the network alone with fixed validation thresholds (the booster needs lane values the live file does not have; the rolling rule needs a week of live history). It is not evaluated: no settled labels for these days. Outside district 04 the network has only been scored, on 07 and 12, as part of the stack.

## Commands (in this folder; `NX_THREADS` = threads, `NX_DISTS` = districts)

```
python 20_train.py bal focal                                  # corridor network variants, district 04
python 25_base.py R1 ALL; python 60_stack.py ALL bal focal; python 45_calib.py bal
NX_DISTS=4,7,12 python 12_fill.py                             # corridor channels of the three districts
NX_DISTS=4,7,12 python 47_transfer.py R1 PF17                 # do thresholds hold across November periods
NX_DISTS=4,7,12 python 65_stageB.py bal 04 RM7 0.25 0.5 0.75  # booster, network, stacks on 522 collisions
NX_DISTS=4,7,12 python 80_freeze.py --net bal --nettag 04 --w 0.25 --mode RM7
NX_DISTS=4,7,12 python 90_test.py                             # sealed test, once
NX_DISTS=4,7,12 python 97_mechanism.py; python 70_throughput.py bal; python 95_report.py
python score_live.py                                          # live files -> alarms.jsonl
```

