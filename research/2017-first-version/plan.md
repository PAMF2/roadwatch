# Plan: collision detector from 5-minute loop-sensor speeds (PEMS-BAY, 2017)

Written on 2026-12-30 **before any score was computed**. What had been looked at when this was written:
file headers, the weekday hourly mean speed over the whole span (to check the time zone), the number of
collision records per month near the sensors (June included: about 350 on freeways within 800 m), and the
text formats of the road field. No detector, rule or model output had been computed on any span.

## 1. Data

- **Speeds**: PEMS-BAY, 325 freeway sensors in Santa Clara County (San José area), miles per hour, one value
  every 5 minutes, 1 Jan 2017 00:00 to 30 Jun 2017 23:55. Sensor table with route, direction, absolute postmile,
  latitude, longitude. Time stamps are local wall-clock (Pacific) time: observed weekday dips at 07-09 h and
  16-18 h and the one-hour hole on 12 March 02:00-03:00 (start of summer time).
  **Assumed** (PeMS documentation, not checked here): a stamp is the *start* of its 5-minute interval, so the
  value stamped τ is only known at `a = τ + 5 min`. All alarm times below are `a`, not `τ`.
  Speed 0 is treated as missing.
- **Collisions**: California Crash Reporting System (CCRS), `Crashes_2017`, California Highway Patrol,
  data.ca.gov. Recorded time to the minute (local), latitude/longitude. Only rows with coordinates can be used.
  **Observed**: recorded minutes pile up on :00, :05, :10, :15, :30 — the recorded time is a human estimate,
  so it can be wrong by several minutes. No name, plate or narrative field is read; the derived file keeps only
  time, coordinates, route number, direction and counts.

## 2. Split (by time)

| span | dates (2017) | use |
|---|---|---|
| train | 1 Jan – 30 Apr | usual-speed profile, model fitting |
| validation | 1 May – 31 May | every choice: thresholds, persistence, which model is "the model" |
| test | 1 Jun – 30 Jun | opened **once**, by `04_test.py`, after everything else is frozen in `frozen.json` |

A collision belongs to the span of its recorded time. The usual-speed profile uses the train span only.

## 3. Definitions

**Collision sets.**
- `C_all`: every CCRS row with coordinates, 1 Jan – 30 Jun 2017, inside the box of the sensors plus 5 km.
- `C_fwy`: rows of `C_all` whose primary-road field names one of the 8 sensor routes (17, 85, 87, 101, 237,
  280, 680, 880). Direction of travel (N/S/E/W) is read from the same field when present.

**Near.** Sensor s is *near* collision c at distance D if s is on the same route, in the same direction
(either direction if the record gives none) and the great-circle distance is ≤ D. Main D = 800 m; 400 m and
1600 m are reported as sensitivity. A collision is **in range** if it is in `C_fwy` and has at least one near
sensor. The **nearest sensor** of c is the closest near sensor.

**Step label** (used for training), for sensor s and stamp τ with `a = τ + 5 min`, `t_c` = recorded time:
- positive: some c ∈ `C_fwy` is near s (D = 800 m) and `t_c − 5 min ≤ a ≤ t_c + 30 min`;
- unclear (left out of training and of the false-alarm count): not positive, but some c ∈ `C_all` (any road,
  any direction) lies within 3 km of s with `|a − t_c| ≤ 90 min`; also any step whose speed is missing;
- negative: everything else.

**Alarm.** A detector gives a score per (s, τ). A step is *flagged* if the score is ≥ θ for k consecutive
steps (k = 1 or 2, chosen on validation). An **alarm** is the first flagged step of a **run**; a run goes on
until the sensor has had 30 minutes (6 steps) without a flag. A run counts once, at its first step.

**Detected** (unit = the collision). An in-range collision is detected if at least one near sensor raises an
alarm (start of a run) with `t_c − 5 min ≤ a ≤ t_c + 30 min`. A run that started earlier and is still on does
**not** count (it was not raised by this collision). Delay = earliest such `a` minus `t_c` (negative = alarm
before the recorded time; cannot be under −5 min by construction).
Secondary, more lenient measure, reported once: "any flagged step in the window" instead of "start of a run".

**False alarm.** An alarm on sensor s at time a with no collision of `C_all` within 3 km of s and
`|a − t_c| ≤ 90 min`. Rate = false alarms ÷ clear sensor-days, where clear sensor-time is the sensor-time that
satisfies the same "no collision within 3 km and 90 min" condition. Alarms that are neither detections nor
false alarms are *unclear* and counted separately. A stricter rate is also given: every alarm that is not a
detection, divided by all sensor-days.

**Known limits of the labels (assumed, cannot be checked here).** CCRS holds only collisions with a police
report; minor crashes, stalled vehicles, debris, road works and police stops are absent, so some "false alarms"
are real incidents. About 3% of freeway records have no coordinates and are lost.

## 4. Detectors

Usual profile `U[s, slot]`: median of train-span speeds of sensor s for the time-of-week slot (7 × 288 slots),
pooled over the slot ± 2 steps; spread = IQR/1.349, floor 1 mph. Upstream/downstream neighbours = next sensors
on the same route and direction by absolute postmile (**assumed**: postmile grows in the N and E directions of
travel, so for S and W the downstream sensor has the smaller postmile).

- **No skill (a1), uniform**: the same number of alarms per sensor as the detector under test, at uniformly
  random times of the span (mean of 200 draws).
- **No skill (a2), other weeks**: the detector's own alarms, scored against the in-range collisions moved by
  ±7, ±14, ±21 days (those that stay in the span). It keeps place and time of week, so it shows what the
  rush-hour pattern alone gives. This is the harder no-skill baseline and the one the "works" rule uses.
- **Rule R1 (main classic rule, no training beyond the profile)**: score = 1 − speed / usual speed.
- **Rule R2**: score = fall in speed over 10 minutes (mph), set to 0 unless the downstream sensor fell by less
  than half as much (if there is no downstream sensor the fall is kept).
- **Model GB**: gradient boosting (scikit-learn `HistGradientBoostingClassifier`) on, for the sensor: speed at
  the last 12 steps (60 min), the same divided by the usual speed, changes over 5/10/15/30 min, min/mean/max/std
  over the last 30 min and the 30 min before, usual speed, z-score; for the first up- and downstream neighbour:
  ratio to usual at lags 0-3 and 6, change over 10 min, distance; second neighbours: ratio and change;
  differences own − downstream and upstream − downstream; time of day (sin, cos), weekend flag, lanes.
  No sensor identity, no coordinates. Fit on all positive steps and a fixed random sample of negative steps of
  the train span; unclear steps left out. Fixed settings (learning rate 0.06, 400 trees, 31 leaves, min 200
  per leaf, L2 1.0), no tuning on test.
- **Model GB-own** (ablation): same without the neighbour features.
- **Model CNN** (optional, done only if time allows): small 1-D convolution over the last 12 steps of the
  ratio/speed of the sensor and its two neighbours.
- "The model" in the headline = whichever of GB, GB-own, CNN detects most validation (May) collisions at
  ≤ 1 false alarm per sensor per week. The others are still reported.

## 5. Choosing thresholds (validation only)

For each detector and each target false-alarm rate (1 per sensor per day, per week = 1/7 per day, per month =
1/30.4 per day): over a grid of thresholds (score quantiles of May) and k ∈ {1, 2}, take the setting with the
most May collisions detected subject to the May false-alarm rate ≤ target. The setting goes to `frozen.json`
and is applied unchanged to June. The June rate actually obtained is reported next to each result.

## 6. Measures on the test span (June)

1. Number of collisions in range (D = 800 m; and 400, 1600).
2. Share detected at the three operating points, for the model, R1, R2, with both no-skill numbers beside.
3. Median delay to first alarm among detected collisions.
4. The same split: rush hour (Mon–Fri, recorded time 06:00–10:00 or 15:00–19:00) vs other hours; day vs night
   (sun above/below the horizon at 37.34 N, 121.89 W at the recorded time).
5. Bootstrap: 2000 resamples of the collisions, 2.5–97.5 percentiles, for shares, median delay, and the paired
   differences detector − no-skill(a2) and model − R1. (The false-alarm rate is not bootstrapped over
   collisions; a 2.5–97.5 interval over resampled days is given.)
6. **Ceiling**: share of in-range collisions whose nearest sensor shows speed ≤ 0.8 × usual at any step with
   `t_c − 5 min ≤ a ≤ t_c + 30 min` ("visibly slows traffic"). Beside it: the same share for the same places
   and times on other weeks (a2), and the stricter "slowdown started in the window" (not ≤ 0.8 × usual at the
   last step before the window).
7. Curve: share detected against false alarms per sensor per day over the whole threshold grid.

## 7. Rule for "works" (fixed now)

On June, with the setting frozen from May for **≤ 1 false alarm per sensor per week**:

- **W1** the detector detects **≥ 50% of the collisions that visibly slow traffic** (the ceiling subset), and
- **W2** the June false-alarm rate obtained is ≤ 1.5 per sensor per week (the May threshold held), and
- **W3** over all in-range collisions the share detected is at least twice the no-skill (a2) share and the
  95% bootstrap interval of the difference excludes 0.

All three → "works". W3 only → "signal, but not a usable detector". Else → "does not work".
The same test is also stated at 1 false alarm per sensor per day ("works only if one false alarm per sensor per
day is tolerable"). Separately, "the model adds something over the rule" only if the paired bootstrap interval
of model − R1 at the weekly operating point excludes 0.

## 8. Things that could make the numbers too good, and what is done

- Rush hour: collisions and congestion share the clock → no-skill (a2) keeps the clock.
- An alarm that is simply "on" during daily congestion → only the start of a run counts.
- Recorded time imprecise → window starts 5 min before; delay reported as measured, not corrected.
- Looking at June more than once → `04_test.py` writes `test_opened.json` and refuses to run again.
- Evaluation code is developed and debugged on May only (`03_validate.py` uses the same functions).

---

# Addition, written 2026-12-30 16:22 UTC: a reinforcement-learning stage (when to raise the alarm)

Requested by the owner after sections 1-8 were written. State of the work at this minute: the supervised models
are fitted on the train span; the May validation run (`03_validate.py`) has just been started and no result of it
had been read; **June has not been opened**; nothing of this stage has been computed. June will be opened once,
for the supervised detectors and for this stage together.

## 9. The decision problem

- **Agent**: one sensor. One decision every 5 minutes: stay silent, or raise an alarm. After an alarm the sensor
  cannot raise another for 30 minutes (the next 6 steps); the next possible alarm is 35 minutes later. With this,
  every alarm of the policy is the start of a run in the sense of section 3, so it is scored by the same code.
- The action does not change the traffic, so the logged speeds are an exact simulator of everything except the
  agent's own memory.
- **State** at step τ (only things known at `a = τ + 5 min`): the gradient-boosting score (GB, with neighbours)
  now and at the 5 previous steps and its changes; the GB score of the two upstream and two downstream sensors;
  speed ÷ usual at lags 0, 1, 2, 3, 6, 11, speed, 10-minute change, usual speed, z-score, minimum of the last
  30 min, the differences own − downstream and upstream − downstream; time of day (sin, cos), weekend flag; and the
  **time since this sensor's last alarm**, in 7 bands (35 min; 40-45; 50-60; 65-90; 95-180; 185-355; 6 h or more
  / never).
  On the train span the GB score is **cross-fitted** (each month scored by a GB fitted on the other three
  months), so the agent learns from scores of the same kind it will meet in May and June. On May and June the
  score is that of the GB fitted on the whole train span.
- **Reward** for an alarm at time `a` on sensor s:
  - if a collision in range of s (same route and direction, ≤ 800 m) has `t_c − 5 min ≤ a ≤ t_c + 30 min` and
    this sensor has not already raised an alarm inside that collision's window: `+1` if `a ≤ t_c`, falling
    linearly to `+0.2` at `a = t_c + 30 min`; a second alarm for the same collision earns 0;
  - else, if the step is clear (no collision of any kind within 3 km and 90 min): `−c`;
  - else (unclear zone): 0. This mirrors the main false-alarm measure; the strict rate (every non-detecting
    alarm) is reported beside it so that alarms parked in the unclear zone are visible.
  Silence earns 0; a missed collision earns nothing.
  **Known simplification**: the reward is per sensor, the measure is per collision (a collision has about two near
  sensors), so two sensors can both be rewarded for one collision.
- **Episodes**: 6-hour stretches of one sensor (72 decisions), train span only: every stretch that contains a
  positive step, plus a random sample of the others, weighted back to their true share. The learner bootstraps
  from the value of the following steps, so a stretch is a sampling unit, not a terminal state.
  Discount 0.9 per step (fixed, not tuned).
- **Learner**: fitted Q-iteration with gradient-boosted trees (two `HistGradientBoostingRegressor`s, one per
  action), 8 iterations (fixed). Iteration 1 uses states visited by a random-threshold rule on the GB score;
  later iterations add states visited by the current policy with a little exploration, so that the "time since
  last alarm" in the data is the one a policy really produces.
- **Trade-off**: run for c ∈ {0.003, 0.006, 0.012, 0.025, 0.05, 0.1}. At use, the policy raises an alarm when
  `Q(alarm) − Q(silent) > m`; m = 0 is the learned policy itself, other m (multiples of c from −0.5c to 4c) only
  fill the gaps between the values of c.

## 10. What it is compared with (same GB score, same axes)

- **GB-thr**: the GB score with a plain threshold (one step over the threshold).
- **GB-pers**: flagged when at least k of the last n steps are over the threshold,
  (k, n) ∈ {(1,1), (2,2), (2,3), (3,3), (2,4), (3,4), (4,4), (3,6), (4,6)}; k, n and the threshold chosen on May.
- For both, alarms are starts of runs as in section 3.

## 11. Choices on May, measures on June

- On May, for each target (1 false alarm per sensor per day, week, month): the pair (c, m) with the most May
  collisions detected subject to the May false-alarm rate ≤ target; the same for GB-thr and GB-pers. Written to
  `frozen_rl.json` before June is opened.
- On June: share detected, false-alarm rate obtained, both no-skill numbers, median delay, bootstrap intervals
  over collisions, and the paired difference policy − GB-pers and policy − GB-thr.
- **Rule for "the policy beats the tuned threshold-and-persistence rule"** at an operating point: the 95%
  paired bootstrap interval of the difference in share detected lies entirely above 0 **and** the policy's June
  false-alarm rate is not more than 10% above the comparator's. Interval entirely below 0 → "loses". Anything
  else → "no difference shown" (a tie is not a gain). The same rule for the median delay is not applied; delays
  are only reported.
- The policy's points (m = 0, one per c) and its frozen operating points are added to `figure.png`.

---

# Addition, written 2026-12-30 17:36 UTC: a profile-free model and a live test on today's open PeMS feed

Requested by the owner after the June 2017 results. State at this minute: about 40 minutes of live speed files
exist (from 08:45 Pacific, 30 Dec 2026). What had been looked at: the file format, the station table, the counts
of stations by type and by "% observed", the incident feed's types and time range, some place lines.
**No live score, alarm or detection share has been computed.** Nothing below may be tuned on live data.

## 12. Profile-free model (2017 data only)

The live archive is hours old, so the usual-speed profile of a station does not exist. A second model is
fitted on 2017 that never uses it.

- **Stations**: mainline (type ML) only: 323 of the 325 PEMS-BAY sensors; neighbours = next mainline sensors on
  the same route and direction by absolute postmile.
- **Units**: PEMS-BAY speeds are PeMS 5-minute station speeds in mph; the live file's 4th column is the same
  quantity ("Avg Speed", mph, per the PeMS page). **Assumed** from the values and the page: columns are
  station, total flow (veh/5 min), occupancy (0-1), speed (mph), vehicle-miles, vehicle-hours, a second speed
  (= vehicle-miles ÷ vehicle-hours), empty, delay, samples, % observed. Checked: column 5 ÷ flow is a constant
  length per station, column 6 = column 5 ÷ speed, samples = 10 × lanes. No conversion is applied.
- **Inputs**: speed of the station at the last 12 steps (60 min), changes over 5/10/15/30 min, min/mean/max/std
  of the last 30 min and of the 30 min before, highest speed of the last hour and speed ÷ that; the same kind of
  values for the first up- and downstream neighbour (lags 0-3 and 6, 10-min change, distance, highest of the
  last hour) and speed and 10-min change of the second neighbours; differences own − downstream and upstream −
  downstream; time of day (sin, cos), day of week, weekend flag, lanes.
  Variant **PF-ff** adds a free-flow estimate from the station's own recent past: the highest 5-minute speed
  of the last H steps, speed ÷ it, speed − it, and H. In training H is drawn at random between 12 and 36 steps
  (1 to 3 hours) for every row, so the model works with whatever history exists; on May/June H = 36; live
  H = steps available, at most 36. Variant **PF-60** has no such inputs.
- Same labels (CCRS, 800 m, same route and direction), same sampling, same gradient-boosting settings as GB.
- **Choice on May 2017**: the variant with the larger share detected at 1 false alarm per station per week;
  its thresholds (k = 1 or 2 consecutive steps) at 1 per station per day, week, month, exactly as in section 5.
  Written to `frozen_live.json`. These three "levels" are what runs live.
- **June 2017** is then scored with the frozen settings. This is a **second use of June** (it was opened for the
  first models at 17:07 UTC today); the numbers are reported beside the profile model and marked so.

## 13. Live run (`live.py --update`)

- Time: the first line of each file is the start of its interval in Pacific time; alarm time `a` = start + 5 min.
- Stations: every mainline station of the collected districts (3, 4, 5, 6, 7, 8, 10, 11, 12) in the station
  table; neighbours from the table (same route and direction, next by absolute postmile, across districts).
- A station is **scored** at a step when its speed is present at that step and the 11 before it. The live file
  also gives "% observed"; where it is 0 the speed is imputed by PeMS and cannot react to a collision.
  A scored step is **measuring** when % observed > 0 at that step. (**Mismatch, cannot be fixed**: the 2017
  file does not say which values were imputed.)
- An alarm is the start of a run, as in section 3, for each of the three levels separately. Every alarm is
  written to `alarms.jsonl` with the % observed. **The live measures use measuring steps only**; the same
  measures with imputed steps included are given beside as a secondary line.

## 14. Live labels and measures (`live_eval.py`)

- **Collision**: an incident of the California Highway Patrol feed whose type contains "Collision" or "Hit and
  Run". `t` = its logged time (Pacific, to the minute). The logged time is when dispatch logged the call, so
  the collision itself is earlier by an unknown amount.
- **Route**: read from the incident's place line (for example a route and a direction letter before the
  slash). All routes named in the line are kept, each with its direction if one follows it. Collisions with no
  place line or no route in it are left out and counted.
- **In range**: at least one mainline station on a named route (same direction when the line gives one for
  that route) within 800 m that was measuring at some step with `t − 15 min ≤ a ≤ t + 30 min`; and the whole of
  that span lies inside the scored span.
- **Detected (main)**: an alarm (start of a run) on such a station with `t ≤ a ≤ t + 30 min`.
  **Detected (wide)**, reported apart: `t − 15 min ≤ a ≤ t + 30 min`, with the distribution of `a − t`
  (negative = the sensors showed it before the police logged it). `a` is the end of the 5-minute interval; the
  file is public some minutes later (lag measured from the collector's file times and reported, not added).
- **False alarm**: an alarm with **no incident of any type** within 3 km and 90 minutes (`|a − t| ≤ 90 min`).
  Rate = false alarms ÷ clear measuring station-days (measuring station-time with no incident within 3 km and
  90 min). An alarm is **settled** only when the incident feed has been seen for 90 minutes after it; rates use
  settled alarms; the unsettled ones are counted apart.
- **What alarms match**: for each settled alarm, the nearest incident within 3 km and 90 minutes, by type group
  (collision, hazard, weather/flooding, closure or works, fire, other, none).
- **No skill**: (b1) the same alarms scored against the collisions moved in time by ±60, ±90, ±120, ±180
  minutes and, once the span allows, ±24 h and ±48 h (only moves that stay inside the scored span; whole-day
  moves are shown apart because only they keep the time of day); (b2) the exact expected share if each station
  raised its alarms at uniformly random scored steps.
- Bootstrap: 2000 resamples of the collisions. Day/night (sun at the collision's place) and rush hour (Mon-Fri
  06-10, 15-19) apart when a group has at least 30 collisions.

## 15. Live rule (fixed now)

At each level, with the 2017 thresholds unchanged:
- **Fewer than 100 collisions in range → "not known yet"**, with the hours still needed at the observed rate.
- With 100 or more: **"transfers"** if the live false-alarm rate is at most 1.5 × the level's allowed rate
  **and** the main detected share is at least twice the no-skill (b1) share with the 95% paired interval of the
  difference above 0. **"Transfers and matches 2017"** if, in addition, the live share's 95% interval reaches
  the profile-free model's June 2017 share for that level. Otherwise **"does not transfer"** (say which part
  failed).
- The 2017 verdict on usefulness (section 7) is not re-opened by the live test: its W1 needs the usual-speed
  profile, which does not exist live yet.
- Known reasons the live numbers can differ from 2017 that are not the model's doing: other label source
  (dispatch log with minor collisions, not police reports), logged time instead of estimated collision time, a
  holiday week, rain, nine districts instead of one county, denser station chain, imputed neighbours.
