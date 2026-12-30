from aud import wtext, HERE
T = r"""# Audit of round two (`../2026-crash-reports/results2.md`), 30 Dec 2026

Audited copy: `results2.md` as rewritten at 21:10:15 UTC (sha256 `ae72738c...1e86`, kept in `work/results2_audited_copy.md`),
`results2.json` of 21:06:19 UTC, `frozen2.json` sha256 `397ff780...a506`. The research folder was only read.
Everything below marked **observed** was computed here by my own scripts (listed at the end). **Assumed** = taken from
the plan or the owner, not tested.

## Verdict

**Headline: CONFIRMED.** From the saved per-step scores and the frozen thresholds, with stations, measuring flags,
crash reading, crash-station matching, alarms and every measure rebuilt by me from the raw files, I get the same
alarms, the same false alarms and the same collisions found, to the unit. One collision of 839 is classed differently.
**No leak found** in six checks. Nothing blocks publication. What needs fixing is wording (list in section 4).

## 1. Findings, most serious first

1. **Medium, wording. "Unseen" and "new places" say more than the test did.** Observed: the model was fitted on
   1-21 Nov of all nine districts and its thresholds were set on 22-25 and 30 Nov of all nine, so the six districts'
   stations were known to it. What was unseen is their December. The same fourteen days had been opened once in round
   one for districts 4, 7, 12, and two choices were made after reading that result: the threshold days (holiday left
   out) and no lane inputs (`plan.md`, "Round two"). Measured effect of the first choice: with thresholds set on all
   nine days 22-30 Nov (the round-one rule) the same model gives on the six districts 30.4 / 28.0 / 20.0% found at
   1.12 / 0.183 / 0.041 false alarms per station per day. So the shares do not come from that choice, but the fact
   that the rates land under the allowed 1 / 0.143 / 0.033 does. (My thresholds here are "lowest level under the
   allowed rate", not the exact frozen rule; at the daily level the two differ.)
2. **Medium. The no-skill row is fair for clock and place, not for the state of the road that day.** Observed: the
   same alarms, same stations, moved 45 minutes before each recorded time, already hit 15.9 / 6.0 / 1.4% of the
   collisions (other weeks: 12.7 / 3.3 / 0.8%). Rule S4 (twice no-skill) still holds against this harder row, at the
   daily level by a thin margin (33.6% against 2 x 15.9 = 31.9%).
3. **Medium. The pooled false-alarm rate hides two districts.** Observed (same as the report's own district table):
   district 8 runs at 1.92 / 0.351 / 0.079 and district 11 at 1.26 / 0.314 / 0.077, that is 2.2 to 2.5 times the
   allowed rate at the weekly and monthly levels; districts 5, 6, 10 run far under. 1 Dec alone: 1.34 / 0.353 /
   0.076. In the nine-district table district 7 runs at 3.07 / 0.602 / 0.153. The verdict line "S3 yes" is true for
   the pool only.
4. **Low. "Detected within 30 minutes" includes alarms that began up to 5 minutes before the recorded time**
   (plan section 4, so declared). Observed: 26 / 7 / 3 of the 282 / 221 / 147 collisions found are of that kind;
   without them 31.4 / 25.7 / 17.2%.
5. **Low. Numbers that disagree inside the report**: S4 column 33.8% and 18.0% against 33.6% and 17.5% in the main
   table (the S4 column is computed on the 790 collisions that have a valid other-week move); "validation 22-30 Nov"
   in the validation table (it is 22-25 and 30 Nov); 34.5% against 34.4% for the same validation number (34.45%).
6. **Low. "Dropped on validation: ... lanes (round one)" is not what happened.** Observed in `validation.md` and
   `plan.md`: on round-one validation lanes were ahead (25.9% against 24.5% at the weekly level); they were dropped
   after the round-one test (-0.1 point) and because the live feed has no lane values.
7. **Low. One collision.** The research parser reads the direction only when it follows the route number, so
   "SOUTHBOUND SR 99" gets no direction and is matched to either side. I read the direction anywhere in the text:
   46 records differ statewide on 1-14 Dec, one of them changes the in-range set (838 instead of 839; it was not found
   at any level). Shares move by at most 0.05 point.
8. **Low. 629 to 721 profile cells built with fewer reference values**: district 6, last two steps of 14 Dec
   (23:50, 23:55). Cause, observed: when that profile was computed the first two steps of 8 Dec were not yet loaded
   for district 6 (hiding them reproduces the saved values exactly). Missing past data, no future data.

## 2. Recomputed table beside the claimed one (six districts, 1-14 Dec)

| measure | `results2.md` | recomputed here | difference, cause |
|---|---|---|---|
| mainline stations / measuring per day | 4800 / about 2943 | 4800 / 2943.2 | none |
| collisions near a station | 1275 | 1275 | none |
| collisions in range | 839 | 838 | one record, direction written before the route (finding 7) |
| found, 1 per day / week / month | 33.6 / 26.3 / 17.5% (282 / 221 / 147) | 33.7 / 26.4 / 17.5% (282 / 221 / 147 of 838) | same collisions found; divisor 838 |
| false alarms per station per day | 0.721 / 0.126 / 0.030 | 0.7208 / 0.1264 / 0.0300 | none (28001 / 4910 / 1166 false alarms, 38849.1 clear measuring station-days) |
| alarms | 34432 / 6992 / 1905 | 34432 / 6992 / 1905 | none |
| alarms detecting a recorded collision | 388 / 323 / 214 = 1.1 / 4.6 / 11.2% | 388 / 323 / 214 = 1.1 / 4.6 / 11.2% | none |
| strict rate | 0.826 / 0.162 / 0.041 | 0.826 / 0.162 / 0.041 | none |
| no skill, other weeks | 12.7 / 3.3 / 0.8% | 12.7 / 3.3 / 0.8% (789 collisions with a move) | none |
| median delay, min | 8 / 10 / 11 | 8 / 10 / 11 | none |
| interval of the share (mine: days only) | 30.0-37.0 / 23.2-29.6 / 14.7-20.5 | 30.3-36.7 / 23.7-29.0 / 14.7-20.3 | theirs is the wider of two bootstraps |
| 2017 profile model, re-set | 33.7 / 19.9 / 12.0% at 0.943 / 0.139 / 0.026 | 283 / 167 / 101 found; 0.943 / 0.139 / 0.026 | none |
| 2017 profile-free model, re-set | 31.7 / 20.4 / 12.5% at 0.793 / 0.157 / 0.033 | 266 / 171 / 105 found; 0.794 / 0.157 / 0.033 | none |
| rule R1 | 30.5 / 18.6 / 9.1% at 1.392 / 0.150 / 0.038 | 256 / 156 / 76 found; 1.392 / 0.150 / 0.038 | none |
| rule R2 | 30.5 / 14.7 / 7.3% at 1.182 / 0.169 / 0.042 | 256 / 123 / 61 found; 1.182 / 0.169 / 0.042 | none |
| California algorithm | 26.9 / 16.7 / 8.7% at 1.026 / 0.140 / 0.035 | 226 / 140 / 73 found; 1.026 / 0.140 / 0.035 | none |
| nine districts, new model | 36.0 / 29.3 / 19.6% at 1.038 / 0.189 / 0.045, 1980 in range | 712 / 581 / 388 of 1979; 1.038 / 0.189 / 0.045 | same one record |
| "confirmed" tier, frozen setting | 51 events, 27% strict, 45% wide | 55 alarms, 51 events, 14 strict (27%), 23 wide (45%) | none |

What "rebuilt by me" covers (observed): station table parsed from `vds_config.xml.gz` (equal to `stations.csv` on id,
district, route, direction, postmile, coordinates); "% observed" read from the 84 raw daily files of the six districts
(19,353,600 cells: equal to `obs.dat`; 16,077 cells have no row in the raw file and are 0 there); crash table from
`crashes_2026.csv` (8,313 rows with coordinates on 1-14 Dec, same rows as theirs; route read differently in 4,
direction in 46); pairs within 800 m, same route, direction when known (haversine); buffer of 3 km and 90 min (equal
cell by cell to `buffer.dat`); alarm = first flagged step after 30 minutes without a flag; window 5 min before to 30
min after; in range = a near station measuring on at least 4 steps of the window. Not rebuilt for the nine-district
row: measuring flags (their `obs.dat`).

Side numbers a reader will ask for (observed): with "in range = any measuring step in the window" 847 collisions,
33.3 / 26.1 / 17.4%. False alarms per *scorable* clear station-day (the model scores 99.36% of measuring steps):
0.725 / 0.127 / 0.030. Alarms per day on the six districts: 2459 / 499 / 136. Crash rows of 1-14 Dec without usable
coordinates: 1,485 of 9,798 (15%); they can neither be found nor excuse an alarm. Of about 1,590 freeway-flagged
crashes whose nearest mainline station (within 5 km) is in these six districts, 839 are in range (my rough count,
no district field was used).

## 3. Leak hunt

| check | result | evidence (observed) |
|---|---|---|
| (a) usual profile uses only earlier days | **pass** | For a day from 22 Nov on the code takes the same weekday 7, 14, 21 days before. I rebuilt the profile of all 14 test days and the 5 threshold days for the 4800 stations reading only those three earlier days: 26,265,600 cells per field, all equal to the saved `u_*.dat` except 629-721 cells (finding 8, missing past data). For district 5 on 8 Dec I rebuilt it from the raw files of 1 Dec, 24 Nov, 17 Nov: equal. The "51 days" of `profile.log` are the days (1 Nov to 21 Dec) that *have* a profile in an early run for districts 4, 7, 12, not days pooled into one profile. Train days (1-21 Nov) do use later November days (up to 28 Nov; 11 Nov uses 3, 17, 24 Nov: equal), as the plan says; that touches the fit only, traffic values only, never December. |
| (b) no input after the scored step | **pass** | Direct test with my own input code from the raw file, district 5, 8 Dec: everything after a cut step replaced by random values marked as measured, profile from earlier raw days only; score at the cut step against the saved score: largest difference 2.4e-07 at cuts 05:00, 08:20, 12:30, 16:40, 20:50, 23:45 (375-378 stations each). Same test on the research code (district 8, 4 Dec; every array garbled after the cut, neighbours and profile included): 2.4e-07 at 5 cuts and on 4000 earlier station-steps each; control with the scored step itself garbled: difference 5.3, so the test can fail. No centred window, no backward fill; neighbours enter at the same or earlier steps. |
| (c) thresholds and choices before the opening | **pass, with the caveat of finding 1** | File times (UTC): model 20:26:15; validation curve of `noD` 20:37:32; last validation entry 20:52:50; `frozen2.json` 20:53:46; opening mark 20:53:47 holding the hash of today's `frozen2.json`; first test-day score flag created 20:53:57; scores done 21:04:15; `results2.json` 21:06:19. The frozen thresholds are the best points of that 20:37 curve; my own measures on 22-25 and 30 Nov at those thresholds give 0.747 / 0.134 / 0.032 (715 collisions by my reading, 717 by theirs). Model file hash = hash in `frozen2.json`. Train rows end on 21 Nov, validation rows on 30 Nov. Every code file used by the test was last changed before the opening; `09_report.py` (21:09:56) and `results2.md` (21:10:15) were changed after, numbers unchanged against `results2.json`. No git: file times and job logs are all the history there is. |
| (d) six districts not scored before | **pass, as far as files can show** | Round-one score files `sc_NEW.dat`, `sc_NEWLIVE.dat`: no value for the six districts on 1-14 Dec (0 of 19.4 million cells; 7.7 million in districts 4, 7, 12). Job logs before the opening: comparators scored days 20-29 Nov only for the six districts; round-one test jobs list districts 4, 7, 12 only. The comparator job that ran after the opening scored all 84 district-days of the six districts itself (it skips days already done, and skipped none). Other agents: `cpu-network-and-thresholds` and `program-search` test districts 4, 7, 12 or 4; `2024-dispatch-log` opened at 21:07, after. The December profiles (traffic only) of the six districts were built at 19:57, which the plan allows. A deleted earlier run cannot be excluded without version history. |
| (e) imputed values left out the same way everywhere | **pass** | Alarms on steps under 50% observed: 0 for every detector, with my own flags. Denominator = measuring and clear steps, one for all detectors. Inputs: my rebuild hides non-measuring values of the station and its neighbours and matches the saved scores; the profile uses measuring values only. The flag does separate copies: among busy steps, speed, flow and occupancy all equal to the same step 7 days earlier in 35.6% of non-measuring steps and 0.02% of measuring steps. Comparators only: the 2017 models and R2 read imputed past values; 1.2 / 2.7 / 5.7% of R2 alarms start from an imputed value, a small handicap for R2, none for R1. |
| (f) no-skill baseline | **fair for clock and place; add one row** | Reproduced (12.7 / 3.3 / 0.8%). Harder rows: 45 min before, same day and stations 15.9 / 6.0 / 1.4%; 60 min before 14.5 / 4.2 / 1.3%; the day before or after 9.6 / 3.7 / 1.1%. The "random times" row is weaker than all of these. |

Task 3 (saved scores come from the stated inputs), **observed**: district 5, 8 Dec, from the raw daily files only
(the day, the three earlier Tuesdays, 1-21 Nov for the "good station" flag), with my own neighbour chains, profile
and 188 inputs, and scikit-learn's own scoring: 89,580 station-steps (steps 04:00 to 23:45, the 397 of 439 stations
whose neighbour chain stays inside the district); largest difference to `sc_NEW2.dat` 2.4e-07; flags at the three
thresholds identical (1045 / 132 / 51). Raw values equal the saved arrays on 30 district-days checked (0 cells
differ in speed, flow, occupancy, % observed).

## 4. Sentences to fix in `results2.md`

1. Title "six districts never scored before" and limit "it tests 'new places'": say "their December had not been
   scored; their November was in the fit and in the thresholds; the same fourteen days had been opened once for
   districts 4, 7, 12, and the threshold days and the choice of no lanes came after that result".
2. "Dropped on validation: ... lanes (round one)": say lanes were dropped after the round-one test and because the
   live feed has none.
3. "Main table: share of collisions detected within 30 minutes": say "from 5 minutes before to 30 minutes after the
   recorded time, among the 839 collisions in range of 1275 near a station".
4. Verdict table, S4: "33.8% vs 12.7%" and "18.0% vs 0.8%" are on 790 collisions; say so or use 33.6% and 17.5%.
5. Verdict table, S3 "yes": add "pooled; districts 8 and 11 are at 2.2 to 2.5 times the allowed rate at the weekly
   and monthly levels".
6. "validation 22-30 Nov" in "Validation against test": 22-25 and 30 Nov.
7. "34.5%" in "what was chosen": 34.4%, as in the other table.
8. "Every number below is written by `08_test.py` / `09_report.py`": the plain answer, the choice table and the
   limits come from hand-written notes (`results2_notes.md`).
9. No-skill rows: add "same alarms 45 minutes before the recorded time: 15.9 / 6.0 / 1.4%".
10. "Median delay after the recorded time 8 / 10 / 11 min": add "counting a value as known 5 minutes after its
    stamp; delay of the feed not included; recorded times are often rounded to 5 minutes".
11. "about 20-25% are missing" and "about 75-80% is the most it could reach": owner's figures, mark as assumed.
12. "Opened once": keep, and add "one opening mark; no version history".
13. Add one line: 15% of the crash rows of 1-14 Dec have no coordinates and are outside every count.

## 5. Not settled by the data

- Whether the archive files hold what the live feed showed at the time: the archive ends 28 Dec, the live capture
  starts 30 Dec, no day in common. The stamp is **assumed** to be the start of the interval.
- How complete the crash file is, and whether missing reports are missing at random (**assumed**).
- Neighbour chains that cross a district border were not rebuilt by me (42 of 439 stations in district 5).
- No later days: the result is one fortnight, the fortnight after Thanksgiving.

## 6. My scripts (all in this folder; nothing written elsewhere)

`aud.py` (helpers), `extract_obs.py` (raw % observed), `crashes.py` (crash table, pairs), `headline.py`
(`work/headline_six.json`, `--nine --only-new` for nine districts), `rescore.py 5 37` (task 3 and truncation),
`trunc_their_code.py 8 33`, `checks.py` (profile, raw spot checks, copies), `val_check.py`, `rule_sens.py`,
`extra.py`, `hp_check.py`. Run with `python`, `PYTHONIOENCODING=utf-8`, `PYTHONDONTWRITEBYTECODE=1`,
`OMP_NUM_THREADS=1`; each under about 0.5 GB and 5 minutes.
"""
wtext(HERE + "/audit.md", T)
print(len(T.split()))
