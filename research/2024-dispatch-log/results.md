# Incident detection from PeMS 5-minute sensors, trained on CHP logs (XTraffic 2024): sealed result

Sealed month: **December 2024**, opened once (2026-12-30 17:07:36 machine time) with the model and thresholds frozen on November (2026-12-30 16:27:34; `frozen.json`, hash in `test_opened.json`). Train 22 Sep-31 Oct, validation November. Definitions and the success rule: `plan.md`. Data: XTraffic, CC BY-NC 4.0, research use only. Every number below comes from `06_test.py` -> `results.json` -> `07_report.py`.

- Sensors: 6960 mainline sensors with values, 8 districts, 31 days, 209222 sensor-days; 81% of that time has no incident of any type within 3 km and 90 minutes ("clear").
- Collisions logged by CHP in December: 16083; with a mainline sensor within 800 m on the same route and direction: 12564; **in range** (that sensor reporting): **9774**. Second-label incidents in range: 13019.

## The short answer

**Verdict by the rule fixed in the plan, at 1 false alarm per sensor per week: signal, not a usable detector.** (W1 at least half of the visibly slowed collisions found: 47.9% -> no; W2 December rate at most 1.5 per week: 0.78 per week -> yes; W3 at least twice no-skill and interval of the difference above 0: 22.5% against 3.2%, difference interval 17.9-20.8 points -> yes.)
At 1 per sensor per day: **works** (W1 57.2%, W2 0.62 per day, W3 31.4% against 12.7%).

The model is **GB (boosting, with usual-value profile)**. Wide window = alarm from 15 minutes before to 30 minutes after the logged minute; narrow = 0 to 30 minutes after.

## Main table (December 2024, collisions in range, wide window; 95% interval by day in brackets)

| | **1 per sensor per day** | **1 per sensor per week** | **1 per sensor per month** |
|---|---|---|---|
| **GB (boosting, with usual-value profile)**: share found | 31.4% (29.7-33.0) | 22.5% (20.8-24.2) | 14.9% (13.4-16.4) |
| - narrow window (0 to +30 min) | 25.0% (23.8-26.2) | 19.7% (18.2-21.2) | 13.9% (12.6-15.2) |
| - interval by sensor (wide) | 30.2-32.7 | 21.4-23.7 | 14.0-15.9 |
| - no skill: other weeks (a2) / random times (a1) | 12.7% / 9.5% | 3.2% / 2.7% | 0.9% / 0.9% |
| - false alarms per sensor per day obtained, main definition (interval) | 0.622 (0.530-0.712); allowed 1.000 | 0.112 (0.091-0.131); allowed 0.143 | 0.029 (0.024-0.033); allowed 0.033 |
| - strict: alarms with no collision within 800 m and 30 min, per sensor per day | 0.883 | 0.204 | 0.063 |
| - alarms; share that matched a near collision | 189595; 2.5% | 45825; 6.9% | 15019; 12.7% |
| - share of the visibly slowed collisions found | 57.2% (55.2-59.5) | 47.9% (45.4-50.7) | 33.2% (30.7-35.7) |
| - second label (any blocking incident in range), same alarms; a2 | 29.2% (27.6-30.5); 11.9% | 20.2% (18.7-21.6); 3.0% | 12.8% (11.6-13.9); 0.9% |
| - minus a2, points (interval by day) | +18.7 (17.4-19.8) | +19.4 (17.9-20.8) | +14.0 (12.6-15.4) |
| - minus R1, paired, points (interval) | +6.5 (5.5 to 7.6) | +10.5 (9.3 to 11.6) | +9.2 (8.0 to 10.4) |
| - minus R2, paired, points (interval) | +9.6 (8.5 to 10.8) | +14.0 (12.3 to 15.6) | +11.5 (10.0 to 13.1) |
| - minus CA, paired, points (interval) | +10.9 (9.7 to 12.0) | +12.5 (11.4 to 13.5) | +10.0 (8.9 to 10.9) |
| **GB-nf (boosting, profile-free)**: share found | 29.8% (28.0-31.5) | 22.3% (20.5-23.9) | 13.6% (12.1-14.9) |
| - narrow window (0 to +30 min) | 23.7% (22.5-24.8) | 19.4% (18.0-20.7) | 12.7% (11.4-14.0) |
| - interval by sensor (wide) | 28.6-31.0 | 21.2-23.5 | 12.7-14.5 |
| - no skill: other weeks (a2) / random times (a1) | 12.0% / 8.9% | 3.8% / 3.0% | 1.0% / 0.9% |
| - false alarms per sensor per day obtained, main definition (interval) | 0.567 (0.467-0.662); allowed 1.000 | 0.129 (0.105-0.153); allowed 0.143 | 0.027 (0.022-0.031); allowed 0.033 |
| - strict: alarms with no collision within 800 m and 30 min, per sensor per day | 0.816 | 0.226 | 0.057 |
| - alarms; share that matched a near collision | 175316; 2.6% | 50501; 6.2% | 13683; 12.5% |
| - share of the visibly slowed collisions found | 56.9% (54.7-59.5) | 47.1% (44.9-49.4) | 30.1% (27.4-32.8) |
| - second label (any blocking incident in range), same alarms; a2 | 27.5% (26.0-29.0); 11.3% | 20.1% (18.5-21.5); 3.6% | 11.6% (10.5-12.7); 1.0% |
| - minus a2, points (interval by day) | +17.8 (16.4-19.1) | +18.5 (17.1-19.9) | +12.6 (11.3-13.9) |
| - minus R1, paired, points (interval) | +4.9 (3.7 to 6.0) | +10.3 (9.1 to 11.3) | +7.9 (6.8 to 9.0) |
| - minus R2, paired, points (interval) | +8.0 (6.8 to 9.2) | +13.8 (12.1 to 15.3) | +10.2 (8.7 to 11.7) |
| - minus CA, paired, points (interval) | +9.2 (8.0 to 10.4) | +12.2 (11.2 to 13.2) | +8.7 (7.7 to 9.6) |
| **R1 speed under usual**: share found | 24.9% (23.2-26.5) | 12.0% (10.9-13.1) | 5.7% (5.1-6.4) |
| - no skill: other weeks (a2) / random times (a1) | 11.0% / 9.5% | 2.6% / 2.0% | 0.6% / 0.5% |
| - false alarms per sensor per day obtained, main definition (interval) | 1.040 (0.861-1.226); allowed 1.000 | 0.140 (0.115-0.163); allowed 0.143 | 0.034 (0.029-0.039); allowed 0.033 |
| - strict: alarms with no collision within 800 m and 30 min, per sensor per day | 1.206 | 0.194 | 0.050 |
| - alarms; share that matched a near collision | 255817; 1.4% | 41991; 3.3% | 11061; 5.4% |
| **R2 sudden fall (10 min)**: share found | 21.8% (20.5-23.0) | 8.5% (7.8-9.2) | 3.4% (3.0-3.8) |
| - no skill: other weeks (a2) / random times (a1) | 8.3% / 7.5% | 1.6% / 1.4% | 0.3% / 0.3% |
| - false alarms per sensor per day obtained, main definition (interval) | 0.808 (0.726-0.885); allowed 1.000 | 0.130 (0.116-0.145); allowed 0.143 | 0.028 (0.025-0.031); allowed 0.033 |
| - strict: alarms with no collision within 800 m and 30 min, per sensor per day | 0.939 | 0.161 | 0.034 |
| - alarms; share that matched a near collision | 199500; 1.5% | 34733; 2.9% | 7545; 4.6% |
| **CA California algorithm**: share found | 20.5% (19.3-21.7) | 10.1% (8.8-11.2) | 4.9% (4.1-5.7) |
| - no skill: other weeks (a2) / random times (a1) | 9.8% / 7.6% | 2.8% / 1.6% | 0.7% / 0.4% |
| - false alarms per sensor per day obtained, main definition (interval) | 0.903 (0.835-0.963); allowed 1.000 | 0.114 (0.099-0.128); allowed 0.143 | 0.026 (0.023-0.029); allowed 0.033 |
| - strict: alarms with no collision within 800 m and 30 min, per sensor per day | 1.004 | 0.153 | 0.036 |
| - alarms; share that matched a near collision | 212155; 1.0% | 32878; 2.8% | 7939; 4.9% |
| *First version* (June 2017, 325 sensors, crash reports, window -5 to +30): model / rule R1 / a2 | 41.3% / 30.5% / 15.9% | 23.4% / 12.0% / 3.4% | 15.3% / 6.9% / 1.3% |
| *First version*: false alarms per sensor per day (no collision within 3 km and 90 min); alarms matched | 0.81; 2.2% | 0.142; 5.9% | 0.031; 12.7% |

The two false-alarm definitions differ a lot: the main one forgives any alarm with any logged incident within 3 km and 90 minutes; the strict one counts every alarm without a collision at that sensor. The first version's rate sits between the two (collisions only, but 3 km and 90 minutes), and its window started 5 minutes before the recorded time, not 15: the rows are not like for like.

## Delay (model, alarm time minus logged minute; alarm time = end of the 5-minute interval)

| level | found (wide) | quartiles 25 / 50 / 75 min | before the log | -15..-10 | -10..-5 | -5..0 | 0..5 | 5..10 | 10..15 | 15..20 | 20..25 | 25..30 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| day | 3070 | -3 / 5 / 13 | 29.1% | 292 | 296 | 306 | 549 | 589 | 344 | 303 | 197 | 194 |
| week | 2203 | 3 / 8 / 15 | 17.3% | 106 | 118 | 157 | 326 | 543 | 378 | 263 | 166 | 146 |
| month | 1457 | 9 / 13 / 19 | 8.6% | 34 | 34 | 57 | 85 | 205 | 426 | 294 | 192 | 130 |

Live, a file is public about 8-10 minutes after the end of its interval (seen by the first version); add that to every delay.

## Ceiling: how many collisions leave a mark at all

| mark at a near sensor in the wide window | collisions | same places and clock, other weeks | started in the window | other weeks, started |
|---|---|---|---|---|
| speed 20% under usual | 35.4% (32.5-38.2) | 16.4% | 23.7% (21.7-25.6) | 9.7% |
| speed, occupancy or flow away from usual | 54.1% (52.1-55.9) | 34.3% | 37.4% (35.9-38.9) | 20.7% |

## Apart: rush hour, other hours, day, night (model, wide window; a2 in brackets)

| group | collisions | day | week | month |
|---|---|---|---|---|
| rush hour (Mon-Fri 06-10, 15-19) | 3992 | 37.6% (19.0%) | 28.4% (4.9%) | 19.2% (1.5%) |
| other hours | 5782 | 27.1% (8.4%) | 18.5% (1.9%) | 11.9% (0.6%) |
| day | 4758 | 35.3% (15.0%) | 26.7% (3.6%) | 17.8% (1.0%) |
| night | 5016 | 27.7% (10.6%) | 18.6% (2.7%) | 12.2% (0.8%) |

## High-precision level (plan addition 3; settings frozen on November, `frozen_precision.json`)

Alarm event = alarms on the same route and direction, at most 3 km and 15 minutes apart, merged. Matched = the highway patrol logged (a) a collision, (b) any incident, on the same route within 3 km, from 30 minutes before to 60 minutes after the event. Chance = the same events against the log moved by whole weeks. "Coverable" = with a measuring mainline sensor of the route within 3 km.

December: 16083 collisions logged in the 8 districts, 12498 coverable; 39109 incidents of any type, 29178 coverable.

| setting (score, target) | reached on November? | threshold, k, confirmation | November: events, precision a / b | **December: alarm events (per day, interval)** | **precision b** (interval); chance | **precision a** (interval); chance | collisions found: coverable / all logged | incidents found: coverable / all logged | collisions found, main measure (800 m, -15..+30) | delay to the collision log, quartiles min (share before the log) |
|---|---|---|---|---|---|---|---|---|---|---|
| GB, a >= 70% | yes | 4.91, 2, none | 200, 72.5% / 82.0% | 188 (6.1; 5.0-7.2) | **78.2%** (71.6-84.0); 16.0% | **69.7%** (62.7-76.4); 8.0% | 1.85% / 1.44% | 0.98% / 0.73% | 1.09% | 10 / 15 / 20 (15%) |
| GB, a >= 80% | **no** (highest precision kept) | 4.91, 3, nb | 105, 75.2% / 81.0% | 92 (3.0; 2.3-3.7) | **85.9%** (77.1-93.3); 17.0% | **80.4%** (71.2-87.7); 9.5% | 1.08% / 0.84% | 0.54% / 0.40% | 0.61% | 12 / 18 / 23 (11%) |
| GB, a >= 90% | **no** (highest precision kept) | 4.91, 3, nb | 105, 75.2% / 81.0% | 92 (3.0; 2.3-3.7) | **85.9%** (77.1-93.3); 17.0% | **80.4%** (71.2-87.7); 9.5% | 1.08% / 0.84% | 0.54% / 0.40% | 0.61% | 12 / 18 / 23 (11%) |
| GB, b >= 70% | yes | 4.42, 1, none | 857, 56.8% / 70.2% | 754 (24.3; 21.4-27.3) | **68.2%** (63.8-72.2); 16.4% | **56.6%** (51.7-61.3); 7.8% | 5.74% / 4.46% | 3.18% / 2.38% | 3.87% | 6 / 11 / 17 (16%) |
| GB, b >= 80% | yes | 4.91, 2, none | 200, 72.5% / 82.0% | 188 (6.1; 5.0-7.2) | **78.2%** (71.6-84.0); 16.0% | **69.7%** (62.7-76.4); 8.0% | 1.85% / 1.44% | 0.98% / 0.73% | 1.09% | 10 / 15 / 20 (15%) |
| GB, b >= 90% | **no** (highest precision kept) | 4.42, 2, sig | 155, 72.3% / 82.6% | 136 (4.4; 3.6-5.2) | **79.4%** (71.1-86.6); 17.0% | **69.1%** (59.7-77.1); 8.5% | 1.43% / 1.11% | 0.77% / 0.58% | 0.75% | 11 / 16 / 21 (10%) |
| GBnf, a >= 70% | yes | 4.50, 2, none | 304, 70.7% / 78.9% | 264 (8.5; 7.1-10.0) | **75.0%** (69.8-80.0); 16.6% | **67.8%** (61.0-73.8); 8.3% | 2.49% / 1.93% | 1.30% / 0.97% | 1.54% | 11 / 16 / 21 (11%) |
| GBnf, a >= 80% | **no** (highest precision kept) | 4.76, 3, nb | 102, 74.5% / 78.4% | 85 (2.7; 2.2-3.4) | **80.0%** (70.7-88.5); 16.4% | **71.8%** (60.9-81.9); 7.8% | 0.95% / 0.74% | 0.48% / 0.36% | 0.64% | 13 / 20 / 24 (10%) |
| GBnf, a >= 90% | **no** (highest precision kept) | 4.76, 3, nb | 102, 74.5% / 78.4% | 85 (2.7; 2.2-3.4) | **80.0%** (70.7-88.5); 16.4% | **71.8%** (60.9-81.9); 7.8% | 0.95% / 0.74% | 0.48% / 0.36% | 0.64% | 13 / 20 / 24 (10%) |
| GBnf, b >= 70% | yes | 3.88, 2, none | 669, 62.0% / 72.9% | 633 (20.4; 18.0-23.1) | **71.7%** (67.7-75.6); 16.3% | **61.8%** (57.7-65.8); 8.5% | 5.30% / 4.12% | 2.89% / 2.15% | 3.54% | 8 / 15 / 20 (16%) |
| GBnf, b >= 80% | yes | 4.99, 1, nb | 233, 70.0% / 80.3% | 200 (6.5; 5.5-7.4) | **72.0%** (64.9-78.2); 16.0% | **63.0%** (55.3-69.9); 7.6% | 1.87% / 1.45% | 0.99% / 0.74% | 1.22% | 9 / 14 / 18 (13%) |
| GBnf, b >= 90% | **no** (highest precision kept) | 4.76, 1, sig | 140, 70.0% / 81.4% | 117 (3.8; 3.2-4.5) | **76.1%** (69.3-83.3); 18.2% | **65.8%** (57.5-74.1); 9.4% | 1.18% / 0.91% | 0.62% / 0.46% | 0.54% | 9 / 15 / 20 (12%) |

False events of the strictest GB level in December, 30 drawn with a fixed seed, mechanical first class (each one is printed in `false_events.md`):

| class | events of 30 |
|---|---|
| incident logged on the route, but farther than 3 km or outside -30..+60 min | 21 |
| nothing in the log: unknown (unlogged event, or congestion not seen in earlier weeks) | 4 |
| recurring congestion (the same slowdown at this clock in earlier weeks) | 3 |

Precision against recall, GB, plain threshold (k = 1, no confirmation), December:

| threshold | alarm events per day | precision b | chance b | precision a | chance a | collisions found (coverable) | incidents found (coverable) |
|---|---|---|---|---|---|---|---|
| 0.60 | 2228.8 | 21.6% | 16.4% | 11.7% | 8.3% | 50.78% | 43.09% |
| 0.82 | 1801.2 | 23.2% | 16.9% | 13.0% | 8.6% | 47.34% | 39.14% |
| 1.04 | 1402.4 | 25.0% | 17.1% | 14.2% | 8.8% | 43.27% | 35.10% |
| 1.26 | 1058.7 | 27.2% | 17.4% | 15.8% | 8.9% | 39.34% | 31.22% |
| 1.49 | 773.7 | 30.0% | 17.6% | 17.8% | 9.0% | 35.38% | 27.32% |
| 1.73 | 547.2 | 33.4% | 17.3% | 20.2% | 8.8% | 30.65% | 23.13% |
| 1.98 | 379.3 | 37.4% | 17.1% | 23.3% | 8.7% | 26.28% | 19.30% |
| 2.27 | 256.6 | 42.0% | 16.9% | 27.1% | 8.6% | 22.28% | 15.84% |
| 2.57 | 178.6 | 47.6% | 16.8% | 31.6% | 8.3% | 18.97% | 13.11% |
| 2.90 | 124.5 | 52.6% | 16.7% | 35.7% | 8.3% | 15.47% | 10.45% |
| 3.25 | 86.5 | 57.3% | 16.4% | 40.3% | 8.0% | 12.73% | 8.25% |
| 3.59 | 62.0 | 60.7% | 16.2% | 44.9% | 7.8% | 10.47% | 6.51% |
| 3.92 | 44.5 | 64.4% | 16.1% | 49.3% | 8.0% | 8.47% | 5.10% |
| 4.20 | 31.5 | 66.3% | 16.5% | 53.1% | 7.9% | 6.75% | 3.89% |
| 4.48 | 22.3 | 68.7% | 16.4% | 57.7% | 7.8% | 5.42% | 2.99% |
| 4.67 | 17.2 | 71.7% | 16.0% | 61.0% | 8.0% | 4.39% | 2.40% |
| 4.88 | 13.1 | 72.8% | 15.5% | 62.0% | 7.7% | 3.35% | 1.84% |
| 5.09 | 9.2 | 76.8% | 15.2% | 65.8% | 7.3% | 2.59% | 1.38% |

## Reading the result

**What works.**
- The model is far above both no-skill lines at every level (weekly: 22.5% against 3.2%; interval of the
  difference 17.9 to 20.8 points) and above the three classic rules (paired intervals exclude 0; weekly: +10.5
  over speed-under-usual, +14.0 over sudden fall, +12.5 over the California algorithm).
- The thresholds held: December false-alarm rates 0.62, 0.112 and 0.029 per sensor per day for allowed 1, 0.143
  and 0.033; November and December shares agree (weekly 23.4% and 22.5%).
- The profile-free model is almost as good (weekly 22.3%), so the live run does not depend on having weeks of
  history; neighbours carry most of the information the profile would give.
- Training on the complete CHP log matches the live label, and it shows: night collisions are found nearly as
  often as rush-hour ones at the weekly level once chance is taken off (18.6% against 2.7% at night, 28.4%
  against 4.9% in rush hour).

**What does not work.**
- Most collisions are missed at any tolerable rate. The ceiling explains most of it: only 35% of in-range
  collisions slow a near sensor by 20% at all (16% on other weeks at the same clock); a 5-minute loop sensor
  every half mile does not see the rest. Of the visibly slowed ones the model finds 57% (daily level), 48%
  (weekly), 33% (monthly).
- Most alarms are not collisions: 2.5% of alarms at the daily level, 6.9% at the weekly and 12.7% at the
  monthly level have a collision at that sensor within 30 minutes. Under the lenient definition 81% of sensor
  time is "clear", so the lenient false-alarm rate is close to the alarm rate.
- By the rule fixed in advance the weekly level is "signal, not a usable detector" (47.9% of the visibly slowed
  collisions, 50% needed); the daily level passes the rule, but one false alarm per sensor per day is about
  6,000 alarms a day over these districts.
- Against the first version (June 2017, 325 sensors, crash reports): the weekly and monthly shares are the same
  within noise (22.5% and 14.9% here; 23.4% and 15.3% there) although the window here is wider. More data, three
  channels and the exact label did not raise the share; they made the result broader (8 districts, 9,774
  collisions instead of 334, intervals of about +-1.5 points) and directly usable live.

## High precision: the plain answer

- **90% precision is not reachable** with these sensors and this definition. On November no setting with at
  least 100 events in the month passed 83% for "any incident" or 76% for "a collision". The settings frozen in
  place of the 90% target gave in December **85.9% (any incident) and 80.4% (collision) at 3 alarm events per
  day in the 8 districts** (interval 77-93% and 71-88%; 92 events in the month; 0.84% of the logged collisions),
  and 79.4% / 69.1% at 4.4 events per day (the setting chosen for "b >= 90%").
- **80%** (any incident): frozen setting gave 78.2% in December (interval 71.6-84.0), 6.1 events per day, 1.4% of
  all logged collisions (1.9% of the coverable ones). **70%**: 68.2% (63.8-72.2), 24 events per day, 4.5% of all
  logged collisions (5.7% of the coverable), 2.4% of all incidents. Chance alone gives 16-17% (any incident) and
  8% (collision), so even the 70% level is four times chance.
- Confirmation rules add a few points at most once the threshold is very high. On November the occupancy
  signature added 8 points at one threshold and 2-step persistence 8 to 9; in December the signature setting
  (79.4%) was no better than a plain higher threshold with 2-step persistence (78.2%). The best December
  setting was 3-step persistence with a neighbour agreeing (85.9%), on 92 events, so its interval is wide.
  The minimum speed drop and "30% under usual" never helped: the score already uses them.
- At these levels the alarm is late: the median event comes 15-18 minutes after the collision was logged
  (plus the 8-10 minutes the public feed needs); 10-16% come before the log.
- **What the false ones are.** The strictest "any incident" level had 28 false events in December; all 28 were
  read (`false_events.md`). In every one the upstream neighbour was also slow (at most 60% of its usual speed):
  these are real queues, not sensor faults. 9 had an incident logged on the same route within 3 km but outside
  the time window (typically logged 31-51 minutes before the alarm: the queue reached this sensor late, or more
  than an hour after); 12 had an incident on the route 3 to 10 km away (the tail of a queue is upstream of its
  cause, or an unrelated log); 3 were recurring congestion deeper than usual; 4 had nothing in the log (two of
  them late evening). No sensor fault and no logged works explained any of them.
  So the precision counted here is a lower bound of "there is a real disturbance": a wider match (10 km or 2
  hours) would call about three quarters of these false events true, but that is not the definition asked for
  and chance matches would rise too.

## What did not help (so far)

- Alarm persistence (k = 2) at the daily and weekly levels (November chose k = 1 there; k = 2 only at the
  monthly level).
- The usual-value profile adds little over the profile-free model (+0.2 points weekly, +1.3 monthly, +1.6 daily).
- Lowering the threshold beyond about 0.7 false alarms per sensor per day: the share found goes *down*, because
  runs of flags merge and an alarm counts only at the start of a run (the daily level sits at 0.62, not 1.0).
- Confirmation rules for precision (above).

## Limits

- One sealed month, one year (2024), 8 districts (district 11 is not in the set). Thresholds come from
  November; both months have a holiday week.
- The CHP minute is the minute the call was logged; the wide window (-15 to +30 min) is generous. The narrow
  window (0 to +30) gives 25.0% / 19.7% / 13.9%.
- Estimates filled in by PeMS: one kind (copy of the week before, 20% of sensor-steps) was found and removed
  before any score; other kinds cannot be seen in this file and may still blunt some sensors. Collisions near
  sensors that only had estimates are not "in range" (12,564 collisions had a mainline sensor within 800 m,
  9,774 had a measuring one).
- 800 m is measured as the crow flies with the same route number and direction; a parallel carriageway of the
  same route and direction within 800 m would count (rare).
- The second label (blocking incidents) is my list of types; the log has no lane field.
- No variant tried after the freeze has a December number. The GPU round uses July 2024 (and May 2024 for a
  changed network) as its own sealed months, so December was opened exactly once.
- The XTraffic paper reports no detection result to compare with (its task: accident / hazard / normal from a
  2-hour window at the nearest sensor, best accuracy about 41%; read from the scout's copy of the paper).
- Licence of the data: CC BY-NC 4.0, research use only.

## Recent techniques: status (2026-12-30, evening)

- **CPU variants (plan addition 2) were stopped** when the owner offered a GPU: the onset-relabel, multiple-instance
  (max-instance and noisy-or) and corridor boosters were fitted on the train span (`work/next_info_*.json`), but
  they were never compared on November and never run on December; there is no number for them and none is
  claimed. Facts from fitting only: of 27,833 collision-sensor pairs in the train span, 8,637 (31%) show a
  "strong drop" (8 mph in 10 minutes, or crossing below 0.8 x usual) in the window; the other 69% have no onset
  to relabel.
- **GPU round (plan additions 5 and 6)**: `colab/xt_gpu.py` trains a corridor temporal-convolution network
  (9 stations x 90 minutes, multiple-instance bags, focal loss, hard-negative mining, mixed precision), an
  XGBoost booster on the same inputs as the bar, and a stack; it freezes on November and opens **July 2024**
  once. Its numbers are produced on the owner's Colab session and are not in this file unless a section
  "GPU round" follows below. Its `queue10` tier is void (pairing bug found by reading the code);
  `colab/xt_gpu2.py` repairs that tier only (second look at July, declared). A changed network is a new candidate
  with **May 2024** as its sealed month (`colab/xt_gpu3.py`).
- The code path of the GPU files was run locally on CPU in SMOKE mode (one district, three days per span) from
  download-skip to the zip; SMOKE numbers mean nothing and are not reported.

## First live numbers (PRELIMINARY; `score_live.py`, `eval_live.py`; full text in `live_results.md`)

Built 2026-12-30 17:52:13 machine time by `eval_live.py`. Model and thresholds frozen on 2024 data (`frozen.json`); nothing is tuned on live data. Alarms: `alarms.jsonl` (written by `score_live.py`).

- Scored span: 2026-12-30 09:40 to 2026-12-30 13:45 Pacific (median 3.9 hours per district; the first hour of files only fills the 60-minute history). Mainline stations: 10073; scored at some step: 5183; measuring (not estimated by PeMS, % observed > 0): 5183; scored with the profile model (GB): 5056, the rest with the profile-free model (GBnf).
- CHP feed read up to 2026-12-30 13:51 Pacific. An alarm is settled when the feed covers 90 minutes after it.
- Differences from the 2024 test, forced by the live data: the route and direction of an incident come from its place line (no place line or no route in it: left out); the second label has no duration, so plain traffic hazards are not in it; "other weeks" does not exist yet, so the no-skill line moves the collisions by 1 to 3 hours either way (same place, same alarms); intervals are a bootstrap over collisions grouped by clock hour.

### Measuring stations (values estimated by PeMS are treated as missing, as in training)

Collisions logged in the span: 343; without a place line: 13; place line without a route: 74; **in range** (station within 800 m, same route and direction, window covered): **79**. Second-label incidents in range: 88. Sensor-days: 667; clear and settled: 281.

| level (2024 threshold) | collisions | found -15..+30 min (interval) | found 0..+30 | no skill: moved 1-3 h | no skill: random times | second label found | false alarms per sensor per day, main, settled (allowed) | strict rate | alarms; matched a near collision | delay quartiles min |
|---|---|---|---|---|---|---|---|---|---|---|
| day | 79 | 24 = **30.4%** (24.3% to 40.4%) | 25.3% | 10.9% (n=258) | 18.0% | 31.8% | 1.423 (1.000); 400 of 908 settled alarms | 2.005 | 1399; 61 | 4 / 8 / 12 |
| week | 79 | 15 = **19.0%** (7.8% to 27.8%) | 19.0% | 2.3% (n=258) | 7.4% | 20.5% | 0.327 (0.143); 92 of 262 settled alarms | 0.520 | 380; 33 | 9 / 13 / 16 |
| month | 79 | 10 = **12.7%** (6.8% to 15.6%) | 12.7% | 1.6% (n=258) | 3.6% | 13.6% | 0.124 (0.033); 35 of 111 settled alarms | 0.171 | 134; 20 | 17 / 20 / 22 |

### High-precision levels (thresholds and confirmation rules frozen on November 2024)

Alarm events = alarms on the same route and direction, at most 3 km and 15 minutes apart, merged. Matched = (a) a collision, (b) any incident, with a place line naming the same route, within 3 km, logged from 30 min before to 60 min after the event. Only events the feed covers for 60 minutes are counted. Chance = the same events against the log moved by 1 to 3 hours either way.

| level | alarm events (settled) | events per day | matched any incident (b) | chance b | matched collision (a) | chance a | collisions in range found (main measure) |
|---|---|---|---|---|---|---|---|
| p70 | 8 | 59 | 5 = 62.5% | 32.8% | 3 = 37.5% | 18.8% | 1 of 79 = 1.3% |
| p80 | 3 | 22 | 3 = 100.0% | 45.8% | 2 = 66.7% | 25.0% | 1 of 79 = 1.3% |
| p90 | 1 | 7 | 0 = 0.0% | 0.0% | 0 = 0.0% | 0.0% | 0 of 79 = 0.0% |

**Reading**: 79 collisions in range on measuring stations. Fewer than 100: no verdict; the shares above are not yet evidence either way.
Add about 8-10 minutes (publication delay of the feed, seen by the first version) to every delay.

## GPU round (added when the repository was built, 2026-12-30)

The GPU round finished after the text above was written. July 2024 was opened once. Its tables are in `gpu-round/results.md`: booster 33.1 / 24.6 / 15.6%, corridor network 33.7 / 23.2 / 15.6%, stack 34.8 / 26.4 / 16.8% of 8,863 collisions in range at the day / week / month levels; best precision tier 83.8% any incident at 4.8 events per day; 90% not reached. The `queue10` tier of that run is void. `false_events.md`, named above, is not published (it prints rows of the dispatch log).

## Commands

`bash run_all.sh` lists every step in order. Sealed result again from the stored scores: `python 06_test.py measure && python 07_report.py && python 12_results.py`. Live loop: `while true; do python score_live.py; python eval_live.py; sleep 240; done`.

