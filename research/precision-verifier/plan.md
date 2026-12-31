# Plan: raising the precision of the freeway incident detector (verifier, mining, synthetic incidents, stopping rule)

Written 2026-12-30 17:25 machine time, **before any precision, recall or other performance number of this work
exists on any span**. Known when written: DetectorXT's own files (its plan, its November table
`validation_precision.md`, the summary of its December result relayed by the main agent), and three label-free
checks made here: the share of November steps above some first-stage scores (to size the candidate set), that
the postmile in the dispatch log agrees with the sensors' postmile (median difference 0.005 mile, 5-95% within
0.17 mile), and the format of the monthly files. Later additions are dated and appended at the end.

## 1. Data

- First stage (read-only, `../2024-dispatch-log`): XTraffic 2024, 8,601 mainline sensors of 8 districts,
  5-minute speed, flow, occupancy; estimated steps (copies of the week before) set to missing; usual value =
  median of the same step in the 6 earlier weeks; the frozen booster `model_GB.txt` and its November scores.
- Truth: the complete highway patrol dispatch log of 2024 (`incidents_y2024.csv`), all types, logged minute,
  coordinates, route, direction, postmile. Collision = type containing "collision" or "hit and run".
  Traffic-affecting = DetectorXT's second label (collision, SIG alert, traffic break, closure, car fire,
  spinout, fatality, jumper, traffic control, or a traffic hazard open 30 minutes or more).
- **Spans.** Train 22 September - 31 October 2024. Validation 1-30 November 2024. **December 2024 is
  DetectorXT's sealed month: it is never read, scored or counted here** (the loader refuses its steps).
- **My sealed test: August 2024** (`2024_p08.npy`, downloaded today; nobody on this machine has scored it).
  June and July 2024 are downloaded only as the earlier weeks its usual-value profile, estimate flags and
  history features need; no model is fitted and no number is read on June or July. August is prepared by the
  same rules as DetectorXT's months (same sensors, same neighbour table, same estimate rule, same profile).
  It is opened **once** by `09_test.py`, after `frozen.json` exists. To save time the *first-stage* scores of
  August may be computed earlier by the frozen booster; nothing is printed or read from them before the freeze
  except the share of missing cells. Stated limits: August is summer and comes before the train span (the first
  stage never saw it; the time order is reversed), and there is one sealed month, not several.
- The first stage was fitted on the train span, so its own scores there are too good. For the train span the
  first stage is **cross-fitted**: two boosters with DetectorXT's settings and its own training rows, one on the
  odd and one on the even weeks; each step is scored by the booster that did not see its week. Their scores are
  put on the scale of the frozen booster by matching upper-tail quantiles (train cross-fit against November
  frozen; no label used). Assumed: both months have the same share of unusual steps.

## 2. Definitions (fixed)

Time of a value = stamp + 5 minutes (when it is known). All windows below are in minutes of the logged time
relative to the event time `te`.

- **Candidate step**: sensor-step with first-stage score >= 1.0 (the top 1.0% of the scored November steps).
- **Alarm**: a fired step at a sensor with no fired step at that sensor in the 30 minutes before.
- **Alarm EVENT**: alarms on the same route and direction, at most 2 miles apart (postmile) and at most 15
  minutes apart, merged; chains merge. Event time = its first alarm; station = the station of the first alarm;
  **head** = the most downstream station of the unbroken run of slow stations (speed under 0.75 x usual, or
  under 40 mph) that starts at the event's station, at the event time (the station itself if none).
- **Precision (a)**: share of events with ANY logged incident on the same route number within 3 km (great
  circle) of the event's station, logged from 30 minutes before to 60 minutes after `te`.
- **Precision (b)**: the same with a collision.
- **Precision (c), strict**: a collision within 800 m on the same route and direction (either direction when
  the log gives none), with `te` from 5 minutes before to 30 minutes after its logged minute.
- **Precision (d), queue of an earlier incident** (asked by the main agent before any number): any incident on
  the same route and direction (either when the log gives none) whose postmile is from 0.5 mile upstream to
  10 km (6.2 miles) downstream of the event's **head** station, logged from 120 minutes before to 60 after `te`.
  Reported beside (a); thresholds are not chosen on it.
- **Chance precision**: the same events against the log moved by whole weeks (-3..+3 without 0), for (a) and
  (b). Keeps place and clock; in dense cities a match is often chance.
- **Found**: a logged collision is found when some event matches it by rule (b); a traffic-affecting incident
  and any incident by rule (a). Denominators: (i) "coverable" = a sensor of the same route that measures at
  least half of the span lies within 3 km; (ii) all logged in the file in the span (any road, whole state).
  Also given: the share of matched events fired before the logged minute.
- **Delay** = event time minus logged minute of the matched collision nearest in time (quartiles).
- **Events per day** = events in the 8 districts / days of the span.
- Intervals: bootstrap over days (1,000 resamples of whole days of events and incidents), 2.5-97.5%.
- **Fixed found shares** for comparing stages: precision (a) and (b) at 1%, 2%, 5% and 10% of coverable
  collisions found (interpolated on the curve). "Better" between two stages = paired day-bootstrap interval of
  the difference in precision (a) at 5% found excludes 0; (b) and the other levels are given beside.

## 3. Steps

1. **Bar** (`03_stage1.py`): DetectorXT's frozen score on November, plain threshold (k = 1, no confirmation),
   the whole curve precision (a), (b), (c), (d) against found share; where 90 / 80 / 70 / 50% sit.
2. **What the false events are** (`04_false.py`): the 200 highest-score November events with no logged incident
   by (a), classed by script, in this order: incident on the route within 3 km but outside the time window
   (-180..-30 or +60..+180 min); incident 3-10 km away on the route in -120..+60; incident on another road
   within 3 km (-30..+60); closure, road works or traffic control logged within 10 km (-12 h..+1 h); sensor
   fault (speed, flow or occupancy stuck for 6 of the last 12 steps, or flow 0 with occupancy over 0, or the
   station slow while both neighbours are within 5 mph of usual); recurring (the station was as slow at this
   clock on at least a third of the 14 earlier days); holiday (28-29 November, 11 November); unknown.
3. **Verifier** (`05_features.py`, `06_verifier.py`): gradient boosting (LightGBM, fixed settings) on the
   candidate steps only; label = (a) at the step (one model) and (b) (a second model). Inputs the first stage
   lacks: first-stage scores over the last hour and over 6 stations up- and downstream; speed, occupancy, flow
   and their deviation from usual at 13 corridor stations, now and 15 minutes ago; queue summary (slow stations
   up- and downstream, head and tail position, length now and 15 minutes ago, growth in miles per hour, flow
   against usual downstream of the head, occupancy step across the head, steps since the station went slow,
   largest 5-minute fall); recurrence (share of the 14 earlier days as slow at this clock, with a fall at this
   clock, slowest of those days, usual speed over free speed); sensor health (share measured in the last day
   and hour, repeated values, flow 0, effective vehicle length against usual, disagreement with neighbours,
   neighbours measured); candidate steps in the corridor in the last 2 hours; clock, weekday, district, urban
   or rural, lanes (road width / lane width; the data has no per-lane series, so **lane spread cannot be
   built**), usual flow. No sensor identity, no coordinates, no incident base rate of the place.
   **Log inputs apart**: "minutes since the last incident logged nearby" uses the log itself. A variant `+log`
   adds it (only incidents logged at or before the step); it is reported apart, with the share of its true
   events already in the log when it fired (a confirmation, not a detection). The main verifier has no log input.
   Firing rule for the curve: a candidate step fires when the verifier score >= threshold.
   **Hard-negative mining**: round 0 = all positive candidate steps of the train span + a random 10% of the
   negative ones. Each round: score the train candidates out of fold (odd / even weeks), add the highest-scored
   negative steps not yet in (as many as 10% of the negatives), refit. Stop when precision (a) at 5% found on
   November stops rising; at most 5 rounds. Each round is reported, with the control "all negatives at once".
4. **Synthetic incidents** (`07_synth.py`): corridors of the train span with no logged incident within 5 km
   and no candidate step for 2 hours before to 3 hours after; a capacity drop at a point (10-60 minutes,
   10-100% of capacity lost); demand = the measured flow upstream; queue by vehicle conservation on a triangular
   flow-density relation fitted per station (free speed, capacity, wave speed from its own earlier week);
   back of queue and recovery wave tracked each minute, averaged to 5 minutes; flow cut downstream with travel
   delay; the stations' own noise kept by scaling where possible, noise added in the queue; missing steps stay
   missing. Re-scored by the cross-fit first stage; only steps that become candidates are used. Sampling is
   uniform over stations and clock (so night, light traffic and rural are far more frequent than among logged
   incidents). Uses: (i) positives with an exact onset (steps from onset to 30 minutes after), (ii) balance.
   Trained real + synthetic, tested on REAL November only; "helps" by the rule of section 2, also apart for
   night and for light traffic. Realism: a classifier (out of fold) that tells synthetic positive steps from
   real strict-positive steps on the verifier inputs; AUC over 0.9 = told apart easily; then the generator is
   fixed **once** (from the inputs that tell them apart) and both versions are reported.
5. **Stopping rule** (`08_policy.py`): an episode = a run of candidate steps at one sensor, cut every 12
   steps; one fire at most per episode. Policy by fitted Q iteration backwards over the step of the episode
   (reward +1 for a true fire by (a), -c for a false one, -0.01 per minute waited; state = verifier scores so
   far (now, maximum, mean, last change), step of the episode, queue summary); fitted on the train span with
   out-of-fold verifier scores; c swept on November. Compared with "verifier score >= threshold for k steps in
   a row" (k = 1, 2, 3, threshold swept), same episodes. Kept only if its precision (a) at 5% found on November
   is higher with a paired day-bootstrap interval above 0.
6. **Freeze** (`frozen.json`): the best pipeline by the rules above; for each target 90 / 80 / 70 / 50% under
   (a) and under (b), the lowest threshold whose November precision is >= target with at least 60 events in the
   month; if none, "not reached" and the highest-precision setting with >= 60 events is frozen in its place.
   Then August once: `results.md`, `figure.png`, `verify.py`, `handover.md`.

## 4. What could make the numbers too good, and what is done

- (a) is lenient where incidents are dense -> chance precision beside every precision; (b), (c), (d) beside.
- The verifier could learn the place instead of the traffic -> no identity, coordinates or base rate inputs;
  the split is by time, the same places are in every span (stated limit; a place-held-out check is given if
  time allows).
- Thresholds on November, a month with Thanksgiving; August has no holiday -> the August precision obtained
  is reported whatever it is, not the target.
- Log inputs make precision trivially high -> apart, never in the main line.
- Many curves compared on one November -> the rule "paired interval excludes 0" at one pre-named point.
- Everything is fitted on 40 days and chosen on 30; intervals by day do not cover month-to-month drift.

## Addition 1 (2026-12-30 17:50). Known now: step 1 (`stage1.md`) and step 2 (`false_stage1.md`) on November. No verifier, synthetic or policy number exists.

What steps 1 and 2 showed: 90% is not on the first-stage curve; of the 200 highest-score events with no
incident by (a), 141 have an incident on the same route just outside the window (88 within 3 km but earlier or
later, 53 at 3-10 km), 34 are recurring slowdowns, 18 unknown, none a sensor fault. So most "false" events are
the queue of a real incident, seen too far upstream or too late for rule (a).

Decided now, before the numbers they concern:

1. **A third head, "(a) or (d)"**: the same verifier fitted on the label "rule (a) or rule (d) holds at the
   step". Its targets 90 / 80 / 70 / 50% are chosen on November under "(a) or (d)" and reported as a third
   block, with its own chance precision (the log moved by whole weeks, same rule). It answers "a logged incident
   explains this slowdown" rather than "an incident is logged here and now"; it does not replace (a) and (b).
   Targets under (a) use head (a), under (b) head (b), under (a or d) head (ad).
2. Synthetic data, two more variants besides "synthetic positives": the same with weight 0.3, and "positives +
   exact negatives" (the generator also knows which candidate steps of its queues are farther than 3 km from
   the point or later than 30 minutes after onset: negatives by rule (a)). The best of the three is judged by
   the rule of section 2; with three tries the rule is lenient, which is said if it decides.
3. The realism classifier uses the verifier inputs without clock, weekday, district, rural, lanes, usual
   values, free speed and distances: the sampling differs there on purpose (uniform over places and clock).
4. Firing rule: besides the policy, "k steps in a row" with k = 2 or 3 is adopted over k = 1 only if its paired
   interval at the pre-named point is above 0; else the plain threshold of step 3 stays (simplest).
5. The `+log` variant is trivial by construction (an incident logged in the last 30 minutes satisfies (a));
   it is reported in one line as what a join of candidates with the live log gives, not as a detector.
6. The monthly files of June-August were fetched as byte ranges and are read straight from the ranges
   (`01_prepare.py`, class `Parts`); sizes are checked against the numpy header.
7. A smoke run of `06_verifier.py` (`P_DEBUG=1`: the first 4 days of November used as fake training rows, 20
   boosting rounds) printed numbers on the console. They are meaningless, kept nowhere and not used.

## Addition 2 (2026-12-30, about 18:20). Known now: the mining rounds and the all-negatives control on November (`work/verifier.log`), the realism check of generator version 1 (AUC 0.999). No synthetic-training, policy or August number exists.

1. **Mining result so far**: round 1 (the hardest tenth of the negatives added) lost 26 points against the
   first stage at 5% found; the rule stopped the rounds there. All negatives at once is the recipe (rule of 3.3).
2. **Generator fix (the one allowed)**: version 1 fell too fast and too deep (largest 5-minute fall: median
   30 mph against 5 mph at real collision steps) on a background that was too quiet. Version 2: capacity loss
   0.05 + 0.9 x Beta(1, 4), built up over 3-15 minutes, windows with earlier candidate steps allowed; synthetic
   rows that were candidates already in the real data are not used. Both AUC values are reported; version 2 is
   the one tested for training whatever its AUC.
3. **More training days, decided by a rule fixed now**: `06b_learning_curve.py` refits head (a) on three
   halves of the train span (first 20 days, last 20, every other day). If their mean precision (a) at 5% found
   is at least 1.0 point under the 40-day fit, **July 2024** is added to the verifier's training rows (the frozen
   first stage never saw July, so its scores there need no cross-fitting; profile from June). Otherwise July
   stays unused. August stays sealed either way; June is never trained on.

## Addition 3 (2026-12-30, about 18:33). Known now: `verifier.md` (November). No number of the variant below, of synthetic training, of the policy or of August exists.

What the verifier showed: under (a) it finds more at equal precision (80% at 11 events a day against 8), but its
chance precision is higher (22% against 18%) and its strict precision (c) lower, and district, clock, lanes
and station spacing are among its strongest inputs. So part of the gain is "fires where incidents are dense".

1. **Variant `nc` (no context)**: the same verifier without clock, weekday, weekend, district, rural, lanes,
   station distances, usual values and free speed. Traffic shape, first-stage scores, recurrence and sensor
   health stay. Heads a, b, ad; all negatives.
2. **Which one is the main pipeline, fixed now**: the one with the higher **skill (a)** at 5% of coverable
   collisions found on November, skill = (precision (a) - chance (a)) / (1 - chance (a)) (`06c_chance.py`).
   This measure replaces raw precision (a) for this one choice, because raw (a) rewards dense places. The other
   variant is frozen as well (its own thresholds by the same rule) and reported on August as a second line.
   Synthetic training and the stopping rule are tested on the main one only.
3. Chance precision and skill are reported for every frozen setting on August.

## Addition 4 (2026-12-30 18:46). Known now: the learning curve, the `nc` variant and the chance table on November (40-day fits), the realism check of generator version 2. No July, synthetic-training, policy or August number exists.

- Learning curve (`work/learning_curve.json`): the three half-span fits are 3.5, 0.1 and 2.9 points under the
  40-day fit at 5% found (mean 2.2): the rule of addition 2 is met, so **July 2024 is added** to the training
  rows of every head of both variants (`06f_july.py`). These refitted heads replace the 40-day ones in all
  later steps (choice of the main variant by skill, synthetic test, stopping rule, freeze); the difference
  against the 40-day heads is reported. Out-of-fold scores of the train span (for the stopping rule) keep the
  odd / even week folds, with the July rows in both.
- Generator version 2: AUC 0.986 (version 1: 0.999). Still told apart easily (its falls are still faster than at
  real collisions). No second fix (plan 3.4); version 2 goes to the training test as it is.
- The machine ran out of memory once (other jobs share it): the August first-stage scoring stopped at step
  7,416 and was resumed from there (the script resumes; no step was scored twice differently).

## Addition 5 (2026-12-30 19:25). Known now: November numbers of the heads refitted with July (`work/july.log`), the chance table, the choice of the main variant. No synthetic-training number, no final policy number, no August number exists.

- July added: head (a) with all inputs +1.6 points [-1.3, +4.4] at 5% found against the 40-day fit; without
  context inputs +2.8 [+0.1, +5.6]. Kept by the rule of addition 2 whatever the size.
- Main variant by the rule of addition 3: **all inputs** (skill (a) at 5% found 71.6% against 69.4% without
  context inputs; first stage 64.6%). The variant without context inputs is frozen as the second line.
- A smoke run of `08_policy.py` (`P_DEBUG=1`: the 40-day head, two values of c) printed November numbers of the
  k-in-a-row rules and two policy points. One thing was changed after it: the grid of the penalty c is now
  0.3 to 8 (16 values) instead of 0.5 to 80, because above c = 8 the policy fired nothing (the best state has a
  probability of (a) under 0.9). The comparison rule is unchanged.
- Order from here: synthetic test (`07b`), stopping rule (`08`), freeze (`09`), August once (`10`).

## Addition 6 (2026-12-30, about 19:35, before August is opened)

- Synthetic rows did not help on real November (best of three variants -0.1 points [-2.3, +2.6] at 5% found;
  plain synthetic positives -3.4 [-5.8, -1.2]): not in the frozen verifier.
- Stopping policy not kept (-0.7 points [-2.7, +1.4] against 2 steps in a row); k = 2 and 3 do not beat k = 1;
  the frozen firing rule is the plain threshold.
- `frozen.json` written (main: all inputs, 71 training days; second line: no context inputs). On November 90%
  is not reached under (a) or (b) (highest settings kept) and is reached under (a or d).
- `10_test.py dry` ran the test code on November to check that it runs and that the stored boosters reproduce
  the frozen November scores. August is opened next, once, by `10_test.py open`.

## Addition 7 (2026-12-30, after August was opened at 19:37 machine time)

August was opened once by `10_test.py open` (`test_opened.json`). Nothing was refitted or re-thresholded after
that. After the opening only the report was edited (`11_report.py`, `12_handover.py`, `results_notes.md`:
wording, the "in short" list, the mining rows of the technique table, the note on when the events fire) and
`06c_chance.py aug` was run (chance precision of the frozen scores on August).
(The clock stamps of the additions were typed by hand and may be a few minutes off the machine clock; the order
of the steps is as written.)
