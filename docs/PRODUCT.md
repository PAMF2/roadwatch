# Roadwatch, the product: how it runs and what it shows

This is the product's own description. The summary of all studies is in [`../README.md`](../README.md).

![The live page: map of alarms and logged collisions, side list, scoreboard](screenshot.png)

Roadwatch reads the open 5-minute loop-sensor feed of Caltrans for nine districts (about 10,000 mainline stations),
compares every station with its usual traffic, and shows on a live map:

1. **Logged collisions with measured impact** (the "fused" tier): every collision in the California Highway
   Patrol's public incident log that lies on a freeway stretch with sensors, with what the sensors measure there
   (speed now against usual, queue length, minutes of slow traffic) and the nearest roadside camera.
   The police log is the source of truth here, so this is not a detection by roadwatch.
2. **Sensor alarms** (four tiers, strictest first: confirmed, monthly, weekly, daily): places where a model sees
   traffic change in a way that often follows a collision, before or without any log entry.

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
Windows only); at most 2 CPU threads; about 150 MB of disk per day kept (14 days by default, `--keep-days`).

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
`--test-alert`. Each part also runs alone: `python -m roadwatch.collect`, `.profile`, `.detect`, `.evaluate`,
`.cameras`, `.server`, `.model`. Stop with Ctrl+C and start again at any time: nothing is fetched, scored,
written or alerted twice.

## What was measured, and its limits

All numbers below come from the research study behind the model (`research/2026-crash-reports`) (records in `model/manifest.json`); the page
shows them beside what this installation measures live. "Found" = an alarm on a station within 800 m on the same
route, from 5 minutes before to 30 minutes after the police-reported time. "False alarm" = no recorded collision
within 3 km and 90 minutes; the rate is per measuring station per day.

**The model that ships** (`model_r2_noD_030405060708101112`): gradient boosting on speed, flow, occupancy, the
station's usual profile and three neighbours each way; fitted on 1 to 21 November 2026, nine districts;
thresholds set on 22 to 25 and 30 November. **Sealed test: 1 to 14 December 2026, six districts (3, 5, 6, 8, 10,
11), 839 collisions in range, opened once on 2026-12-30.** Their December had not been scored; their November was
in the fit and in the thresholds, and the same fourteen days had been opened once for districts 4, 7, 12 (see the
audit, `research/2026-crash-reports/audit/audit.md`).

| level | collisions found (95% interval) | false alarms per station per day (allowed) | alarms that found a recorded collision | median delay |
|---|---|---|---|---|
| daily | 33.6% (30.0 to 37.0), 282 of 839 | 0.721 (1.000) | 388 of 34,432 (1.1%) | 8 min |
| weekly | 26.3% (23.2 to 29.6), 221 of 839 | 0.126 (0.143) | 323 of 6,992 (4.6%) | 10 min |
| monthly | 17.5% (14.7 to 20.5), 147 of 839 | 0.030 (0.033) | 214 of 1,905 (11.2%) | 11 min |

On the same test the 2017 model with thresholds set again found 33.7 / 19.9 / 12.0%, the classic rule "speed
under usual" 30.5 / 18.6 / 9.1%, and alarms moved to other weeks (no skill) 12.7 / 3.3 / 0.8%.

**The confirmed tier** (score at least 3.78, speed at most 60% of usual, an occupancy step of 0.05 against the
next station) was aimed at half of its events being recorded collisions. It reached that only on the days it was
chosen on (16 of 32 events). **On the sealed test 14 of 51 events had a recorded collision within 800 m and 30
minutes (27%, interval 16 to 42%), 23 of 51 within 3 km (45%), and it found 15 of 839 collisions (1.8%).**
Settings aimed at 70, 80 and 90% precision were not reached at all. So "confirmed" means "the strictest sensor
tier", not "verified".

**An earlier model** of the same design, fitted on districts 4, 7 and 12 only, is kept as
`model/manifest_round1.json` with its own sealed test (1 to 14 December, those three districts, 1,142 collisions):
39.7 / 28.7 / 16.3% found at 1.18 / 0.230 / 0.044 false alarms per station per day.

Limits you should know before reading the map:

- **Most collisions leave no clear mark in 5-minute data.** In the earlier sealed test 62% of collisions showed
  any sign in speed, occupancy or flow at the nearest station within 30 minutes, and the same places showed such
  a sign on 35% of other weeks.
- **Only about half of the collisions near a station are in range.** For the rest no station within 800 m was
  measuring (about 45% of station-steps are filled in by PeMS, not measured).
- **The crash file used as truth is incomplete** (about 75 to 82% of a usual month when the study ran), so some
  "false alarms" are real crashes, stalls, debris or road works. False-alarm rates are upper bounds.
- **The live numbers use another yardstick**: the highway patrol incident log, which holds what was phoned in,
  with the time the call was logged. Live and test columns are shown side by side but are not the same measure.
  On the first afternoon (30 December 2026, 09:35 to 13:20, a holiday week, 404 station-days) the live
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
the interval; traffic runs to larger postmile for N and E; the feeds keep their layout.

## How it works

```
 Caltrans PeMS 5-minute feed            CHP incident log (QuickMap)        Caltrans camera lists
 9 districts, last ~35 min online       all open incidents                 once a day
            |                                    |                                  |
      collect.py  ---------------------------> data/live/*.gz, data/incidents.jsonl, data/cameras.json
            |
 PeMS daily archive --> profile.py --> usual speed, occupancy, flow of every station (3 earlier same weekdays)
            |                |
      detect.py: features.py (inputs) + model.py (model/ bundle: scores, tiers)
            |        --> data/state/score_*.npy, data/alarms.jsonl   (one line per station, time, tier)
            |
   +--------+-----------------------+-------------------------------+
   |                                |                               |
 evaluate.py                     fuse.py                        notify.py
 alarms against the log:         logged collisions + measured   optional webhook to the
 precision, found share,         impact + model alarm + camera  operator's own channel
 false alarms, delay             data/fused.json                data/alerts.jsonl
 data/scoreboard.json
   |                                |
   +---------- server.py + web/ ----+----> http://localhost:8787  (map, lists, scoreboard; JSON under /api/)
```

`run.py` runs these steps in one process, one after the other, every 4 minutes, and serves the page from a
second thread.

### The tiers

| tier | what it is | who says "collision" |
|---|---|---|
| Logged collisions (fused) | a collision in the highway patrol log on a stretch with sensors, plus measured impact | the police log |
| Confirmed | score at least 3.78 at the start of a run, speed at most 60% of usual, occupancy step 0.05 | nobody: a sensor alarm |
| Monthly / weekly / daily | score over the threshold that allowed about one false alarm per station per month / week / day on the threshold days | nobody: a sensor alarm |

An alarm is the first 5-minute step of a run over the threshold; a run ends after 30 minutes under it. Alarms of
neighbouring stations (same route and direction, within 2 miles, at most 15 minutes apart) are merged into one
event. The page shows logged collisions and confirmed events by default; the other levels are behind a toggle.

Fused impact, measured at the measuring stations of the same route and direction within 3 km, from the step
before the logged time to now (at most 2 hours after the log): a station is *slow* at 80% of its usual speed or less. **Slowing** = some station slow.
**Queue** = two or more neighbouring stations slow at once, or one station at 50% of usual or less for 10
minutes. **Blocked** = a station at 15 mph or less and at most 50% of usual for 10 minutes. Also shown: speed
now against usual, the lowest speed since the log, the queue in stations and km, minutes of slow traffic,
whether traffic recovered, and whether the sensor model raised an alarm and how many minutes before or after the
log.

### The live scoreboard

For each sensor tier, measured on this installation's own data (`roadwatch/evaluate.py` states the rules):
precision of events (share with a logged collision, and with any incident, within 3 km on the same route from 30
minutes before to 60 minutes after; only events at least 60 minutes old), collisions found (shown as "not known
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
  sound; choose logged collisions with a queue or blocked (default), blocked only, any slowing, or confirmed
  sensor alarms.
- Outgoing webhook: copy `config.example.json` to `config.json` (not committed) and set `enabled`, `format`
  (`generic`, `discord` or `telegram`) and the address. `tiers` (default `["fused"]`) and `min_severity` (default
  `"queue"`) choose what is sent. One POST per event, once, also across restarts; at most `max_per_hour` (default
  12), the rest are written down as dropped. `python run.py --test-alert` sends one test message. The body
  carries time, route, direction, place, coordinates, speeds, tier, the tier's measured precision with its count
  (or "not measured yet"), the nearest incident, camera addresses and a link to the page.

## Swapping or retraining the model

The detector loads whatever `model/manifest.json` names: a model file (checked against its sha256 before the
pickle is opened), the station table, the tiers and the test records shown on the page. To switch to the earlier
model, copy `model/manifest_round1.json` over `model/manifest.json` and restart: the old alarms are set aside and
the last day is scored again. To take a new model from the research scripts:

```
python -m roadwatch.model --adopt frozen2.json --pkl work/model_NAME.pkl
```

then enter the new model's own test numbers in the manifest by hand (they are emptied on purpose).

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

19 tests, run on 2026-12-30 (Windows, Python 3.11): 18 pass, 1 is skipped unless the research folder is given.
They cover the three parsers on saved samples of the real feeds, the detector writing every alarm once (also
after a restart and after a crash), the tier rules, the merging into events, the scoreboard ("not known yet",
no number without a count), the fused impact classes, the cameras, the alerts (once per event, rate limit,
formats) and every JSON endpoint of the server.

**Equality with the research scorer.** `tests/research_equality.py` ran the research scorer and roadwatch on the
same 446 live files of 2026-12-30: 166,326 scores, largest difference 0.0; the usual profiles built from the raw
archive are identical; the 2,333 alarms (3 of them confirmed) are the same (`docs/equality.json`).
`tests/test_equality.py` repeats the comparison on a saved two-hour case of district 5 (5,564 scores) without the
research folder.

## Sources and licences

| what | where | terms as read on 2026-12-30 |
|---|---|---|
| 5-minute station data, live and archive; station table | [Caltrans PeMS feeds](https://pems.dot.ca.gov/) (`/feeds/D<n>/Data/5min/`, `/feeds/clhouse/`, `/feeds/vds_config.xml`) | open without login; Caltrans [conditions of use](https://dot.ca.gov/conditions-of-use): information on its sites is "considered in the public domain" unless marked otherwise |
| incident log | California Highway Patrol via [Caltrans QuickMap](https://quickmap.dot.ca.gov/) (`/data/chp-only.kml`) | same conditions; only number, type, logged time, road text and coordinates are kept, never the dispatcher's free text |
| camera lists and stills | [Caltrans CWWP2](https://cwwp2.dot.ca.gov/documentation/cctv/cctv.htm) | "available for integration into your application", no charge; stills are loaded by the browser, not stored |
| collision reports used to fit and test the model | California Crash Reporting System (CCRS), 2026 file | not redistributed here; only counts appear |
| map tiles | © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors, ODbL; tiles from `tile.openstreetmap.org` under its [tile usage policy](https://operations.osmfoundation.org/policies/tiles/) | attribution on the map; fine for light use, use your own tile source for heavy use |
| map library | [Leaflet](https://leafletjs.com/) 1.9.4, copy in `web/vendor/leaflet/` | BSD 2-Clause |
| this code | | Apache License 2.0 (`LICENSE`) |

This folder redistributes three small pieces of Caltrans data: `model/stations.csv` (the station table with the
neighbour order used in training), the test samples in `tests/fixtures/`, and nothing else. This is a reading of
published terms, not legal advice; check before redistributing more.

No names, no plates, no vehicle descriptions are collected. The collector asks one request at a time, names
the project in its user agent and backs off when a feed fails.

## What it does not do

- It does not detect most collisions, and most of its sensor alarms are not collisions.
- It does not verify anything: the fused tier repeats the police log, the sensor tiers are statistics.
- It does not notify any agency, and must not be wired to one as it is.
- It does not look at camera pictures.
- It does not cover city streets, ramps, districts 1, 2 and 9, or stations that are not measuring.
- It does not keep the model fresh: thresholds were set on five days of November 2026.
