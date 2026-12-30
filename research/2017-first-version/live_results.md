# Live test — PRELIMINARY

Built 2026-12-30 14:53 machine time. Model `PFff` and thresholds frozen from 2017 (`frozen_live.json`); nothing tuned on live data. Definitions: `plan.md` sections 13-15.

- Scored span: 2026-12-30 09:40:00 to 2026-12-30 10:40:00 Pacific (1.0 hours). Mainline stations: 10081; scored at the last step: 10080; measuring (not imputed): 3833.
- Highway patrol collisions logged inside the span (with 15 min before and 30 min after covered): 32; without a place line: 2; place line without a route: 4; **in range of a measuring mainline station: 9** (counting imputed stations too: 14).
- A file was on disk a median 11 minutes after the end of its interval (17 District 4 files; the collector looks every 4 minutes, so this is an upper bound). Delays below are counted at the end of the interval; add this to get the real alarm time.

**Rule (plan section 15): not known yet — 9 collisions in range, 100 needed; at the observed rate (36.0 per hour of usable span) about 3 more hours.**

## Measuring stations only (the main measure)

| level (2017 threshold) | collisions in range | detected within 30 min after the log (interval) | no skill: same alarms, collisions moved 1-3 h (n) | no skill: moved whole days (n) | no skill: uniform | detected from 15 min before the log (interval) | false alarms per station per day, settled (allowed) | alarms per station per day | verdict |
|---|---|---|---|---|---|---|---|---|---|
| 1 per day | 9 | 2 = **22.2%** (1.4% to 54.2%) | n/a (0) | n/a (0) | 15.1% | 2 = 22.2% (1.4% to 54.2%) | n/a (1.000) | 1.013 | not known yet |
| 1 per week | 9 | 1 = **11.1%** (0.8% to 32.5%) | n/a (0) | n/a (0) | 6.5% | 1 = 11.1% (0.8% to 32.5%) | n/a (0.143) | 0.176 | not known yet |
| 1 per month | 9 | 0 = **0.0%** (0.0% to 0.0%) | n/a (0) | n/a (0) | 0.0% | 0 = 0.0% (0.0% to 0.0%) | n/a (0.033) | 0.085 | not known yet |

## Secondary: imputed station-steps included

| level (2017 threshold) | collisions in range | detected within 30 min after the log (interval) | no skill: same alarms, collisions moved 1-3 h (n) | no skill: moved whole days (n) | no skill: uniform | detected from 15 min before the log (interval) | false alarms per station per day, settled (allowed) | alarms per station per day | verdict |
|---|---|---|---|---|---|---|---|---|---|
| 1 per day | 14 | 2 = **14.3%** (0.9% to 34.8%) | n/a (0) | n/a (0) | 16.8% | 3 = 21.4% (1.1% to 41.8%) | n/a (1.000) | 0.892 | not known yet |
| 1 per week | 14 | 1 = **7.1%** (0.5% to 20.9%) | n/a (0) | n/a (0) | 5.9% | 1 = 7.1% (0.5% to 20.9%) | n/a (0.143) | 0.162 | not known yet |
| 1 per month | 14 | 1 = **7.1%** (0.5% to 20.9%) | n/a (0) | n/a (0) | 4.2% | 1 = 7.1% (0.5% to 20.9%) | n/a (0.033) | 0.067 | not known yet |

## Alarms (measuring stations)

| level | alarms in the span | settled (feed seen 90 min after) | of the settled: no incident within 3 km and 90 min (false) | nearest incident a collision | hazard | weather or flooding | closure or works | fire | other | not yet settled | false-alarm rate if unsettled alarms are counted now |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 per day | 202 | 0 | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) | 202 | 0.690 |
| 1 per week | 35 | 0 | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) | 35 | 0.093 |
| 1 per month | 17 | 0 | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) | 17 | 0.036 |

A match within 3 km and 90 minutes happens often by chance where incidents are dense; it is a description, not a detection.

## Delay, wide window (alarm time minus logged time, minutes; negative = sensors first)

| level | detected (wide) | quartiles 25 / 50 / 75 | share before the log | -15 | -10 | -5 | 0 | 5 | 10 | 15 | 20 | 25 | 30 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 per day | 2 | 13 / 14 / 16 | 0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 1 per week | 1 | 17 / 17 / 17 | 0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 1 per month | 0 | n/a | n/a | | | | | | | | | | |

## Day and rush hour (only groups with at least 30 collisions)

| level | group | collisions | detected within 30 min after (interval) |
|---|---|---|---|
| 1 per day | rush hour | 4 | too few |
| 1 per day | other hours | 5 | too few |
| 1 per day | day | 9 | too few |
| 1 per day | night | 0 | too few |
| 1 per week | rush hour | 4 | too few |
| 1 per week | other hours | 5 | too few |
| 1 per week | day | 9 | too few |
| 1 per week | night | 0 | too few |
| 1 per month | rush hour | 4 | too few |
| 1 per month | other hours | 5 | too few |
| 1 per month | day | 9 | too few |
| 1 per month | night | 0 | too few |
