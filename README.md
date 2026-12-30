# Roadwatch: live freeway collisions and alarms for California (research prototype)

![The live page: map of alarms and logged collisions, side list, scoreboard](docs/screenshot.png)

Roadwatch reads the open 5-minute loop-sensor feed of Caltrans (nine districts, about 10,000 mainline stations) and
the public incident log of the California Highway Patrol. On a live map it shows:

1. **Logged collisions with measured impact**: each collision in the police log on a stretch with sensors, with what
   the sensors measure there (speed against usual, queue, minutes of slow traffic). The police log says "collision";
   roadwatch only measures.
2. **Sensor alarms**: places where a model sees traffic change in a way that often follows a collision.

This repository holds the product (root) and every study behind it (`research/`), including the ones that failed.
All of it was made on one day, 2026-12-30.

An AI coding agent (Claude, anthropic/claude-fable-5-2) wrote this. No person has reviewed the code yet.

## Quick start

```
git clone https://github.com/PAMF2/roadwatch.git && cd roadwatch
pip install -r requirements.txt
python run.py
```

Then open <http://localhost:8787>. Python 3.11. Run so far on Windows only. The first scores come about half an
hour after a cold start. Details, options and how the page works: [`docs/PRODUCT.md`](docs/PRODUCT.md).

## Results

One row per sealed test. "Sealed" = the model and thresholds were frozen in a file, then the period was scored once.
"Found" = share of collisions in range with an alarm at a station within 800 m, at thresholds that were set to allow
one false alarm per station per day / week / month. The false-alarm rate actually obtained is in brackets (allowed:
1.000 / 0.143 / 0.033 per station per day). Intervals and full tables: [`RESULTS.md`](RESULTS.md).

| study | data | sealed period | collisions in range | found, day / week / month level (false alarms obtained) | best baseline | no skill | who checked it |
|---|---|---|---|---|---|---|---|
| First version | 325 Bay Area sensors, speed only; crash reports | June 2017 | 334 | 41.3 / 23.4 / 15.3% (0.81 / 0.142 / 0.031) | rule "speed under usual": 30.5 / 12.0 / 6.9% | 15.9 / 3.4 / 1.3% | own scripts only |
| Crash reports 2026, round one | PeMS archive, districts 4, 7, 12; crash reports | 1-14 Dec 2026 | 1,142 | 40.0 / 28.6 / 17.3% (1.368 / 0.238 / 0.049) | 2017 model, thresholds set again: 34.3 / 18.5 / 11.7% | 15.8 / 3.3 / 1.0% | re-scored by the CPU-network study, same row; no audit |
| Crash reports 2026, round two (**the model that ships**) | PeMS archive, districts 3, 5, 6, 8, 10, 11; crash reports | 1-14 Dec 2026 | 839 | 33.6 / 26.3 / 17.5% (0.721 / 0.126 / 0.030) | 2017 model, thresholds set again: 33.7 / 19.9 / 12.0% | 12.7 / 3.3 / 0.8% (harder: 15.9 / 6.0 / 1.4%) | independent audit: confirmed, no leak found |
| Dispatch log 2024 | XTraffic, 8 districts; highway patrol log | Dec 2024 | 9,774 | 31.4 / 22.5 / 14.9% (0.622 / 0.112 / 0.029) | rule "speed under usual": 24.9 / 12.0 / 5.7% | 12.7 / 3.2 / 0.9% | own scripts only |
| Dispatch log 2024, GPU round: stack of booster and corridor network | same | July 2024 | 8,863 | 34.8 / 26.4 / 16.8% (0.600 / 0.145 / 0.034) | booster alone: 33.1 / 24.6 / 15.6% | 14.1 / 4.6 / 1.3% | run log only; no written report, no audit |
| Program search, frozen candidate | PeMS archive, district 4; crash reports | 1-14 Dec 2026 | 705 | 36.9 / 25.4 / 15.6% (1.292 / 0.208 / 0.038) | plain booster: 33.3 / 27.8 / 18.2% | 15.8 / 4.6 / 0.7% | own scripts only |
| CPU corridor network + booster, rolling thresholds | PeMS archive, districts 4, 7, 12; crash reports | 1-14 Dec 2026 | 1,142 | 36.5 / 28.3 / 18.8% (1.208 / 0.241 / 0.057) | booster, same threshold method: 39.1 / 28.2 / 18.3% | 14.3 / 3.4 / 0.8% | own scripts only |

How to read it:

- The rows are not like for like. The time window is 5 minutes before to 30 after the recorded time for crash
  reports, and 15 minutes before to 30 after the logged minute for the dispatch log. False alarms are counted
  against collisions only (crash reports) or against any logged incident (dispatch log).
- "In range" means a station within 800 m was measuring. In round one that is 1,142 of 2,478 collisions near a
  station; in round two 839 of 1,275.
- Round two is not a test on new places. The six districts' November was in the fit and in the thresholds; only
  their December had not been scored. The same fourteen days had been opened once for districts 4, 7, 12, and two
  choices (which days set the thresholds, no lane inputs) were made after that result. There is one opening mark
  and no version history.
- Round two beats the baselines at the weekly and monthly levels only. At the daily level it does not (33.6%
  against 33.7% for the 2017 model).
- The pooled false-alarm rate of round two hides two districts: 8 and 11 run at 2.2 to 2.5 times the allowed rate
  at the weekly and monthly levels.
- Most alarms match no recorded collision: in round two 1.1% / 4.6% / 11.2% of alarms found one.
- The median alarm comes 8 / 10 / 11 minutes after the recorded time (round two), counting a value as known 5
  minutes after its stamp. The delay of the public feed (about 8 minutes, observed) is not included.
- Every sealed test is one period: one fortnight or one month.

## High precision: 90% was not reached anywhere

Asked: can a strict tier be right nine times in ten?

- **Best measured: 85.9% of alarm events had any logged incident** within 3 km and from 30 minutes before to 60
  after (interval 77.1 to 93.3%; 80.4% had a collision). That was at **3.0 events per day over 8 districts, 92 events
  in December 2024, 0.84% of the logged collisions**. Chance alone gives 17%. The 90% target was not reached on the
  November days used to choose the setting (81.0% there); the setting kept was the most precise one seen.
- GPU round, July 2024: the stack gave 83.8% (78 to 90) at 4.8 events per day, 1.28% of logged collisions. Its 90%
  target was also not reached on November (84.2%).
- Crash reports 2026, the shipped "confirmed" tier: aimed at 50%, measured **27%** on the sealed test (14 of 51
  events, interval 16 to 42%; 45% with a 3 km match). Targets of 70, 80 and 90% were not reached on validation.
- Program search, district 4: 77.0% (67.7 to 87.5) at 4.4 events per day, with a wider match (any recorded crash
  within 3 km). 90% and 80% were not reached on validation.

So a very strict tier is right about four times in five against the dispatch log, and it then covers about 1% of
collisions. Against crash reports no tier came close.

## What did not help

- **Corridor network on CPU** (7 stations x 95 minutes): alone 22.7% at the weekly level against 28.2% for the
  booster; stacked with the booster +0.1 point at the weekly level and -2.5 at the daily level (interval -4.3 to
  -0.9). 1,142 collisions.
- **Corridor network on GPU** (9 stations x 90 minutes, dispatch log): alone 20.9% against 23.9% for the booster on
  November, and 23.2% against 24.6% on sealed July (-1.4 points, interval -2.2 to -0.5). Stacked with the booster it
  did add a little on sealed July: +1.7 / +1.8 / +1.2 points (intervals 0.9 to 2.5, 1.3 to 2.4, 0.8 to 1.6). That
  small gain is the only positive result among the network trials, and it has no written report or audit yet.
- **Program search** (22 candidate programs): the frozen candidate was not shown to be better at the daily and
  weekly levels (+3.5, interval 0.0 to +6.9; -2.4, -5.2 to +0.4) and was worse at the monthly level (-2.6, -4.6
  to -0.5). 705 collisions.
- **Inputs from recent papers** (fundamental diagram, change point, shock wave, recurrent part removed): at the
  weekly level +0.2 / +0.2 / -1.3 / -2.3 points; no interval lies above zero. Validation only, 522 collisions.
- **Rolling thresholds** (follow the last 7 days): the false-alarm rate ended at 1.21 / 1.69 / 1.73 times the target
  in December, against 1.37 / 1.66 / 1.48 for fixed thresholds.
- **Lane inputs**: -0.1 point at the weekly level on the sealed test (interval -1.6 to +1.3).
- **Blind camera check**: alarms kept when the camera showed an incident or congestion were right 18% of the time
  (6 of 33, interval 9 to 34%) against 14% for the alarm alone (27 of 187, 10 to 20%). No gain shown. One rainy
  morning, one judge.
- **Reinforcement-learned alarm policy** (2017 data): 18.6% against 23.4% for a plain threshold at the weekly level
  (-4.8 points, interval -8.1 to -1.5).

## What limits it

- **Most collisions leave no clear mark at the nearest sensor.** In the dispatch-log study 35.4% of collisions in
  range slowed a near sensor by 20% or more (interval 32.5 to 38.2%), and the same places did so on 16.4% of other
  weeks. In the 2017 study it was 41% against 22%. Of the visibly slowed ones the 2024 model found 57 / 48 / 33%.
- **About half of the mainline stations are estimates, not measurements.** Observed: on the first live afternoon
  5,183 of 10,073 mainline stations were measuring; in the sealed tests about 1,910 of 5,281 (round one) and 2,943
  of 4,800 (round two) measured per day. A collision next to an estimated station cannot be found.
- **Crash reports are about 75 to 80% complete** when a study runs (the owner's figure; assumed, not measured
  here). 15% of the crash rows of the test days have no usable coordinates (measured by the audit). Some "false
  alarms" are therefore real crashes, and precision against crash reports cannot be shown above about 75 to 80%.
- **Thresholds drift.** Thresholds set in a holiday week gave 1.4 to 2.2 times the allowed rate in December (round
  one). On the first live afternoon the product ran at 1.39 / 0.325 / 0.131 false alarms per station per day, two to
  four times its test rates (a holiday week, 404 station-days).
- **It is late.** Add about 8 minutes of feed delay to a median of 8 to 11 minutes. Dispatch usually knows sooner.

## What is running now

Started, no result yet, so no number is claimed for any of them:

- a check of the 30-second per-lane raw data of PeMS (does finer data show more collisions?);
- an automatic research loop that proposes and scores changes under a fixed evaluator;
- a second-stage "verifier" that tries to raise the precision of the strict tier (dispatch log, August 2024 kept
  sealed);
- a camera model trained on roadside stills.

## What it is not

- It is not validated for dispatch. Nothing is sent to any agency, and it must not be wired to one as it is.
- A sensor alarm means "unusual slowdown here", never "collision here".
- The "confirmed" tier is the strictest sensor tier, not a verified one.
- It does not look at camera pictures. The page links the nearest Caltrans camera so that a person can look.
- It does not cover city streets, ramps, or districts 1, 2 and 9.

## Sources and licences

| what | where | terms |
|---|---|---|
| 5-minute station data, live and archive; station table | [Caltrans PeMS feeds](https://pems.dot.ca.gov/) | open without login; Caltrans [conditions of use](https://dot.ca.gov/conditions-of-use) |
| incident log (live) | California Highway Patrol via [Caltrans QuickMap](https://quickmap.dot.ca.gov/) | same conditions; not redistributed here |
| crash reports 2017 and 2026 | California Crash Reporting System (CCRS), dataset `ccrs` on [data.ca.gov](https://data.ca.gov) | "Other (Public Domain)" as stated there; not redistributed here, only counts appear |
| PEMS-BAY speeds (2017 study) | [Zenodo record 5146275](https://zenodo.org/records/5146275) | CC BY 4.0; not redistributed here |
| XTraffic 2024: sensors and dispatch log (2024 studies) | Gou et al., TraffiDent / XTraffic, [Kaggle `gpxlcj/xtraffic`](https://www.kaggle.com/datasets/gpxlcj/xtraffic), [GitHub](https://github.com/XAITraffic/XTraffic) | **CC BY-NC 4.0**, research use only; cited and linked, no file copied here |
| camera lists and stills | [Caltrans CWWP2](https://cwwp2.dot.ca.gov/documentation/cctv/cctv.htm) | loaded by the browser, never stored; no still is in this repository |
| map tiles | © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors, ODbL | attribution on the map |
| map library | [Leaflet](https://leafletjs.com/) 1.9.4 in `web/vendor/leaflet/` | BSD 2-Clause |
| this code and text | | Apache License 2.0 (`LICENSE`) |

This repository holds no raw data beyond small feed samples used by the tests (`tests/fixtures/`). It does hold three small pieces of Caltrans data: `model/stations.csv` (station
table), the feed samples in `tests/fixtures/`, and the model files in `model/`. The models trained on XTraffic are
not included. The terms are a reading of the published pages on 2026-12-30, not legal advice.

## Repeat a study

Each folder under `research/` has its plan (written before the numbers), its results, its figure and its scripts.
The data is not included; [`research/README.md`](research/README.md) says what to download, where to put it and
which commands to run for each study.

| folder | what |
|---|---|
| `research/2017-first-version` | June 2017, 325 sensors; also the reinforcement-learned alarm policy |
| `research/2026-crash-reports` | both rounds, the transfer check, and the audit in `audit/` |
| `research/2024-dispatch-log` | December 2024, and the GPU round in `gpu-round/` |
| `research/program-search` | 22 candidate programs under one evaluator |
| `research/cpu-network-and-thresholds` | corridor network on CPU, rolling thresholds |
| `research/arxiv-inputs` | papers read and four input groups tried |
| `research/camera-blind-check` | blind check of camera stills (text and numbers only) |
| `research/techniques-survey` | notes on methods and open data |

Tests of the product (use `unittest`; `pytest` is not supported because it also collects the research scripts): `python -m unittest discover -s tests` (19 tests; on 2026-12-30, Windows, Python 3.11: 18
pass, 1 is skipped because it needs the research data).
