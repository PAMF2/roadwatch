# Plan: alarms that fire while the log is silent ("sensors first")

Written 2026-12-31 23:50 (machine clock, UTC-4), **before any count, share or lead time of this study was
computed on any span**. Looked at so far: the earlier study's plan, frozen files, validation tables and
`false_events.md` in `../2024-dispatch-log`; file lists and `STATE.md` of `local/pooled`; the header of
the collision table of a sibling study on secondary collisions (not published); the list of type texts in the 2024 log with their counts; `explain.py`
and the field names and date ranges of the product's stored files. No score file has been opened.
Later additions are dated and appended at the end; nothing above them is changed once a number exists.

## 0. Question

When a strong sensor alarm fires and the highway patrol log has nothing nearby, how often is an incident
logged at that place afterwards, how long afterwards, and how far above chance is that?

`false_events.md` of the earlier study does not answer it: it describes 30 events without a match from 30
minutes before to 60 after, with no baseline, and its own "no match" allows an entry logged before the alarm.

## 1. Data (all read-only, none copied except small extracts)

- **Scores**: `../2024-dispatch-log/work/score_GB_val.f16` (1-30 November 2024) and `score_GB_test.f16`
  (1-31 December 2024): raw score of the boosting model GB per mainline sensor (8,601) and 5-minute step.
  GB was fitted on 22 Sep-31 Oct 2024. November is where that study chose its thresholds; December was its
  sealed month. Both months are held out from the fit. The rule quantities R1, R2, CA1, CA3 of the same
  folder are used for the confirmation rules of the strict levels.
- **Sensor series**: `V.f16`, `O.f16`, `Q.f16` (speed mph, occupancy, flow; estimated values already set to
  missing) and the usual values `PV.f16`, `PO.f16` (median of the previous 6 weeks) of the same folder.
  Read with plain file reads (no memory map).
- **Log**: `../2024-dispatch-log/work/incidents.csv` = the 2024 CHP log as shipped with XTraffic, September to
  December, every type: logged minute, coordinates, route number, direction, postmile, type text, duration.
  The collision table of the sibling study holds only collisions and is not needed.
- **Time**: a value stamped g is known at `a = stamp + 5 min`; every alarm time is `a` (as in the earlier
  study). The logged minute is when the call was written down.
- **More months**: March-August 2024 sensor files exist in `local/pooled/data`, but no GB score for them.
  They are scored only if the two months prove too few for the strict levels and the machine is free
  (decision and reason appended here before it is done). The second detector there (`S24`) has its levels set
  on December itself and is not used for a headline.
- **2026**: `../../data/alarms.jsonl`, `incidents.jsonl`, `events.json` (description only, section 9).

## 2. Spans

| span | dates (2024) | use here |
|---|---|---|
| **earlier** | 1-30 November | every choice of this study: the operating level (section 7); any cut not fixed in this file |
| **later** | 1-31 December | reported with everything frozen; no choice is made on it |

The alarm levels of sections 3 and 7 are fixed before December is computed by this study
(`frozen_first.json`, written by the November run; the December run refuses to start without it).
December is not untouched: the earlier study opened it once for its own measures (share of collisions found,
precision). This study's quantities (silent alarms and what follows them) were never computed on it.
Both months are shown side by side everywhere; the **headline is December**.

## 3. Alarms and levels

A flagged step = score >= threshold for k steps in a row, and the confirmation rule where one is named.
An alarm = a flagged step with no flag on that sensor in the 30 minutes before.
**Alarm event** (the unit everywhere, called "alarm" below) = alarms on the same route and direction, at
stations at most 3 km apart along the road, at most 15 minutes apart, merged (chains merge). Its time is the
first alarm's time `a`, its place the first alarm's station. This is the earlier study's event and close to
the product's.

Levels, taken unchanged from `frozen.json` and `frozen_precision.json` of the earlier study (chosen there on
November 2024):

| name | threshold | k | confirmation | what it was chosen for |
|---|---|---|---|---|
| day | 0.468 | 1 | none | 1 false alarm per sensor per day |
| week | 1.622 | 1 | none | 1 per sensor per week |
| month | 1.958 | 2 | none | 1 per sensor per month (the product's "strong" starts at its monthly level) |
| p70 | 4.418 | 1 | none | 70% of events with an incident nearby |
| p80 | 4.913 | 2 | none | 80% |
| p90 | 4.418 | 2 | sig | highest precision seen, any incident (occupancy up here, down downstream) |
| pc | 4.913 | 3 | nb | highest precision seen, collision (a neighbour also scores high); **the strictest** |

Confirmation rules as in the earlier study: `sig` = occupancy at the sensor minus downstream >= 0.08 and
downstream occupancy fell >= 10% over 10 minutes; `nb` = the first up- or downstream neighbour has a score
>= threshold - 1 at this step or one of the two before; `drop` = speed fell >= 8 mph over 10 minutes at this
step or the one before; `slow` = speed at least 30% under usual.

## 4. Silent

An alarm at station s, time a, is **silent** when the log holds **no entry of any type** whose coordinates
are within **3 km** (great circle, **any road, any direction**) of the station and whose logged minute t is in
**[a - 90 min, a + G]**, with **G = 5 minutes** (main). G allows for a call that was being written down as
the alarm fired. The whole study is repeated with G = 0 and G = 10 and the movement is reported.

Reported per level and span: alarms a day, silent alarms a day, silent share of all alarms (8 districts:
3, 4, 5, 6, 7, 8, 10, 12).

## 5. What follows

**Followed within H** (H = 15, 30, 60, 120 minutes after the alarm): the log holds an entry with
`a + G < t <= a + H` within **800 m** (great circle) of the alarm's station, on the **same route number and
the same direction** (either direction when the log gives none; 0.07% of entries).
Given for: any type; collision (type text contains "collision" or "hit and run"); and by type group, from the
type text:

| group | type texts |
|---|---|
| hazard | 1125-Traffic Hazard |
| animal | 1125A-Animal Hazard, ANIMAL-Live or Dead Animal |
| debris | 23114-Object Flying From Veh, SPILL-Spilled Material |
| fire | FIRE-Report of Fire, CFIRE-Car Fire |
| closure | CLOSURE of a Road, CLOSURE-Closure of a Road, SIG Alert, BREAK-Traffic Break |
| roadwork | CZP-Assist with Construction, MZP-Assist CT with Maintenance, 1184 traffic control |
| weather | 1013-Road/Weather Conditions, FLOOD, FOG, WIND, SNOW, SLIDE, CHAINS, ESCORT |
| other | the rest |

**Known limit, stated now:** this file has no "stalled vehicle" type and almost no "debris" type; both sit
inside "1125-Traffic Hazard" and the detail text is not in the file. They cannot be told apart.

**Secondary, wide follow-up** (to compare with the product's hint, which uses 3 km and 90 minutes): an entry
on the same route number (either direction) within 3 km, `a + G < t <= a + H`, H = 60 and 90.

**Lead** = t - a of the first such entry (minutes): median and quartiles, for H = 60 and H = 120.
It is the most the archive can give: live, the sensor file arrives some minutes after `a`.

### Chance baselines (both measured with exactly the same follow-up rule)

- **A, other weeks**: for each silent alarm (s, a) the moments (s, a +- 7, 14, 21 days) **at which the log
  was also silent** by the rule of section 4 and whose follow-up window lies inside the log (the log ends
  31 Dec 2024, so late December alarms keep only the earlier weeks). Keeps place and clock.
- **B, equally slow, not flagged** (harder): for each silent alarm with a measured speed and a usual speed,
  r = speed / usual at the alarm step. Control moments: the same station, another day of the same span,
  a measured step with |speed / usual - r| <= 0.05, the log silent there by the same rule, and **no flagged
  step of that level** at the station at that step or in the 30 minutes before. One step drawn at random
  (fixed seed) from each of up to 5 such days. Keeps place and slowness; drops the clock.
  The share of silent alarms that get at least one control is reported; lift and difference use only the
  alarms that have controls. If fewer than half get one, a wider form is given beside it: stations of the
  same district, clock within 30 minutes, another day, same slowness, silent, not flagged.

For each: share followed, baseline share, **difference** and **lift** (ratio), with 95% intervals.

**Intervals**: 2,000 resamples of whole days (the alarm's calendar day; the controls of an alarm travel with
it), 2.5 to 97.5 percentiles. A month has 30 or 31 days, so this is the number of independent units.

## 6. Same event or coincidence (followed alarms), and the never-followed

Notation at the alarm step: a station is **slow** when measured and speed <= 0.8 x usual (the product's
rule). Position along the road = postmile, growing in the direction of travel for N and E, falling for S
and W (checked in the earlier study). For a later entry at postmile x: **upstream side** = the nearest
measuring station from 0.15 mile downstream of x back to 3 miles upstream; **downstream side** = the nearest
measuring station more than 0.15 mile downstream of x, up to 3 miles.

**Split of the followed alarms** (any type, H = 60, first entry), first rule that applies:

1. **cannot tell**: no measuring station on one of the two sides.
2. **head at the entry**: upstream side slow, downstream side not slow: the slow stretch ends where the
   entry is. This is what an incident that blocks the road looks like: *same event likely*.
   Given apart: *fresh* (the upstream side was not slow 30 minutes before the alarm) or *standing*.
3. **inside the queue of an incident already logged farther on**: both sides slow, and the log holds an entry
   on the same route and direction between 3 and 15 km downstream of the station (outside the silence
   radius), logged from 120 minutes before the alarm to the alarm: *the sensors were not first*.
4. **inside a queue, head farther downstream, nothing logged there**: both sides slow: the entry is inside a
   queue that starts elsewhere: *coincidence or a crash caused by the queue*.
5. **at the tail**: upstream side not slow, downstream side slow.
6. **no slowdown at the place**: neither side slow (the alarm came from something other than a 20% fall).

Beside the split: the share of followed alarms that chance alone would give (baseline A and B as a fraction
of the observed share) as a second, rule-free reading of "how many are coincidence".

**30 cases in detail**: drawn with seed 1 from the silent alarms of the **month** level followed within 60
minutes in December (filled from November if fewer than 30). For each: speed at the alarm station, at the
upstream and downstream side of the entry, usual speed, from 30 minutes before to 60 after, the entry's type,
distance and minute. A table with one line of reading each, written by looking at the series.

**Never followed** = no entry of any type within 800 m on the same route and direction in the 120 minutes
after, at the month level and at the strictest level. Split, first rule that applies:

1. **logged, but not at this place**: an entry of any type within 3 km on any road in (a + G, a + 120], or on
   the same route and direction from 1 km upstream to 15 km downstream of the station logged in
   [a - 120, a + 60]. (Within 3 km before the alarm is impossible: the alarm is silent.)
2. **roadwork or closure in the log**: an entry of the roadwork or closure group on the same route within
   10 km, from 6 hours before to 2 hours after. The 2024 file has **no lane-closure field**; roadwork that
   the patrol did not log is invisible here.
3. **sensor fault**: *flat or impossible values* (the same speed in 4 or more steps in a row between 15
   minutes before and 30 after; or speed <= 5 mph with occupancy <= 0.02), or *one station alone* (both
   first neighbours measure, neither is slow and neither moved by 5 mph or more against its value 15 minutes
   before, at the alarm step and the two after).
4. **weather or a wide slowdown** (proxy only; no weather data on this machine): a weather-group entry
   within 25 km from 3 hours before to 1 hour after, or the share of the district's measuring stations that
   are slow at the alarm step is above that district's 95th percentile over all steps of November.
5. **tail of usual congestion**: the station was slow against free flow (speed <= 0.8 x the highest usual
   speed of that day) at this clock, within 10 minutes, in at least 3 of the previous 4 weeks; or the usual
   speed at the alarm step is itself <= 0.8 x that free speed; or the downstream neighbour was already slow
   15 minutes before the alarm (a queue reaching back to this station).
6. **brief dip**: the station is back above 0.9 x usual within 15 minutes.
7. **sustained slowdown starting here, nothing logged**: slow for at least 20 of the next 30 minutes and the
   downstream neighbour not slow: *looks like an event the log never got*.
8. **other**.

These cuts are fixed here and not tuned. They are a reading aid, not a measurement of cause.

## 7. Operating point for the product

Candidate levels, all computed on **November**: the seven of section 3, and a grid of GB thresholds
{1.958, 2.5, 3.0, 3.5, 4.0, 4.418, 4.913, 5.5, 6.0} x k in {1, 2, 3} x confirmation in {none, nb, sig, drop,
slow}. **Chosen on November**: among the settings with at least 30 silent alarms in the month (one a day) and
at least half of them followed within 60 minutes (any type, main rule, G = 5), the one with the **most
followed silent alarms**. If no setting reaches half, that is the finding; the setting with the highest share
(at least 30 silent alarms) is frozen in its place and named "half not reached". The same choice is made
under the wide follow-up rule and kept apart (`op_wide`). Written to `frozen_first.json`; then December:
silent alarms a day, share followed (any type; collision), both baselines, median lead. The strictest level
(pc) is reported the same way. The November share of a chosen setting is picked from 135 and is too high by
construction; December is the number.

## 8. What counts as a result, fixed now

On **December**, level **month**, H = 60, any type, G = 5:

- **R1** share followed minus baseline A: the 95% interval excludes 0 and the lift is at least 2.
- **R2** share followed minus baseline B: the interval excludes 0.
- **R3** the operating level frozen on November has at least half of its silent alarms followed within 60
  minutes in December with the lower end of the interval at 40% or more, at least 1 silent alarm a day, and a
  median lead of at least 10 minutes.

R1, R2 and R3: "there is a class of alerts where the sensors are first, and it can be shown as such".
R1 and R2 without R3: "silent strong alarms are followed well above chance, but most are never followed:
a hint with a measured rate, not an alert". R1 without R2: "what follows is what any equally slow traffic
gets: the model adds nothing there". Not R1: **null**, reported as plainly.
The same three are stated for collisions. A null at the month level with a result at a stricter level is
reported as exactly that.

## 9. 2026 live check (description only; no test)

From `../../data`: the product's alarm events since its first stored alarm, built with the product's own
`build_events` logic re-implemented here (nothing in the product is run or changed), its levels (day, week,
month, confirmed; strong = month or confirmed), the stored log `incidents.jsonl`. Same definitions as
sections 4 and 5 (silent: 3 km, 90 minutes before, G = 5; followed: 800 m, same route and direction, and the
wide rule). Counts, share followed, lead. Control: at each silent strong alarm's time, all other stations of
the product's table that had no alarm of any level in the 60 minutes before and a silent log: share followed
by the same rule. The product's own stored count (`events.json`, `unexplained_strong`) is quoted beside.
Then: from the 2024 rates, how many days of stored alarms and log a test of R1 needs.

## 10. What could make the numbers wrong, and what is done

- A dense city has an entry within 800 m every few hours anyway -> baseline A (place and clock).
- Slow traffic produces crashes and calls by itself -> baseline B (same slowness, no flag).
- The call is written minutes after the event -> G = 0, 5, 10.
- Neighbouring stations alarm together -> events, and intervals by whole days.
- 800 m may miss the entry that caused the queue (it is usually downstream) -> wide rule beside; the
  never-followed split counts entries farther down the road.
- The log misses events (stalls cleared without a call) -> a never-followed alarm is not proven false;
  class 7 of the split counts the ones that look real. This cannot be settled with these data.
- Two months, one winter, 2024 -> stated; 2026 is description only.

## Addition 1 (2026-12-31 23:56 machine clock, UTC-4; November has been computed, **no December number exists**)

What November showed (`work/meas_nov.json`, `work/grid_nov.json`; event counts of the strict levels equal the
earlier study's: 857 / 200 / 155 / 105, and its "matched" counts are reproduced exactly, 164 of 200 at p80):

- **No setting reaches one half.** Over the 7 levels and the 135 grid settings, the highest November share of
  silent alarms followed within 60 minutes (800 m, same route and direction) is 11.8% (8 of 68; threshold 4.0,
  k = 2, `sig`). Under the wide rule the highest is 25.7% (9 of 35; the p80 level). Both are frozen as `op`
  and `op_wide` with "half not reached" (`frozen_first.json`, written 2026-12-31 23:54:01 by the November run).
- Baseline B found a control for 76% to 96% of the silent alarms at every level, so the wider form of B is
  not needed and is not computed.

Decisions, fixed now:

1. **No further months are scored.** The strict levels have 18 to 68 silent alarms in November and the upper
   ends of their intervals are far below one half; six more months would narrow the intervals and cannot move
   a verdict of section 8. Scoring them costs about three hours of a machine that another job is using.
   Stated as a limit in the results.
2. **One exploratory measure is added** (after seeing November, so it is marked "added later" wherever it
   appears and carries no verdict): the **road rule**, close to the product's "queue of an incident
   downstream". The cause of a queue is usually downstream of the first slow station, often by more than
   800 m. *Road-silent* = silent as in section 4 **and** no entry on the same route and direction from 1 km
   upstream to 10 km downstream of the station (by postmile) in [a - 120, a + G]. *Followed on the road* = an
   entry in that stretch in (a + G, a + H]. Baseline A only (same station and clock on other weeks that were
   road-silent too). Computed for November and December alike.
3. The 30 cases, the two splits and every cut stay as written above.

## Addition 2 (2027-01-01 00:11 machine clock, UTC-4; after December was computed): what was added, what differs

Nothing above was changed. For the record:

- **Added after the numbers, as description only, each marked where it appears**: the exact binomial interval
  beside the day-resampling interval (a resample of days cannot move a count of 0); the table of the two months
  together for p70, p80, p90 and pc; inside the never-followed class "logged, but not at this place", where and
  when the other entry is; the minutes between an entry's logged minute and the product first seeing it.
- **Section 6, 30 cases**: December had 89 followed silent alarms at the month level, so no November case was
  needed. The readings are mine, made from the printed series (`work/cases_dec.md`) after the rule classes
  were computed and visible; the two are shown side by side.
- **Section 5, baseline B**: the wider form was not needed (addition 1) and not computed.
- **Section 9 (2026)**: the control uses a random 1,500 of the eligible other stations at each of the 77 alarm
  times (fixed seed); intervals are exact binomial over events, since two days cannot be resampled. Entries
  without a route (38% of the stored log) cannot meet the same-route rule; an "any road, 800 m" column is
  given beside it.
- **No further months were scored** (addition 1, decision 1). The second detector of `local/pooled` was not
  used.
- **A defect of the split rule found by reading the cases**: a station up to 0.15 mile past the entry counts
  as its upstream side; in 1 of the 30 cases this hid a slow stretch that ends at the entry, and in 2 others
  the 80% cut applied at the single alarm step misread a fresh blockage. The rule was
  left as written; the readings by eye are reported beside it.
