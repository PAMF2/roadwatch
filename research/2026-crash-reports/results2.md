# Round two: sealed test, 1-14 December 2026, six districts whose December had not been scored

> Wording corrected after the independent audit (`audit/audit.md`, section 4). The numbers are unchanged. What was new to the model: the December of these six districts. Their November was in the fit and in the thresholds. The same fourteen days had been opened once for districts 4, 7, 12, and the threshold days and the choice of no lanes came after that result.

Opened **once** (2026-12-30T20:53:47Z; one opening mark, no version history) with the model and thresholds of `frozen2.json` (frozen 2026-12-30 20:52 UTC). Districts: **3, 5, 6, 8, 10, 11** (4800 mainline stations, about 2943 measuring per day). Collisions near a mainline station: 1275; **in range** (a near station was measuring): **839**. Definitions and the rule: `plan.md`. The tables are written by `08_test.py` / `09_report.py`; the plain answer, the choice table and the limits come from hand-written notes (`results2_notes.md`). 15% of the crash rows of 1-14 Dec (1,485 of 9,798) have no usable coordinates and are outside every count (audit).

## Verdict under the rule fixed in advance (plan section 10)

**Better at some levels** (S1-S4 hold at: 1 per week, 1 per month). S3 is pooled over the six districts: districts 8 and 11 are at 2.2 to 2.5 times the allowed rate at the weekly and monthly levels (audit; see the district table).

| level | S1 beats every classic rule | S2 beats both 2017 models (thresholds re-set) | S3 false-alarm rate <= 1.5 x target | S4 at least twice no-skill | all |
|---|---|---|---|---|---|
| 1 per day | no | no | yes (0.721 vs 1.000) | yes (33.8% vs 12.7%, on the 790 collisions with a valid other-week move; 33.6% on all 839) | **no** |
| 1 per week | yes | yes | yes (0.126 vs 0.143) | yes (26.3% vs 3.3%) | **yes** |
| 1 per month | yes | yes | yes (0.030 vs 0.033) | yes (18.0% vs 0.8%, on the 790 collisions with a valid other-week move; 17.5% on all 839) | **yes** |

Usable collision alarm at the weekly level (at least half of the collisions that visibly change traffic are detected): **no** (44.0%, interval 38.9% to 48.8%).

## Main table: share of collisions detected from 5 minutes before to 30 minutes after the recorded time, among the 839 collisions in range of 1275 near a station

Intervals: wider of two bootstraps (resampling days; resampling stations), 2000 resamples.

| detector | 1 false alarm per station per **day** | per **week** | per **month** |
|---|---|---|---|
| **Round-two model (noD)** | **33.6%** (30.0% to 37.0%) at 0.721/day | **26.3%** (23.2% to 29.6%) at 0.126/day | **17.5%** (14.7% to 20.5%) at 0.030/day |
| 2017 profile model, thresholds re-set on 22-25, 30 Nov 2026 | 33.7% (30.2% to 37.3%) at 0.943/day | 19.9% (16.6% to 23.0%) at 0.139/day | 12.0% (9.5% to 14.6%) at 0.026/day |
| 2017 profile-free model, thresholds re-set on 22-25, 30 Nov 2026 | 31.7% (28.3% to 35.1%) at 0.793/day | 20.4% (17.0% to 23.9%) at 0.157/day | 12.5% (9.8% to 15.5%) at 0.033/day |
| Classic rule R1 (speed under usual) | 30.5% (26.9% to 33.9%) at 1.392/day | 18.6% (15.5% to 21.7%) at 0.150/day | 9.1% (6.9% to 11.3%) at 0.038/day |
| Classic rule R2 (10-min fall, downstream not falling) | 30.5% (27.2% to 33.9%) at 1.182/day | 14.7% (12.2% to 17.3%) at 0.169/day | 7.3% (5.4% to 9.3%) at 0.042/day |
| California algorithm (occupancy up/down) | 26.9% (23.7% to 30.3%) at 1.026/day | 16.7% (13.8% to 19.6%) at 0.140/day | 8.7% (6.5% to 11.0%) at 0.035/day |
| 2017 profile model, 2017 thresholds as they are | 31.5% (27.9% to 35.0%) at 0.597/day | 17.2% (13.7% to 20.5%) at 0.087/day | 10.1% (7.5% to 13.0%) at 0.018/day |
| 2017 profile-free model, 2017 thresholds as they are | 31.9% (28.7% to 35.3%) at 0.669/day | 19.2% (16.0% to 22.6%) at 0.129/day | 13.1% (10.3% to 15.9%) at 0.033/day |
| No skill: the new model's alarms on other weeks (same place and clock) | 12.7% | 3.3% | 0.8% |
| No skill: same number of alarms at random times | 6.8% | 1.7% | 0.5% |
| No skill (added by the audit, `audit/audit.md`): same alarms 45 minutes before the recorded time | 15.9% | 6.0% | 1.4% |
| New model, false alarms per station per day obtained (interval by day) / allowed | 0.721 (0.559 to 0.903) / 1.000 | 0.126 (0.092 to 0.171) / 0.143 | 0.030 (0.023 to 0.039) / 0.033 |
| New model, median delay after the recorded time, min (a value counts as known 5 minutes after its stamp; delay of the feed not included; recorded times are often rounded to 5 minutes) | 8 | 10 | 11 |
| New model, alarms that detect a recorded collision | 388 of 34432 (1.1%) | 323 of 6992 (4.6%) | 214 of 1905 (11.2%) |
| New model, strict rate (every non-detecting alarm per measuring station-day) | 0.826 | 0.162 | 0.041 |
| New model, share of the visibly changed collisions detected | 49.2% (44.1% to 55.9%) | 44.0% (38.9% to 48.8%) | 30.6% (25.9% to 35.8%) |
| First version on June 2017 (325 Bay Area sensors), for reference | 41.3% | 23.4% | 15.3% |

## New model minus each comparator (paired over collisions; interval = wider of day and station bootstrap)

| comparator | 1 per day | 1 per week | 1 per month |
|---|---|---|---|
| Classic rule R1 (speed under usual) | +3.1 (0.0% to 6.2%) | +7.7 (4.7% to 10.6%) | +8.5 (5.8% to 11.0%) |
| Classic rule R2 (10-min fall, downstream not falling) | +3.1 (-0.8% to 6.8%) | +11.7 (8.5% to 14.8%) | +10.3 (7.5% to 12.8%) |
| California algorithm (occupancy up/down) | +6.7 (2.8% to 10.4%) | +9.7 (6.5% to 12.5%) | +8.8 (6.3% to 11.5%) |
| 2017 profile model, thresholds re-set on 22-25, 30 Nov 2026 | -0.1 (-3.5% to 3.2%) | +6.4 (3.7% to 9.2%) | +5.5 (3.0% to 8.1%) |
| 2017 profile-free model, thresholds re-set on 22-25, 30 Nov 2026 | +1.9 (-1.7% to 5.3%) | +6.0 (3.3% to 8.7%) | +5.0 (2.5% to 7.5%) |
| 2017 profile model, 2017 thresholds as they are | +2.1 (-1.8% to 5.5%) | +9.2 (6.5% to 11.9%) | +7.4 (4.8% to 10.0%) |
| 2017 profile-free model, 2017 thresholds as they are | +1.7 (-2.2% to 5.3%) | +7.2 (4.5% to 10.0%) | +4.4 (1.8% to 7.1%) |

## Read from the test curves at exactly the allowed rate (not frozen operating points)

The frozen thresholds do not give exactly the allowed rates, so the table above compares detectors at slightly different rates. Here each detector's own test curve (one step over the threshold) is read at exactly 1 per day / week / month. This uses the test days to place the threshold, so it is a description, not a result under the rule.

| detector | 1 per day | 1 per week | 1 per month |
|---|---|---|---|
| **Round-two model (noD)** | 31.7% | 26.8% | 18.4% |
| 2017 profile model, thresholds re-set on 22-25, 30 Nov 2026 | 33.8% | 19.9% | 13.1% |
| 2017 profile-free model, thresholds re-set on 22-25, 30 Nov 2026 | 31.9% | 19.8% | 13.1% |
| Classic rule R1 (speed under usual) | 28.7% | 18.5% | 9.6% |
| Classic rule R2 (10-min fall, downstream not falling) | 28.9% | 13.3% | 6.0% |
| California algorithm (occupancy up/down) | 26.9% | 16.9% | 5.3% |

The 2017 thresholds as they are gave these false-alarm rates in December 2026 (allowed 1.000 / 0.143 / 0.033): 2017 profile model: 0.597 / 0.087 / 0.018; 2017 profile-free model: 0.669 / 0.129 / 0.033.

## Ceiling: collisions that visibly change traffic (window: 5 min before to 30 min after)

Signs: speed <= 0.8 x usual; occupancy >= 1.5 x usual and 0.03 above; flow <= 0.7 x usual. 'Other weeks' = same place and clock, 7 days earlier or later.

| where | sign | collisions with the sign (interval) | other weeks | sign started in the window | other weeks |
|---|---|---|---|---|---|
| nearest | speed | 44.5% (40.1% to 48.7%) | 19.0% | 27.5% | 10.6% |
| nearest | occupancy | 38.3% (33.7% to 43.0%) | 17.1% | 26.1% | 11.7% |
| nearest | flow | 29.3% (24.0% to 35.8%) | 8.7% | 26.5% | 6.5% |
| nearest | any | 54.9% (49.8% to 59.2%) | 28.6% | 35.0% | 17.6% |
| nearest or neighbours | speed | 53.9% (48.1% to 59.2%) | 27.1% | 37.2% | 17.0% |
| nearest or neighbours | occupancy | 50.9% (45.4% to 56.3%) | 26.2% | 39.8% | 19.1% |
| nearest or neighbours | flow | 40.4% (35.3% to 46.7%) | 15.8% | 36.8% | 12.2% |
| nearest or neighbours | any | 67.9% (62.5% to 72.3%) | 42.0% | 49.0% | 28.8% |

Any sign at the nearest station, by group (other weeks): rush 61.6% (40.6%); other 48.6% (16.8%); day 56.1% (30.8%); night 53.7% (26.2%).

## New model by time of day (no skill, other weeks, in brackets)

Collisions: rush hour 411, other hours 428, day 446, night 393.

| group | 1 per day | 1 per week | 1 per month |
|---|---|---|---|
| rush | 40.6% (34.2% to 46.8%) [21.4%] | 32.1% (27.4% to 36.8%) [4.8%] | 20.4% (16.1% to 24.6%) [1.0%] |
| other | 26.9% (22.3% to 31.3%) [4.0%] | 20.8% (16.6% to 25.2%) [1.8%] | 14.7% (10.4% to 18.8%) [0.5%] |
| day | 35.2% (30.7% to 39.5%) [13.9%] | 28.3% (24.1% to 32.5%) [3.8%] | 17.9% (14.3% to 21.8%) [1.2%] |
| night | 31.8% (26.9% to 36.6%) [11.3%] | 24.2% (19.4% to 28.7%) [2.7%] | 17.0% (12.8% to 21.7%) [0.3%] |

## By district (district of the nearest station)

| district | collisions in range | 1 per day: share [other weeks] at rate | 1 per week | 1 per month | 2017 profile model (re-set), 1 per week |
|---|---|---|---|---|---|
| 3 | 210 | 31.4% [17.9%] at 0.625 | 30.5% [5.8%] at 0.117 | 20.5% [0.5%] at 0.032 | 30.5% at 0.146 |
| 5 | 79 | 25.3% [6.3%] at 0.263 | 24.1% [1.3%] at 0.045 | 20.3% [1.3%] at 0.013 | 25.3% at 0.076 |
| 6 | 108 | 31.5% [11.2%] at 0.452 | 15.7% [0.9%] at 0.050 | 7.4% [0.9%] at 0.012 | 8.3% at 0.102 |
| 8 | 168 | 33.3% [9.5%] at 1.917 | 26.8% [3.2%] at 0.351 | 11.9% [1.6%] at 0.079 | 13.1% at 0.239 |
| 10 | 118 | 42.4% [14.4%] at 0.543 | 31.4% [2.5%] at 0.057 | 23.7% [0.0%] at 0.008 | 24.6% at 0.149 |
| 11 | 156 | 35.9% [11.1%] at 1.257 | 25.0% [3.3%] at 0.314 | 20.5% [0.7%] at 0.077 | 14.7% at 0.153 |

## Validation against test (new model)

| level | validation 22-25 and 30 Nov: share at rate | test 1-14 Dec: share at rate |
|---|---|---|
| 1 per day | 34.4% at 0.747 | 33.6% at 0.721 |
| 1 per week | 25.5% at 0.134 | 26.3% at 0.126 |
| 1 per month | 17.0% at 0.032 | 17.5% at 0.030 |

## High-precision ("confirmed") level: alarm events on the six test districts

An event = confirmed alarms on the same route and direction within 2 miles and 15 minutes. Strict: a recorded freeway collision within 800 m, alarm from 5 min before to 30 min after its recorded time. Wide: any recorded crash within 3 km, alarm from 30 min before to 60 min after. Thresholds and rules were set on 22-25 and 30 Nov (`hp_validation.md`). Intervals: wider of exact binomial and bootstrap over days.

| target (validation) | setting | events (per day) | strict precision (interval) | wide precision (interval) | share of in-range collisions found (interval) | median delay, min |
|---|---|---|---|---|---|---|
| 90% | with confirmation rules: **not reached on validation, nothing frozen** | | | | | |
| 90% | score only: **not reached on validation, nothing frozen** | | | | | |
| 80% | with confirmation rules: **not reached on validation, nothing frozen** | | | | | |
| 80% | score only: **not reached on validation, nothing frozen** | | | | | |
| 70% | with confirmation rules: **not reached on validation, nothing frozen** | | | | | |
| 70% | score only: **not reached on validation, nothing frozen** | | | | | |
| 50% (validation 50%, 32 events) | with confirmation rules: score >= 3.78, k=1, rules v=0.6, s=0.05 | 51 (3.6) | **27%** (16% to 42%) | 45% (28% to 63%) | 1.8% (0.9% to 2.9%) | 11 |
| 50% | score only: **not reached on validation, nothing frozen** | | | | | |

Score only, one step, over thresholds (the curve of the figure's right panel):

| threshold | events per day | strict precision | wide precision | share of collisions found |
|---|---|---|---|---|
| 0.60 | 270.8 | 5% | 21% | 26.3% |
| 1.09 | 140.4 | 9% | 26% | 23.2% |
| 1.59 | 77.6 | 13% | 31% | 18.2% |
| 2.14 | 43.6 | 19% | 35% | 14.2% |
| 2.69 | 25.1 | 23% | 41% | 9.8% |
| 3.20 | 13.9 | 28% | 46% | 6.8% |
| 3.66 | 7.9 | 30% | 45% | 4.2% |
| 4.00 | 4.6 | 38% | 54% | 3.2% |
| 4.25 | 2.6 | 42% | 50% | 1.9% |
| 4.48 | 1.4 | 58% | 68% | 1.4% |

## All nine districts together (partly seen: districts 4, 7, 12 were opened in round one), 1980 collisions in range

| detector | 1 per day | 1 per week | 1 per month |
|---|---|---|---|
| **Round-two model (noD)** | 36.0% (33.6% to 38.2%) at 1.038/day | 29.3% (27.3% to 31.6%) at 0.189/day | 19.6% (17.7% to 21.5%) at 0.045/day |
| Classic rule R1 (speed under usual) | 30.7% (28.4% to 33.1%) at 1.420/day | 18.3% (15.8% to 20.5%) at 0.189/day | 8.1% (6.3% to 9.8%) at 0.051/day |
| Classic rule R2 (10-min fall, downstream not falling) | 27.5% (25.3% to 29.7%) at 1.077/day | 11.9% (10.4% to 13.5%) at 0.147/day | 5.2% (4.1% to 6.3%) at 0.035/day |
| California algorithm (occupancy up/down) | 28.3% (26.2% to 30.5%) at 1.088/day | 14.8% (12.9% to 16.9%) at 0.147/day | 7.8% (6.4% to 9.3%) at 0.038/day |
| 2017 profile model, thresholds re-set on 22-25, 30 Nov 2026 | 34.2% (31.9% to 36.4%) at 1.072/day | 19.1% (17.2% to 21.2%) at 0.168/day | 11.2% (9.7% to 13.0%) at 0.033/day |
| 2017 profile-free model, thresholds re-set on 22-25, 30 Nov 2026 | 33.9% (31.6% to 36.1%) at 0.936/day | 21.8% (19.2% to 24.7%) at 0.205/day | 13.1% (11.0% to 15.7%) at 0.051/day |


## High-precision level: the plain answer

- **90%, 80% and 70% precision were not reached**: on the five validation days no setting, with or without
  confirmation rules, had that precision with at least 15 events, so nothing was frozen for them.
- **50% was reached on validation only with rules** (very high score, speed at most 0.6 of usual, and the
  occupancy signature against a neighbour): 16 true of 32 events. **It did not hold on the six test districts:
  27% strict precision (interval 16% to 42%), 45% by the wide count (28% to 63%), 51 events in 14 days (3.6 a
  day over six districts), 1.8% of collisions found.**
- Score alone, on the six test districts: precision rises with the threshold but slowly: about 28% strict / 46%
  wide at 14 events a day (6.8% of collisions found), about 40% / 50% at 3-5 events a day (2-3% found), near
  58% / 68% only at about 1.4 events a day (1.4% found, a handful of events).
- **What the label allows** (assumed: the completeness figure is the owner's, not measured here): with a crash file 75-80% complete, a perfect collision detector would show about
  75-80% strict precision; 90% cannot be shown with this label. The measured 27-58% is far below that ceiling,
  so the shortfall is not explained by the missing reports alone: most high-score events are slowdowns with no
  recorded collision within 800 m and 30 minutes.
- A "confirmed" tier at 90% precision is therefore **not available**. The frozen key `high_precision` holds one
  setting (`p50`); the live tier it gives should be shown as "strong signal, about 1 in 4 to 1 in 2 matches a
  recorded crash", not as "confirmed".

## Round two: what was chosen and why

Fit on 1-21 Nov, nine districts; validation 22-25 and 30 Nov (Thanksgiving break left out), 717 collisions in
range (`validation2.md`). Share detected at the validation thresholds for 1 false alarm per station per day /
week / month:

| candidate | day | week | month |
|---|---|---|---|
| booster without lanes (`noD`) **chosen: largest at the weekly level** | 34.4% | 25.5% | 17.0% |
| the same with persistence k of n | validation chose one step: no change | | |
| score + 1 x its rise over 30 min | 39.1% | 24.4% | 16.3% |
| sequence model (1-D convolution, 60 min) | 33.6% | 22.7% | 13.8% |
| booster + sequence model | 32.8% | 24.8% | 17.6% |
| 2017 profile model / profile-free model, thresholds set the same way | 31.7 / 32.6% | 17.0 / 19.3% | 8.5 / 10.5% |
| R1 / R2 / California | 27.3 / 22.6 / 24.1% | 12.7 / 10.9 / 9.9% | 5.4 / 5.2 / 5.3% |

- **Dropped on validation**: persistence rules (no gain), the "rise" score (better at the daily level only),
  the sequence model (below the booster at every level; averaging it with the booster gives no gain at the
  weekly level). Lanes were not dropped on validation: on round-one validation they were ahead (25.9% against 24.5% at the weekly level); they were dropped after the round-one test (-0.1 point) and because the live feed has no lane values.
- **Not run** (the shared machine was at 100% CPU with about 1 GB of free memory; fits failed for lack of memory
  and the run budget ended): station-character inputs (group G), the label windows, weights, hard negatives,
  onset repair, the second-stage model on neighbours' scores. Entries of `validation2.json` written after the
  choice (if any) were not used.
- The chosen model is the round-one live design fitted on nine districts, so no separate reference row exists.

## Limits specific to round two

- The test set is other districts on the same fourteen days, not later days. It does not test new places: the
  six districts' November was in the fit and in the thresholds; only their December had not been scored. The
  same fourteen days had been opened once for districts 4, 7, 12, and the threshold days (non-holiday days)
  and the choice of no lanes came after that result.
- The high-precision settings were picked on five validation days from tens of events; their validation
  precision is optimistic by construction. Read the test column.
- An "event" that matches no recorded collision may be a real crash not yet in the file (about 20-25% are
  missing: the owner's figure, assumed, not measured here), a stall, debris or road works. Strict precision is therefore a lower bound on "something really
  happened", and about 75-80% is the most it could reach for a perfect collision detector (assumed, from the owner's completeness figure).
- Late December (15-28 Dec) is downloaded but only partly parsed (the parser stopped for lack of memory). To
  finish: `python 00_parse.py && python 01_build.py && python 02_profile.py` (improves the live profiles only).

## Commands (round two)

```
python 04_cache.py && python 02b_station_stats.py
python 05_fit.py --r2 --baselines && python 05_fit.py --r2 noD SEQ pers:noD rise:noD:1 avg:noD:1   # validation2.md
python 07_freeze.py --r2 noD && python 15_hp.py        # frozen2.json, hp_validation.md, key copied into frozen.json
python 08_test.py --r2                                 # opens the six test districts once; results2.md, figure2.png
python score_live.py --loop                            # live alarms, with the "confirmed_pXX" tiers
```

