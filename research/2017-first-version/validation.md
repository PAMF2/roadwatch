Dress rehearsal on May. Every threshold and setting was chosen on this same month, so these numbers are optimistic; they are not the result.

# Results on the validation span (01 May to 31 May 2017)

Sensors: 325. Collisions in range (same route and direction, within 800 m of a sensor): **345** (400 m: 255; 1600 m: 394). Rush hour: 177, other hours: 168; day: 275, night: 70. Share of sensor-time that is 'clear' (no collision within 3 km and 90 min): 85.7%.

All intervals are 2.5-97.5 percentiles of 2000 bootstrap resamples of the collisions (false-alarm rates: resamples of the days). 'No skill, other weeks' = same alarms scored against the same places and times of week on other weeks. 'No skill, uniform' = same number of alarms per sensor at random times. Speeds are in mph.

## Ceiling: collisions that visibly slow traffic

Speed at the nearest sensor at least 20% under the usual at some step from 5 min before to 30 min after the recorded time.

| group | collisions | visibly slow | interval | same place and time, other weeks | slowdown started in the window | other weeks |
|---|---|---|---|---|---|---|
| all | 345 | 35% | 30% to 40% | 20% | 21% | 9% |
| rush hour | 177 | 40% | 33% to 47% | 31% | 24% | 15% |
| other hours | 168 | 31% | 24% to 38% | 10% | 18% | 4% |
| day | 275 | 41% | 36% to 47% | 25% | 24% | 12% |
| night | 70 | 13% | 6% to 21% | 1% | 10% | 1% |

## Main table: share of collisions detected at each allowed false-alarm rate

Thresholds were fixed on May. 'Rate obtained' is what the same threshold gave on this span.

| detector | allowed false alarms per sensor | rate obtained, per sensor per day (interval) | detected / in range | share detected (interval) | no skill, other weeks | no skill, uniform | detected minus other weeks (interval) | share of the visibly slowed detected (interval) | median delay, min (interval) |
|---|---|---|---|---|---|---|---|---|---|
| GB **(the model)** | 1 per day | 0.792 (0.656 to 0.921) | 139 / 345 | **40.3%** (35.4% to 45.5%) | 13.6% | 6.7% | 26.7% (21.8% to 31.9%) | 69.7% (61.1% to 77.9%) | 10 (10 to 10) |
| GB **(the model)** | 1 per week | 0.129 (0.110 to 0.148) | 70 / 345 | **20.3%** (15.9% to 24.6%) | 2.5% | 1.4% | 17.8% (13.5% to 22.1%) | 40.2% (31.2% to 49.1%) | 12 (10 to 15) |
| GB **(the model)** | 1 per month | 0.026 (0.020 to 0.033) | 47 / 345 | **13.6%** (10.1% to 17.4%) | 0.8% | 0.4% | 12.8% (9.3% to 16.6%) | 27.0% (19.4% to 34.9%) | 15 (15 to 18) |
| GB-own | 1 per day | 0.999 (0.871 to 1.123) | 128 / 345 | **37.1%** (32.2% to 42.0%) | 16.3% | 7.6% | 20.8% (16.2% to 25.4%) | 59.0% (50.4% to 67.5%) | 10 (7 to 10) |
| GB-own | 1 per week | 0.136 (0.116 to 0.155) | 56 / 345 | **16.2%** (12.5% to 20.3%) | 3.0% | 1.3% | 13.2% (9.4% to 17.3%) | 34.4% (26.2% to 43.2%) | 19 (14 to 20) |
| GB-own | 1 per month | 0.032 (0.027 to 0.039) | 28 / 345 | **8.1%** (5.2% to 11.0%) | 0.9% | 0.4% | 7.2% (4.5% to 10.0%) | 18.9% (11.8% to 25.9%) | 20 (15 to 24) |
| CNN | 1 per day | 0.905 (0.718 to 1.092) | 117 / 345 | **33.9%** (28.7% to 38.8%) | 12.8% | 6.5% | 21.1% (15.9% to 26.1%) | 59.0% (49.6% to 67.5%) | 15 (10 to 15) |
| CNN | 1 per week | 0.140 (0.110 to 0.169) | 65 / 345 | **18.8%** (15.1% to 23.2%) | 1.7% | 1.2% | 17.1% (13.1% to 21.3%) | 36.9% (28.4% to 45.5%) | 15 (12 to 15) |
| CNN | 1 per month | 0.030 (0.024 to 0.037) | 35 / 345 | **10.1%** (7.0% to 13.6%) | 0.6% | 0.3% | 9.6% (6.4% to 12.8%) | 20.5% (13.3% to 28.1%) | 20 (15 to 20) |
| R1 | 1 per day | 0.952 (0.794 to 1.109) | 97 / 345 | **28.1%** (23.2% to 32.8%) | 12.0% | 6.5% | 16.1% (11.4% to 20.9%) | 58.2% (49.5% to 66.9%) | 9 (5 to 10) |
| R1 | 1 per week | 0.142 (0.110 to 0.175) | 47 / 345 | **13.6%** (10.1% to 17.1%) | 3.0% | 1.2% | 10.7% (7.3% to 14.1%) | 32.8% (24.6% to 41.4%) | 15 (15 to 20) |
| R1 | 1 per month | 0.033 (0.023 to 0.042) | 22 / 345 | **6.4%** (4.1% to 9.0%) | 1.0% | 0.3% | 5.4% (3.0% to 7.9%) | 17.2% (10.7% to 24.2%) | 20 (15 to 25) |
| R2 | 1 per day | 0.970 (0.864 to 1.077) | 101 / 345 | **29.3%** (24.9% to 34.2%) | 11.8% | 6.3% | 17.5% (13.2% to 21.9%) | 50.8% (41.3% to 59.6%) | 10 (10 to 15) |
| R2 | 1 per week | 0.136 (0.115 to 0.156) | 40 / 345 | **11.6%** (8.4% to 15.1%) | 2.6% | 1.0% | 9.0% (5.9% to 12.3%) | 27.9% (20.0% to 35.7%) | 10 (10 to 14) |
| R2 | 1 per month | 0.031 (0.026 to 0.036) | 25 / 345 | **7.2%** (4.6% to 10.1%) | 0.7% | 0.3% | 6.5% (4.0% to 9.4%) | 18.9% (11.9% to 26.2%) | 14 (8 to 15) |

Delay = time the first alarm could be issued (end of its 5-minute interval) minus the recorded time, among detected collisions; by construction it lies between -5 and +30 minutes.

## What the alarms were

| detector | allowed | alarms (runs) in the span | detecting a collision | false (clear zone) | unclear (collision within 3 km / 90 min, not a detection) | strict rate: every non-detecting alarm, per sensor per day | share of steps flagged |
|---|---|---|---|---|---|---|---|
| GB | 1 per day | 9765 | 190 | 6831 | 2744 | 0.950 | 1.59% |
| GB | 1 per week | 1800 | 99 | 1112 | 589 | 0.169 | 0.15% |
| GB | 1 per month | 455 | 64 | 226 | 165 | 0.039 | 0.03% |
| GB-own | 1 per day | 11827 | 163 | 8618 | 3046 | 1.158 | 2.89% |
| GB-own | 1 per week | 1843 | 62 | 1172 | 609 | 0.177 | 0.19% |
| GB-own | 1 per month | 498 | 32 | 280 | 186 | 0.046 | 0.04% |
| CNN | 1 per day | 10842 | 170 | 7811 | 2861 | 1.059 | 3.11% |
| CNN | 1 per week | 1851 | 81 | 1204 | 566 | 0.176 | 0.18% |
| CNN | 1 per month | 485 | 42 | 262 | 181 | 0.044 | 0.04% |
| R1 | 1 per day | 10935 | 129 | 8216 | 2590 | 1.073 | 3.59% |
| R1 | 1 per week | 1871 | 52 | 1224 | 595 | 0.181 | 0.48% |
| R1 | 1 per month | 437 | 22 | 281 | 134 | 0.041 | 0.09% |
| R2 | 1 per day | 10903 | 115 | 8374 | 2414 | 1.071 | 0.65% |
| R2 | 1 per week | 1644 | 43 | 1175 | 426 | 0.159 | 0.08% |
| R2 | 1 per month | 407 | 24 | 265 | 118 | 0.038 | 0.02% |

## Model against the classic rule (paired over collisions)

| allowed | model | R1 | model minus R1 (interval) |
|---|---|---|---|
| 1 per day | 40.3% | 28.1% | 12.2% (7.8% to 16.8%) |
| 1 per week | 20.3% | 13.6% | 6.7% (2.6% to 11.0%) |
| 1 per month | 13.6% | 6.4% | 7.2% (3.8% to 10.7%) |

## Split by rush hour and by daylight

| detector | allowed | group | collisions | share detected (interval) | no skill, other weeks | median delay, min |
|---|---|---|---|---|---|---|
| GB | 1 per day | rush hour | 177 | 48.0% (40.9% to 55.7%) | 19.4% | 10 |
| GB | 1 per day | other hours | 168 | 32.1% (25.3% to 39.4%) | 7.3% | 10 |
| GB | 1 per day | day | 275 | 45.5% (39.6% to 51.3%) | 16.2% | 10 |
| GB | 1 per day | night | 70 | 20.0% (11.3% to 29.6%) | 3.0% | 10 |
| GB | 1 per week | rush hour | 177 | 19.2% (13.3% to 25.1%) | 2.9% | 15 |
| GB | 1 per week | other hours | 168 | 21.4% (15.3% to 27.3%) | 2.1% | 10 |
| GB | 1 per week | day | 275 | 22.2% (17.3% to 27.0%) | 3.2% | 13 |
| GB | 1 per week | night | 70 | 12.9% (6.2% to 20.8%) | 0.0% | 10 |
| GB | 1 per month | rush hour | 177 | 12.4% (7.9% to 17.5%) | 1.0% | 16 |
| GB | 1 per month | other hours | 168 | 14.9% (9.6% to 20.3%) | 0.6% | 15 |
| GB | 1 per month | day | 275 | 13.8% (9.9% to 17.9%) | 0.9% | 15 |
| GB | 1 per month | night | 70 | 12.9% (6.2% to 20.8%) | 0.5% | 16 |
| R1 | 1 per day | rush hour | 177 | 29.4% (22.3% to 36.2%) | 18.3% | 10 |
| R1 | 1 per day | other hours | 168 | 26.8% (20.5% to 33.8%) | 5.4% | 5 |
| R1 | 1 per day | day | 275 | 30.9% (25.4% to 36.3%) | 14.5% | 5 |
| R1 | 1 per day | night | 70 | 17.1% (9.3% to 26.2%) | 1.9% | 10 |
| R1 | 1 per week | rush hour | 177 | 12.4% (7.7% to 17.7%) | 4.2% | 15 |
| R1 | 1 per week | other hours | 168 | 14.9% (9.6% to 20.2%) | 1.6% | 15 |
| R1 | 1 per week | day | 275 | 14.2% (10.3% to 18.3%) | 3.7% | 15 |
| R1 | 1 per week | night | 70 | 11.4% (5.0% to 19.1%) | 0.0% | 17 |
| R1 | 1 per month | rush hour | 177 | 4.0% (1.2% to 6.9%) | 1.5% | 20 |
| R1 | 1 per month | other hours | 168 | 8.9% (4.8% to 13.5%) | 0.5% | 20 |
| R1 | 1 per month | day | 275 | 6.2% (3.5% to 9.1%) | 1.2% | 19 |
| R1 | 1 per month | night | 70 | 7.1% (1.5% to 13.6%) | 0.0% | 25 |

## Sensitivity: distance D, and the lenient measure

| detector | allowed | D = 400 m: detected / in range, share (other weeks) | D = 800 m | D = 1600 m | lenient, D = 800 m: any flagged step in the window (other weeks) |
|---|---|---|---|---|---|
| GB | 1 per day | 84 / 255, 32.9% (9.6%) | 139 / 345, 40.3% (13.6%) | 185 / 394, 47.0% (20.1%) | 51.6% (21.8%) |
| GB | 1 per week | 46 / 255, 18.0% (2.0%) | 70 / 345, 20.3% (2.5%) | 90 / 394, 22.8% (3.5%) | 22.0% (3.2%) |
| GB | 1 per month | 35 / 255, 13.7% (1.0%) | 47 / 345, 13.6% (0.8%) | 57 / 394, 14.5% (1.2%) | 13.6% (0.8%) |
| R1 | 1 per day | 64 / 255, 25.1% (9.2%) | 97 / 345, 28.1% (12.0%) | 133 / 394, 33.8% (16.8%) | 46.7% (28.0%) |
| R1 | 1 per week | 32 / 255, 12.5% (2.1%) | 47 / 345, 13.6% (3.0%) | 72 / 394, 18.3% (4.8%) | 19.1% (5.4%) |
| R1 | 1 per month | 13 / 255, 5.1% (0.7%) | 22 / 345, 6.4% (1.0%) | 30 / 394, 7.6% (1.4%) | 8.7% (1.4%) |

## Verdict by the rule fixed in plan.md (section 7)

| detector | allowed | W1: at least 50% of the visibly slowed detected | W2: rate obtained at most 1.5 x allowed | W3: at least 2 x no skill (other weeks) and interval of the difference above 0 | verdict |
|---|---|---|---|---|---|
| GB | 1 per week | no (40.2%) | yes (0.129 vs 0.143) | yes (20.3% vs 2.5%) | **signal, but not a usable detector** |
| GB | 1 per day | yes (69.7%) | yes (0.792 vs 1.000) | yes (40.3% vs 13.6%) | **works** |
| R1 | 1 per week | no (32.8%) | yes (0.142 vs 0.143) | yes (13.6% vs 3.0%) | **signal, but not a usable detector** |
| R1 | 1 per day | yes (58.2%) | yes (0.952 vs 1.000) | yes (28.1% vs 12.0%) | **works** |
| R2 | 1 per week | no (27.9%) | yes (0.136 vs 0.143) | yes (11.6% vs 2.6%) | **signal, but not a usable detector** |
| R2 | 1 per day | yes (50.8%) | yes (0.970 vs 1.000) | yes (29.3% vs 11.8%) | **works** |

## Reinforcement-learning stage: when to raise the alarm

The policy decides, per sensor and every 5 minutes, to stay silent or raise an alarm (then 30 minutes of forced silence). It is compared with the same GB score used with a plain threshold and with a tuned persistence rule. All settings were fixed on May.

| detector | allowed false alarms per sensor | rate obtained, per sensor per day (interval) | detected / in range | share detected (interval) | no skill, other weeks | no skill, uniform | detected minus other weeks (interval) | share of the visibly slowed detected (interval) | median delay, min (interval) |
|---|---|---|---|---|---|---|---|---|---|
| Learned policy (fitted Q-iteration) [c = 0.012, margin = 0.5 x c] | 1 per day | 0.934 (0.800 to 1.070) | 141 / 345 | **40.9%** (35.7% to 46.1%) | 15.8% | 7.7% | 25.1% (20.2% to 30.2%) | 69.7% (60.8% to 77.5%) | 10 (5 to 10) |
| Learned policy (fitted Q-iteration) [c = 0.025, margin = 1.0 x c] | 1 per week | 0.116 (0.097 to 0.136) | 60 / 345 | **17.4%** (13.3% to 21.4%) | 2.1% | 1.2% | 15.3% (11.3% to 19.3%) | 36.1% (27.7% to 44.3%) | 14 (10 to 15) |
| Learned policy (fitted Q-iteration) [c = 0.1, margin = 0.5 x c] | 1 per month | 0.027 (0.021 to 0.035) | 34 / 345 | **9.9%** (6.9% to 13.0%) | 0.6% | 0.3% | 9.2% (6.1% to 12.6%) | 21.3% (14.1% to 28.6%) | 20 (15 to 25) |
| GB score, threshold + persistence (k of n) [1 of the last 1 steps] | 1 per day | 0.792 (0.656 to 0.921) | 139 / 345 | **40.3%** (35.4% to 45.5%) | 13.6% | 6.7% | 26.7% (21.8% to 31.9%) | 69.7% (61.1% to 77.9%) | 10 (10 to 10) |
| GB score, threshold + persistence (k of n) [1 of the last 1 steps] | 1 per week | 0.129 (0.110 to 0.148) | 70 / 345 | **20.3%** (15.9% to 24.6%) | 2.5% | 1.4% | 17.8% (13.5% to 22.1%) | 40.2% (31.2% to 49.1%) | 12 (10 to 15) |
| GB score, threshold + persistence (k of n) [2 of the last 4 steps] | 1 per month | 0.025 (0.021 to 0.031) | 47 / 345 | **13.6%** (10.1% to 17.1%) | 0.8% | 0.4% | 12.8% (9.4% to 16.4%) | 27.9% (20.2% to 36.2%) | 20 (19 to 20) |
| GB score, plain threshold [1 step] | 1 per day | 0.792 (0.656 to 0.921) | 139 / 345 | **40.3%** (35.4% to 45.5%) | 13.6% | 6.7% | 26.7% (21.8% to 31.9%) | 69.7% (61.1% to 77.9%) | 10 (10 to 10) |
| GB score, plain threshold [1 step] | 1 per week | 0.129 (0.110 to 0.148) | 70 / 345 | **20.3%** (15.9% to 24.6%) | 2.5% | 1.4% | 17.8% (13.5% to 22.1%) | 40.2% (31.2% to 49.1%) | 12 (10 to 15) |
| GB score, plain threshold [1 step] | 1 per month | 0.026 (0.020 to 0.033) | 47 / 345 | **13.6%** (10.1% to 17.4%) | 0.8% | 0.4% | 12.8% (9.3% to 16.6%) | 27.0% (19.4% to 34.9%) | 15 (15 to 18) |

Strict false-alarm rate (every alarm that does not detect a collision, per sensor per day): POLICY at 1 per day: 1.134; POLICY at 1 per week: 0.149; POLICY at 1 per month: 0.039; GBpers at 1 per day: 0.950; GBpers at 1 per week: 0.169; GBpers at 1 per month: 0.038.

### Does the policy beat the tuned rules? (paired over collisions)

Rule fixed in plan.md section 11: 'beats' only if the interval of the difference is entirely above 0 and the policy's false-alarm rate is not more than 10% above the comparator's.

| allowed | compared with | policy share | comparator share | difference (interval) | policy rate / comparator rate | median delay policy / comparator, min | verdict |
|---|---|---|---|---|---|---|---|
| 1 per day | GB score, threshold + persistence (k of n) | 40.9% | 40.3% | 0.6% (-4.1% to 5.2%) | 0.934 / 0.792 | 10 / 10 | **no difference shown** |
| 1 per day | GB score, plain threshold | 40.9% | 40.3% | 0.6% (-4.1% to 5.2%) | 0.934 / 0.792 | 10 / 10 | **no difference shown** |
| 1 per week | GB score, threshold + persistence (k of n) | 17.4% | 20.3% | -2.9% (-6.1% to 0.0%) | 0.116 / 0.129 | 14 / 12 | **no difference shown** |
| 1 per week | GB score, plain threshold | 17.4% | 20.3% | -2.9% (-6.1% to 0.0%) | 0.116 / 0.129 | 14 / 12 | **no difference shown** |
| 1 per month | GB score, threshold + persistence (k of n) | 9.9% | 13.6% | -3.8% (-6.4% to -0.9%) | 0.027 / 0.025 | 20 / 20 | **policy loses** |
| 1 per month | GB score, plain threshold | 9.9% | 13.6% | -3.8% (-6.7% to -0.9%) | 0.027 / 0.026 | 20 / 15 | **policy loses** |

The learned policy as trained (margin 0), one line per false-alarm cost c:

| c | false alarms per sensor per day | strict rate | share detected | no skill, other weeks | median delay, min |
|---|---|---|---|---|---|
| 0.003 | 4.643 | 5.352 | 68.4% | 48.6% | 5 |
| 0.006 | 3.209 | 3.793 | 62.9% | 40.1% | 8 |
| 0.012 | 1.945 | 2.343 | 56.5% | 29.7% | 10 |
| 0.025 | 0.742 | 0.926 | 35.4% | 13.0% | 10 |
| 0.05 | 0.272 | 0.349 | 23.2% | 5.2% | 10 |
| 0.1 | 0.106 | 0.141 | 16.8% | 2.2% | 16 |
