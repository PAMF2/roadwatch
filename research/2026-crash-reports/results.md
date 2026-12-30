# Statewide collision detector, PeMS 5-minute data: sealed test 1-14 December 2026

Opened **once** (2026-12-30T19:58:37Z) with the model and thresholds of `frozen.json` (frozen 2026-12-30 19:58 UTC). Districts: **4, 7, 12** (5281 mainline stations, about 1910 measuring per day). Collisions near a mainline station: 2478; **in range** (a near station was measuring): **1142**. Definitions and the rule: `plan.md`. Every number below is written by `08_test.py` / `09_report.py`.

## Verdict under the rule fixed in advance (plan section 10)

**Better at some levels** (S1-S4 hold at: 1 per day, 1 per month).

| level | S1 beats every classic rule | S2 beats both 2017 models (thresholds re-set) | S3 false-alarm rate <= 1.5 x target | S4 at least twice no-skill | all |
|---|---|---|---|---|---|
| 1 per day | yes | yes | yes (1.368 vs 1.000) | yes (39.5% vs 15.8%) | **yes** |
| 1 per week | yes | yes | no (0.238 vs 0.143) | yes (28.7% vs 3.3%) | **no** |
| 1 per month | yes | yes | yes (0.049 vs 0.033) | yes (17.5% vs 1.0%) | **yes** |

Usable collision alarm at the weekly level (at least half of the collisions that visibly change traffic are detected): **no** (42.6%, interval 38.5% to 47.1%).

## Main table: share of collisions detected within 30 minutes

Intervals: wider of two bootstraps (resampling days; resampling stations), 2000 resamples.

| detector | 1 false alarm per station per **day** | per **week** | per **month** |
|---|---|---|---|
| **New model (2026)** | **40.0%** (36.9% to 43.2%) at 1.368/day | **28.6%** (25.9% to 31.5%) at 0.238/day | **17.3%** (14.6% to 19.9%) at 0.049/day |
| New model without lane inputs (the one that runs live) | 39.7% (36.6% to 42.7%) at 1.177/day | 28.7% (25.9% to 31.6%) at 0.230/day | 16.3% (13.4% to 19.1%) at 0.044/day |
| 2017 profile model, thresholds re-set on Nov 2026 | 34.3% (31.3% to 37.5%) at 1.339/day | 18.5% (15.5% to 21.6%) at 0.215/day | 11.7% (9.4% to 14.7%) at 0.048/day |
| 2017 profile-free model, thresholds re-set on Nov 2026 | 34.1% (31.2% to 37.1%) at 1.220/day | 20.8% (16.9% to 25.1%) at 0.248/day | 12.0% (9.1% to 15.4%) at 0.056/day |
| Classic rule R1 (speed under usual) | 30.3% (27.5% to 33.4%) at 1.652/day | 19.3% (16.7% to 21.6%) at 0.320/day | 8.6% (6.6% to 10.4%) at 0.084/day |
| Classic rule R2 (10-min fall, downstream not falling) | 28.7% (25.8% to 31.6%) at 1.213/day | 12.6% (10.6% to 15.2%) at 0.198/day | 5.8% (4.5% to 7.2%) at 0.045/day |
| California algorithm (occupancy up/down) | 29.2% (26.4% to 32.2%) at 1.359/day | 15.1% (12.1% to 18.3%) at 0.200/day | 7.9% (5.6% to 10.2%) at 0.054/day |
| 2017 profile model, 2017 thresholds as they are | 33.5% (30.5% to 36.4%) at 0.939/day | 16.3% (13.6% to 19.2%) at 0.131/day | 8.9% (6.9% to 11.5%) at 0.022/day |
| 2017 profile-free model, 2017 thresholds as they are | 35.9% (33.0% to 38.9%) at 1.042/day | 20.3% (16.6% to 24.5%) at 0.232/day | 12.5% (9.5% to 16.3%) at 0.061/day |
| No skill: the new model's alarms on other weeks (same place and clock) | 15.8% | 3.3% | 1.0% |
| No skill: same number of alarms at random times | 10.3% | 2.6% | 0.7% |
| New model, false alarms per station per day obtained (interval by day) / allowed | 1.368 (1.136 to 1.608) / 1.000 | 0.238 (0.193 to 0.278) / 0.143 | 0.049 (0.040 to 0.057) / 0.033 |
| New model, median delay after the recorded time, min | 10 | 10 | 15 |
| New model, alarms that detect a recorded collision | 599 of 43040 (1.4%) | 461 of 9029 (5.1%) | 272 of 2250 (12.1%) |
| New model, strict rate (every non-detecting alarm per measuring station-day) | 1.587 | 0.320 | 0.074 |
| New model, share of the visibly changed collisions detected | 52.6% (48.7% to 56.9%) | 42.6% (38.5% to 47.1%) | 27.1% (22.7% to 31.6%) |
| First version on June 2017 (325 Bay Area sensors), for reference | 41.3% | 23.4% | 15.3% |

## New model minus each comparator (paired over collisions; interval = wider of day and station bootstrap)

| comparator | 1 per day | 1 per week | 1 per month |
|---|---|---|---|
| Classic rule R1 (speed under usual) | +9.7 (6.8% to 12.6%) | +9.4 (6.3% to 12.5%) | +8.7 (5.7% to 11.8%) |
| Classic rule R2 (10-min fall, downstream not falling) | +11.3 (7.7% to 14.8%) | +16.0 (13.3% to 18.9%) | +11.5 (8.8% to 14.0%) |
| California algorithm (occupancy up/down) | +10.8 (7.3% to 14.1%) | +13.5 (10.9% to 16.2%) | +9.4 (7.2% to 11.6%) |
| 2017 profile model, thresholds re-set on Nov 2026 | +5.7 (2.4% to 8.8%) | +10.2 (7.6% to 12.7%) | +5.5 (3.3% to 7.7%) |
| 2017 profile-free model, thresholds re-set on Nov 2026 | +6.0 (2.8% to 9.1%) | +7.8 (4.6% to 10.5%) | +5.3 (2.6% to 7.5%) |
| 2017 profile model, 2017 thresholds as they are | +6.6 (3.4% to 9.7%) | +12.3 (9.7% to 14.9%) | +8.3 (5.9% to 10.6%) |
| 2017 profile-free model, 2017 thresholds as they are | +4.1 (0.7% to 7.4%) | +8.3 (5.2% to 11.0%) | +4.7 (1.9% to 6.9%) |
| New model without lane inputs (the one that runs live) | +0.4 (-1.7% to 2.3%) | -0.1 (-1.6% to 1.3%) | +1.0 (-0.2% to 2.1%) |

## Read from the test curves at exactly the allowed rate (not frozen operating points)

The frozen thresholds do not give exactly the allowed rates, so the table above compares detectors at slightly different rates. Here each detector's own test curve (one step over the threshold) is read at exactly 1 per day / week / month. This uses the test days to place the threshold, so it is a description, not a result under the rule.

| detector | 1 per day | 1 per week | 1 per month |
|---|---|---|---|
| **New model (2026)** | 38.7% | 25.1% | 15.5% |
| New model without lane inputs (the one that runs live) | 39.8% | 25.2% | 15.4% |
| 2017 profile model, thresholds re-set on Nov 2026 | 33.6% | 16.8% | 9.6% |
| 2017 profile-free model, thresholds re-set on Nov 2026 | 35.2% | 17.0% | 10.1% |
| Classic rule R1 (speed under usual) | 28.0% | 12.9% | 4.6% |
| Classic rule R2 (10-min fall, downstream not falling) | 26.8% | 10.5% | 4.9% |
| California algorithm (occupancy up/down) | 28.4% | 12.6% | 4.5% |

The 2017 thresholds as they are gave these false-alarm rates in December 2026 (allowed 1.000 / 0.143 / 0.033): 2017 profile model: 0.939 / 0.131 / 0.022; 2017 profile-free model: 1.042 / 0.232 / 0.061.

## Ceiling: collisions that visibly change traffic (window: 5 min before to 30 min after)

Signs: speed <= 0.8 x usual; occupancy >= 1.5 x usual and 0.03 above; flow <= 0.7 x usual. 'Other weeks' = same place and clock, 7 days earlier or later.

| where | sign | collisions with the sign (interval) | other weeks | sign started in the window | other weeks |
|---|---|---|---|---|---|
| nearest | speed | 47.8% (43.1% to 52.1%) | 22.9% | 25.8% | 9.7% |
| nearest | occupancy | 42.8% (37.6% to 47.9%) | 22.8% | 27.1% | 12.4% |
| nearest | flow | 29.9% (26.8% to 33.5%) | 9.5% | 26.3% | 6.8% |
| nearest | any | 62.3% (58.1% to 66.0%) | 34.9% | 34.9% | 16.8% |
| nearest or neighbours | speed | 62.3% (57.4% to 66.3%) | 34.6% | 42.8% | 19.5% |
| nearest or neighbours | occupancy | 60.4% (54.7% to 65.8%) | 36.5% | 46.9% | 25.0% |
| nearest or neighbours | flow | 36.7% (33.6% to 40.9%) | 15.6% | 32.0% | 11.8% |
| nearest or neighbours | any | 75.0% (71.4% to 78.0%) | 51.5% | 52.6% | 32.5% |

Any sign at the nearest station, by group (other weeks): rush 66.9% (42.8%); other 58.1% (27.6%); day 64.0% (37.4%); night 60.4% (32.1%).

## New model by time of day (no skill, other weeks, in brackets)

Collisions: rush hour 543, other hours 599, day 602, night 540.

| group | 1 per day | 1 per week | 1 per month |
|---|---|---|---|
| rush | 43.8% (39.5% to 48.1%) [20.0%] | 32.2% (27.9% to 36.5%) [4.7%] | 20.1% (15.5% to 24.7%) [1.8%] |
| other | 36.6% (32.2% to 41.0%) [12.0%] | 25.4% (21.6% to 29.3%) [2.0%] | 14.7% (11.9% to 17.9%) [0.4%] |
| day | 42.2% (37.8% to 46.4%) [17.1%] | 28.6% (24.7% to 32.5%) [3.7%] | 17.8% (14.6% to 21.1%) [0.9%] |
| night | 37.6% (31.1% to 43.5%) [14.5%] | 28.7% (24.1% to 33.6%) [2.7%] | 16.7% (12.5% to 21.4%) [1.2%] |

## By district (district of the nearest station)

| district | collisions in range | 1 per day: share [other weeks] at rate | 1 per week | 1 per month | 2017 profile model (re-set), 1 per week |
|---|---|---|---|---|---|
| 4 | 705 | 38.2% [13.6%] at 1.061 | 27.5% [2.3%] at 0.187 | 18.0% [0.7%] at 0.036 | 19.4% at 0.210 |
| 7 | 254 | 41.7% [21.9%] at 2.734 | 30.7% [5.1%] at 0.451 | 15.4% [2.1%] at 0.116 | 16.1% at 0.353 |
| 12 | 183 | 44.8% [16.7%] at 1.507 | 30.1% [5.1%] at 0.268 | 16.9% [0.7%] at 0.048 | 18.0% at 0.147 |

## Validation against test (new model)

| level | validation 22-30 Nov: share at rate | test 1-14 Dec: share at rate |
|---|---|---|
| 1 per day | 34.1% at 0.817 | 40.0% at 1.368 |
| 1 per week | 25.9% at 0.138 | 28.6% at 0.238 |
| 1 per month | 16.5% at 0.033 | 17.3% at 0.049 |

## How to read this

- **The new model is better than the 2017 model and than the classic rules, at every level, on days it never
  saw**: about +6 / +10 / +5.5 points over the 2017 profile model at equal thresholds-setting, intervals above 0.
- **It is still not a collision alarm.** At one false alarm per station per week it finds about 29% of recorded
  collisions, and 95% of its alarms match no recorded collision. 62% of collisions show any visible sign in
  speed, occupancy or flow at the nearest station within 30 minutes, but the same places show such a sign on 35%
  of other weeks; a sign that *starts* in the window: 35% against 17%. Occupancy and flow raise the ceiling over
  speed alone (48%), yet most recorded collisions still leave no clear mark at 5-minute resolution.
- **The thresholds did not hold**: set on 22-30 Nov (with the Thanksgiving break), they gave 1.4 to 2.2 times the
  allowed false-alarm rate in December for every detector, the new model included (1.37 / 0.238 / 0.049 against
  1.000 / 0.143 / 0.033). This is why the rule's S3 fails at the weekly level. Comparisons between detectors
  are still fair (same days, same way of setting thresholds, similar rates obtained), but the shares in the
  table belong to the rates obtained, not to the round targets.

## What validation supported, and what was not tested (round one)

Validation 22-30 Nov, districts 4, 7, 12, 522 collisions in range (`validation.md`):

| detector | 1 per day | 1 per week | 1 per month |
|---|---|---|---|
| new, all inputs (frozen as the model) | 34.1% | 25.9% | 16.5% |
| new, without lanes (frozen as the live variant) | 36.0% | 24.5% | 15.9% |
| 2017 profile model, thresholds re-set | 32.6% | 17.4% | 10.0% |
| 2017 profile-free model, thresholds re-set | 33.7% | 18.6% | 10.0% |
| R1 / R2 / California | 28.9 / 23.2 / 24.9% | 14.8 / 11.1 / 9.8% | 6.3 / 7.1 / 5.7% |

- **Kept**: occupancy and flow, the usual profile and deviations from it, three neighbours each way with
  distances, the California quantities as inputs (all inside the frozen model; their separate contributions were
  not measured in round one).
- **Did not help**: differences between lanes (+1.4 points at the weekly level on validation, within noise; on
  the sealed test -0.1 points, interval -1.6 to +1.3). The California algorithm as a detector on its own is no
  better than the plain rules.
- **Not tested in round one** (the owner asked for the sealed result first): label windows, class weights, hard
  negatives, onset repair, persistence k of n, score transforms, station-character inputs, the model without the
  profile (its run failed for lack of memory), the sequence model. See round two (`plan.md`, `results2.md` if it
  exists).

## Limits

- **Districts 4, 7, 12 only** (Bay Area, Los Angeles, Orange County). The other six were downloaded but their
  inputs were not built when the freeze was ordered.
- **Only 46% of the collisions near a mainline station are "in range"** (1,142 of 2,478): for the rest no station
  within 800 m was measuring (% observed under 50); the detector says nothing about them.
- **Incomplete crash file**: November holds about 82% of a usual month and 1-16 December about 75% (owner's
  figures), so some "false alarms" are real crashes not yet reported, besides stalls, debris and road works that
  are never in the file. False-alarm rates are upper bounds; "alarms that detect a recorded collision" is a
  lower bound.
- **Crash times are officer-reported** (they pile up on multiples of 5 minutes); the window starts 5 minutes
  before the recorded time; delays are as measured.
- "No skill, other weeks" on a 14-day test can only move a collision by 7 days.
- The live variant has no scores for the two hours before 1 Dec 00:00, so a few of its first alarms of 1 Dec may
  be counted that a running detector would not raise (6 steps of 4,032).
- The neighbour table was rebuilt when other districts were added: a few border stations got a neighbour on the
  test days that they did not have in training.
- The 2017 profile model was given a three-week rolling profile here, not its four-month 2017 profile.
- Train profile days use traffic (not crashes) of 22-28 Nov.

## Observed, and assumed

Observed: file layout (52 fields; % observed = share of lanes flagged observed; total flow = sum of lane flows);
about 45% of the mainline station-steps of District 4 are imputed (% observed under 50); 1 Nov has 288 steps (no repeated hour in the
file); route read for 54% of crashes with coordinates and a direction for 91% of those; the 2017 thresholds of
the profile model still give about the allowed false-alarm rate nine years later.
Assumed, not checked: time stamps are local wall clock and mark the start of the interval; travel goes to larger
postmile for N and E; the California reference values (0.08, 0.5, 0.16); missing crash reports are missing at
random with respect to detection.

## Differences from the plan

1. Round one was frozen early on the owner's order: only `ALL` and `noD` were compared, on three districts.
2. The transfer check finished after the sealed test was opened (its numbers are November only).
3. Curves in the figure use 60 thresholds and one step (k = 1).
4. `fastpred.py` replaces scikit-learn's predict (same trees; largest difference on a sample: 0.0).
5. Memory-mapped reads were replaced by plain reads (`c26.rd`) after they proved about 100 times slower.

## Commands

```
cd ../2026-crash-reports
python 00_parse.py                 # archive files -> work/day/*.npz
python 01_build.py && python 02_profile.py && python 02b_station_stats.py
python 03_transfer.py 4 7 12       # transfer.md
python 04_cache.py                 # model inputs for train and validation
python 05_fit.py --baselines --dists=4,7,12 && python 05_fit.py --dists=4,7,12 ALL noD   # validation.md
python 07_freeze.py ALL noD        # frozen.json
python 08_test.py                  # opens the sealed test once; results.json, results.md, figure.png
python 09_report.py                # rebuilds results.md and figure.png from results.json
while true; do python score_live.py --update; sleep 240; done    # live alarms -> alarms.jsonl
```

