# Live test of the XTraffic-trained detector: PRELIMINARY

Built 2026-12-30 17:52:13 machine time by `eval_live.py`. Model and thresholds frozen on 2024 data (`frozen.json`); nothing is tuned on live data. Alarms: `alarms.jsonl` (written by `score_live.py`).

- Scored span: 2026-12-30 09:40 to 2026-12-30 13:45 Pacific (median 3.9 hours per district; the first hour of files only fills the 60-minute history). Mainline stations: 10073; scored at some step: 5183; measuring (not estimated by PeMS, % observed > 0): 5183; scored with the profile model (GB): 5056, the rest with the profile-free model (GBnf).
- CHP feed read up to 2026-12-30 13:51 Pacific. An alarm is settled when the feed covers 90 minutes after it.
- Differences from the 2024 test, forced by the live data: the route and direction of an incident come from its place line (no place line or no route in it: left out); the second label has no duration, so plain traffic hazards are not in it; "other weeks" does not exist yet, so the no-skill line moves the collisions by 1 to 3 hours either way (same place, same alarms); intervals are a bootstrap over collisions grouped by clock hour.

## Measuring stations (values estimated by PeMS are treated as missing, as in training)

Collisions logged in the span: 343; without a place line: 13; place line without a route: 74; **in range** (station within 800 m, same route and direction, window covered): **79**. Second-label incidents in range: 88. Sensor-days: 667; clear and settled: 281.

| level (2024 threshold) | collisions | found -15..+30 min (interval) | found 0..+30 | no skill: moved 1-3 h | no skill: random times | second label found | false alarms per sensor per day, main, settled (allowed) | strict rate | alarms; matched a near collision | delay quartiles min |
|---|---|---|---|---|---|---|---|---|---|---|
| day | 79 | 24 = **30.4%** (24.3% to 40.4%) | 25.3% | 10.9% (n=258) | 18.0% | 31.8% | 1.423 (1.000); 400 of 908 settled alarms | 2.005 | 1399; 61 | 4 / 8 / 12 |
| week | 79 | 15 = **19.0%** (7.8% to 27.8%) | 19.0% | 2.3% (n=258) | 7.4% | 20.5% | 0.327 (0.143); 92 of 262 settled alarms | 0.520 | 380; 33 | 9 / 13 / 16 |
| month | 79 | 10 = **12.7%** (6.8% to 15.6%) | 12.7% | 1.6% (n=258) | 3.6% | 13.6% | 0.124 (0.033); 35 of 111 settled alarms | 0.171 | 134; 20 | 17 / 20 / 22 |

## High-precision levels (thresholds and confirmation rules frozen on November 2024)

Alarm events = alarms on the same route and direction, at most 3 km and 15 minutes apart, merged. Matched = (a) a collision, (b) any incident, with a place line naming the same route, within 3 km, logged from 30 min before to 60 min after the event. Only events the feed covers for 60 minutes are counted. Chance = the same events against the log moved by 1 to 3 hours either way.

| level | alarm events (settled) | events per day | matched any incident (b) | chance b | matched collision (a) | chance a | collisions in range found (main measure) |
|---|---|---|---|---|---|---|---|
| p70 | 8 | 59 | 5 = 62.5% | 32.8% | 3 = 37.5% | 18.8% | 1 of 79 = 1.3% |
| p80 | 3 | 22 | 3 = 100.0% | 45.8% | 2 = 66.7% | 25.0% | 1 of 79 = 1.3% |
| p90 | 1 | 7 | 0 = 0.0% | 0.0% | 0 = 0.0% | 0.0% | 0 of 79 = 0.0% |

**Reading**: 79 collisions in range on measuring stations. Fewer than 100: no verdict; the shares above are not yet evidence either way.
Add about 8-10 minutes (publication delay of the feed, seen by the first version) to every delay.

