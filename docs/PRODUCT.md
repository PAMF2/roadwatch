# Roadwatch, the product: how it runs and what it shows

This is the product's own description. The summary of all studies is in [`../README.md`](../README.md).

![The live page on 30 December 2026, with the previous default model: notice with that model's test numbers, map of logged collisions and alarms, side list](screenshot.png)

The picture was taken on 30 December 2026, before the default model changed: its numbers (33.6 / 26.3 / 17.5%)
are those of the previous default (`--model r2`), and its side text still says "unseen test", a word the page no
longer uses (it now says "hold-out test"; why: `../research/2026-crash-reports/audit/audit.md`). It also predates
the sorting of the logged collisions by the delay measured now: its list is in the earlier order (by class,
newest first) and shows no rank and no delay.

Roadwatch reads the open 5-minute loop-sensor feed of Caltrans for nine districts (about 10,000 mainline stations),
compares every station with its usual traffic, and shows on a live map:

1. **Logged collisions with measured impact** (the "fused" tier): every collision in the California Highway
   Patrol's public incident log that lies on a freeway stretch with sensors, with what the sensors measure there
   (speed now against usual, queue length, minutes of slow traffic) and the nearest roadside camera.
   The list is sorted by the delay the sensors measure now, largest first.
   The police log is the source of truth here, so this is not a detection by roadwatch.
2. **Sensor alarms** (four tiers, strictest first: confirmed, monthly, weekly, daily): places where a model sees
   traffic change in a way that often follows a collision. The alarm reads the sensors only, but the log is
   almost always first: on the 2024 archive about half of the monthly-level alarms and 72% to 92% of the
   stricter ones already had a log entry within 3 km when they fired.
3. **An explanation for every sensor alarm**, from more open sources: a logged collision or other incident
   nearby, the queue of an incident up to 10 km downstream, road works (lane closures reported in place),
   recurring congestion, a message sign, or **unexplained**. A strong unexplained alarm means "nothing logged
   nearby when the alarm came out", not "an event nobody has reported": on the 2024 archive about 3 in 100 such
   alarms got a log entry at the place within the hour, against about 2 in 100 by chance (numbers and source
   below). Each is followed for 90 minutes.

**It is a research prototype. It is not validated for dispatch. Nothing is sent to any agency.** An alarm means
"unusual slowdown here", never "collision here". Most sensor alarms match no recorded collision (numbers below).

An AI coding agent (Claude, anthropic/claude-fable-5-2) wrote this. No person has reviewed the code yet.

## Quick start

```
git clone https://github.com/PAMF2/roadwatch.git && cd roadwatch
pip install -r requirements.txt
python run.py
```

Then open <http://localhost:8787>. Python 3.11; written to run on Windows, Linux and macOS (run so far on
Windows only); at most 2 CPU threads; about 6.6 GB of disk once it has run for 60 days: 112 MB a day for the
collected files, scores and recurrence tables, kept 14 days (`--keep-days`, or `raw_days` under "retention" in
`config.json`), and 84 MB a day for the day arrays and usual profiles that the delay after a logged collision is
computed from, kept 60 days (`outcome_days`), with the travel times read from message signs (about 1 MB a day,
`data/sign_times/`). The parsed archive days in `data/archive/` are not deleted.
Memory does not grow with the logs: `alarms.jsonl` and `incidents.jsonl` are never deleted, and every cycle
reads them as streams and holds only the rows of the period it works on (the days whose scores are stored for
the scoreboard, the places of 21 days of incidents for the chance reference, 27 hours for the page and the
explanations). Measured on a copy of the data with the logs lengthened to 60 days: the detector's start, one
scoreboard and one explanation peaked at 0.5 GB of working memory, and at 1.6 GB before this was done.

What the first start does, in order:

- It builds the **usual profile** of today: 27 archive files (three earlier days with the same weekday, nine
  districts, about 330 MB) are downloaded one at a time and parsed. Observed here: one 11.5 MB file took 15
  seconds to fetch and parse. If you already hold the daily files, pass `--archive DIR` and nothing is downloaded.
- It collects. The feed keeps only the last 35 minutes or so, and a station is scored once it has measured on
  9 of the 12 steps before, so **the first scores come about half an hour after a cold start**.
- Every 4 minutes: new files, new scores, new alarms, the scoreboard, the fused tier. The page refreshes itself
  every minute.

Other ways to start: `python run.py --backfill DIR` (copy 5-minute files collected earlier),
`--incidents FILE` (import an incident log collected earlier), `--once` (one cycle, no page), `--port N`,
`--model NAME` (another model, see "Choosing, swapping or retraining the model"), `--test-alert`. Each part also runs alone: `python -m roadwatch.collect`, `.profile`, `.detect`, `.evaluate`,
`.cameras`, `.server`, `.model`. Stop with Ctrl+C and start again at any time: nothing is fetched, scored,
written or alerted twice.

## What was measured, and its limits

All numbers below come from the records named with them; the page shows the default model's beside what this
installation measures live. "Found" = an alarm on a station within 800 m on the same route, from 5 minutes
before to 30 minutes after the police-reported time. "False alarm" = no recorded collision within 3 km and 90
minutes; the rate is per measuring station per day. Truth for every 2026 number: the state crash reports (CCRS).

**The model that ships** (`model_r3_noD_big_030405060708101112`, default since 2026-12-31): gradient boosting
on speed, flow, occupancy, the station's usual profile and three neighbours each way; fitted on 1 to 30
November 2026, nine districts; 600 trees of up to 63 leaves. It is the previous default's design fitted on 30
days instead of 21 and three times larger. **Hold-out: 1 to 14 December 2026, six districts (3, 5, 6, 8, 10,
11), 839 collisions in range.** Its thresholds were placed without crash labels: each flags the same share of
scored steps on those 14 days as the previous model's threshold did. Records: `model/manifest.json`
(`sealed_test`); 95% intervals, the wider of resampling days and resampling stations.

| level | collisions found (95% interval) | false alarms per station per day (allowed) | alarms that found a recorded collision | median delay |
|---|---|---|---|---|
| daily | 35.9% (32.5 to 39.4), 301 of 839 | 0.726 (1.000) | 416 of 34,683 (1.2%) | 9 min |
| weekly | 28.5% (25.1 to 31.8), 239 of 839 | 0.118 (0.143) | 355 of 6,686 (5.3%) | 10 min |
| monthly | 19.4% (16.5 to 22.5), 163 of 839 | 0.029 (0.033) | 236 of 1,863 (12.7%) | 13 min |

Alarms moved to other weeks (no skill) find 10.0 / 2.7 / 0.8%. On all nine districts (1,980 collisions): 36.7 /
30.2 / 20.8% found at 1.053 / 0.180 / 0.043 false alarms per station per day, so over the allowance at the
weekly and monthly level there.

**Why it replaced the previous default.** A rule written before the measurement said: a new model becomes the
default only if, on 1 to 14 December 2026, it finds more collisions than the default at the default's own
false-alarm rates, with a 95% interval (resampling the 14 days) above zero on the mean of the three levels and
no level's interval entirely below zero.
Share of collisions found, new minus previous, in points:

| set | daily | weekly | monthly | mean of the three |
|---|---|---|---|---|
| nine districts, 1,980 collisions (the set named in the rule) | +0.9 (-1.1 to +2.8) | +0.9 (+0.1 to +1.6) | +1.5 (+0.5 to +2.6) | +1.08 (+0.53 to +1.72) |
| six districts, 839 collisions | +2.0 (+0.4 to +3.7) | +2.0 (+1.0 to +3.4) | +2.4 (+1.4 to +3.7) | +2.15 (+1.31 to +3.04) |

The gain is small: one to two collisions more in a hundred. Two other fits were scored beside it: 30 days at
the old size (mean difference 0.00, interval -0.69 to +0.72, nine districts) and the old 21 days at the larger
size (+0.07, -0.92 to +0.97). More days alone or more size alone showed no gain here; both together did.
Records: `model/manifest.json` (`against_previous_default`, `what_helped`).

**The confirmed tier** (score at least 4.02, speed at most 60% of usual, an occupancy step of 0.05 against the
next station) is the previous model's strictest tier carried over: the same two rules, and the score threshold
that flags as many steps. **On the hold-out 24 of 57 events had a recorded collision within 800 m and 30
minutes (42%, interval 28 to 56%), 31 of 57 within 3 km (54%), and it found 25 of 839 collisions (3.0%).** On
nine districts: 61 of 153 events (40%, interval 32 to 48%). The previous model's tier had 14 of 51 (27%) on the
six districts; its settings aimed at 70, 80 and 90% precision were not reached at all, and none was tried again.
So "confirmed" means "the strictest sensor tier", not "verified": most of its events have no recorded collision
at that place and time.

**The previous default** (`model/manifest_r2.json`, `--model r2`): fitted on 1 to 21 November 2026, thresholds
set on 22 to 25 and 30 November, tested once on the same six districts and days before anything else had been
scored there: 33.6% (30.0 to 37.0) / 26.3% (23.2 to 29.6) / 17.5% (14.7 to 20.5) found at 0.721 / 0.126 / 0.030
false alarms per station per day. On that test the 2017 model with thresholds set again found 33.7 / 19.9 /
12.0% and the classic rule "speed under usual" 30.5 / 18.6 / 9.1%.

**The first model** of the same design, fitted on districts 4, 7 and 12 only (`model/manifest_round1.json`,
`--model round1`), with its own sealed test (1 to 14 December, those three districts, 1,142 collisions):
39.7 / 28.7 / 16.3% found at 1.18 / 0.230 / 0.044 false alarms per station per day.

**A research model trained on 2024 data** (`model/manifest_xt203.json`, `--model xt203`; **research and other
non-commercial use only**, see "Sources and licences"). An automated search of 49 experiments on the XTraffic
2024 dataset (8,601 sensors, labels from the highway patrol dispatch log) ended with one finding: more
training days and a larger booster help a little, and nothing else tried did. Its results on its own sealed
month, February 2024, 10,161 collisions (another yardstick than above: dispatch log, alarm from 15 minutes
before to 30 minutes after the logged minute; record: `model/manifest_xt203.json`, `research_test_2024`):

| model of that study | daily | weekly | monthly | false alarms per station per day |
|---|---|---|---|---|
| booster on 203 days, larger (the one offered here) | 33.4% (31.7 to 34.8) | 23.4% (21.9 to 24.8) | 14.5% (12.9 to 16.1) | 0.59 / 0.123 / 0.027 |
| booster on 40 days | 31.4% (29.4 to 33.2) | 21.7% (20.2 to 23.2) | 13.3% (11.8 to 14.9) | 0.51 / 0.129 / 0.028 |
| stack of a booster and a corridor network | 34.1% | 18.9% | 11.9% | 0.90 / 0.140 / 0.036 |

The larger booster gained 1.63 points on the mean of the three levels over the 40-day one (interval 1.16 to
2.15). **The stack with the network, which the study's own rule had named its winner, did not hold on the
sealed month** (0.52 points below the 40-day booster, interval -0.87 to -0.18, with more false alarms at the
daily level) **and is not part of roadwatch.**

On the 2026 feed the booster runs with exactly the inputs it was trained on (checked value for value on saved
rows, `tests/test_xt.py`). Measured on 1 to 14 December 2026 with the 2026 yardstick, nine districts, at the
previous default's false-alarm rates, in points of collisions found (record: `model/manifest_xt203.json`,
`holdout_2026`):

| compared with | daily | weekly | monthly | mean of the three |
|---|---|---|---|---|
| the previous default | -4.4 (-6.0 to -2.7) | -0.2 (-1.3 to +0.9) | -0.4 (-2.3 to +1.4) | -1.65 (-2.58 to -0.72) |
| the default | -5.3 (-6.8 to -3.5) | -1.1 (-2.2 to 0.0) | -1.9 (-3.3 to -0.5) | -2.7 (-3.5 to -1.9) |

So it is **not better than the 2026 models on 2026 data**, and it is not the default. With its 2024 thresholds
as they are it found 35.6 / 27.6 / 17.3% at 0.622 / 0.149 / 0.038 false alarms per station per day. At its
strictest threshold (score at least 5.84) 35 of 61 alarms in the 14 days had a recorded collision within 800 m
(57%, interval 45 to 69%; the previous default at a threshold with as many alarms: 28 of 61).

Limits you should know before reading the map:

- **Most collisions leave no clear mark in 5-minute data.** In the earlier sealed test 62% of collisions showed
  any sign in speed, occupancy or flow at the nearest station within 30 minutes, and the same places showed such
  a sign on 35% of other weeks.
- **Only about half of the collisions near a station are in range.** For the rest no station within 800 m was
  measuring (about 45% of station-steps are filled in by PeMS, not measured).
- **The crash file used as truth is incomplete** (about 75 to 82% of a usual month when the study ran), so some
  "false alarms" are real crashes, stalls, debris or road works. False-alarm rates are upper bounds.
- **The default model's test is not as clean as the previous one's.** The same 14 days had been the previous
  model's sealed test, so other models had been scored on them before; three refits were scored there (one
  named in advance as the candidate); the thresholds were placed on those days' scores (without crash labels).
  One fit, one random seed, 14 days. The refit is also nine days closer in time to the test than the previous
  model, so "more days" and "more recent days" cannot be told apart.
- **The live numbers use another yardstick**: the highway patrol incident log, which holds what was phoned in,
  with the time the call was logged. Live and test columns are shown side by side but are not the same measure.
  On the first afternoon (30 December 2026, 09:35 to 13:20, a holiday week, 404 station-days, previous default) the live
  false-alarm rates were 1.39 / 0.325 / 0.131 per station per day at the daily / weekly / monthly level, two
  to four times the test rates, and 73 logged collisions were in range (too few for a found share). The page
  shows the current numbers with their counts.
- **Delay.** A 5-minute value is public about 8 minutes after its interval ends (observed), and the median
  alarm comes 8 to 11 minutes after the reported time. Dispatch usually knows sooner.
- **Fused severity classes use fixed thresholds that were not tuned on data** (below). "No measurable effect"
  means no station within 3 km dropped to 80% of usual, not that nothing happened.
- The usual profile comes from three earlier same-weekday days. Holidays and weather shift it.

Observed: the layouts of the three feeds on 2026-12-30 (tests hold samples); the update times; the scores equal
those of the research scorer (below). Assumed, not checked: time stamps are Pacific wall clock at the start of
the interval; the feeds keep their layout. Traffic is taken to run to larger postmiles for N and E, except on
the routes where the station table shows the postmiles growing the other way (see "Direction along the road").

## How it works

```
 Caltrans PeMS 5-minute feed      CHP incident log (QuickMap)     Caltrans camera lists, lane closures, message signs
 9 districts, last ~35 min        all open incidents              once a day / every 30 min / every cycle
            |                              |                                  |
      collect.py, cameras.py, context.py --> data/live/*.gz, incidents.jsonl, cameras.json, closures.json, signs*.json, sign_times/
            |
 PeMS daily archive --> profile.py --> usual speed, occupancy, flow of every station (3 earlier same weekdays)
            |                |
      detect.py: features.py (inputs) + model.py (model/ bundle: scores, tiers) [+ drift.py: tracked thresholds]
            |        --> data/state/score_*.npy, data/alarms.jsonl   (one line per station, time, tier)
            |
   +--------+----------------+---------------------------+-------------------------+
   |                         |                           |                         |
 evaluate.py              explain.py                  fuse.py                   notify.py
 alarms against the log:  every event: head and tail, logged collisions +       optional webhook to the
 precision, found share,  cause, class, follow-up     measured impact + model   operator's own channel
 false alarms, delay      data/events.json            alarm + camera            data/alerts.jsonl
 data/scoreboard.json                                 data/fused.json
   |                         |                           |
   +----------- server.py + web/ ------------------------+----> http://localhost:8787  (map, lists, scoreboard; /api/)
```

`run.py` runs these steps in one process, one after the other, every 4 minutes, and serves the page from a
second thread.

The line at the top of the page gives the clock, the newest sensor step, and **per district the share of its
stations that measure at its newest step** (`cycle.detect.measuring` in `/api/status`: % observed of 50 or more).
A district where none measures on the three latest steps that have a file is written "sensor feed outage" (`outage`; one step at
0% is not enough: districts 6 and 8 had 20 to 30 minutes of it on days they measured), and a district whose
newest step is more than 30 minutes old has its age written beside it. Before 1 January 2027 the page did not
say this: district 4 (Bay Area) has had no measuring loop since 30 December 2026 10:25 Pacific and district 8
(San Bernardino / Riverside) none since 1 January 2027 01:40, while their 5-minute files kept coming with 0%
observed, and the top line showed only "sensor data to" the newest step of any district, with nothing stale;
the outage was visible only as hundreds of collisions marked "no working sensor".

**Direction along the road.** Everything measured "upstream" of a place (the stretch of the delay, the head and
tail of a queue, a sign before a collision) needs to know which way the postmiles grow. They were taken to grow
north and east everywhere. The station table says otherwise for three routes (`explain.reversed_routes`: at
least 5 stations, spread along the signed axis, correlation of postmile and coordinate of -0.9 or under): on
**I-580** and **I-780** they grow westward, on **SR-71** southward (correlation -0.999 over 178 and 56 stations,
-1.000 over 6). Until 1 January 2027 the delay of a collision on those routes was measured on the stretch behind
it. On a copy of the data, at 30 December 10:20 (district 4 still measuring), 4 of the 9 collisions on I-580
changed: the delay now of the four went from 1.06 / 6.75 / 26.93 / 7.41 to 17.38 / 4.72 / 5.98 / 14.73
vehicle-hours and their places in the list from 30 / 8 / 1 / 6 to 2 / 10 / 9 / 4; the 99 collisions on other
routes kept every value, and 24 of them moved in rank because those four did. At the newest step of the copy
(1 January 12:40) no ranked row changed (no loop measures on these routes now); 10 collisions on SR-71 changed
their delay since the log. The explanations of the alarms on these routes use the same sense and changed too:
the reviewer found 13 of 15 events there changed (head, tail or class; the count of "nothing logged nearby,
strong" went from 12 to 11 and the class counts moved by 1 or 2) and checked them against the coordinates.
SR-70, signed east and west where it runs north, cannot be judged this way and is left as it was.

### The tiers

| tier | what it is | who says "collision" |
|---|---|---|
| Logged collisions (fused) | a collision in the highway patrol log on a stretch with sensors, plus measured impact | the police log |
| Confirmed | score at least 4.02 at the start of a run, speed at most 60% of usual, occupancy step 0.05 | nobody: a sensor alarm |
| Monthly / weekly / daily | score over a fixed threshold, meant to allow about one false alarm per station per month / week / day (measured rates: the table above) | nobody: a sensor alarm |

An alarm is the first 5-minute step of a run over the threshold; a run ends after 30 minutes under it. Alarms of
neighbouring stations (same route and direction, within 2 miles, at most 15 minutes apart) are merged into one
event. The page shows logged collisions and confirmed events by default; the other levels are behind a toggle.

**The order of the logged collisions: delay now.** `roadwatch/triage.py` measures, for every logged collision
with a route and a direction, the vehicle-hours traffic is losing in the newest 5-minute step on its side of the
road, from 0.5 mile downstream of the collision to 5 miles upstream: at every measuring station (% observed at
least 50), flow x (1 / speed - 1 / usual speed) x the miles the station covers (half-way to its measuring
neighbours, at most 1 mile to each side), where traffic is slower than usual. The page shows it as
vehicle-hours lost per hour and sorts by it, largest first, with a rank. It is the delay of the whole stretch:
two collisions in one queue both carry it. Beside it, not ranked by, `delay_now_split_vh` gives the equal
share: a station-step on the stretch of several collisions logged in the last 3 hours is split equally between
them, and log entries of one collision (same road, within 2 miles and 30 minutes) count once. A collision is ranked for 3 hours after its
log and only when the measuring stations cover at least half of the 5.5 miles with one of them near the scene;
the others come after the ranked ones, never mixed in, with the reason ("no working sensor", "waiting for
data"). Among those with no working sensor, the ones with blocking reported in the first 5 minutes
come first (see "Beside the impact" below). When the road text names no direction, the slower side is measured and the entry says so. The page asks
for the logged collisions of the last 3 hours, so it holds every ranked one and numbers them 1, 2, 3 ...; with a
district chosen the numbers are the places inside that district (`rank` in `/api/fused` counts over the state).
It has no fitted weight: it is a measurement against the usual profile, so recurring congestion is taken out
once, through the usual speed, and whatever else slows that stretch is counted as if it were the collision's.
What it takes from the study below: the distances and the 3 hours are design constants of that study's plan, and
one choice of method (the newest single step, not a sum of the last few) was picked on its September-October
2024 span, before its test.

What is known about this order was measured once, on another year, in a study of its own
([`../research/impact-triage`](../research/impact-triage/results.md): plan, results, scripts; table in
[`../RESULTS.md`](../RESULTS.md), section 17). Its data: the highway
patrol dispatch log of 2024 and the sensor arrays of XTraffic 2024 (Gou et al., TraffiDent / XTraffic,
[Kaggle `gpxlcj/xtraffic`](https://www.kaggle.com/datasets/gpxlcj/xtraffic),
[GitHub](https://github.com/XAITraffic/XTraffic); **CC BY-NC 4.0**: credit required, non-commercial use only).
The numbers quoted here and under the list are derived statistics of that dataset and carry its licence; that
licence is also why only the measurement is in the product and not the model the study fitted. The result:
on November and December 2024, 13,297 logged collisions with sensors, looked at 10 minutes after the log, the
first 5% of the order held 37% (32 to 44) of the delay of the following three hours, against 17% (14 to 21) when
sorting by the log alone, and half of that delay was in the first 18 collisions a day (13 to 24) instead of 46.
Limits: only 53% of logged collisions had the sensors; the order reads the state of the road more than the
collision (about a third of the heaviest cases were congestion that was there anyway, and the collisions that
turn heavy from free flow are not found by it); the study had a postmile for every entry and merged the log
entries of one collision, where this list interpolates the postmile and shows every entry; and nothing of it
has been confirmed on 2026 data. For that test the product now
stores, per fused collision, one row in `data/triage.jsonl` at the first cycle at or after log + 10 minutes
(the delay, its equal share, stations used and class as they stood at the step of the logged minute, and the log fields), the
coded lines of the dispatcher's log in `data/incident_details.jsonl` (time, line number and codes such as
"blocking", lanes, "ambulance", a change of type; never the text), keeps the arrays the three-hour outcome
is computed from for 60 days, and writes one row to `data/incident_closes.jsonl` when a log entry leaves the
feed (the time it was last seen, its last type, when five codes were first written; see "Beside the impact"
below).

The class shown on the page is the class **now** (the rule below on the last two measured steps), so it goes
down again when the queue clears; the worst class since the log is named beside it and is the one alerts and the
scoreboard use.

Fused impact, measured at the measuring stations of the same route and direction within 3 km, from the step
before the logged time to now (at most 3 hours after the log, as long as a collision keeps its rank; the page
lists the logged collisions of the last 3 hours): a station is *slow* at 80% of its usual speed or less. **Slowing** = some station slow.
**Queue** = two or more neighbouring stations slow at once, or one station at 50% of usual or less for 10
minutes. **Blocked** = a station at 15 mph or less and at most 50% of usual for 10 minutes. Also shown: speed
now against usual, the lowest speed since the log, the queue in stations and km, minutes of slow traffic,
whether traffic recovered, and whether the sensor model raised an alarm and how many minutes before or after the
log.

### Beside the impact: the log entry, the road, a sign, a sign's travel time, blocking

Five more things stand on the row of a logged collision (`log`, `road_state`, `sign`, `sign_time`, `flags` and
`blocking_5min` in `/api/fused`; the four notes under the list are `notes`). Each says where it comes from; none is a verdict.
The evidence for them is thin and is named with each: the 2024 study for the road state, and two to three
holiday days of this installation's own data (30 December 2026 to 1 January 2027, a storm, New Year's night) for
the sign and the blocking marker (the counts are also in `RESULTS.md`, section 19, of the public repository).

**Log entry open or closed.** The collector remembers which incidents were in the highway patrol feed at the last
good fetch (`data/incidents_open.json`). When one is no longer there, a row goes to `data/incident_closes.jsonl`:
the last fetch that still held it (`last_seen`), the first without it (`gone`), its last type, and the codes
below. The entry closed between `last_seen` and `gone`; the width of that window is `gone` minus `last_seen`
(one round of 4 minutes when the collector ran without a gap, longer after downtime or a back-off). A fetch that fails, or a feed that comes back empty or cut,
closes nothing. The row on the page says "log entry open" or "closed after 11:42", and the type now when it
changed. This is stored from 1 January 2027 on: an entry that had left the feed before has no state, and how long
log entries last has not been measured here yet.

**Still slow / flowing again.** For a collision with a measuring station at the scene, `roadwatch/triage.py`
reads the road from the loops at every step since the log: a *queue* is a measuring station between 0.5 mile
downstream and 2 miles upstream of the collision at 80% of its usual speed or less. "Still slow": a queue that
began within 60 minutes of the log was there in the last 15 minutes. "Flowing again": it has been gone for 15
minutes (with the time it ended and the minutes since the log). "No queue" is not shown. The badge does not
depend on the log entry: it stays after the entry closes, for the 3 hours the collision is listed, and goes back
to "still slow" if the queue returns. It is the "back to usual" rule of the 2024 study
(`research/impact-triage`), read at the newest step instead of once in hindsight.
What that study measured (highway patrol log of 2024 with the XTraffic sensor data, Gou et al., **CC BY-NC 4.0**),
and what it means for the badge:

- **About half of these queues are background traffic.** A queue by this rule was seen at 47% of logged
  collisions and at 26% of moments with nothing logged. The badge says the road is slow at the scene, not that
  the collision is why.
- **The log seldom tells when the road is clear.** Of 29,279 collisions with a queue in the first hour, over all the
  months of 2024 the study used (22 March to 31 December), the log
  entry closed within 10 minutes of the loops' return to usual in 18%, at least 10 minutes earlier in 54%
  (median 37 minutes early) and at least 10 minutes later in 27.5% (median 36 minutes late); 7.5% had not
  recovered in 3 hours.
- **How long a visible queue lasts**, 2,545 collisions of the study's test span (November and December 2024)
  with a queue visible 10 minutes after the log:

  | minutes after the log | 30 | 60 | 90 | 120 |
  |---|---|---|---|---|
  | still slow | 70% | 46% | 28% | 18% |

  This is a table over all such collisions, shown as a static note. It is not a clock for one collision: a
  model for the minutes to clear was off by 38 minutes on average in that study, against 42 for "always the
  median".

None of this has been confirmed on 2026 data. The close times needed for it are stored only since 1 January 2027.

**Shown on a Caltrans sign.** `fuse.match_signs` marks a logged collision when a message sign with a crash text
(CRASH, COLLISION, ACCIDENT, INCIDENT) fits a strict rule: same route; the direction the log names (a log entry
without a direction cannot match); the sign from 0 to 10 km upstream of the collision along the road; the text
first seen from 10 minutes before to 120 minutes after the log; a text that names another road ("CRASH W-80" on a
sign of route 580) does not count; and one sign text counts for one collision, the nearest ahead of it. The row
then shows the sign's own words, with "lanes blocked, shown on a Caltrans sign" when the text names blocked lanes
and "shown on a Caltrans sign" otherwise. The 10 km are the distance signs already had in the explanation of
alarms; it was not tuned (on the stored days 8 km gives 24 collisions, 10 km 25, 13 to 16 km 28).
On the stored days (30 December 2026 14:02 to 1 January 2027 11:18, 45 hours; 75 sign texts with a known start;
2,243 logged collisions in the fused tier, 1,334 of them with no working sensor at the log):

| | |
|---|---|
| collisions with a sign, strict rule | 25: 2 on 30 December (10 hours), 18 on 31 December, 5 on 1 January (11 hours); about 13 a day |
| of them with no working sensor | 17 of 25 |
| share of the no-sensor collisions that get a sign | 17 of 1,334 (1.3%); with sensors 8 of 909 (0.9%) |
| the text names blocked lanes | 20 of 25 |
| sign first seen after the log | median 22 minutes (quartiles 11 to 30); never before the log |
| the loose match first tried (same route, 25 km, any direction, the latest collision in 120 minutes) | 46 collisions; the strict rule keeps 15, drops 31 (14 other direction, 5 farther than 10 km, 4 sign downstream, 3 the sign went to a nearer collision, 2 another route named in the text, 2 not in the fused tier, 1 no direction in the log) and adds 10 |
| by chance: the same rule with the sign times moved one day earlier / later | 1 collision from 31 texts (8 without the move) / 1 from 38 (16 without) |

Those counts were made with two faults in the reader, both mended on 1 January 2027. The incident texts of
districts 3, 8, 11 and 12 were not read at all: these four write "True" where the others write "true" for a sign
in service, and the reader took only the second (at 12:38 that day it kept 55 incident texts; with both
spellings, at 12:55, 70). And a sign was known by its index alone, which every sign of district 12 shares ("1";
four of district 11 share one too), so the texts of one such district would have fallen into one row. Signs are
now told apart by district, index, route, direction and name; the rows stored before hold these fields and are
read as before.

So the sign is a second source for very few collisions, most of them where no sensor works (district 4: 14 of
the 25), it comes later than the log, and about one match in ten could be chance. Whether a sign marks a
heavier collision was not measured: too few of them have a loop outcome.

**Sign travel time.** Some message signs show minutes to places ahead ("DUBLIN 10 MIN", "MINUTES TO: / WATT
15"). The product fetched that feed every cycle and dropped these messages until 1 January 2027; it now keeps
them (`context.py`): one series per sign and destination, one stored row per change
(`data/sign_times/<day>.jsonl`, kept with the outcome arrays), each with `lowest`: the lowest minutes that
series showed in the last 14 days. It stands for free flow; it is a lowest value, not a usual one, and the page
gives it only once the sign has been read on 5 days (`lowest_days`). A logged collision gets `sign_time` when a
sign stands upstream of it on the same route, in the direction the log names, and the collision lies on the
sign's stretch (`fuse.match_sign_times`), for 3 hours after the log and while the sign shows the time. The row
then reads like "Sign travel time, not tested: 18 min to CA-91 · lowest in 14 days 16 · 2 min more than at the
log · sign 2.4 miles before". **It is shown in the row only where no loop measures** (class "no working sensor")
**and only for the matches that may be shown** (`shown`, below); the API carries every match. **It gives no rank
and no class: it has not been tested** (`RESULTS.md`, section 20, of the public repository).

- Where the stretch ends is not in the feed. When the destination (or the road of a "VIA I-15 TO" line) is a
  route number and stations of that route stand within 2.5 km of the sign's road ahead of it, the stretch ends
  at that junction (`end_by` "junction"). Otherwise it is the lowest minutes at 65 mph along the sign's own
  road ("minutes"), which is wrong past the junction when the place is reached over another road: on 1 January
  a collision on I-10 west in Los Angeles County matched "Devore" on a sign 32 miles before it.
- **What the page shows** (`shown`): a stretch that ends at a junction; or a stretch by the minutes when the
  sign stands at most 5 miles before the collision and its lowest minutes have seen 5 days. The rule comes from
  an independent review of the first version on 1 January 2027, a small sample with the geography judged by
  hand: 38 of 231 matches of 24 hours were on the wrong road (16.5%; among the collisions with no working
  sensor 15 of 134, 11.2%), and 3 of the 44 rows then shown (7%), all on stretches by the minutes (38 of 170),
  none of the 61 that end at a junction. Under the rule the same review found none wrong among 72 shown over 24
  hours, which still allows up to 5.1% (upper 95% bound). The cost is about two rows in three. With
  several matches the order is: those that may be shown, the nearest sign, on one sign the junction before the
  minutes, then the destination the sign names first (the third line of a three-line sign is often a place on
  another road). `miles_before` is a difference of postmiles and understates the distance where the postmiles
  of a route jump.
- A dry run on a copy of the data, 1 January 2027, a holiday, 13:43 to 13:45 Pacific (2 readings): 65 signs
  showed 164 series (district 4: 34 signs, district 8: 17, district 3: 13, district 7: 1); 25 series end at a
  junction, 131 by the minutes, 8 stand on roads without stations. Of the 688 collisions of the last 24 hours
  with no working sensor, 136 lay on a stretch (district 4: 54 of 108; district 8: 80 of 217; district 7: 2 of
  304); of the 765 others, 85. For 33 of the 136 the collision was at most 3 hours old and the sign showed a
  time: the first version showed all 33 (district 8: 30, district 4: 3); the rule above shows 13, all in
  district 8 and all ending at a junction. No sign had been read on 5 days; with 5 days it would show 14 of
  the 33, and 47 of the 136 over 24 hours (district 4: 14 of 54; district 8: 31 of 80).
- What was seen about the minutes themselves, the same day (60 readings over 118 minutes): of 33 collisions
  with sign minutes before and after, 4 rose by 2 minutes or more (12%), against 10.8% of 1,001 moments with no
  collision. No effect shown, and too few to show one.
- For the test, the row of `data/triage.jsonl` at log + 10 minutes holds `sign_times`: every series whose
  stretch holds the collision, shown or not, with or without loops, with the minutes then, at the logged
  minute, `lowest`, `lowest_days`, `end_by`, `miles_before` and `shown`, so that the test can filter.
  The test (does the rise over free flow rank the delay of the next three hours where loops measure it) was
  written down before any row existed: `research/sign-times/plan.md` in the public repository. It needs 10
  ordinary weekdays, and loops and signs in the same place: on 1 January only district 3 had both.

**Blocking reported in the first 5 minutes.** The coded lines of the dispatcher's log (no text is kept) are
summed up per incident: when "blocking", a number of lanes blocked, "lanes open", an ambulance and a SigAlert
were each first written, and when this installation first saw that line (`flags`; stored in the close row, and
as known 10 minutes after the log in `data/triage.jsonl`). A collision with a "blocking" line written at most 5
minutes after the logged minute carries the marker. **It is a second sort key only among the collisions with no
working sensor** (logged in the last 3 hours): those come first in that group. Where sensors measure, the order
by delay is unchanged. The evidence, one holiday night (31 December 2026 17:20 to 1 January 2027 07:45, 319
collisions with a loop outcome): the 103 with early blocking (32%) held 50% of the delay of the three hours
after the log; 17 of 103 were in the heaviest tenth, against 15 of 216 without. Those counts were made before the
reading of the lines was tightened: a line that denies or doubts it ("not blocking", "no lanes blocked", "unk if
blkg", "not sure if blocking") no longer counts, and "blkd" now does. The stored rows hold no text, so the counts
could not be made again; on the one copy of the feed kept with its text (83 collisions, 1 January 2027) 3 lines
lost the code and 2 gained it, and the marker went from 18 collisions to 16 (2 lost, none gained). The rule was
not fixed before looking, and no rule on these lines reached a precision worth a tier of its own. The first "blocking" line came
a median of 2 minutes after the log; "lanes open" followed "blocking" for only 38 of 390 collisions, so the log
tells when the lanes reopened for about one in ten.

### Every alarm event explained

`roadwatch/explain.py` gives each event a head (the most downstream slow measuring station of its queue) and a
tail, looks for causes on the same route, and names one class, the first that applies:

| class | rule |
|---|---|
| collision logged | near rule: a highway patrol collision within 3 km, logged from 30 minutes before to 60 after |
| queue of an incident downstream | head rule: an incident from 1 km upstream to 10 km downstream of the head, same direction, logged from 120 minutes before to 60 after (a collision found this way outranks another incident nearby) |
| other incident logged | near rule with another incident type, or a message sign up to 10 km upstream of the head showing an incident text |
| road works | a lane closure the crew reported in place, overlapping the stretch from 1 km upstream of the tail to 3 km downstream of the head |
| recurring congestion | the station was this slow (at most 1.1 times the event's speed) within 10 minutes of this clock time on at least 3 of the last 7 days of the same type (Monday to Friday, or weekend) |
| unexplained | none of the above |

The card and the alert show the class and the rule that found it. Events classed as road works or recurring
congestion are never alerted. A blind check of camera stills did not help to tell real from false alarms, so
cameras stay for the human eye only. None of these distances and windows was tuned on data; `docs/fusion.md`
holds the replay of 30 December 2026 through this logic, before and after.

### Unexplained, strong: nothing logged nearby when the alarm came out

Events of the monthly level or stricter that were unexplained when they came out (no class applied with the
incidents logged up to 10 minutes after the alarm) form the tier **unexplained, strong**. The name says that
nothing was logged nearby at that moment. It does not say that something happened which nobody has reported.
Each is followed for 90 minutes and the scoreboard, `/api/scoreboard` and `/api/status` count:

| count | rule |
|---|---|
| an incident was logged later, wide rule (`incident_logged_later`) | near rule (3 km, same route) or head rule (up to 10 km downstream of the queue head), logged from 10 to 90 minutes after the alarm; with the median minutes from the alarm to that entry (`minutes_to_entry_median`: the time to the next entry nearby, **not a lead over the first call**) |
| an incident was logged at the place (`followed_at_place`) | within 800 m of the event's station, same route and direction (or no direction in the log), logged from 10 to 60 minutes after the alarm. A log entry without a route cannot count |
| the wide rule without its head rule (`followed_nearby`) | near rule alone (3 km, same route), logged from 10 to 90 minutes after the alarm: the part of the wide count that the reference below can be compared with |
| without an alarm (`chance`) | what the counts give by chance, two ways: at every other station at the same minutes (`other_stations`); and at the event's own station at the same clock time on the other days of the same type, up to 21 days away, that the stored log covers (`other_days`). In both, a moment counts only where the station was measuring, had no alarm of any tier in the hour before, and nothing was known by the near rule. A place without an alarm has no queue head, so `nearby` is the near rule alone (compare it with `followed_nearby`, not with the wide count) and `at_place` is the rule of the row above. A share is given from 200 moments on, otherwise only the counts |
| nothing logged: traffic recovered, or still slow after 90 minutes | as before |

The other-stations reference keeps the clock and the weather and loses the place; busy places alarm more and
are logged more, so it flatters the alarms. The other-days reference keeps the place; it needs days of stored
log and of stored sensor data, cannot see a time when the collector was down, and is short in the first weeks.

**What is known about such alarms was measured once, on another year**
([`../research/sensors-first`](../research/sensors-first/results.md): plan written before the numbers, results,
scripts; [`../RESULTS.md`](../RESULTS.md), section 18). Data: the highway
patrol dispatch log of 2024 and the sensor arrays of XTraffic 2024 (Gou et al., TraffiDent / XTraffic,
[Kaggle `gpxlcj/xtraffic`](https://www.kaggle.com/datasets/gpxlcj/xtraffic),
[GitHub](https://github.com/XAITraffic/XTraffic); **CC BY-NC 4.0**: credit required, non-commercial use only;
the numbers below are derived statistics of that dataset and carry its licence). December 2024, 8 districts
(not San Diego), the monthly level of that study's model, levels fixed on November 2024:

- 48% of the monthly-level alarm events had nothing logged within 3 km on any road in the 90 minutes before
  (100 a day).
- **2.9% of those (95% interval 2.3 to 3.4) were followed by a log entry at the place within 60 minutes**
  (800 m, same route and direction). The same place and clock on other weeks: **1.6%**. Equally slow moments
  at the same station that the model did not flag: **2.0%**. For collisions alone: 1.4% against 0.7% and 1.3%.
- **About half of the alarms never followed had a log entry elsewhere**; for 27% an incident had been logged
  farther down the same road before the alarm, so the station was in its queue. 18% were the tail of usual
  congestion. About 4 in 100 were a sustained slowdown starting at the station with nothing logged anywhere
  near; whether those were real events cannot be told without pictures.
- No level, however strict, came near one half: the best of 142 settings on November (12%) gave 0 of 43 in
  December.
- Read one by one, 6 of 30 followed alarms looked like an event the sensors saw first.

Limits: one dataset, one winter month, another model and another station set than this product's; the study's
"nothing logged" is wider than the product's (3 km on any road against the product's rules on the same route)
and its grace is 5 minutes, not 10; the logged minute is the call, not the event. On the product's own first
33 hours (two days of storm) none of its 33 unexplained strong events had an entry at the place within 60
minutes, while its wide rule counted 16 of 32; other stations at the same minutes reached 11% under the 3 km
rule with no alarm at all. A test on the product's own data needs about 1,500 such alarms and three weeks of
stored log before them.

### Threshold drift

Fixed thresholds drift with the traffic of the week (the research test saw 1.4 to 2.2 times the allowed
false-alarm rate). `roadwatch/drift.py` holds a label-free budget tracker from the research handover: the
threshold of a level is the quantile of the scores of the 7 days before that flags the same share of steps as on
the days the thresholds were set on. It lags by design: inside a holiday week it still follows the normal days
before. It is switched by `budget_share.enabled` in `model/manifest.json` (`--fixed-thresholds` overrides); the
days before the installation ran are scored from the archive with `python -m roadwatch.drift --bootstrap`.
**It is off in the shipped manifests**: replayed for the previous default on 30 December 2026 with the
Christmas week as its history it lowered all three thresholds and moved the false-alarm rates further from
their targets (1.60 / 0.343 / 0.133 against 1.36 / 0.285 / 0.107 with the fixed thresholds; `docs/fusion.md`).
Replayed on 1 to 14 December 2026 it gave 0.948 / 0.185 / 0.045 against 1.038 / 0.189 / 0.045 on nine districts
and 0.874 / 0.187 / 0.050 against 0.721 / 0.126 / 0.030 on the six test districts (allowed 1.000 / 0.143 /
0.033): no clear gain. It was not replayed for the present default. Its score history is kept per model: when
the model changes, the old model's history is set aside.

### The live scoreboard

For each sensor tier, measured on this installation's own data (`roadwatch/evaluate.py` states the rules):
precision of events under both rules, named (near rule: a logged collision within 3 km on the same route from 30
minutes before to 60 minutes after; head rule added: or up to 10 km downstream of the queue head from 120
minutes before; only events at least 60 minutes old), the share explained by each class, collisions found (shown as "not known
yet" under 100 collisions in range), false alarms per station per day, alarms by incident type, delay, share of
events with a camera. Intervals are 95% bootstrap intervals. For the fused tier: how many logged collisions fell
into each impact class and how often the sensor model also raised an alarm.

### Cameras

For each event the page shows the nearest Caltrans cameras in service on the same route within 2 km (up to 3),
so a person can look before believing an alarm. The browser loads the still straight from Caltrans, with credit;
roadwatch never downloads, stores, crops, enlarges or analyses a picture. `screenshot.png` was taken with the
camera host blocked, so it holds no camera picture.

### Alerts

Alerts go to **the operator's own channels only**. Sending them to police, fire or civil defence needs their
agreement and a validated false-alarm rate first; this prototype has neither. Every alert text starts with
"research prototype, unverified alarm".

- In the page: a checkbox (off by default, remembered by the browser) for a browser notification and a short
  sound; choose logged collisions with a queue or blocked (default), blocked only, any slowing, confirmed
  sensor alarms, or strong sensor alarms with nothing logged nearby (the unexplained tier; its notification
  says "nothing logged nearby yet" and promises no unreported event).
- Outgoing webhook: copy `config.example.json` to `config.json` (not committed) and set `enabled`, `format`
  (`generic`, `discord` or `telegram`) and the address. `tiers` (default `["fused"]`; also the sensor tiers by
  name and `"unexplained"`) and `min_severity` (default `"queue"`) choose what is sent. A sensor event classed as
  road works or recurring congestion is never sent; every sensor alert names its class. One POST per event, once, also across restarts; at most `max_per_hour` (default
  12), the rest are written down as dropped. `python run.py --test-alert` sends one test message. The body
  carries time, route, direction, place, coordinates, speeds, tier, the tier's measured precision with its count
  (or "not measured yet"), the nearest incident, camera addresses and a link to the page.

## Choosing, swapping or retraining the model

The detector loads whatever `model/manifest.json` names: a model file (checked against its sha256 before it is
opened), the station table, the tiers and the test records shown on the page. Other models sit beside it as
`model/manifest_NAME.json` and are chosen at the start, for every part of the product at once:

```
python run.py --model r2          # the previous default (fitted on 1-21 November 2026)
python run.py --model round1      # the first model (districts 4, 7, 12)
python run.py --model xt203       # the research model trained on XTraffic 2024: non-commercial use only
```

(or set the environment variable `ROADWATCH_MANIFEST=NAME`, which also works for `python -m roadwatch.detect`
and the other parts). When the model changes, the old model's alarms are set aside
(added to `data/alarms_<old model>.jsonl`), the last day is scored again and the page shows the new model's records.

`--model xt203` needs two things that a plain checkout does not have: the `xgboost` package (`pip install -r
requirements-xt203.txt`; 3.2.0 is the version tested here, the booster was trained with 3.4.1; it is not in
`requirements.txt`) and the booster file `model/xt203_e51_days203_big.json` (14 MB; sha256 in the manifest),
which is not published with this repository because of its licence. Without them the start stops with a
message that says which one is missing. This model reads its own usual values (the same weekday of the 6 weeks
before), so the first start downloads 54 archive files for a day instead of 27.

To take a new model from the research scripts:

```
python -m roadwatch.model --adopt frozen2.json --pkl work/model_NAME.pkl
```

then enter the new model's own test numbers in the manifest by hand (they are emptied on purpose).

The default model was fitted with those scripts' inputs and model type on 1 to 30 November, 600 trees, learning
rate 0.05, 63 leaves (the scripts as they are fit 1 to 21 November with 200 trees, 0.1, 31 leaves).

To retrain from the archive, `training/` holds the research scripts as they were on 2026-12-30 (not exercised by
this folder's tests; they also need `pyarrow`, `scipy` and `numba`). Set `ROADWATCH_ARCHIVE_ROOT` (a folder with
`data/<daily archive files>` and the CCRS crash file `crashes_2026.csv`) and `ROADWATCH_LIVE_ROOT` (a folder with
`vds_config.xml.gz`), then:

```
cd training
python 00_parse.py && python 01_build.py && python 02_profile.py     # archive -> arrays, station table, usual profile
python 04_cache.py && python 05_fit.py --r2 noD                      # inputs, fit, validation numbers
python 07_freeze.py --r2 noD && python 15_hp.py                      # thresholds and the confirmed tier -> frozen2.json
```

`training/plan.md` is the study plan, written before any number was computed: spans, definitions, the rule for
success. The sealed-test script also scores the 2017 models and is not included here.

## Tests

```
python -m unittest discover -s tests
```

95 tests, run on 2027-01-01 (Windows, Python 3.11, without `xgboost`): 91 pass and 4 are skipped (2 need the
research booster, its two score files and `xgboost`, 2 need a research folder; the count with those installed
was not taken again).
They cover the parsers on saved samples of the real feeds (sensors, incidents, archive, cameras, lane closures,
message signs), the detector writing every alarm once (also after a restart and after a crash), the tier rules,
the merging into events, the scoreboard ("not known yet", no number without a count), the fused impact
classes (the worst since the log, and the class now going down again), the explanation of events (head and
tail, each class, what was known at the alarm, the follow-up under the wide rule and at the place, the chance
reference at other stations and on other days), the budget tracker, the cameras, the alerts
(once per event, rate limit with the worst class first, formats, classes that are never sent) and every JSON
endpoint of the server. `tests/test_triage.py` covers the delay now on a small made-up road (the side of the
road for N, S, E and W, upstream and downstream, stations that do not measure or have no usual speed, the
equal share and the entries of one collision, when there is no number), the order of the fused list with the
unranked last, the page's 3-hour request holding every rank without a gap, the direction inferred when the log
names none, the row stored once 10 minutes after the log and the reason it gives, the two retentions, and the
log lines kept as codes without their text. `tests/test_evaluate.py` covers the matching of alarms to the log
(window edges, radius, a log that is not in time order) and what a cycle may hold in memory: the resampling in
blocks gives the numbers of one draw and stays small, the readers of the incident log and of the alarms keep the
rows of their period and count the whole file, alarms are read back as far as the events of the period need and
no further, the scoreboard is handed no row from before its period, the rows of the last hours are held without
the older ones, and the detector remembers the alarms of the last 23 days only.
`tests/test_roadstate.py` covers the strict match of a message sign (direction, route, a road named in the text,
upstream only, the 10 km, both ends of the time window, one sign text for one collision), the codes summed up per
incident from the coded lines (first mention, first seen, an ambulance that was declined; blocking that is
denied or doubted is not blocking), the close row (written
once when the entry leaves the feed, with its last type, also across a restart; nothing when a fetch fails or the
feed comes back empty or cut) and the states of the road (still slow, flowing again after 15 minutes, a queue
that returns, steps that are not known, a queue that begins after the first hour). Two more tests in
`tests/test_triage.py` cover the order with the blocking marker (only among the collisions with no working
sensor, not in another class without a rank, only for 3 hours) and the row as built (log state, road state kept after the entry closed, sign).
`tests/test_signtimes.py` covers the travel times on message signs: the reading of 13 real signs of 1 January
2027 (the header "MINUTES TO", "VIA ... TO", a slash inside a destination, numbers written against a road
name also with 100 minutes and more, words of a delay that are not a travel time, and signs that show chain
control, a slogan on two pages, nothing, or are out of service), one stored row
per change with the lowest minutes over 14 days, the day files leaving with the outcome arrays, five real signs
of district 12 that share the index "1" (incident texts and travel times kept apart; a row stored under the old
key carried on), the routes whose postmiles grow west or south (a made-up one, and the three of the station
table), and the match of a collision to a stretch (direction, route, sign upstream, inside and outside, the
junction rule, what the page may show, the order of several matches). Two more tests in `tests/test_triage.py`
cover the minutes in the list and in the row stored at log + 10 (with and without loops, no rank and no class
moved, nothing carried when the sign was not read for 15 minutes) and the share of stations measuring per
district (observed under 50% is not measuring; an outage needs three steps at 0).

**Equality with the research scorer.** `tests/research_equality.py` ran the research scorer and roadwatch on the
same 446 live files of 2026-12-30: 166,326 scores, largest difference 0.0; the usual profiles built from the raw
archive are identical; the 2,333 alarms (3 of them confirmed) are the same (`docs/equality.json`).
`tests/test_equality.py` repeats the comparison on a saved two-hour case of district 5 (5,564 scores) without the
research folder. That proof was made with the previous default (`--model r2`). For the present default the same
research scorer was run with the new model file put in its place, on the saved case only (5,564 scores, checked
by the same test).

**The research model's inputs.** `tests/test_xt.py` checks that `roadwatch/features_xt.py` returns the 127
inputs of the research function, value for value, on 5,784 saved rows of 9 December 2026, and that two hours of
saved live files score like the research code path (5,564 scores, to 1e-5).

## Sources and licences

| what | where | terms as read on 2026-12-30 |
|---|---|---|
| 5-minute station data, live and archive; station table | [Caltrans PeMS feeds](https://pems.dot.ca.gov/) (`/feeds/D<n>/Data/5min/`, `/feeds/clhouse/`, `/feeds/vds_config.xml`) | open without login; Caltrans [conditions of use](https://dot.ca.gov/conditions-of-use): information on its sites is "considered in the public domain" unless marked otherwise |
| incident log | California Highway Patrol via [Caltrans QuickMap](https://quickmap.dot.ca.gov/) (`/data/chp-only.kml`) | same conditions; only number, type, logged time, road text and coordinates are kept, and codes read from the dispatcher's lines (time, "blocking", lanes, "ambulance" ...); never the dispatcher's free text; and when an entry leaves the feed, the time it was last seen and its last type |
| camera lists and stills | [Caltrans CWWP2](https://cwwp2.dot.ca.gov/documentation/cctv/cctv.htm) | "available for integration into your application", no charge; stills are loaded by the browser, not stored |
| lane closures; message signs | Caltrans CWWP2 [lane closure system](https://cwwp2.dot.ca.gov/documentation/lcs/lcs.htm) and [message signs](https://cwwp2.dot.ca.gov/documentation/cms/cms.htm) | the same sentences as for the cameras ("available for integration into your application", no charge, conditions of use) |
| travel times shown on message signs (the same feed, kept since 2027-01-01) | Caltrans CWWP2 [changeable message signs](https://cwwp2.dot.ca.gov/changeable-message-signs.html) | as read by the source hunt of 2027-01-01 (`RESULTS.md`, section 20, of the public repository): "These files are available for integration into your application ... There is no charge for the use for this data."; Caltrans [conditions of use](https://dot.ca.gov/conditions-of-use): "information presented on this website, unless otherwise indicated, is considered in the public domain." |
| collision reports used to fit and test the model | California Crash Reporting System (CCRS), 2026 file | not redistributed here; only counts appear |
| training data of the opt-in research model (`--model xt203`); the 2024 measurement quoted for the order of the logged collisions (the note under the list, `fuse.RANKING_NOTE`); the 2024 measurement quoted for the unexplained strong tier (the note in the scoreboard, `explain.FOLLOW_NOTE`) | XTraffic 2024 (Gou et al., TraffiDent / XTraffic; [Kaggle `gpxlcj/xtraffic`](https://www.kaggle.com/datasets/gpxlcj/xtraffic), [GitHub](https://github.com/XAITraffic/XTraffic)) | CC BY-NC 4.0: credit required, **non-commercial use only**. No XTraffic data is in this folder. The model fitted on it is treated here as non-commercial too: it is never the default, its manifest says so, and its file is not published with this repository. The quoted percentages are derived statistics of that dataset; the delay measurement itself holds no XTraffic data and no fitted weight |
| map tiles | © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors, ODbL; tiles from `tile.openstreetmap.org` under its [tile usage policy](https://operations.osmfoundation.org/policies/tiles/) | attribution on the map; fine for light use, use your own tile source for heavy use |
| map library | [Leaflet](https://leafletjs.com/) 1.9.4, copy in `web/vendor/leaflet/` | BSD 2-Clause |
| this code | | Apache License 2.0 (`LICENSE`) |

**What the licence of the research model means for you.** The code here is under the Apache License 2.0, which
allows commercial use. The research model does not come under those terms: use it, and alarms made with it,
for research and other non-commercial purposes only, and credit the XTraffic authors. Whether a licence on
data binds a model fitted on it is not settled; this folder takes the careful reading. The default model and
the two older ones were fitted on Caltrans and CCRS data only and carry no such limit.

This folder redistributes three small pieces of Caltrans data: `model/stations.csv` and `model/stations_xt.csv`
(the station table with the neighbour order used in training, by each model's rule), the test samples in
`tests/fixtures/` (the ones under `xt/` are 2026 Caltrans values with the model inputs computed from them; the two
files that hold scores of the research model, `booster_scores.npz` and `live_expected.npz`, are not published and
the tests that read them are skipped without them), and nothing else. This is a reading of
published terms, not legal advice; check before redistributing more.

No names, no plates, no vehicle descriptions are collected. The collector asks one request at a time, names
the project in its user agent and backs off when a feed fails.

## What it does not do

- It does not detect most collisions, and most of its sensor alarms are not collisions.
- It does not lower the false-alarm rate by explaining: an explained alarm is still an alarm. On 30 December
  2026 a quarter to a third of the events stayed unexplained (`docs/fusion.md`).
- It does not prove a cause: "queue of an incident downstream" means an incident was logged within 10 km ahead
  and 2 hours before, nothing more.
- It does not find events before they are reported: an unexplained strong alarm is an alarm with nothing
  logged nearby, and on the 2024 archive 97 in 100 of those got no log entry at the place within the hour.
- It does not verify anything: the fused tier repeats the police log, the sensor tiers are statistics.
- It does not say when a road is clear: "flowing again" is the loops at the scene, about half of the queues it
  follows are background traffic, and a sign or a blocking code on a row is a second hint, not a confirmation.
- It does not notify any agency, and must not be wired to one as it is.
- It does not look at camera pictures.
- It does not cover city streets, ramps, districts 1, 2 and 9, or stations that are not measuring.
- It does not keep the model fresh: the default model was fitted on November 2026 and its thresholds placed on
  1 to 14 December 2026.
