# Plan: statewide collision detector from PeMS 5-minute station data, November-December 2026

Written 2026-12-30 18:45-19:00 UTC, **before any detector, rule or model output was computed on any span**.
Seen before writing: the field layout of one daily file (District 4, 28 Dec), the share of station-steps by
"% observed" in that file, the road-name strings of the crash file, the crash counts by month given by the owner,
the first version's plan and June 2017 results, and the scout's notes `techniques.md` (version 1).
The archive is still downloading (district by district). The pipeline is built on District 4 first; districts are
added as they complete. No number from 1-14 December is computed before section 9 says so.

## 1. Data

- **Traffic**: Caltrans PeMS clearinghouse, `station_5min` daily text files, districts 3, 4, 5, 6, 7, 8, 10, 11, 12,
  1 Nov to 28 Dec 2026. **Assumed layout** (classic PeMS): time stamp, station, district, freeway, direction, lane
  type, station length, samples, % observed, total flow (vehicles per 5 minutes), average occupancy (0-1), average
  speed (mph), then for each of 8 lanes: samples, flow, occupancy, speed, observed flag. **Observed** on the file
  of 28 Dec, District 4: 52 fields; samples = 10 per lane; % observed = 100 x share of lanes with flag 1; total
  flow = sum of the lane flows; speeds 3-83. Time stamps: **assumed** local wall clock and start of the interval
  (the PeMS page says start); the value stamped t is known at alarm time a = t + 5 min. The time zone is checked
  on the weekday rush-hour dip before any scoring.
- **Stations**: lane type ML (mainline) only, from the station table `vds_config.xml` (coordinates, route,
  direction, absolute postmile, lanes). Order along the road: by absolute postmile; **assumed** travel goes to
  larger postmile for N and E, smaller for S and W.
- **Measuring**: a station-step is *measuring* when % observed >= 50. Where it is lower PeMS has filled the
  values in (imputed) and they cannot react to a collision. About 42% of mainline station-steps of the one file
  seen had % observed = 0.
- **Good stations**: measuring on at least half of the steps of the train span. Neighbours of any station = the
  next good stations up- and downstream on the same route and direction (up to 3 each way; a neighbour more than
  5 miles per hop away is treated as absent).
- **Crashes**: California Crash Reporting System 2026 (`crashes_2026.csv`), rows not deleted, one per collision
  id, with coordinates. Only time, coordinates and the primary-road text are read. Route and direction are read
  from the road text with the first version's pattern, for every route that has a mainline station.
  The file is incomplete (owner's figures: November about 82% of a usual month, 1-16 December about 75%).

## 2. Spans (by time)

| span | dates 2026 | use |
|---|---|---|
| train | 1-21 Nov | model fitting |
| validation | 22-30 Nov | every choice: inputs, labels, model type, persistence, thresholds |
| sealed test | 1-14 Dec | opened **once**, by `08_test.py`, with one frozen model and frozen thresholds |
| late December | 15-28 Dec | not scored (crash file too incomplete); traffic only, for the live profiles |

Known oddities, fixed now and not tuned: Veterans Day (11 Nov) is in train; Thanksgiving and the day after (26, 27
Nov) are in validation, so validation traffic is lighter than December's and the thresholds may give more false
alarms on the test than on validation. The rule in section 10 allows 1.5 times the target for that reason.

## 3. Usual profile (rolling, causal on validation and test)

For a station and a day d: the median, over the same weekday on the three previous weeks (d-7, d-14, d-21) and the
time slot +-2 steps, of the measuring values: usual speed, usual occupancy, usual flow; spread of speed =
IQR/1.349, floor 1 mph. Validation and test days use only earlier days. **Train days** (1-21 Nov) have no three
earlier weeks, so they use the three *other* weeks among 1-28 Nov; this reads traffic values (never crash labels)
of 22-28 Nov. Live: the three most recent same-weekday days in the archive.

## 4. Definitions (as in the first version, extended to "measuring")

- `C_all`: all crashes with coordinates. `C_fwy`: those whose road text names a station route.
- **Near**: station on the same route, same direction (either if the record gives none), great-circle distance
  <= 800 m.
- **Window** of a crash with recorded time t_c: the steps with alarm time `t_c - 5 min <= a <= t_c + 30 min`.
- **In range**: a `C_fwy` crash with at least one near station that is measuring on at least 4 steps of its
  window. Only such near stations count for it.
- **Alarm**: a detector gives a score per station-step. A step is flagged when the score is >= threshold on k
  consecutive steps (or k of the last n). An alarm is the first flagged step of a run; a run ends after 30 minutes
  without a flag.
- **Detected**: an alarm (start of a run) on a near station inside the window. Delay = alarm time - t_c.
- **False alarm**: an alarm on a station-step with no crash of `C_all` within 3 km and 90 minutes.
  Rate = false alarms / clear measuring station-days (the same denominator for every detector). Also reported:
  share of all alarms that detect a recorded collision, and the strict rate (every non-detecting alarm).
- **Step labels for training**: positive / unclear / negative as in the first version (positive = near station
  and inside the window; unclear = other crash within 3 km and 90 min); only measuring steps are used.
  Variants of the positive window are candidates (section 7).

## 5. Baselines and comparators (all scored on the same stations, steps and collisions)

- **No skill, other weeks**: the detector's own alarms scored against the collisions moved by +-7, +-14, +-21 days
  (moves that stay in the span and where a near station is measuring in the moved window).
- **No skill, uniform**: the same number of alarms per station at uniformly random measuring steps (exact
  expectation).
- **R1**: 1 - speed / usual speed. **R2**: fall of speed over 10 minutes, kept only when the downstream station
  fell by less than half as much.
- **CA** (California algorithm, basic form): with up = the station, dn = its downstream neighbour:
  OCCDF = occ_up - occ_dn, OCCRDF = OCCDF / occ_up, DOCCTD = (occ_dn two steps ago - occ_dn now) / occ_dn two
  steps ago. Score = min(OCCDF / 0.08, OCCRDF / 0.5, DOCCTD / 0.16): one common scale on the three tests, so that
  one threshold moves all three together. **Assumed** reference values (from memory of the literature; only their
  ratios matter here). k = 1 or 2 chosen on validation (k = 2 is the "persistence" form).
- **2017 models, frozen**: the first version's profile model (`GB`, with the usual speed of section 3 as its
  profile) and its profile-free model (`PFff`), their code and files unchanged. Two ways: (i) with their 2017
  thresholds as they are; (ii) with thresholds set again on validation 2026 exactly like every other detector.
  Way (ii) is the fair comparison at equal false-alarm rate and is the one the rule uses.

## 6. Transfer check (stage 2; uses November only)

The two frozen 2017 models on November 2026, each district as it arrives: (a) 2017 thresholds on all of November:
share detected, false-alarm rate obtained against allowed, both no-skill numbers, bootstrap by day; (b) thresholds
set on 1-21 Nov and applied to 22-30 Nov, beside R1 treated the same way. "Holds" at a level if the rate obtained
is at most 1.5 x allowed and the share is at least twice no-skill (other weeks) with the interval of the
difference above 0; "matches 2017" if in addition the interval of the share reaches the June 2017 share
(41.3 / 23.4 / 15.3% profile model, 41.6 / 24.9 / 15.0% profile-free). Written to `transfer.md`.

## 7. New model: candidates, judged on validation only

Base learner: gradient boosting (scikit-learn `HistGradientBoostingClassifier`), no station identity, no
coordinates. Scored where the station is measuring now and on at least 9 of the 12 steps before. Values of
non-measuring steps are hidden from the model (missing). Input groups, added one at a time:

- **A speed**: last 18 steps (90 min), changes over 5-60 min, summary of the last and the previous 30 min, own
  recent maximum (free-flow estimate), time of day, weekday, lanes.
- **B occupancy and flow**: last 12 steps of each, changes, flow / recent mean, occupancy / recent mean.
- **C profile**: usual speed, occupancy, flow; ratios and differences to them at several lags; z-score.
- **D lanes**: lowest and highest lane speed, lowest and highest lane occupancy, lowest lane flow relative to
  the mean lane, with their recent changes (observed lanes only).
- **E first neighbours** up and down: speed, occupancy, flow at several lags, changes, distance, and the
  California quantities (OCCDF, OCCRDF, DOCCTD) for the section downstream and the section upstream.
- **F second and third neighbours**: speed, occupancy, changes, distances.

Other choices tried on validation: positive window (a) -5..+30 min, (b) -5..+15 min, (c) "onset repair": inside
-15..+30 min only the steps from the largest 10-minute speed fall of the near station on; weight of positives;
hard negatives (a second fit with the highest-scored clear train steps added); persistence k of n; a small
sequence model (1-D convolution or GRU over the last 18 steps of speed, occupancy, flow of the station and its
first neighbours) alone and averaged with the booster; a second-stage booster on the scores of neighbours.

**How a choice is made**: each candidate gets thresholds on validation (section 8); the candidate with the largest
validation share detected at 1 false alarm per station per week wins; ties (within 0.3 points) go to the larger
mean over the three levels, then to the simpler one. A group or idea is **kept** only if it raises that number;
everything dropped is listed in `results.md` with its validation numbers. Because thresholds and choices share
the nine validation days, validation numbers are optimistic; only the sealed test counts.

## 8. Thresholds (validation only)

For each detector and each target (1 false alarm per station per day; per week = 1/7 per day; per month =
1/30.4 per day): over a grid of thresholds (score quantiles of validation) and k in {1, 2}, the setting with the
most validation collisions detected subject to the validation false-alarm rate <= target. Written to
`frozen.json` with the model's hash before the test is opened.

## 9. Sealed test (1-14 Dec), opened once

`08_test.py` refuses to run without `frozen.json` and writes `test_opened.json`; a second run only rebuilds the
report from saved scores. Districts included: every district whose 1 Nov-14 Dec files are complete at that time
(listed in the report). Measures:

1. collisions in range; share detected at the three levels for the new model, R1, R2, CA, the two 2017 models
   (both ways), with both no-skill numbers and the false-alarm rate obtained;
2. median delay; share of alarms that detect a recorded collision; strict rate;
3. paired differences new - each comparator;
4. splits: rush hour (Mon-Fri 06-10, 15-19) / other; day / night (sun at the crash's place); per district;
5. bootstrap, 2000 resamples, two ways: resampling **days** and resampling **stations** (collisions grouped by
   their nearest station); both intervals are given and the rule uses the wider one;
6. **ceiling**, measured again: share of in-range collisions with a visible change inside the window at the
   nearest measuring station, and at that station or its first neighbours: speed <= 0.8 x usual; occupancy >=
   1.5 x usual and at least 0.03 above it; flow <= 0.7 x usual (where usual flow >= 30 vehicles per 5 min); any
   of the three; and the same for the same places on other weeks. Also "started in the window";
7. curve: share detected against false alarms per station per day for every method (`figure.png`).

## 10. Success rule (fixed now)

At a level (day, week, month), on the sealed test, with validation thresholds:

- **S1** new model - best classic rule (R1, R2, CA, each at its own validation threshold): paired interval above 0;
- **S2** new model - each 2017 model with thresholds set again on validation 2026: paired interval above 0;
- **S3** the new model's false-alarm rate obtained is at most 1.5 x the target;
- **S4** the share detected is at least twice no-skill (other weeks) and the interval of the difference is above 0.

"**Clearly better**" = S1-S4 at all three levels. "Better at some levels" = S1-S4 at one or two levels (named).
Otherwise "not shown to be better". Separately, as in the first version, "**usable collision alarm**" at the
weekly level only if it also detects at least half of the collisions that visibly change traffic (ceiling subset,
any of the three signs at the nearest station). If the 2017 thresholds as they are give more than 1.5 x the
allowed rate in 2026, that is reported as "2017 thresholds do not hold" and does not count for or against S2.

## 11. What could make the numbers too good, and what is done

- Rush hour: no-skill "other weeks" keeps place and clock.
- Alarm simply "on" in daily congestion: only starts of runs count.
- Incomplete crash file: some false alarms are real unreported crashes (rates are upper bounds); shares of
  recorded crashes detected are not affected if the missing reports are missing at random (**assumed**).
- Officer-reported times: window starts 5 min early; delay reported as measured.
- Many variants tried on nine validation days: the test is opened once, after freezing.
- Train profile uses traffic (not labels) of 22-28 Nov: stated in section 3.
- Districts arrive one by one: models are fitted again when districts are added, always on train only; the
  final fit uses every district complete for 1 Nov-14 Dec.

## 12. Live (stage 5)

`score_live.py`: frozen model and thresholds on the open 5-minute files, profiles from the archive (section 3),
alarms appended once to `alarms.jsonl`. Not evaluated here (no settled labels yet).

---

# Addition, written 2026-12-30 19:06 UTC (no detector, rule or model number computed yet on any span)

Asked by the owner through the coordinating agent after the plan above was written:

1. **Two declared candidates on the sealed days.** A second agent (`../cpu-network-and-thresholds`) reads this
   folder's prepared arrays, crash matches, split and measures and builds its own model. It scores its own frozen
   model on the sealed days once; this folder scores its own frozen model once: two declared candidates, both
   reported.
2. **Two rounds.** The owner needs a sealed result today. Round one = gradient boosting only (inputs of section
   7, label window, weight of positives, persistence), frozen and tested as in sections 8-10. The sequence
   model, the second-stage model and other refinements are a separate round two, done only after the sealed
   result exists, on validation, and if they are to be tested they need a new unseen period declared in this file
   before use (for example 15-22 Dec, with the caveat of the incomplete crash file). The sealed test of 1-14 Dec
   stays opened once.
3. **Districts.** The freeze uses the districts complete for 1 Nov-14 Dec at that time; the report lists them.
4. The machine is shared (4 threads allowed). If scoring the 2017 models on every step of November for every
   district is too slow, the transfer check is reported for the districts done, and says which.
5. Suggestions received from the scout after the plan (crash minute rounded to 5 in 58% of records; a
   notification time field; "keep an alarm only when a neighbour also departs"; per-station thresholds): none
   changes the main measure. Any of them that is tried is tried on validation only and listed in `results.md`.

---

# Addition, written 2026-12-30 19:39 UTC

State at this minute: one validation number of the new model has been seen (variant "all groups" on districts 4,
7, 12, 22-30 Nov: 34.1 / 25.9 / 16.5% at the three levels); no baseline or 2017-model number on any span has been
seen yet; December untouched. Two things are added to round one, both judged on validation only:

- **Input group G, "station character"**: constants per station computed on the train span only, from traffic
  values and never from crashes: spread of the 5-minute speed change, 99th and 99.9th percentile of the 10-minute
  speed fall, 1st percentile of speed / usual, share of steps at or under 0.8 x usual, mean and spread of speed,
  spread of the 5-minute occupancy change, 99th percentile of occupancy, share of steps measuring. Reason: the
  false-alarm budget is an average over stations and noisy stations spend most of it; these inputs let the model
  ask more of a noisy station (the scout's "per-sensor threshold" idea in a form that needs no per-sensor
  calibration set). Not a station identity: the same constants are used for the test and live.
- **The live file has no lane values.** If the chosen model uses lane inputs (group D), a second model without
  them is frozen at the same time as "live" variant, scored in the same single opening of the sealed test and
  reported as a secondary row; `score_live.py` runs that one. If lanes do not help on validation, one model
  without them is frozen for both.
- Memory on the shared machine limits the training sample to all positive steps and 4% of the negative steps.

---

# Addition, written 2026-12-30 19:58 UTC, before the sealed test was opened

(This text was saved at 19:58:28 UTC, `frozen.json` at 19:58:28, the opening mark `test_opened.json` at 19:58:37;
the header line was reworded a minute later, nothing else.)

The owner asked for the sealed result now. State: validation numbers seen so far (districts 4, 7, 12; table in
`validation.md`): new model with all input groups (`ALL`), the same without lanes (`noD`), R1, R2, CA and the two
2017 models. **Not run in round one** (no number exists): input group G, the label windows, weights, hard
negatives, onset repair, persistence k of n, score transforms, the variant without the profile (its run failed
for lack of memory), the sequence model.

- By the rule of section 7 (largest validation share at 1 per week): `ALL` 25.9% against `noD` 24.5% -> **`ALL`
  is frozen as the model**. It uses lane inputs, which the live files do not have, so **`noD` is frozen as the
  live variant** and scored in the same single opening, as a secondary row (addition of 19:39 UTC).
- **Districts of the sealed test: 4, 7, 12 only.** The other six districts were downloaded and parsed, but their
  model inputs were not built when the freeze was ordered. They are left for round two.
- Known small mismatch: the neighbour table was rebuilt when the other districts were added, so a few stations at
  district borders get a neighbour on the test days that they did not have in training and validation.
- The transfer check (section 6) had not produced a number yet when the test was opened; it runs after.

---

# Round two. Written 2026-12-30 20:13 UTC, before any round-two number

State: the sealed test of round one (1-14 Dec, districts 4, 7, 12) has been opened once and reported
(`results.md`); the transfer check is written (`transfer.md`). Nothing has been computed for districts 3, 5, 6, 8,
10, 11 on any day of December, by any detector: their inputs for 1-14 Dec do not exist.

**What round one showed and what round two changes because of it.** The new model beat every rule and both 2017
models at all three levels, but every detector gave 1.4 to 2.2 times its allowed false-alarm rate in December,
because the thresholds came from nine days that held the Thanksgiving break. Lane inputs made no difference on
the test (paired -0.1 points at the weekly level).

1. **Unseen test set of round two: 1-14 Dec 2026 on the six districts 3, 5, 6, 8, 10, 11.** Opened once, by
   `18_test2.py`, with one frozen model and frozen thresholds (`frozen2.json`). All nine districts together are
   also reported, marked as "partly seen" (districts 4, 7, 12 were seen in round one).
2. **Fit**: 1-21 Nov, all nine districts. **Validation**: 22-30 Nov, all nine districts.
3. **Thresholds**: set on the validation days outside the Thanksgiving break, that is 22, 23, 24, 25 and 30 Nov
   (26-29 Nov left out of the false-alarm count and of the collision count), for every detector alike. This is
   the one change made because of the round-one test result.
4. **Candidates** (validation only; the rule of section 7: largest share at 1 per week, ties within 0.3 points
   to the larger mean over the three levels, then the simpler):
   - `noD`: the round-one live design (groups A, B, C, E, F; no lanes) fitted on nine districts. It is also frozen
     and reported as the reference whatever is chosen;
   - with group G (station character, addition of 19:39 UTC);
   - positive window -5..+15 min; positives weighted 3 times; hard negatives weighted 5 times; onset repair;
   - persistence k of n on the chosen score; the "rise" score (score + beta x its rise over the 6 steps before,
     beta 1 and 3);
   - if the machine allows: a small sequence model (1-D convolution over the last 18 steps of speed, occupancy,
     flow of the station and its first neighbours), alone and averaged with the booster.
   Lanes are not used (no gain on the round-one test, absent from the live files). At most 600,000 negative steps
   are used for fitting (memory).
5. **Comparators and rule**: R1, R2, CA, the two 2017 models with thresholds set the same way; the success rule
   S1-S4 of section 10 unchanged, read on the six unseen districts.
6. If the shared machine does not let the nine-district fit finish, the report says so and round one stands.

---

# Round two, high-precision level. Written 2026-12-30 20:24 UTC, before any number of it

Asked by the owner through the coordinating agent. State: round-two fits are running; no round-two validation
number has been read; nothing has been computed for 1-14 Dec on the six unseen districts.

**Aim**: a "confirmed" tier: few alarms, most of them matching a recorded collision.

- **Confirmed alarm**: a start of a run of the round-two model's score at a (high) threshold, with k = 1 or 2
  steps, that also passes a confirmation rule at that step. Rules tried on validation, alone and together:
  (n) a neighbour agrees: the highest score of the first station up- or downstream over the last 3 steps is at
  least the monthly or the weekly threshold; (v) speed at most 0.8 or 0.6 of usual; (d) speed fell at least 10
  or 20 mph from its highest of the 3 steps before; (s) upstream-rise / downstream-fall signature: occupancy of
  the station minus occupancy downstream at least 0.05 or 0.10, or occupancy upstream minus the station's at
  least 0.05 or 0.10. Only information up to the alarm step is used.
- **Event**: confirmed alarms on the same route and direction, at most 2 miles apart (absolute postmile) and at
  most 15 minutes apart, are one event (chains allowed). Its time is its first alarm.
- **True event, strict**: one of its alarms has a recorded freeway collision within 800 m of its station (same
  route, direction when known) with the alarm time from 5 min before to 30 min after the recorded time.
  **True event, wide** (second count): one of its alarms has any recorded crash within 3 km of its station with
  the alarm time from 30 min before to 60 min after the recorded time.
- **Precision** = true events / events. Interval: the wider of an exact binomial interval and a bootstrap over
  days.
- **Choice of thresholds** (validation days 22-25 and 30 Nov, nine districts): for each target 90%, 80%, 70%,
  50% strict precision, among the settings (threshold on a grid above the monthly threshold, k, rules) with
  validation precision at least the target **and at least 15 events**, the one with the most true events. If no
  setting qualifies the level is declared "not reached on validation" and nothing is frozen for it. Which rules
  the chosen settings use is "what validation supports"; the best score-only setting is reported beside.
  Written to `frozen2.json` (key `high_precision`) before the unseen test is opened, and copied into
  `frozen.json` under the same key for the live product (the round-one content of `frozen.json` is not changed;
  a byte copy of the original is kept as `frozen_round1_original.json`).
- **Reported on the six unseen districts, 1-14 Dec**: per level: events, events per day, strict and wide
  precision with intervals, share of in-range collisions found by a confirmed alarm (the main definition of
  "detected"), median delay; and the curve of precision against share found over all score thresholds.
- **What the label allows**: the crash file holds about 82% of a usual November and about 75% of a usual 1-16
  December (owner's figures). A detector that fired only on real police-reported collisions would therefore
  score about 75-80% strict precision in this file in December, and less after stalls, debris and other real
  incidents that are never in the file. So **90% cannot be shown with this label even if it were true**; if the
  validation search still returns a 90% setting it rests on a handful of events and is reported as such.
- With five validation days the counts are small (tens of events); the test is the judge.
