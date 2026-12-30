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
