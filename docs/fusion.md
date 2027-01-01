# Fusion replay: every alarm explained, before and after

Written by `python -m roadwatch.replay` on 2026-12-30 18:19 local time, from this installation's own data. One day only: **2026-12-30 09:35 to 2026-12-30 14:10 Pacific, 30 December 2026, a holiday week**; read every number with that in mind. Nothing here was tuned: the distances and time windows of the rules were fixed before this replay (`roadwatch/explain.py`), and one replay is not a test.

## What went in

- Model `model_r2_noD_030405060708101112`, scores of 219,088 station-steps (534 station-days old enough to settle).
- Alarms recomputed from the stored scores with the fixed thresholds: 2,956; the live file holds 2,956 for the same span; 2,956 are in both (identical).
- Highway patrol log: 1,082 incidents logged in the span, 397 of them collisions; 762 name a state route.
- Lane closures: 512 listed, 105 reported in place at some time in the span.
- Message signs: 66 incident texts seen, **collected only from 2026-12-30 14:02** (the feed has no history), so signs explain almost nothing in this replay.
- Recurrence: speeds of 7 earlier days of the same type (2026-12-28, 2026-12-25, 2026-12-24, 2026-12-23, 2026-12-22, 2026-12-21, 2026-12-18).

## 1. Events per tier and what explains them

An event = alarms of one tier on neighbouring stations merged. Settled = at least 60 minutes old. The class is the first that applies, in the order of the columns.

### Fixed thresholds (what ran live)

| tier | settled events | collision logged | queue of an incident downstream | other incident logged | road works | recurring congestion | unexplained |
|---|---|---|---|---|---|---|---|
| confirmed | 4 | 1 (25.0%) | 2 (50.0%) | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) | 1 (25.0%) |
| month | 87 | 27 (31.0%) | 18 (20.7%) | 12 (13.8%) | 2 (2.3%) | 6 (6.9%) | 22 (25.3%) |
| week | 199 | 51 (25.6%) | 41 (20.6%) | 28 (14.1%) | 4 (2.0%) | 17 (8.5%) | 58 (29.1%) |
| day | 689 | 121 (17.6%) | 141 (20.5%) | 78 (11.3%) | 11 (1.6%) | 131 (19.0%) | 207 (30.0%) |

## 2. Precision of each tier: old rule and new rule

Old rule (near): a logged collision within 3 km on the same route, from 30 minutes before to 60 after. New rule adds the head rule: a collision from 1 km upstream to 10 km downstream of the queue's head, same direction, logged from 120 minutes before to 60 after. "Any logged cause" = collision or other incident by either rule, or a message sign.

| tier | events with a collision, old rule | with the head rule added | with any logged cause | explained by any class |
|---|---|---|---|---|
| confirmed | 1 of 4 = 25% (0 to 75%) | 3 of 4 = 75% (25 to 100%) | 3 of 4 = 75% (25 to 100%) | 3 of 4 = 75% (25 to 100%) |
| month | 27 of 87 = 31% (22 to 40%) | 40 of 87 = 46% (36 to 56%) | 57 of 87 = 66% (55 to 75%) | 65 of 87 = 75% (66 to 83%) |
| week | 51 of 199 = 26% (20 to 32%) | 76 of 199 = 38% (32 to 45%) | 120 of 199 = 60% (53 to 67%) | 141 of 199 = 71% (64 to 77%) |
| day | 121 of 689 = 18% (15 to 20%) | 204 of 689 = 30% (26 to 33%) | 340 of 689 = 49% (45 to 53%) | 482 of 689 = 70% (66 to 73%) |

## 3. The alerted set: before and after

Before: every event of the tier would alert. After: an event classed as road works or recurring congestion when it came out is not alerted. Precision is given under both rules for both sets.

| tier | set | events | collision, old rule | collision, head rule added | any logged cause |
|---|---|---|---|---|---|
| confirmed | before: all | 4 | 1 of 4 = 25% (0 to 75%) | 3 of 4 = 75% (25 to 100%) | 3 of 4 = 75% (25 to 100%) |
| confirmed | after: not road works, not recurring | 4 | 1 of 4 = 25% (0 to 75%) | 3 of 4 = 75% (25 to 100%) | 3 of 4 = 75% (25 to 100%) |
| month | before: all | 87 | 27 of 87 = 31% (22 to 41%) | 40 of 87 = 46% (36 to 56%) | 57 of 87 = 66% (55 to 76%) |
| month | after: not road works, not recurring | 79 | 27 of 79 = 34% (24 to 43%) | 40 of 79 = 51% (39 to 62%) | 57 of 79 = 72% (62 to 82%) |

Dropped from the alerts: confirmed: 0 events no longer alerted (0 road works, 0 recurring), of which 0 did have a logged collision by either rule; month: 8 events no longer alerted (2 road works, 6 recurring), of which 0 did have a logged collision by either rule.

## 4. Unexplained, strong: nothing logged nearby when the alarm came out

*Reworded on 1 January 2027. The counts below are those of the replay of 30 December; the heading and the
reading have changed. This section used to call these alarms "the candidates for early detection" and the
minutes a "lead". A study on the 2024 archive (`research/sensors-first` in the public repository) then measured
what follows such alarms: 2.9% get a log entry at the place (800 m, same route and direction) within 60 minutes,
against 1.6% at the same place and clock on other weeks. The count below uses the wide rule (3 km on the route,
or up to 10 km downstream, 90 minutes), for which no chance level was taken in this replay; the count at the
place was not taken either. The live page now shows both, with what chance gives.*

Of 77 settled events of the monthly level or stricter (all tiers merged), 24 had no explanation when they came out. 22 of those are at least 90 minutes old:

- an incident was logged later under the wide rule for 7 of 22 (31.8%), 2 of them collisions; median 25 minutes from the alarm to that entry;
- nothing was logged and traffic recovered for 15 (68.2%);
- nothing was logged and traffic was still slow after 90 minutes for 0.

The wide rule is the near rule or the head rule, with the log entry between 10 and 90 minutes after the event. The minutes are the time to the next entry under that rule; they are not a lead over the first call.

## 5. False-alarm rates, and the budget tracker

False alarm (the scoreboard's rule, unchanged): a single-station alarm with no incident of any type within 3 km and 90 minutes; only alarms at least 90 minutes old; per scored station per day. "Unexplained events" is the new count: settled events of the tier with class unexplained, per station-day.

| tier | thresholds | threshold | alarms | false alarms per station per day (target) | events | unexplained events per station per day | collisions found |
|---|---|---|---|---|---|---|---|
| confirmed | fixed | 3.782 | 4 | 0.004 (2 of 3 settled alarms; target none) | 4 | 0.002 (1 events) | 0 of 94 |
| confirmed | tracker | 3.782 | 4 | 0.004 (2 of 3 settled alarms; target none) | 4 | 0.002 (1 events) | 0 of 94 |
| month | fixed | 1.644 | 202 | 0.107 (57 of 169 settled alarms; target 0.033) | 87 | 0.041 (22 events) | 13 of 94 |
| month | tracker | 1.460 | 250 | 0.133 (71 of 207 settled alarms; target 0.033) | 101 | 0.049 (26 events) | 17 of 94 |
| week | fixed | 0.602 | 567 | 0.285 (152 of 416 settled alarms; target 0.143) | 199 | 0.109 (58 events) | 23 of 94 |
| week | tracker | 0.370 | 696 | 0.343 (183 of 504 settled alarms; target 0.143) | 243 | 0.127 (68 events) | 27 of 94 |
| day | fixed | -0.820 | 2,183 | 1.357 (724 of 1614 settled alarms; target 1.0) | 689 | 0.388 (207 events) | 38 of 94 |
| day | tracker | -1.015 | 2,452 | 1.595 (851 of 1841 settled alarms; target 1.0) | 764 | 0.439 (234 events) | 32 of 94 |

Tracker thresholds: the (1 - share) quantile of 9,678,433 scores of 2026-12-28, 2026-12-27, 2026-12-26, 2026-12-25, 2026-12-24, 2026-12-23, 2026-12-22 (archive days scored with the same model; 29 December was not in the archive yet). Shares per level come from the days the model's thresholds were set on (`model/manifest.json`, `budget_share`).

- month: 0.107 fixed, 0.133 tracked, target 0.033: the tracker is further from the target; collisions found 13 fixed, 17 tracked.
- week: 0.285 fixed, 0.343 tracked, target 0.143: the tracker is further from the target; collisions found 23 fixed, 27 tracked.
- day: 1.357 fixed, 1.595 tracked, target 1.0: the tracker is further from the target; collisions found 38 fixed, 32 tracked.

**Tracker nearer to the target at 0 of 3 levels.**

### Classes with the tracker's thresholds

| tier | settled events | collision logged | queue of an incident downstream | other incident logged | road works | recurring congestion | unexplained |
|---|---|---|---|---|---|---|---|
| confirmed | 4 | 1 (25.0%) | 2 (50.0%) | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) | 1 (25.0%) |
| month | 101 | 30 (29.7%) | 23 (22.8%) | 12 (11.9%) | 2 (2.0%) | 8 (7.9%) | 26 (25.7%) |
| week | 243 | 60 (24.7%) | 56 (23.0%) | 34 (14.0%) | 4 (1.6%) | 21 (8.6%) | 68 (28.0%) |
| day | 764 | 127 (16.6%) | 151 (19.8%) | 88 (11.5%) | 8 (1.0%) | 156 (20.4%) | 234 (30.6%) |

## 6. Reading: what improved, and what did not

Written by hand after the replay above. Sections 1 to 5 are rewritten by `python -m roadwatch.replay --out docs/fusion.md`
(by default it writes `docs/fusion_replay.md`, so this reading is not lost).

**What improved**

- **Most alarms now carry a reason.** About 70 to 75% of the settled events of every tier fall into a class other
  than unexplained (month: 65 of 87). Before, the card said only "nearby incident" or nothing.
- **The head rule finds the cause the 3 km rule missed.** Counting a collision up to 10 km downstream of the queue
  head, the share of events with a logged collision goes from 31% to 46% at the monthly level (27 to 40 of 87),
  26% to 38% at the weekly level, 18% to 30% at the daily level. This is a wider rule, not a better detector: the
  alarms are the same; more of them are understood as the queue of something already logged.
- **Not alerting road works and recurring congestion costs nothing here and removes a little.** At the monthly
  level 8 of 87 events drop out (2 road works, 6 recurring); none of the 8 had a logged collision by either rule.
  Precision of the alerted set moves from 31% to 34% (old rule) and from 46% to 51% (head rule added); the
  intervals overlap widely, so this is a direction, not a result.
- **The alarms with nothing logged nearby are counted now.** 22 strong events had no explanation when they came
  out and are 90 minutes old: for 7 an incident was logged later under the wide rule (2 collisions), median 25
  minutes after the alarm; 15 recovered with nothing logged. *(Corrected on 1 January 2027: this line used to
  conclude that one such alarm in three "was ahead of the log". That does not follow. Its 3 km part alone catches an
  entry about one time in ten at stations with no alarm (30 and 31 December 2026), and on the 2024 archive only 3 in 100 such alarms were followed at the
  place within the hour, against 2 in 100 by chance.)*

**What did not improve**

- **The false-alarm rates did not move.** The scoreboard's false-alarm rule counts single alarms with no incident
  of any type within 3 km and 90 minutes; explaining an alarm does not remove it. They stay at 1.36 / 0.285 / 0.107
  per station per day (daily / weekly / monthly) against targets of 1.0 / 0.143 / 0.033.
- **The budget tracker made them worse today, so it stays off.** Its history was the Christmas week (22 to 28
  December), lighter than today; it lowered all three thresholds and gave 1.60 / 0.343 / 0.133, further from the
  target at 3 of 3 levels. This is the lag its authors describe, seen from the other side: after a light week it
  over-alarms. It is in the code (`budget_share.enabled` in `model/manifest.json`) and should be replayed again
  on a week whose seven days before are ordinary days.
- **A quarter to a third of the events remain unexplained** (month 22 of 87, week 58 of 199, day 207 of 689), and
  two in three of the strong unexplained ones simply recovered with nothing logged.
- **The confirmed tier has 4 settled events.** 3 of 4 are a collision or its queue; nothing can be concluded from 4.
- **Message signs explained nothing**: the sign feed has no history and collection started at 14:02, after almost
  all of these events. Their worth will show only in the live scoreboard over the next days.
- **Road works explain few events** (2 to 11 per tier, about 2%), with 105 closures in place during the span.
- **The share of collisions found did not change** (13 / 23 / 38 of 94 in range at the monthly / weekly / daily
  level): nothing in this round touches detection.
- **"Recurring congestion" rests on 7 earlier days that include Christmas**; on an ordinary week it will mark more
  of the daily commute and may hide a real incident inside it. None of the 6 monthly-level events it removed had a
  logged collision, but 6 events prove little.

**Limits of this replay**

- One afternoon of a holiday week (4 hours 35 minutes of scores, 534 station-days). Intervals are bootstrap
  intervals over events and do not cover day-to-day variation.
- The rules were written before the replay but after reading that most "false" confirmed events were queues of
  incidents 3 to 10 km away; the head rule was made for that finding, on data of this same day. The precision
  "with the head rule added" is therefore optimistic until it is measured on later days, which the live
  scoreboard now does.
- A cause "explains" by distance and time only. Nobody checked that the incident 7 km ahead really caused the queue.
- Travel direction along a route is assumed from the postmiles (N and E run to larger postmiles).
- The incident log holds what was phoned in; an unexplained event may still be a real, unlogged incident, and
  nothing here can tell. "Unexplained" says that nothing was logged nearby, not that something went unreported.
