# Plan: incident and collision detector from PeMS 5-minute sensors, trained on CHP logs (XTraffic 2024)

Written 2026-12-30, about 15:00 machine time, **before any detector, rule or model output was computed on any
span**. Looked at so far: the Kaggle file list, the readme, the incident file (type counts, months), the sensor
table (types, districts), the first 200 sensor rows of October (value ranges, to find the column order).
Later additions to this file are dated and appended at the end; nothing above them is changed after the first
score exists.

## 1. Data (details and hashes in `sources.md`)

- **XTraffic / TraffiDent** (Kaggle `gpxlcj/xtraffic`, licence CC BY-NC 4.0: research use only, not commercial).
  One file per month, array (16,972 sensors, steps, 3), 5-minute steps. Observed on October: column 0 = flow
  (vehicles per 5 minutes), 1 = occupancy (fraction 0-1), 2 = speed (mph); no empty cells, missing is 0.
  Speed 0 is treated as "no value" for all three. **Assumed, checked in `02_check.py` before use**: step 0 of a
  file is 00:00 local time of day 1 and a stamp is the start of its interval, so a value is known at
  `a = stamp + 5 min`. All alarm times are `a`.
- **Chosen**: the four files September to December 2024 (3.5-3.6 GB each) and `incidents_y2024.csv`,
  `sensor_meta_feature.csv`, `node_order.npy`. Why: the live run is in winter, so the latest months of the
  latest year are the closest season; four months give the earlier weeks the usual-value profile needs plus
  train, validation and a sealed month; the download ran at about 7-11 MB/s, so a fifth file was not worth
  10 more minutes. All 8 districts in the set are kept (3, 4, 5, 6, 7, 8, 10, 12; district 11 is not in it).
- **Sensors**: the 8,601 of type Mainline with coordinates. Neighbours = next sensors on the same route and
  direction by absolute postmile, not further than 3 miles (**assumed**: postmile grows in the N and E
  directions of travel; checked in `02_check.py` with the side of the collision that slows).
- **Incidents**: CHP log as shipped: logged minute (local), coordinates, route number, direction, type text,
  duration of the log. 162,677 rows from September to December with time and coordinates. No names or plates
  are in the file; none are read.
- **Cannot be checked**: PeMS fills gaps with estimated values. The file does not say which values are
  estimates. An estimated series cannot react to a collision, so some sensors are blind and I cannot tell which.

## 2. Split (by time, steps counted from 1 September 2024 00:00)

| span | dates (2024) | use |
|---|---|---|
| warm-up | 1-21 Sep | only as "earlier weeks" for the usual-value profile |
| train | 22 Sep - 31 Oct | model fitting |
| validation | 1-30 Nov | every choice: features, model, thresholds, persistence |
| **sealed test** | 1-31 Dec | opened **once** by `06_test.py`, after `frozen.json` is written |

The profile at any step uses only earlier weeks (section 4), so no span sees its own future.
Nothing is computed on December before the freeze: no scores, no rules, no counts of alarms. (The December
series is copied into the working arrays by the same script as the other months; no number is printed from it
except the share of missing cells.)

## 3. Definitions

**Collision** = log type containing "collision" or "hit and run" (any case). **Second label (L2)** = collision,
or a type containing SIG alert, traffic break, closure, car fire, spinout, fatality, jumper, traffic control,
or a "traffic hazard" whose log stayed open 30 minutes or more. This list is my guess at "blocks or slows
traffic"; the file has no lane field (**assumed**).

**Near.** Sensor s is near incident c if it is a mainline sensor on the same route number, in the same
direction (either direction when the log gives none) and the great-circle distance is at most 800 m.
A collision is **in range** if at least one near sensor has a speed value in at least 6 of the 10 steps of
its window. The count without that condition is given beside.

**Alarm.** A detector gives a score per sensor and step. A step is flagged when score >= threshold (for k
steps in a row; k = 1 unless validation supports 2). An alarm is a flagged step with no flag on that sensor in
the 30 minutes before; so a run of flags counts once, at its start.

**Detected** (unit = the collision). Wide window (main, because the logged minute is when the call was
written down, not when the crash happened): some near sensor raises an alarm with
`t - 15 min <= a <= t + 30 min`. Narrow window, reported apart: `t <= a <= t + 30 min`.
Delay = earliest such `a` minus `t`.

**False alarm (main definition).** An alarm at sensor s, time a, with **no incident of any type** within 3 km
(any road) and `|a - t| <= 90 min`. Rate = false alarms / clear sensor-days, where clear sensor-time = steps of
sensors with a speed value and no incident within 3 km and 90 min. **Strict definition** (comparable with the
first version): every alarm with no collision near (800 m, same route and direction) within 30 minutes,
divided by all sensor-days with a speed value. Both rates are reported everywhere.

**Step label for training.** Positive: a near collision with `t - 5 min <= a <= t + 30 min`. Left out: steps
that are not positive but have any incident within 3 km and 90 min; steps without a speed value. Negative: the
rest (a random sample).

## 4. Detectors

Usual value `U[s, step]` for speed, occupancy and flow: median of the same sensor at the same time of week in
the previous 6 weeks (at least 3 present), then a 3-step running mean. Holidays are not treated.

- **No skill (a2), other weeks**: the detector's own alarms against the in-range collisions moved by +-7, 14,
  21 days. Keeps place and clock, so it shows what rush hour alone gives. The harder baseline.
- **No skill (a1), random times**: the same number of alarms per sensor at uniformly random steps (expected
  value, closed form).
- **R1, speed under usual**: score = 1 - speed / usual speed.
- **R2, sudden fall**: score = speed 10 minutes ago - speed now.
- **CA, California algorithm** (basic form, one step, 5-minute data): flag when occupancy upstream minus
  downstream >= T1, the same divided by upstream occupancy >= T2, and the relative fall of downstream occupancy
  over 10 minutes >= T3. Pair = the sensor (upstream) and its downstream neighbour; the alarm is at the sensor.
  T1, T2, T3 from a grid, chosen on validation for each false-alarm level.
- **GB (the model)**: gradient boosting (scikit-learn `HistGradientBoostingClassifier`, fixed settings) on,
  per sensor and step: speed and occupancy at the last 12 steps, flow at the last 6; changes and spread;
  first up- and downstream neighbour: speed, occupancy (6 steps), flow (3 steps); occupancy differences
  upstream - own - downstream at 3 lags and their relative forms, relative fall of downstream occupancy
  (the California signature); speed differences and their change over 15 minutes; second neighbours (light);
  distance to neighbours; deviation from the usual value (speed 7 lags, occupancy 4 lags, flow ratio, same for
  neighbours); step of day, weekday, weekend. No sensor identity, no coordinates.
- **GB-nf (profile-free)**: the same without the usual-value features, for live use where no history exists.
- "The model" in the headline = GB or GB-nf, whichever detects more validation collisions (wide window) at
  <= 1 false alarm per sensor per week. Both are reported.
- Only if time allows and validation supports it: label-onset repair, alarm persistence (k = 2), a small
  sequence model. Each is adopted only if validation at the weekly level improves; what was tried and dropped
  is reported.

## 5. Thresholds (validation only)

For each detector and each level (1 false alarm per sensor per day, per week = 1/7 per day, per month =
1/30.4 per day; main false-alarm definition): over a grid of thresholds, the one with most validation
collisions detected (wide window) with validation rate <= level. Written to `frozen.json`, applied unchanged to
December. The December rate actually obtained is reported beside each result, under both definitions.

## 6. Measures on the sealed month

1. Collisions in range; share detected (wide and narrow window) at the three levels, each detector, both
   no-skill numbers beside. The same for the second label with the same alarms.
2. False alarms per sensor per day obtained, both definitions; share of alarms that matched a near collision.
3. Delay distribution among detected collisions (quartiles, 5-minute bins, share before the logged minute).
4. Apart: rush hour (Mon-Fri, logged 06-10 or 15-19 h), other hours; day and night (sun above or below the
   horizon at the place and time).
5. Bootstrap, 1000 resamples, 2.5-97.5 percentiles: by day (whole days of collisions and alarms) and by
   sensor (collisions grouped by nearest sensor). For shares, for model minus a2 and model minus R1 (paired).
6. **Ceiling**: share of in-range collisions with a visible change at a near sensor in the wide window:
   (i) speed <= 0.8 x usual (as in the first version); (ii) any of: speed <= 0.8 x usual, occupancy >=
   1.5 x usual + 0.02, flow <= 0.7 x usual where usual flow >= 20. Beside each: the same places and clock on
   other weeks (+-7, 14, 21 days), and the "started in the window" form (not present at the step before).
7. Curve: share detected against false alarms per sensor per day (log scale), all detectors, no-skill lines.

## 7. Success rule (fixed now)

At **1 false alarm per sensor per week** (threshold frozen on November), on December, wide window:

- **W1** the model detects at least 50% of the collisions with a visible speed change (ceiling (i));
- **W2** the December false-alarm rate (main definition) is at most 1.5 per sensor per week;
- **W3** the share detected over all in-range collisions is at least twice the no-skill (a2) share and the
  95% day-bootstrap interval of the difference excludes 0.

All three: "works". W3 only: "signal, not a usable detector". Else: "does not work". The same is also stated
at 1 per day ("works only if one false alarm per sensor per day is tolerable"). "The model adds to the classic
rules" only if the paired interval of model minus the best classic rule at the weekly level excludes 0.

## 8. What could make the numbers too good, and what is done

- Rush hour: collisions and congestion share the clock -> no-skill (a2) keeps place and clock.
- An alarm that stays on during daily congestion -> only the start of a run counts.
- The main false-alarm definition is lenient (any incident within 3 km and 90 minutes excuses an alarm; in a
  dense city that is a large part of the time) -> the strict rate and the share of alarms that matched a
  collision are always given beside it.
- The wide window lets an alarm 15 minutes before the log count; an alarm that old may be ordinary congestion
  -> the narrow window is given apart, and a2 uses the same window.
- Leakage through time: profile from earlier weeks only; features use only steps <= the scored step.
- Thresholds chosen on November, a month with a holiday week; December has one too. Rates may drift; the
  obtained rate is reported, not the target.
- Live differences are listed in `results.md` (other year, other station set, estimates flagged live but not
  in training, publication delay of the feed).

## Addition 1 (2026-12-30, about 15:20, still before any detector, rule or model output on any span)

What the data check on October showed (`check.md`, no scores involved):

- Clock, units and columns are as assumed: weekday flow is lowest at 02-03 h, speed dips at 08 h and 16-17 h;
  around the logged minute of 10,414 October collisions the speed at the sensor upstream of the collision
  starts to fall in the step that contains the logged minute, upstream occupancy rises and downstream occupancy
  falls. So the stamps are local time, the logged minute is close to the start of the visible effect, and the
  postmile direction is as assumed.
- **Estimated values can partly be seen.** About 21% of sensor-steps repeat the value of the week before
  exactly, in speed, flow and occupancy; 19% of sensors do so almost all month. These are estimates filled in
  by PeMS, not measurements. Two of six long collisions looked at had such a sensor: nothing moved.

Changes, fixed now:

1. A step is **estimated** when its speed equals the speed one week earlier at that step and at the step before
   (first week of September: one week later instead). Estimated steps are set to missing in speed, flow and
   occupancy. They are not trained on, not scored, not used as neighbour values and not used in the profile.
   Other kinds of estimate (for example from neighbour sensors) cannot be seen and stay in.
2. "A speed value" everywhere in section 3 now means a **measured** value. So a collision is in range only if a
   near sensor measures in at least 6 of the 10 steps of its window; the count with estimated sensors included
   is given beside. This matches the live feed, which flags estimates ("% observed" = 0), and the main live
   measure of the first version (measuring stations only).
3. Neighbours are the next sensors up- and downstream that measure in at least half of the train span (decided
   on the train span only), still within 3 miles (6 for the second neighbour).

Nothing else changes. Live, a value with "% observed" = 0 is treated the same way as an estimated step here.

## Addition 3 (2026-12-30, about 16:25, before December is opened): a high-precision operating level

New target from the owner. No December number exists yet. When this was written the November scores of the
detectors existed and their threshold curves were being computed; no precision of any kind had been computed.

**Alarm event.** Alarms (starts of runs, section 3) on the same route and direction, at stations at most 3 km
apart along the road, whose alarm times are at most 15 minutes apart, are merged into one event (chains merge).
Time of the event = its first alarm; place = the station of that first alarm.

**Precision.** An event is matched when the highway patrol logged (a) a collision, (b) an incident of any
type, on the same route number (either direction), within 3 km (great circle) of the event's station, from 30
minutes before to 60 minutes after the event time. Precision (a), (b) = matched events / all events.
**Chance precision** is given beside it: the same events against the log moved by whole weeks (+-1, 2, 3),
which keeps place and clock; where incidents are dense a match is often chance.

**Found (recall) at this level.** A logged collision (incident) is found when some event matches it by the
same rule. Two denominators: those with a measuring mainline sensor of the same route within 3 km ("coverable")
and all logged in the 8 districts. The main measure of section 3 (800 m, -15 to +30 min) is given too.
Delay = event time minus logged minute of the matched collision (incident) nearest in time.

**Confirmation rules that may be combined with the score threshold** (all use only values known at the alarm):
persistence k = 1, 2, 3 (score over the threshold for k steps in a row); `nb`: the first up- or downstream
neighbour has a score over (threshold - 1.0) at this step or one of the two before; `sig`: occupancy at the
sensor minus downstream >= 0.08 and downstream occupancy fell by >= 10% over 10 minutes (the upstream-rise,
downstream-fall signature); `drop`: speed fell by >= 8 mph over 10 minutes, at this step or the one before;
`slow`: speed at least 30% under usual; `nb+drop`; `nb+slow`. Score = the frozen model GB (and GBnf for the
profile-free line). Grid: 12 thresholds in the upper tail x 3 k x 7 confirmations.

**Choice on November, frozen in `frozen_precision.json` before any December number:** for each target
(90%, 80%, 70%) under (b), and the same under (a), the setting with the most matched events among those with
November precision >= target and at least 100 events in the month. If no setting reaches a target, that is
reported as "not reached on November" and the setting with the highest precision (>= 100 events) is frozen in
its place, named as such.

**On December, for each frozen setting:** precision (a) and (b) with day-bootstrap interval, chance precision,
alarm events per day in the 8 districts, share of collisions and of all incidents found (both denominators),
delay quartiles; the whole precision-against-recall curve (plain threshold, k = 1, no confirmation, and the
best confirmation family) in `figure.png`. Then 30 false events of the strictest level, drawn with a fixed
seed, are looked at one by one (`false_events.md`): incident logged farther away or outside the time window,
recurring congestion (the same slowdown at that clock in earlier weeks), works or closure logged nearby,
sensor fault (values that no traffic produces, or a lone sensor moving while its neighbours do not), unknown.
Stated in advance: if 90% is not reachable, or only for a tiny share of collisions, the report says so.

**Order of work, for time.** `frozen.json` (model and the three false-alarm levels) is written first and the
December *scores* are computed while the precision settings are chosen on November. No December number
(count of alarms, share, precision, curve) is computed or looked at until `frozen_precision.json` exists;
`06_test.py open` checks for both files and runs once.

## Addition 2 (2026-12-30, written after the freeze of the boosting model and before any number of the variants below)

Asked by the owner after the plan was written: try recent techniques on this base. The sealed result of
section 6 is the one of the frozen model and is not replaced. Everything here is fitted on the train span and
compared on November only, with the same definitions, thresholds and measures (`05_validate.py`).
December is then used **a second time**, declared in `december_second_use.json`, only for the variants named
there before it is scored; those numbers are marked "second use" wherever they appear.

Variants (`08_next.py`, `09_cnn.py`), same boosting settings as the frozen model unless said. To keep the
computing small on a shared machine, **every variant is used as a second stage**: it re-scores only the steps
that the frozen GB puts in its top 10% (cut fixed on November, `work/cnn_cut.json`); other steps never alarm.
At one false alarm per sensor per day or fewer, far fewer than 10% of steps are flagged, so the cut should not
bind; a variant that would fire where GB sees nothing at all cannot show it here (stated limit).

- **GBpl** control: plain label, refit on the new sample (must match GB within noise).
- **Weak labels for the logged time.** The log gives the minute of the call, not of the crash, and not every
  near sensor sees it. Bag = all rows of the near sensors from 15 minutes before to 30 minutes after the log.
  - **GBon / GBonB**, onset relabel: positive = the first strong drop in the bag row of that sensor (speed
    falls 8 mph or more in 10 minutes, or speed crosses below 0.8 x usual) and the two steps after it; the other
    rows of the bag are left out. Sensors with no drop keep the plain label (GBon) or are left out (GBonB).
  - **GBmil**, max-instance: the two rows of each bag with the highest out-of-fold score of the plain model
    (folds = alternate weeks) are positive; the rest of the bag is left out.
  - **GBnor**, noisy-or bag loss inside the boosting: loss = -log(1 - prod(1 - p)) over the bag (at least one
    row of the bag must fire); negatives keep the plain logistic loss.
- **Corridor window.**
  - **GBcor**: boosting with 7 stations (3 upstream, the sensor, 3 downstream) by 90 minutes as inputs.
  - **CNN**: a small convolutional network (about 30,000 weights) on the same window (7 stations x 18 steps x
    7 channels).
  - Corridor inputs with the better weak label, if both help.
- Alarm persistence (k = 2) on the frozen GB scores.

Rule: a variant "helps" only if, on November at 1 false alarm per sensor per week, it finds more collisions
than GB and the paired day-bootstrap interval of the difference excludes 0. The best such variant (if any)
and, for the record, one variant of each family go to the declared second use of December.
Known bias, stated now: the measure counts an alarm only if it starts between 15 minutes before and 30 minutes
after the log; a variant that learns to fire at the true onset more than 15 minutes before the log is counted
as a miss.

The XTraffic paper (Gou et al., TraffiDent, NeurIPS 2025; text read from the scout's copy) reports no incident
detection result: its task is classifying a 2-hour window at the nearest sensor as accident, hazard or normal
(best accuracy about 41%). It is not comparable with a detection share at a false-alarm rate and is only cited.

## Addition 4 (2026-12-30, about 16:45, before December is opened): what happened while freezing

- `frozen.json` was written at 16:27 (model GB; thresholds of all detectors for the three levels).
- `frozen_precision.json` was first written when only the GB grid existed, deleted and written again a minute
  later with the GBnf grid added. The GB settings are the same in both (the choice is mechanical). No December
  number existed at either time.
- November result for the high-precision level, known before opening: 90% is **not reached** under (b) by any
  setting with at least 100 events in the month (highest 82.6%); 80% under (a) is not reached (highest 75.2%).
  Per the rule above, the setting with the highest November precision is frozen in their place.
- The machine ran out of memory twice (other jobs share it). The precision grid and all alarm computations were
  rewritten to hold only the steps above a cut (same alarms: checked equal to the first method on 1,500 sensors
  at the three frozen thresholds), and the December scoring was restarted from the step where it stopped
  (`04_score.py` now resumes). No definition changed.

## Addition 5 (2026-12-30, about 17:25): a GPU round on a new sealed month (July 2024)

Asked by the owner after the December result: the CPU variants of addition 2 are stopped (fitted, never
compared on November, never run on December; `december_second_use.json` was not written). Instead one
notebook, `colab/xt_gpu.ipynb`, runs on a Colab GPU: the same preparation and split (train 22 Sep-31 Oct,
validation November 2024), a corridor sequence network with weak labels, the booster on the same rows as the
bar, a stack of both, and **July 2024 as a new sealed month that nothing here has scored or read** (June is
used only as earlier weeks for the July profile). The notebook writes its own freeze file (models, thresholds,
precision tiers chosen on November) with a time stamp before it reads any July incident, then scores July
once. Its definitions are declared in its first cell. December stays the sealed result of the boosting model.

## Addition 6 (2026-12-30, about 17:40): rules for the GPU round, fixed before any July number was seen by me

- `colab/xt_gpu.py` (the 17:25 file) is running on the Colab GPU. It opens **July 2024 once**. Its three levels
  and its `any`, `collision` and `strict` precision tiers are the sealed result of the models it freezes.
- A bug was found by reading the code while it ran (not from any result): its `queue10` tier pairs incidents
  with the wrong rows when the log gives no direction. **The `queue10` numbers of that run are void.**
- `colab/xt_gpu2.py` may recompute **only** the repaired `queue10` tier for the same frozen models: thresholds
  for it are chosen again on November first (`out/freeze_queue10.json`), then July is looked at a second time
  for that tier alone. It is reported as a repaired definition, second look at July. Nothing else is recomputed.
- Any retrained or changed network (other starting bias, more rounds, other loss) is a **new candidate** and
  gets a month nobody has scored: **May 2024** (April 2024 as earlier weeks for its profile), in a third file,
  with its own freeze file written before any May incident is read. August 2024 belongs to another agent.

## Addition 7 (2026-12-30, about 18:00): state at hand-over

- `colab/xt_gpu3.py` (new candidate network, sealed May 2024) is written and declared in its first cell. When
  this was written its local SMOKE run had passed syntax and was still running; it has not been run on a GPU.
  Its network changes were fixed without any November result of the first network (none had reached me).
- No GPU number of any file had reached this folder when this was written; `results.md` holds none.
