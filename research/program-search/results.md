# Search over detector programs: results

**In short** (written after the sealed score, 2026-12-30 21:40 UTC). A loop of 22 candidate programs (7 seeds,
15 changes or recombinations) under one fixed evaluator did **not** find a detector better than the boosting
baseline recipe. On the search split the best candidate was 0.7 point above the boosting seed (26.75 against
26.09), inside the noise. On the sealed days (1-14 Dec, district 04, 705 collisions, thresholds from
validation) the frozen candidate `c_013` detected 36.9 / 25.4 / 15.6% of collisions at the day / week / month
levels against 33.3 / 27.8 / 18.2% for the boosting seed: mean 25.96 against 26.43. Paired differences:
day +3.5 (0.0 to +6.9), week -2.4 (-5.2 to +0.4), month -2.6 (-4.6 to -0.5): not shown to be better at the day
and week levels, **worse at the month level**. Both boosters are far above the classic rules at the week and
month levels (R1 19.3 / 9.9%) and far above the no-skill lines. Every detector exceeded its false-alarm target
in December (frozen candidate 1.29, 1.45 and 1.15 times the target). At equal false-alarm rate on the sealed days (curves of `figure.png`) the boosting
seed lies above the frozen candidate over the whole range; the frozen candidate's +3.5 at the day level comes
from where the two validation thresholds landed, not from a better curve. High-precision report (section 4):
90% and 80% precision were not reachable on validation; the 70% setting gave 77% precision on the sealed days
with 4.4 events per day and 7% of collisions found; the 50% setting gave 61%, 10.9 events per day, 13% found.


Every number below is read from files written by `evaluate.py` (measures: the base's `ev26.Ev`, district 04).
Share = share of in-range collisions with an alarm starting at a near station from 5 min before to 30 min
after the recorded time. Levels = thresholds allowing 1 false alarm per station per day, week, month.

## 1. The search

22 candidates were scored on the search split (fit 1-14 Nov, scored 15-21 Nov, 405 collisions). Objective = mean share over the three levels. Boosting seed: 26.09.

| # | candidate | parent | objective | best so far | day / week / month | time (s) | change |
|---|---|---|---|---|---|---|---|
| 1 | c_000 | seed | 18.27 | 18.27 | 33.6 / 14.6 / 6.7 | 0.2 | Seed: classic rule R1 = 1 - speed / usual speed. |
| 2 | c_001 | seed | 18.19 | 18.27 | 34.6 / 14.6 / 5.4 | 0.2 | Seed: classic rule R2 = fall of speed over 10 minutes, kept when the downstream station fell less than half as much. |
| 3 | c_004 | seed | 20.82 | 20.82 | 35.6 / 17.8 / 9.1 | 1.0 | Seed, idea A (no labels): new slowdown against usual (not there 15-40 min ago) times downstream still near usual, small bonus when upstream slows. |
| 4 | c_005 | seed | 26.25 | 26.25 | 38.3 / 24.2 / 16.3 | 269.4 | Seed, idea B: compact booster, about 70 whole-array inputs (level, change, profile, lanes, neighbours, California quantities, slowdown age), positives kept only where something is visible, 8% negatives, 300 rounds. |
| 5 | c_006 | seed | 16.46 | 26.25 | 29.6 / 13.8 / 5.9 | 12.7 | Seed, idea C (no labels): R1 ranked per station against its own 14 days before, plus the pooled rank. |
| 6 | c_002 | seed | 17.86 | 26.25 | 32.4 / 15.1 / 6.2 | 0.3 | Seed: California algorithm, basic form (occupancy difference to the downstream station, relative difference, fall of downstream occupancy). |
| 7 | c_003 | seed | 26.09 | 26.25 | 38.0 / 23.2 / 17.0 | 403.6 | Seed: gradient boosting with the baseline's 253 inputs (f26.build, groups A-F) and settings (200 rounds, 31 leaves, 4% negatives, window -5..+30). |
| 8 | c_007 | c_005 | 25.02 | 26.25 | 35.8 / 23.9 / 15.3 | 232.1 | No label cleaning: every step of the base's window is positive, visible or not. |
| 9 | c_016 | c_005 | 25.02 | 26.25 | 38.3 / 21.7 / 15.1 | 73.5 | Gate: fit and score only steps where something is visible (visible_v1); 30% of the visible negatives. |
| 10 | c_014 | c_004 | 20.33 | 26.25 | 34.6 / 17.0 / 9.4 | 10.8 | Recombination c_004 x c_006: the neighbour-signature rule ranked per station against its own 14 days, added to the pooled rank. |
| 11 | c_010 | c_005 | 24.44 | 26.25 | 37.3 / 21.5 / 14.6 | 233.7 | Label window: positive only from -5 to +15 minutes of the recorded time (later steps left out). |
| 12 | c_008 | c_005 | 26.50 | 26.50 | 38.8 / 24.4 / 16.3 | 229.4 | Alarm logic, novelty: the score minus half of its own highest value 30-90 minutes ago (above a quiet level). |
| 13 | c_012 | c_003 | 25.84 | 26.50 | 39.0 / 23.9 / 14.6 | 388.8 | Recombination c_003 x c_005: the baseline's 253 inputs with cleaned labels and 8% negatives. |
| 14 | c_015 | c_005 | 24.12 | 26.50 | 36.5 / 22.5 / 13.3 | 198.2 | Labels, onset only: for each crash and station only the first 3 visible steps of the window stay positive. |
| 15 | c_013 | c_005 | 26.58 | 26.58 | 38.5 / 25.4 / 15.8 | 316.1 | Inputs: 30 more on top of feats_v1 (raw lags of speed and occupancy, time since free flow, 2-hour low and high, flow per occupancy, downstream starvation, earlier falls at the neighbours, usual spread, detector length). |
| 16 | c_017 | c_005 | 26.75 | 26.75 | 38.5 / 25.4 / 16.3 | 291.2 | Inputs, the station's own recent days: share of the last 7 days slow (under 0.85 and 0.7 of usual) at the same clock time, speed ratio yesterday and a week ago at that time. |
| 17 | c_019 | c_005 | 26.01 | 26.75 | 38.0 / 23.7 / 16.3 | 275.7 | Weights: each positive step counts 3 times. |
| 18 | c_030 | c_005 | 25.10 | 26.75 | 37.8 / 22.2 / 15.3 | 302.7 | Inputs, the station's character from its own traffic of the 14 days before: share of time slow, flow per lane, 95th percentile of occupancy, 85th percentile of speed, share measuring. |
| 19 | c_028 | c_005 | 25.68 | 26.75 | 39.0 / 22.7 / 15.3 | 308.9 | Inputs, the whole district now: share of stations under 0.85 and 0.7 of usual, median ratio, their change over 30 minutes, own ratio minus district median. |
| 20 | c_027 | c_016 | 25.60 | 26.75 | 37.3 / 24.4 / 15.1 | 269.4 | Hard negatives in two stages on gated steps (looser gate): a first booster scores every gated negative of the fit days; the hardest 15% plus a random 15% train a second; score = mean of both. |
| 21 | c_021 | c_005 | 25.60 | 26.75 | 37.8 / 23.0 / 16.1 | 334.7 | Alarm logic, neighbour confirmation: a quarter of the higher first neighbour's score (this or the previous step) is added to the station's own score. |
| 22 | c_032 | c_017 | 25.43 | 26.75 | 38.5 / 23.0 / 14.8 | 431.8 | Recombination c_017 x c_030 x c_028: recurrence, station character and district state together, 12% negatives. |

Best objective against candidate number (each new record): #1 c_000 18.27; #3 c_004 20.82; #4 c_005 26.25; #12 c_008 26.50; #15 c_013 26.58; #16 c_017 26.75.

Checks of the evaluator (not candidates, not in the journal): random scores gave 1.56; two candidates that read the future (`x_peek`: speed of the next 10 minutes; `x_peek2`: statistics of the whole view) were both flagged as leaks and scored 0 (unchecked they would have scored 16.4 and 14.2).

## 2. Validation (fit 1-21 Nov, scored 22-30 Nov), once per model

| model | search objective | validation objective | day | week | month |
|---|---|---|---|---|---|
| c_017 (top 3) | 26.75 | 21.32 | 30.0% (22.7% to 38.8%) | 19.8% (14.7% to 25.1%) | 14.2% (9.6% to 19.0%) |
| EVOLVE frozen (c_013) **(frozen)** | 26.58 | 21.86 | 31.6% (24.8% to 39.1%) | 19.0% (14.0% to 24.5%) | 15.0% (10.3% to 19.8%) |
| c_008 (top 3) | 26.50 | 22.13 | 32.0% (22.8% to 42.6%) | 20.2% (15.2% to 25.5%) | 14.2% (9.8% to 18.8%) |
| boosting seed (baseline's inputs) | 26.09 | 21.19 | 28.7% (23.0% to 35.9%) | 20.2% (14.9% to 25.8%) | 14.6% (9.8% to 19.5%) |
| rule R1 (1 - speed / usual) | 18.27 | 14.98 | 26.7% (19.1% to 35.3%) | 13.8% (9.3% to 19.4%) | 4.5% (1.9% to 7.7%) |
| rule R2 (10-minute fall, downstream quiet) | 18.19 | 14.98 | 23.9% (18.5% to 31.0%) | 13.0% (8.7% to 17.6%) | 8.1% (4.6% to 12.1%) |
| California algorithm | 17.86 | 11.61 | 18.6% (11.7% to 25.9%) | 10.5% (6.6% to 14.9%) | 5.7% (2.6% to 9.2%) |

247 collisions in range. Thresholds are set on these same nine days, so the shares are optimistic. Rule of the freeze: largest validation objective among the three best of the search; ties within 0.3 points: larger search objective. Frozen at 2026-12-30 21:13:41 UTC.

## 3. Sealed days 1-14 Dec, scored once, thresholds from validation

705 collisions in range, district 04. Intervals: bootstrap by day and by station, the wider of the two.

**1 false alarm per station per day** (target 1.000 per station-day)

| model | share detected | interval | false alarms per station-day | no skill, other weeks | no skill, uniform | median delay (min) | difference to boosting seed |
|---|---|---|---|---|---|---|---|
| EVOLVE frozen (c_013) | 36.9% (260 of 705) | 32.4% to 41.3% | 1.292 (1.035 to 1.546) | 15.8% | 9.2% | 10.0 | +3.5 (+0.0 to +6.9) |
| boosting seed (baseline's inputs) | 33.3% (235 of 705) | 29.9% to 37.1% | 1.277 (1.076 to 1.475) | 13.0% | 8.9% | 10.0 | - |
| rule R1 (1 - speed / usual) | 29.5% (208 of 705) | 25.5% to 34.4% | 1.379 (1.098 to 1.685) | 14.2% | 8.5% | 10.0 | -3.8 (-7.3 to -0.2) |
| rule R2 (10-minute fall, downstream quiet) | 33.6% (237 of 705) | 29.5% to 38.6% | 1.309 (1.123 to 1.478) | 12.9% | 7.7% | 10.0 | +0.3 (-3.5 to +4.1) |
| California algorithm | 28.7% (202 of 705) | 25.0% to 32.6% | 1.432 (1.239 to 1.606) | 13.8% | 9.0% | 10.0 | -4.7 (-8.8 to -0.6) |

**1 false alarm per station per week** (target 0.143 per station-day)

| model | share detected | interval | false alarms per station-day | no skill, other weeks | no skill, uniform | median delay (min) | difference to boosting seed |
|---|---|---|---|---|---|---|---|
| EVOLVE frozen (c_013) | 25.4% (179 of 705) | 21.5% to 29.4% | 0.208 (0.162 to 0.252) | 4.6% | 2.2% | 15.0 | -2.4 (-5.2 to +0.4) |
| boosting seed (baseline's inputs) | 27.8% (196 of 705) | 24.2% to 31.4% | 0.191 (0.151 to 0.226) | 3.0% | 2.1% | 10.5 | - |
| rule R1 (1 - speed / usual) | 19.3% (136 of 705) | 15.7% to 22.8% | 0.324 (0.251 to 0.400) | 4.6% | 2.5% | 15.0 | -8.5 (-11.9 to -5.1) |
| rule R2 (10-minute fall, downstream quiet) | 17.7% (125 of 705) | 14.7% to 20.8% | 0.227 (0.184 to 0.268) | 3.3% | 1.7% | 15.0 | -10.1 (-13.8 to -6.3) |
| California algorithm | 15.9% (112 of 705) | 12.5% to 19.9% | 0.200 (0.157 to 0.242) | 1.6% | 1.6% | 10.0 | -11.9 (-15.4 to -8.5) |

**1 false alarm per station per month** (target 0.033 per station-day)

| model | share detected | interval | false alarms per station-day | no skill, other weeks | no skill, uniform | median delay (min) | difference to boosting seed |
|---|---|---|---|---|---|---|---|
| EVOLVE frozen (c_013) | 15.6% (110 of 705) | 12.8% to 18.7% | 0.038 (0.031 to 0.044) | 0.7% | 0.5% | 15.0 | -2.6 (-4.6 to -0.5) |
| boosting seed (baseline's inputs) | 18.2% (128 of 705) | 15.2% to 21.3% | 0.042 (0.034 to 0.049) | 0.9% | 0.6% | 13.0 | - |
| rule R1 (1 - speed / usual) | 9.9% (70 of 705) | 7.8% to 12.3% | 0.104 (0.077 to 0.134) | 1.6% | 0.8% | 18.0 | -8.2 (-11.2 to -5.3) |
| rule R2 (10-minute fall, downstream quiet) | 7.8% (55 of 705) | 5.4% to 10.6% | 0.046 (0.037 to 0.055) | 0.1% | 0.4% | 15.0 | -10.4 (-13.6 to -7.0) |
| California algorithm | 7.9% (56 of 705) | 5.3% to 10.8% | 0.044 (0.033 to 0.055) | 0.7% | 0.4% | 16.0 | -10.2 (-13.3 to -7.3) |

Paired differences of the frozen candidate (same collisions; positive = frozen candidate finds more):

| level | minus boosting seed | minus best classic rule | false-alarm rate obtained / target | words of the plan |
|---|---|---|---|---|
| day | +3.5 (+0.0 to +6.9) | +3.3 (-1.8 to +8.0) vs c_001 | 1.29 | not shown to be better than boosting |
| week | -2.4 (-5.2 to +0.4) | +6.1 (+2.9 to +9.3) vs c_000 | 1.45 | not shown to be better than boosting |
| month | -2.6 (-4.6 to -0.5) | +5.7 (+2.9 to +8.5) vs c_000 | 1.15 | worse than boosting |

Mean over the three levels: EVOLVE frozen (c_013) 25.96; boosting seed (baseline's inputs) 26.43; rule R1 (1 - speed / usual) 19.57; rule R2 (10-minute fall, downstream quiet) 19.72; California algorithm 17.49.

## 4. High-precision report (added to the plan before the sealed score)

Alarm event = alarms of neighbouring stations at most 15 minutes apart, merged. True = a recorded collision
(any road, with coordinates) within 3 km of a station of the event, event time from 30 minutes before to 60
minutes after the recorded time. Threshold and confirmation rule chosen on validation (22-30 Nov) for each
target precision; sealed days 1-14 Dec scored once with them. District 04.

Precision of chance (random measuring station-steps): validation 4.3%, sealed days 4.6%.

| target precision | rule | threshold | validation: precision (events, per day) | validation: share found | sealed: precision (interval by day) | sealed: events (true), per day | sealed: share found |
|---|---|---|---|---|---|---|---|
| 90.0% | not reached on validation with at least 20 events (best: 71.4%) | | | | | | |
| 80.0% | not reached on validation with at least 20 events (best: 71.4%) | | | | | | |
| 70.0% | 2 consecutive steps | 2.739 | 71.4% (21, 2.3 per day) | 5.7% | 77.0% (67.7% to 87.5%) | 61 (47), 4.4 per day | 7.2% of 705 |
| 50.0% | 2 consecutive steps | 1.911 | 51.0% (49, 5.4 per day) | 9.3% | 61.2% (55.6% to 66.7%) | 152 (93), 10.9 per day | 12.8% of 705 |

Share found = share of the in-range collisions of the main measure that have such an event (within 3 km,
event time from 30 min before to 60 min after the recorded time). Validation precision is optimistic: the
thresholds were chosen on it. About 20% of collisions are missing from the crash file, so some events
counted false are real; and in dense traffic a collision within 3 km and 90 minutes can be a coincidence
(see the precision of chance).

## 5. What the search learned

- Seven seeds, then 15 changes or recombinations: 22 candidates in all (the plan said at least 25; the search
  was stopped by the coordinating agent when the best candidates were inside each other's noise and the
  machine was short of memory). Nine more files were written and not scored (listed in `lessons.md`).
- Search curve in words: the rules start at 18; the label-free neighbour rule reaches 20.8; the first compact
  booster jumps to 26.3 (candidate 4) and the boosting seed gives 26.1 (candidate 7); after that 15 candidates
  add 0.5 point in three small steps (26.5 at candidate 12, 26.6 at 15, 26.75 at 16) and nothing after.
  The curve is flat: the search found no change that is larger than its own noise (about 2 points).
- Helped most (search split, against the parent or the rule it replaces): boosting on compact inputs instead of
  rules (+5.4 over the best rule); "new slowdown x downstream free" as a rule (+2.5 over R1); label cleaning
  (+1.2); recurrence at the same clock time over the last 7 days (+0.5); 30 more inputs (+0.3). Only the first
  two are outside the noise.
- Failed: per-station calibration (-1.8, twice); onset-only labels (-2.1); shorter label window (-1.8);
  station-character inputs (-1.2); gate on visible steps (-1.2, but 4 times cheaper); also no gain from
  district-state inputs, positive weights, neighbour confirmation, hard negatives.
- Reusable parts are in `skills.py` (causal lags and windows, the frame over a view, the compact inputs, the
  booster drivers with and without a gate, the recurrence inputs, the per-station rank).

## 6. Limits

- **The search split was used 22 times**, with thresholds set on the same 7 days that are scored. The best
  search objective is therefore optimistic; this is why only three candidates went to validation and one to
  the sealed days. The table of section 2 shows how much of the search ranking survived on validation.
- One district (04). 405, then a few hundred collisions per span: differences under about 2 points cannot be
  told apart, and the search could not have found a real gain smaller than that.
- The usual profile of 1-21 Nov is built from the three other weeks of 1-28 Nov (the base's choice), so on the
  search split it is a little better informed than on validation and on the sealed days.
- Crash times are rounded and often late; about 20% of crashes are missing from the file, so false-alarm rates
  are upper bounds. The dispatch-notification time was not used (not in the base's crash table).
- Validation holds Thanksgiving; December traffic is heavier: see the false-alarm rates obtained against the
  targets in section 3.
- The evaluator was changed once, after one score (reading only; `plan.md`, "Change of the evaluator"); both
  versions give the same numbers on the two runs that existed. The budget is counted in processor time.
- The boosting seed is my re-implementation of the baseline recipe inside this evaluator (the base's own input
  code `f26.build`, its settings, district 04 only). The base agent's own model is fitted on more districts and
  is reported by that agent; the two numbers are not the same thing.
- Seven search runs died of the machine's memory (kept in `runs/search/failed/`); `c_021` and `c_027` were run
  again and scored, `c_009`, `c_024`, `c_031` were dropped with the rest of the queue; `c_029` was stopped by hand.
  No sealed run died: the exception written in the plan was not used.

## 7. Live

`score_live.py` ran the frozen candidate once on the live files of district 04 present at 21:17 UTC: 50 steps
(30 Dec 08:45 to 12:50 local), 25,249 measuring station-steps, 13,814 scored (a step is scored after an hour of
history). New alarms written to `alarms.jsonl`: 206 at the daily level, 33 weekly, 16 monthly. Not evaluated (no
settled labels). Two warnings: the live file has no lane values, so 9 of the 102 inputs are missing live, and
the first scorable steps of a start-up count as starts of runs; the daily level therefore fired about 3 times
its target rate in these 4 hours. The usual profile came from 23, 16 and 9 December.

## 8. Commands

```
bash run.sh c_017                                   # one candidate on the search split
python journal.py show                              # the journal
PHASE=val bash run.sh c_017 c_013 c_008             # validation (state saved)
python freeze.py c_017 c_013 c_008                  # frozen.json
python evaluate.py cands/<frozen>.py --phase dry    # check: saved state reproduces validation
python precision.py --freeze                        # high-precision thresholds on validation
python evaluate.py cands/<frozen>.py cands/c_003.py cands/c_000.py cands/c_001.py cands/c_002.py --phase test
python precision.py --test                          # high-precision report on the sealed days
python report.py                                    # results.md, figure.png
python score_live.py                                # frozen candidate on the live files -> alarms.jsonl
```

