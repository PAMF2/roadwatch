# Which logged collisions will hold the delay: results

Plan (`plan.md`) written 31 Dec 2026 19:34 machine clock, before any number; its last section lists six changes with
their times. Models and thresholds frozen 20:16:44 (`work/frozen.json`); TEST (1 Nov-31 Dec 2024) opened once at
20:19:34. Every interval is a 95% interval from 2,000 resamples of calendar days (2026: of hours). "Delay" is net
vehicle-hours on the measuring sensors from 0.5 mile downstream of the logged place to 5 miles upstream, after taking
out the same place and clock of other weeks; "future delay" is the part after the decision time (170 of the 180 minutes
for log + 10). Sensor arrays: XTraffic 2024, licence CC BY-NC 4.0.

## Summary

**1. The delay is concentrated, but a good part of the concentration is noise.** On TEST, with hindsight, the top 1% of
logged collisions hold 26% (22 to 32) of all net delay, the top 5% hold 76% (66 to 91), the top 10% hold 107% (94 to
127). Shares pass 100% because 46% of incidents have a net delay below zero (the road was faster than in other weeks);
with negative values set to zero the shares are 17%, 49% and 70%. Five or six incidents a day (5.5; 3.9 to 7.2) hold half
of the delay, 12 (8 to 16) hold 80%, out of 218 a day. The outcome also picks up congestion that has nothing to do with
the logged collision: at the same place and clock two weeks earlier, 1.8% of moments reach what the top 5% of collisions
reach (1.7% against 4.5% for the frozen "major" cut). About a third of the "major" class is therefore background.

**2. At log + 10 minutes the loops rank better than the log and the place, and a little better than persistence.**
Share of all future delay held by the top of each ranking, TEST, 13,297 collisions with sensors:

| ranking | top 1% | top 5% | top 10% |
|---|---|---|---|
| L, log only | 5.2 (3.5 to 6.9) | 16.8 (13.5 to 20.5) | 29.1 (25.5 to 32.5) |
| P, log + place and clock | 5.2 (4.0 to 7.0) | 21.8 (18.9 to 25.9) | 32.4 (29.1 to 37.5) |
| Q, the delay the loops measure now, no model | 12.7 (10.3 to 16.3) | 37.0 (31.9 to 43.7) | 55.0 (48.7 to 63.1) |
| S, P + loops up to t0 | 14.0 (11.7 to 17.1) | 42.1 (35.7 to 50.6) | 63.2 (56.1 to 75.2) |
| hindsight | 26.8 (22.7 to 32.8) | 76.8 (66.8 to 92.3) | 108.5 (95.5 to 128.3) |
| S - L | 8.8 (6.3 to 12.1) | 25.2 (20.2 to 32.7) | 34.2 (28.1 to 46.2) |
| S - P | 8.8 (6.5 to 11.5) | 20.3 (14.8 to 27.0) | 30.8 (24.4 to 40.5) |
| S - Q | 1.3 (-0.3 to 2.5) | 5.1 (2.4 to 8.4) | 8.3 (5.3 to 14.3) |

S is better than each baseline at the top 5% and 10% (intervals above zero). At the top 1% it is not told apart from
persistence. Of the 20 points S gains over P at the top 5%, 15 are had by sorting on one number the loops already
give (Q); the model adds 5. Ranking by the classifier's probability or fitting the delay itself instead of its
logarithm gives the same 42-43% on CHOOSE, so the 42% is not an accident of the model settings.

**3. No operating point at 90% precision.** For collisions no threshold reached 90% precision on CHOOSE, for L, P or
S. The 80% threshold of S (fixed on CHOOSE: 31 flagged, 81%) flagged 32 collisions on TEST, **0.52 a day (0.34 to
0.72)**, with precision **66% (52 to 79)**, recall 3.5% (2.3 to 4.8), holding 3.5% (2.2 to 5.1) of the future delay.
So "this collision will be major" cannot be said with 90% or 80% precision at log + 10 minutes. The probabilities are
calibrated (section 4.3): where S says 20-40% the observed share is 27%; where it says 40-60%, 48%.

**4. List lengths.** Incidents a day an operator has to look at, from the top of each ranking, to cover the future delay
(of 218 collisions with sensors a day in the eight districts):

| ranking | 50% of the delay | 80% of the delay |
|---|---|---|
| L | 46 (39 to 53) | 105 (94 to 117) |
| P | 38 (32 to 45) | 88 (76 to 100) |
| Q | 18 (13 to 24) | 46 (33 to 59) |
| S | 14 (10 to 18) | 33 (23 to 43) |
| hindsight | 5.4 (3.9 to 7.0) | 11.7 (8.2 to 15.7) |

**5. What is persistence and what is new.** On TEST a queue was already visible at t0 (a slow station at the scene) for
24% of collisions; they hold 77% (72 to 87) of the future delay and 62% of the major ones. Of the major collisions
with a visible queue, S's top 5% holds 56% (51 to 61), Q's 50% (45 to 55), P's 23%. Of the major collisions **without**
a visible queue (38% of the major ones) S's top 5% holds **7% (4 to 10)**, Q's 6%, P's 18%, L's 17%. So nearly all of
what the loops add is reading a queue that is already there; the collisions that become major from free flow are not
found by anything tried here. At placebo moments (same place and clock, two weeks earlier, nothing logged) 3.5% score
above Q's top-5% cut and 2.1% above S's, where 5% of true collisions do: the rankings read the state of the road more
than they read the collision. Shuffling inputs on CHOOSE: the gross delay already measured carries 22 of S's 42
points, the scene zone 5.5, the log line 3.3, demand upstream 3.1, flow past the scene and capacity 1.6.

**6. Decision time.** Top-5% share of S: 39.8% at log + 5, 42.1% at log + 10, 49.2% at log + 20 (Q: 36.0, 37.0, 41.8).
S - Q grows from 3.8 (2.0 to 6.2) to 7.5 (4.8 to 12.0) points. At log + 20 the thresholds flag 1.0 a day at 80% asked
(precision on TEST 65%; 52 to 77) and 0.25 a day at 90% asked (67%; 38 to 90).

**7. Coverage.** Of 117,786 logged freeway collisions (after grouping, 22 Mar-31 Dec 2024) 61,906 (53%) have the
sensors at t0; 58% inside the eight districts with 2024 sensor data. District 12: 82%, 10: 75%, 4: 72%, 5: 68%, 6: 63%,
3: 61%, 8: 58%, **7: 37%**. All numbers above are about these; for the other half nothing can be said.

**8. All incident types** (521 a day with sensors on TEST). Top 5%: L 27.7%, P 34.5%, Q 60.5%, S 68.5% (54 to 96),
hindsight 120%; S - Q 8.0 (5.0 to 13.6). Here the thresholds exist and hold on TEST: at 90% asked, 0.46 a day with
precision 93% (82 to 100) holding 3.2% of the delay; at 80% asked, **1.6 a day (1.2 to 2.0) with precision 83% (75 to
90) holding 10.2% (7.4 to 14.6)**. Half of this set's delay sits in station-steps shared by two or more incidents, and
52% of its incidents have a net delay below zero, so its shares are noisier than those of collisions.

**9. 2026.** The product's stored log (first seen 29 Dec 18:08 to 31 Dec 16:21) does not overlap the prepared 2026
arrays (they end 28 Dec). It overlaps the product's own sensor state of 30 and 31 Dec: 29 hours with data. 267 logged
collisions have the sensors there (none in district 4: the live feed reports 0% observed for every district-4 station
from 30 Dec about 10:30 on). Three are major by the frozen cut. Their total net delay is below zero (New Year's week
against the four weeks before), so shares of the total have no meaning. Mean future delay of each ranking's top 5% (13
incidents): S 99 vehicle-hours (-18 to 246), P 72, Q 66, L 59, hindsight 352; no ranking is told apart from another.
**The 2026 check neither confirms nor contradicts 2024.**

**10. Verdict, by the bars set in the plan.** S beats L, P and Q: yes. "Worth an operator's attention" needed (a) at
least 5 points over the best baseline at the top 5%: met at 5.1, lower bound 2.4; (b) a 90% or 80% threshold flagging
at least one incident a day that holds at least 5% of the delay: **not met for collisions at log + 10** (0.5 a day,
3.5%, precision 66%). Met for all incident types. Plain reading: **sort the fused list by the delay the loops measure
now; that is worth building and needs no model. A fitted model on top adds about 5 points of delay in the top 5% and
does not give a "major" label that can carry a precision claim for collisions. The incidents an operator would most
want warned about, those that turn major from free flow, stay unfound at 10 minutes.**

## 1. Coverage: who has the sensors for this

**Logged collisions, 22 Mar-31 Dec 2024** (145,443 entries; 144,848 with route, direction and postmile; 117,786 incidents after grouping)

| district | entries | incidents | on a route and direction with sensors | a station on the stretch | has the sensors at t0 | share of incidents |
|---|---|---|---|---|---|---|
| no sensor within 15 km | 3,043 | 2,423 | 1,940 | 0 | 0 | 0% |
| 3 | 11,303 | 8,949 | 8,943 | 8,443 | 5,498 | 61% |
| 4 | 33,869 | 26,410 | 26,301 | 25,377 | 19,049 | 72% |
| 5 | 3,070 | 2,962 | 2,949 | 2,489 | 2,023 | 68% |
| 6 | 4,218 | 3,844 | 3,837 | 3,490 | 2,428 | 63% |
| 7 | 44,456 | 35,712 | 35,658 | 34,583 | 13,297 | 37% |
| 8 | 18,977 | 15,579 | 15,282 | 13,735 | 9,047 | 58% |
| 10 | 5,050 | 4,470 | 4,465 | 4,310 | 3,370 | 75% |
| 11 (no 2024 sensor data) | 10,047 | 8,642 | 4,025 | 70 | 25 | 0% |
| 12 | 11,410 | 8,795 | 8,795 | 8,777 | 7,169 | 82% |
| all | 145,443 | 117,786 | 112,195 | 101,274 | 61,906 | 53% |

Of the incidents of the eight districts that have 2024 sensor data: 58%.

**All incident types, 22 Mar-31 Dec 2024** (381,487 entries; 379,424 with route, direction and postmile; 315,199 incidents after grouping)

| district | entries | incidents | on a route and direction with sensors | a station on the stretch | has the sensors at t0 | share of incidents |
|---|---|---|---|---|---|---|
| no sensor within 15 km | 11,356 | 9,203 | 7,339 | 0 | 0 | 0% |
| 3 | 29,600 | 25,036 | 25,006 | 23,203 | 14,886 | 59% |
| 4 | 80,387 | 66,512 | 66,222 | 63,473 | 46,276 | 70% |
| 5 | 9,577 | 9,236 | 9,192 | 7,960 | 6,566 | 71% |
| 6 | 11,903 | 11,189 | 11,165 | 10,197 | 7,119 | 64% |
| 7 | 112,110 | 90,212 | 90,009 | 86,848 | 32,768 | 36% |
| 8 | 51,118 | 42,344 | 41,576 | 37,440 | 24,331 | 57% |
| 10 | 12,980 | 11,923 | 11,911 | 11,519 | 8,887 | 75% |
| 11 (no 2024 sensor data) | 30,290 | 26,151 | 12,278 | 189 | 61 | 0% |
| 12 | 32,166 | 23,393 | 23,390 | 23,315 | 19,129 | 82% |
| all | 381,487 | 315,199 | 298,088 | 264,144 | 160,023 | 51% |

Of the incidents of the eight districts that have 2024 sensor data: 57%.

## 2. The outcome and its hindsight concentration (step 1)

Definitions: plan.md section 2. D = net vehicle-hours on the stretch from 0.5 mile downstream to 5 miles upstream, three hours from the log step, other weeks subtracted, shared station-steps split. Intervals: 2,000 resamples of days.

### Collisions, FIT

- incidents with sensors: 35,082 on 163 days (215 a day); net delay 11,972 vehicle-hours a day (10,766 to 13,212)
- D per incident (vehicle-hours): mean 56; 5% -144, 25% -11, median 1, 75% 59, 90% 251, 95% 438, 99% 940, 99.9% 1825; 45% below zero; negative mass / positive mass 30%

| share of all net delay held by (hindsight) | top 1% | top 5% | top 10% |
|---|---|---|---|
| D, three hours, split, N = 5 (headline) | 24.0 (22.1 to 26.0) | 68.3 (64.0 to 73.1) | 98.1 (92.6 to 104.4) |
| future delay after t + 10 | 24.4 (22.5 to 26.4) | 69.4 (65.0 to 74.2) | 99.4 (93.9 to 105.6) |
| negative values set to zero | 16.8 (15.9 to 17.7) | 47.9 (46.4 to 49.4) | 68.8 (67.3 to 70.3) |
| not split between incidents | 23.2 (21.4 to 25.2) | 66.0 (61.9 to 70.4) | 95.3 (90.2 to 100.9) |
| N = 2 miles | 22.6 (21.0 to 24.2) | 64.9 (61.5 to 68.4) | 93.3 (89.1 to 97.7) |
| N = 10 miles | 28.1 (25.1 to 31.6) | 78.4 (71.4 to 87.1) | 112.1 (102.9 to 123.7) |

- with hindsight, 6.4 incidents a day (5.7 to 7.3) hold 50% of the delay, 14.3 (12.6 to 16.1) hold 80%
- delay in station-steps shared by two or more incidents: 26.1 (24.3 to 27.8)% of the not-split total; not split / split = 1.16; totals a day: N = 2 8,058, N = 5 11,972, N = 10 11,740 vehicle-hours
- a queue (slow station at the scene) at some step of the three hours: 56.1 (54.7 to 57.5)%; two or more slow stations in a row: 38%; longest reach given a queue: median 1.5, 75% 2.6, 90% 4.0, 99% 7.2 miles
- queue in the first hour: 48%; of those, minutes until back to usual: 25% 30, median 55, 75% 90, 90% 145; not back inside three hours 7%
- share of the stretch that enters the outcome (mean): 87%; incidents with merged entries: 23%

### Collisions, CHOOSE

- incidents with sensors: 13,527 on 61 days (222 a day); net delay 10,888 vehicle-hours a day (8,834 to 13,068)
- D per incident (vehicle-hours): mean 49; 5% -159, 25% -16, median 0, 75% 56, 90% 244, 95% 421, 99% 897, 99.9% 1866; 47% below zero; negative mass / positive mass 35%

| share of all net delay held by (hindsight) | top 1% | top 5% | top 10% |
|---|---|---|---|
| D, three hours, split, N = 5 (headline) | 25.8 (22.6 to 29.8) | 74.1 (66.3 to 84.8) | 106.9 (96.4 to 121.2) |
| future delay after t + 10 | 26.3 (23.1 to 30.3) | 75.2 (67.3 to 85.8) | 108.2 (97.6 to 122.3) |
| negative values set to zero | 16.7 (15.5 to 17.8) | 47.8 (45.9 to 49.9) | 69.0 (66.9 to 71.2) |
| not split between incidents | 24.6 (21.6 to 28.3) | 71.5 (64.2 to 81.2) | 103.6 (93.6 to 116.8) |
| N = 2 miles | 24.0 (21.3 to 27.3) | 70.9 (64.7 to 78.9) | 102.0 (93.9 to 112.8) |
| N = 10 miles | 31.2 (25.7 to 38.8) | 88.7 (74.9 to 109.7) | 127.1 (108.2 to 156.3) |

- with hindsight, 5.9 incidents a day (4.7 to 7.1) hold 50% of the delay, 12.7 (9.9 to 15.6) hold 80%
- delay in station-steps shared by two or more incidents: 27.1 (23.5 to 30.8)% of the not-split total; not split / split = 1.16; totals a day: N = 2 7,319, N = 5 10,888, N = 10 10,070 vehicle-hours
- a queue (slow station at the scene) at some step of the three hours: 56.5 (54.1 to 58.7)%; two or more slow stations in a row: 37%; longest reach given a queue: median 1.5, 75% 2.5, 90% 4.0, 99% 7.2 miles
- queue in the first hour: 48%; of those, minutes until back to usual: 25% 30, median 55, 75% 90, 90% 150; not back inside three hours 8%
- share of the stretch that enters the outcome (mean): 86%; incidents with merged entries: 24%

### All incident types, FIT

- incidents with sensors: 93,870 on 163 days (576 a day); net delay 14,853 vehicle-hours a day (12,652 to 17,093)
- D per incident (vehicle-hours): mean 26; 5% -126, 25% -13, median -0, 75% 19, 90% 135, 95% 275, 99% 701, 99.9% 1526; 52% below zero; negative mass / positive mass 46%

| share of all net delay held by (hindsight) | top 1% | top 5% | top 10% |
|---|---|---|---|
| D, three hours, split, N = 5 (headline) | 40.7 (36.2 to 46.4) | 106.7 (96.0 to 120.8) | 144.7 (131.2 to 162.5) |
| future delay after t + 10 | 41.4 (36.8 to 47.1) | 108.0 (97.2 to 122.1) | 145.9 (132.4 to 163.6) |
| negative values set to zero | 22.2 (21.2 to 23.1) | 58.1 (56.5 to 59.5) | 78.7 (77.2 to 80.0) |
| not split between incidents | 37.3 (33.6 to 42.2) | 98.7 (89.8 to 109.8) | 134.4 (123.3 to 148.6) |
| N = 2 miles | 37.3 (34.2 to 41.0) | 97.6 (90.4 to 106.2) | 131.6 (122.7 to 142.2) |
| N = 10 miles | 51.3 (42.5 to 64.6) | 133.7 (112.7 to 167.4) | 182.0 (154.9 to 226.0) |

- with hindsight, 7.9 incidents a day (6.4 to 9.4) hold 50% of the delay, 16.9 (13.5 to 20.5) hold 80%
- delay in station-steps shared by two or more incidents: 44.7 (42.3 to 47.5)% of the not-split total; not split / split = 1.31; totals a day: N = 2 10,655, N = 5 14,853, N = 10 13,166 vehicle-hours
- a queue (slow station at the scene) at some step of the three hours: 46.1 (44.9 to 47.3)%; two or more slow stations in a row: 28%; longest reach given a queue: median 1.4, 75% 2.3, 90% 3.7, 99% 7.0 miles
- queue in the first hour: 37%; of those, minutes until back to usual: 25% 25, median 45, 75% 80, 90% 135; not back inside three hours 7%
- share of the stretch that enters the outcome (mean): 87%; incidents with merged entries: 20%

### All incident types, CHOOSE

- incidents with sensors: 34,398 on 61 days (564 a day); net delay 13,255 vehicle-hours a day (9,686 to 16,886)
- D per incident (vehicle-hours): mean 24; 5% -137, 25% -15, median -0, 75% 20, 90% 137, 95% 275, 99% 682, 99.9% 1474; 53% below zero; negative mass / positive mass 50%

| share of all net delay held by (hindsight) | top 1% | top 5% | top 10% |
|---|---|---|---|
| D, three hours, split, N = 5 (headline) | 42.8 (35.0 to 55.5) | 113.9 (95.1 to 144.8) | 155.1 (130.3 to 196.7) |
| future delay after t + 10 | 43.5 (35.6 to 56.3) | 115.4 (96.4 to 146.3) | 156.6 (131.7 to 197.7) |
| negative values set to zero | 21.4 (19.9 to 23.0) | 57.0 (54.6 to 59.5) | 77.7 (75.4 to 80.0) |
| not split between incidents | 38.2 (32.1 to 47.7) | 104.3 (88.9 to 127.6) | 142.5 (122.6 to 173.3) |
| N = 2 miles | 39.6 (34.0 to 47.5) | 105.0 (92.3 to 123.4) | 142.1 (125.6 to 165.6) |
| N = 10 miles | 55.9 (40.8 to 92.7) | 148.4 (110.6 to 241.1) | 202.7 (152.3 to 324.5) |

- with hindsight, 7.1 incidents a day (4.8 to 9.7) hold 50% of the delay, 15.0 (9.9 to 20.7) hold 80%
- delay in station-steps shared by two or more incidents: 47.9 (43.1 to 53.9)% of the not-split total; not split / split = 1.35; totals a day: N = 2 9,448, N = 5 13,255, N = 10 11,205 vehicle-hours
- a queue (slow station at the scene) at some step of the three hours: 47.3 (45.2 to 49.3)%; two or more slow stations in a row: 28%; longest reach given a queue: median 1.4, 75% 2.3, 90% 3.8, 99% 6.9 miles
- queue in the first hour: 38%; of those, minutes until back to usual: 25% 25, median 45, 75% 80, 90% 140; not back inside three hours 7%
- share of the stretch that enters the outcome (mean): 86%; incidents with merged entries: 20%

### Placebo, collisions, FIT (three-hour delay not split)

| | incidents | mean | median | 95% | 99% | above zero |
|---|---|---|---|---|---|---|
| logged collisions | 35,082 | 64 | 1 | 496 | 1058 | 55% |
| same place and clock 14 days away | 33,128 | -9 | -4 | 217 | 615 | 34% |

1.6% of the placebo moments reach the true 95th percentile (496 vehicle-hours), where 5% of the logged collisions do.

### Placebo, collisions, CHOOSE (three-hour delay not split)

| | incidents | mean | median | 95% | 99% | above zero |
|---|---|---|---|---|---|---|
| logged collisions | 13,527 | 57 | 1 | 485 | 977 | 53% |
| same place and clock 14 days away | 12,489 | -2 | -4 | 229 | 686 | 36% |

1.9% of the placebo moments reach the true 95th percentile (485 vehicle-hours), where 5% of the logged collisions do.


### Collisions, TEST

- incidents with sensors: 13,297 on 61 days (218 a day); net delay 10,455 vehicle-hours a day (7,888 to 13,176)
- D per incident (vehicle-hours): mean 48; 5% -154, 25% -13, median 1, 75% 54, 90% 228, 95% 408, 99% 912, 99.9% 1782; 46% below zero; negative mass / positive mass 35%

| share of all net delay held by (hindsight) | top 1% | top 5% | top 10% |
|---|---|---|---|
| D, three hours, split, N = 5 (headline) | 26.4 (22.4 to 32.3) | 75.7 (65.8 to 91.1) | 107.3 (94.4 to 127.0) |
| future delay after t + 10 | 26.8 (22.7 to 32.8) | 76.8 (66.8 to 92.3) | 108.5 (95.5 to 128.3) |
| negative values set to zero | 17.1 (15.7 to 18.7) | 49.1 (46.4 to 52.1) | 69.5 (66.7 to 72.6) |
| not split between incidents | 25.3 (21.6 to 30.7) | 72.5 (63.5 to 86.4) | 103.2 (91.5 to 121.0) |
| N = 2 miles | 24.9 (21.8 to 28.9) | 70.2 (63.0 to 79.9) | 100.1 (90.4 to 113.3) |
| N = 10 miles | 31.2 (25.4 to 41.5) | 86.5 (71.8 to 112.9) | 121.8 (102.3 to 156.7) |

- with hindsight, 5.5 incidents a day (3.9 to 7.2) hold 50% of the delay, 12.0 (8.3 to 16.1) hold 80%
- delay in station-steps shared by two or more incidents: 30.0 (26.1 to 34.1)% of the not-split total; not split / split = 1.19; totals a day: N = 2 7,010, N = 5 10,455, N = 10 10,638 vehicle-hours
- a queue (slow station at the scene) at some step of the three hours: 54.8 (51.7 to 57.7)%; two or more slow stations in a row: 35%; longest reach given a queue: median 1.5, 75% 2.6, 90% 4.0, 99% 7.3 miles
- queue in the first hour: 47%; of those, minutes until back to usual: 25% 30, median 55, 75% 85, 90% 145; not back inside three hours 7%
- share of the stretch that enters the outcome (mean): 86%; incidents with merged entries: 22%

### All incident types, TEST

- incidents with sensors: 31,755 on 61 days (521 a day); net delay 11,917 vehicle-hours a day (7,661 to 16,330)
- D per incident (vehicle-hours): mean 23; 5% -144, 25% -16, median -0, 75% 22, 90% 139, 95% 274, 99% 701, 99.9% 1516; 52% below zero; negative mass / positive mass 52%

| share of all net delay held by (hindsight) | top 1% | top 5% | top 10% |
|---|---|---|---|
| D, three hours, split, N = 5 (headline) | 44.9 (35.0 to 64.5) | 118.3 (93.9 to 167.9) | 161.3 (129.5 to 225.3) |
| future delay after t + 10 | 45.7 (35.7 to 65.7) | 120.0 (95.3 to 170.0) | 163.0 (131.1 to 227.2) |
| negative values set to zero | 21.4 (19.7 to 23.2) | 56.4 (53.2 to 59.6) | 76.9 (73.7 to 79.9) |
| not split between incidents | 39.7 (32.0 to 53.8) | 106.6 (87.2 to 141.9) | 146.1 (120.9 to 193.3) |
| N = 2 miles | 39.8 (33.2 to 50.6) | 104.6 (88.7 to 131.5) | 142.0 (121.6 to 176.6) |
| N = 10 miles | 56.3 (39.0 to 110.0) | 148.5 (104.8 to 284.7) | 204.0 (145.7 to 385.7) |

- with hindsight, 6.1 incidents a day (3.5 to 9.2) hold 50% of the delay, 12.9 (7.0 to 20.0) hold 80%
- delay in station-steps shared by two or more incidents: 48.8 (43.9 to 57.0)% of the not-split total; not split / split = 1.36; totals a day: N = 2 8,754, N = 5 11,917, N = 10 10,883 vehicle-hours
- a queue (slow station at the scene) at some step of the three hours: 46.2 (43.3 to 48.9)%; two or more slow stations in a row: 27%; longest reach given a queue: median 1.4, 75% 2.3, 90% 3.8, 99% 7.1 miles
- queue in the first hour: 37%; of those, minutes until back to usual: 25% 25, median 50, 75% 80, 90% 140; not back inside three hours 7%
- share of the stretch that enters the outcome (mean): 86%; incidents with merged entries: 19%

### Placebo, collisions, TEST (three-hour delay not split)

| | incidents | mean | median | 95% | 99% | above zero |
|---|---|---|---|---|---|---|
| logged collisions | 13,297 | 57 | 1 | 467 | 999 | 54% |
| same place and clock 14 days away | 12,108 | -6 | -4 | 225 | 598 | 35% |

1.8% of the placebo moments reach the true 95th percentile (467 vehicle-hours), where 5% of the logged collisions do.


## 3. What was chosen on CHOOSE and frozen (2026-12-31 20:16:44 machine clock; TEST opened 2026-12-31 20:19:34)

**Collisions**: FIT 35,082 incidents, CHOOSE 13,527; major cut 423 vehicle-hours of future delay (major on CHOOSE: 4.8%); persistence uses the last 1 known step(s).

| inputs | regression (leaves / smallest leaf / trees) | classifier | average precision on CHOOSE |
|---|---|---|---|
| L | 31 / 200 / 200 | 15 / 200 / 200 | 0.129 |
| P | 31 / 50 / 100 | 15 / 200 / 100 | 0.195 |
| S | 15 / 200 / 100 | 15 / 200 / 200 | 0.349 |

| CHOOSE (1 Sep-31 Oct), share of future delay held | top 1% | top 5% | top 10% |
|---|---|---|---|
| L, log only | 4.8 (3.8 to 5.9) | 18.5 (15.9 to 21.7) | 29.8 (26.9 to 33.1) |
| P, log + place and clock | 8.0 (6.3 to 9.9) | 23.7 (20.7 to 27.0) | 37.9 (34.4 to 41.8) |
| Q, delay already measured | 11.7 (9.7 to 14.3) | 33.3 (29.8 to 38.1) | 50.6 (46.4 to 55.3) |
| S, P + loops up to t0 | 11.7 (9.7 to 14.4) | 42.3 (37.7 to 47.3) | 61.9 (56.5 to 68.6) |
| hindsight (ceiling) | 26.3 (23.1 to 30.3) | 75.2 (67.3 to 85.8) | 108.2 (97.6 to 122.3) |

| thresholds fixed on CHOOSE | precision asked | score | flagged on CHOOSE | precision | recall |
|---|---|---|---|---|---|
| L | 90% | not reached | | | |
| L | 80% | not reached | | | |
| P | 90% | not reached | | | |
| P | 80% | not reached | | | |
| S | 90% | not reached | | | |
| S | 80% | 0.689 | 31 | 81% | 3.9% |

**All incident types**: FIT 93,870 incidents, CHOOSE 34,398; major cut 266 vehicle-hours of future delay (major on CHOOSE: 4.9%); persistence uses the last 1 known step(s).

| inputs | regression (leaves / smallest leaf / trees) | classifier | average precision on CHOOSE |
|---|---|---|---|
| L | 15 / 50 / 400 | 15 / 200 / 400 | 0.160 |
| P | 15 / 200 / 200 | 31 / 50 / 100 | 0.201 |
| S | 31 / 50 / 400 | 15 / 50 / 400 | 0.394 |

| CHOOSE (1 Sep-31 Oct), share of future delay held | top 1% | top 5% | top 10% |
|---|---|---|---|
| L, log only | 8.4 (6.5 to 11.2) | 28.8 (24.5 to 36.2) | 43.2 (38.2 to 51.8) |
| P, log + place and clock | 10.2 (8.4 to 13.2) | 34.0 (29.2 to 41.7) | 50.3 (44.9 to 58.5) |
| Q, delay already measured | 20.3 (16.4 to 25.5) | 54.0 (45.2 to 67.2) | 75.4 (65.3 to 90.8) |
| S, P + loops up to t0 | 22.5 (18.7 to 29.0) | 64.3 (54.8 to 80.3) | 92.2 (79.9 to 113.3) |
| hindsight (ceiling) | 43.5 (35.6 to 56.3) | 115.4 (96.4 to 146.3) | 156.6 (131.7 to 197.7) |

| thresholds fixed on CHOOSE | precision asked | score | flagged on CHOOSE | precision | recall |
|---|---|---|---|---|---|
| L | 90% | not reached | | | |
| L | 80% | not reached | | | |
| P | 90% | not reached | | | |
| P | 80% | not reached | | | |
| S | 90% | 0.811 | 20 | 90% | 1.1% |
| S | 80% | 0.704 | 96 | 80% | 4.5% |

## 4. TEST, 1 Nov-31 Dec 2024, logged collisions, decision at log + 10 minutes

13,297 incidents with sensors on 61 days (218 a day); future net delay 9960 (7532 to 12556) vehicle-hours a day; major (frozen cut): 4.5% (9.8 a day).

### 4.1 Share of all future delay held by the top of each ranking

| ranking | top 1% | top 5% | top 10% | incidents a day for 50% of delay | for 80% |
|---|---|---|---|---|---|
| L, log only | 5.2 (3.5 to 6.9) | 16.8 (13.5 to 20.5) | 29.1 (25.5 to 32.5) | 46.1 (39.0 to 53.3) | 105.3 (94.1 to 116.7) |
| P, log + place and clock | 5.2 (4.0 to 7.0) | 21.8 (18.9 to 25.9) | 32.4 (29.1 to 37.5) | 38.4 (31.6 to 45.2) | 88.3 (75.9 to 100.4) |
| Q, delay already measured | 12.7 (10.3 to 16.3) | 37.0 (31.9 to 43.7) | 55.0 (48.7 to 63.1) | 18.2 (13.3 to 23.8) | 45.8 (33.3 to 58.9) |
| S, P + loops up to t0 | 14.0 (11.7 to 17.1) | 42.1 (35.7 to 50.6) | 63.2 (56.1 to 75.2) | 14.0 (10.3 to 18.1) | 32.7 (23.3 to 43.3) |
| hindsight (ceiling) | 26.8 (22.7 to 32.8) | 76.8 (66.8 to 92.3) | 108.5 (95.5 to 128.3) | 5.4 (3.9 to 7.0) | 11.7 (8.2 to 15.7) |

| paired difference (points of all future delay) | top 1% | top 5% | top 10% |
|---|---|---|---|
| S - L | 8.8 (6.3 to 12.1) | 25.2 (20.2 to 32.7) | 34.2 (28.1 to 46.2) |
| S - P | 8.8 (6.5 to 11.5) | 20.3 (14.8 to 27.0) | 30.8 (24.4 to 40.5) |
| S - Q | 1.3 (-0.3 to 2.5) | 5.1 (2.4 to 8.4) | 8.3 (5.3 to 14.3) |

![share of delay against share of incidents](figure.png)

### 4.2 Class target: major, at the thresholds fixed on CHOOSE

| inputs | precision asked (on CHOOSE) | flagged | precision | recall | flagged a day | share of all future delay |
|---|---|---|---|---|---|---|
| L | 90% | not reached on CHOOSE | | | | |
| L | 80% | not reached on CHOOSE | | | | |
| P | 90% | not reached on CHOOSE | | | | |
| P | 80% | not reached on CHOOSE | | | | |
| S | 90% | not reached on CHOOSE | | | | |
| S | 80% | 32 | 65.6 (51.6 to 79.3) | 3.5 (2.3 to 4.8) | 0.52 (0.34 to 0.72) | 3.5 (2.2 to 5.1) |

### 4.3 Calibration of S

| predicted probability of major | incidents | mean predicted | observed major |
|---|---|---|---|
| 0.00-0.02 | 8,344 | 0.7% | 0.4% |
| 0.02-0.05 | 2,292 | 3.2% | 3.9% |
| 0.05-0.10 | 1,173 | 7.0% | 9.3% |
| 0.10-0.20 | 795 | 14.0% | 15.2% |
| 0.20-0.40 | 468 | 27.5% | 27.1% |
| 0.40-0.60 | 165 | 48.0% | 47.9% |
| 0.60-0.80 | 53 | 69.2% | 71.7% |
| 0.80-0.90 | 7 | 83.8% | 57.1% |

Brier score 0.0349 (always saying the base rate: 0.0430).

| tenth of the regression score | incidents | exp(predicted log) - 1 | observed mean future delay | observed median |
|---|---|---|---|---|
| 1 | 1,330 | 0 | -16 | -1 |
| 2 | 1,330 | 1 | -21 | -2 |
| 3 | 1,330 | 1 | -18 | -3 |
| 4 | 1,330 | 2 | -13 | -2 |
| 5 | 1,330 | 3 | -4 | -1 |
| 6 | 1,330 | 5 | 15 | 2 |
| 7 | 1,330 | 8 | 37 | 10 |
| 8 | 1,329 | 15 | 62 | 22 |
| 9 | 1,329 | 29 | 126 | 72 |
| 10 | 1,329 | 111 | 289 | 176 |

### 4.4 Splits

| part of TEST | incidents | share of delay | share of major | L top 5% | P top 5% | Q top 5% | S top 5% | hindsight | S - P | S - Q |
|---|---|---|---|---|---|---|---|---|---|---|
| day (06-20h) | 10,057 | 92.2 (90.0 to 94.2) | 95% | 14.9 (11.9 to 18.5) | 20.1 (16.6 to 24.3) | 33.4 (28.6 to 39.7) | 36.5 (31.3 to 44.7) | 69.1 (59.9 to 83.6) | 16.4 (12.0 to 23.4) | 3.1 (0.8 to 6.9) |
| night | 3,240 | 7.8 (5.8 to 10.0) | 5% | 35.0 (22.5 to 46.2) | 36.0 (24.1 to 46.5) | 50.6 (36.1 to 64.5) | 49.1 (37.1 to 68.1) | 101.2 (88.4 to 123.3) | 13.1 (-1.6 to 37.2) | -1.5 (-8.8 to 12.2) |
| queue visible at t0 | 3,208 | 77.4 (71.7 to 86.7) | 62% | 9.4 (7.5 to 11.1) | 11.6 (9.5 to 13.7) | 19.5 (16.7 to 22.3) | 20.5 (18.1 to 23.0) | 36.3 (34.1 to 38.5) | 8.9 (5.8 to 12.2) | 1.0 (-0.7 to 3.3) |
| no queue visible at t0 | 10,089 | 22.6 (13.3 to 28.3) | 38% | 29.1 (18.4 to 46.6) | 39.8 (28.4 to 66.8) | 54.8 (37.5 to 100.8) | 69.6 (48.4 to 137.5) | 174.9 (122.8 to 347.6) | 29.7 (15.1 to 73.4) | 14.7 (8.1 to 36.3) |
| district 3 | 1,366 | 7.6 (5.4 to 10.2) | 4% | 9.6 (4.8 to 16.2) | 14.5 (7.8 to 21.3) | 28.1 (18.9 to 35.5) | 30.4 (22.9 to 39.6) | 61.5 (50.0 to 77.5) | 15.9 (7.1 to 27.7) | 2.3 (-2.7 to 11.6) |
| district 4 | 4,120 | 29.4 (24.0 to 35.1) | 34% | 14.3 (10.5 to 21.0) | 23.1 (17.5 to 29.6) | 36.5 (29.8 to 44.2) | 41.9 (34.2 to 52.3) | 81.9 (69.0 to 101.6) | 18.8 (10.4 to 28.6) | 5.4 (0.2 to 11.9) |
| district 5 | 422 | 2.0 (1.1 to 3.2) | 2% | 12.0 (2.1 to 24.3) | 32.2 (9.7 to 45.8) | 26.2 (13.6 to 46.7) | 40.7 (22.2 to 59.8) | 72.7 (58.2 to 97.6) | 8.5 (-10.5 to 39.0) | 14.5 (-1.7 to 27.4) |
| district 6 | 576 | 4.2 (2.8 to 6.1) | 3% | 17.4 (6.9 to 28.9) | 24.1 (13.5 to 38.3) | 39.2 (22.7 to 50.3) | 42.8 (24.6 to 53.4) | 69.1 (56.3 to 82.4) | 18.8 (0.3 to 30.9) | 3.7 (-11.8 to 22.1) |
| district 7 | 2,621 | 28.6 (22.2 to 34.2) | 34% | 16.2 (11.8 to 22.5) | 20.9 (14.9 to 30.4) | 38.5 (31.7 to 48.6) | 41.8 (34.1 to 54.0) | 72.3 (59.5 to 95.5) | 20.9 (12.1 to 30.5) | 3.3 (-1.7 to 10.2) |
| district 8 | 1,874 | 12.6 (8.9 to 16.0) | 13% | 17.9 (10.8 to 26.4) | 22.5 (14.1 to 31.3) | 46.0 (33.2 to 63.4) | 47.0 (36.0 to 68.6) | 82.1 (65.5 to 116.4) | 24.5 (14.0 to 44.9) | 1.1 (-4.3 to 10.6) |
| district 10 | 754 | 5.7 (4.1 to 8.0) | 5% | 12.4 (5.5 to 19.4) | 17.5 (8.3 to 25.5) | 33.9 (19.8 to 46.6) | 36.8 (22.9 to 51.0) | 67.1 (56.8 to 81.4) | 19.3 (5.0 to 36.2) | 2.9 (-4.1 to 10.9) |
| district 12 | 1,560 | 9.8 (7.1 to 12.3) | 6% | 21.0 (11.6 to 32.5) | 21.2 (11.9 to 34.1) | 24.4 (17.3 to 38.6) | 29.6 (20.7 to 45.1) | 65.8 (52.0 to 89.9) | 8.4 (-3.4 to 22.5) | 5.3 (-2.3 to 14.4) |

Shares are taken inside each part (top 5% of the part's incidents, share of the part's delay).

| part of TEST | major a day | S at 90%: flagged a day | precision | recall | S at 80%: flagged a day | precision | recall |
|---|---|---|---|---|---|---|---|
| day (06-20h) | 9.3 | - | - | - | 0.51 (0.33 to 0.70) | 64.5 (50.0 to 78.6) | 3.5 (2.2 to 4.9) |
| night | 0.5 | - | - | - | 0.02 (0.00 to 0.05) | 100.0 (100.0 to 100.0) | 3.2 (0.0 to 12.0) |
| queue visible at t0 | 6.1 | - | - | - | 0.52 (0.34 to 0.72) | 65.6 (51.6 to 79.3) | 5.7 (3.6 to 7.8) |
| no queue visible at t0 | 3.8 | - | - | - | 0.00 (0.00 to 0.00) | - | 0.0 (0.0 to 0.0) |
| district 3 | 0.4 | - | - | - | 0.02 (0.00 to 0.05) | 100.0 (100.0 to 100.0) | 4.3 (0.0 to 12.1) |
| district 4 | 3.3 | - | - | - | 0.15 (0.07 to 0.23) | 55.6 (20.0 to 87.5) | 2.5 (0.5 to 4.9) |
| district 5 | 0.1 | - | - | - | 0.00 (0.00 to 0.00) | - | 0.0 (0.0 to 0.0) |
| district 6 | 0.3 | - | - | - | 0.00 (0.00 to 0.00) | - | 0.0 (0.0 to 0.0) |
| district 7 | 3.3 | - | - | - | 0.26 (0.13 to 0.43) | 62.5 (45.5 to 81.8) | 4.9 (2.4 to 7.5) |
| district 8 | 1.3 | - | - | - | 0.05 (0.00 to 0.11) | 66.7 (0.0 to 100.0) | 2.5 (0.0 to 6.7) |
| district 10 | 0.4 | - | - | - | 0.03 (0.00 to 0.08) | 100.0 (100.0 to 100.0) | 7.4 (0.0 to 17.7) |
| district 12 | 0.6 | - | - | - | 0.02 (0.00 to 0.05) | 100.0 (100.0 to 100.0) | 2.6 (0.0 to 6.8) |

### 4.5 What is persistence and what is new

Major incidents on TEST: 599; with no queue visible at t0: 229 (38%).

| share of the major incidents that are inside the ranking's top 5% | queue visible at t0 | no queue visible at t0 | all |
|---|---|---|---|
| L | 16.2 (12.2 to 20.5) | 17.0 (10.5 to 23.3) | 16.5 (12.8 to 20.2) |
| P | 23.2 (18.9 to 27.6) | 18.3 (13.1 to 23.8) | 21.4 (18.0 to 24.4) |
| Q | 50.3 (45.4 to 54.8) | 6.1 (2.7 to 10.5) | 33.4 (29.4 to 37.4) |
| S | 55.7 (50.8 to 60.6) | 6.6 (3.6 to 9.7) | 36.9 (32.8 to 41.1) |

### 4.6 The same rankings at placebo moments (plan change 3)

12,108 placebo moments with sensors (the TEST collisions, 14 days earlier, same place and clock). Mean future delay -5 vehicle-hours against 46 at the logged collisions; 'major' by the frozen cut: 1.7 (1.3 to 2.0)% of placebo moments against 4.5% of collisions.

| ranking | share of placebo moments scoring above the cut that holds the top 5% of true collisions | major among those (placebo) | major among the true top 5% |
|---|---|---|---|
| L | 4.9 (4.2 to 5.5) | 3% | 15% |
| P | 5.0 (4.5 to 5.5) | 4% | 19% |
| Q | 3.5 (3.0 to 4.0) | 18% | 30% |
| S | 2.1 (1.7 to 2.5) | 24% | 33% |

- S classifier at the 80% threshold: flags 0.02 (0.00 to 0.07)% of placebo moments (3 moments, of which major: 100%) against 0.24% of the logged collisions.

### 4.7 Other decision times (description)

| decision time | newest known step | L top 5% | P top 5% | Q top 5% | S top 5% | hindsight | S - P | S - Q | S at 90%: flagged a day, recall | S at 80%: flagged a day, recall |
|---|---|---|---|---|---|---|---|---|---|---|
| log + 5 min | the one before the log minute | 16.7 (13.5 to 20.1) | 21.2 (18.1 to 24.7) | 36.0 (30.8 to 43.0) | 39.8 (34.0 to 47.8) | 76.1 (66.2 to 91.4) | 18.6 (13.6 to 25.5) | 3.8 (2.0 to 6.2) | not reached | not reached |
| log + 10 min | the one holding the log minute | 16.8 (13.5 to 20.5) | 21.8 (18.9 to 25.9) | 37.0 (31.9 to 43.7) | 42.1 (35.7 to 50.6) | 76.8 (66.8 to 92.3) | 20.3 (14.8 to 27.0) | 5.1 (2.4 to 8.4) | not reached | 0.52 (0.34 to 0.72); 3.5 (2.3 to 4.8) |
| log + 20 min | two after it | 17.7 (14.5 to 21.4) | 22.5 (19.3 to 26.6) | 41.8 (35.7 to 50.4) | 49.2 (42.8 to 60.3) | 79.9 (69.3 to 96.3) | 26.7 (21.6 to 35.7) | 7.5 (4.8 to 12.0) | 0.25 (0.13 to 0.39); 1.7 (0.6 to 2.9) | 1.02 (0.72 to 1.33); 6.7 (4.6 to 8.8) |

## 5. All incident types, TEST, decision at log + 10 minutes

31,755 incidents with sensors (521 a day); future net delay 11299 (7276 to 15485) vehicle-hours a day; major (own frozen cut): 4.9% (25.6 a day).

| ranking | top 1% | top 5% | top 10% | incidents a day for 50% of delay | for 80% |
|---|---|---|---|---|---|
| L, log only | 8.7 (6.4 to 12.6) | 27.7 (22.8 to 36.9) | 44.5 (38.0 to 57.0) | 63.0 (41.8 to 81.1) | 164.4 (102.0 to 207.0) |
| P, log + place and clock | 10.0 (7.6 to 14.4) | 34.5 (28.4 to 45.6) | 50.6 (43.1 to 65.3) | 51.4 (30.6 to 66.1) | 129.1 (77.4 to 182.9) |
| Q, delay already measured | 22.3 (17.1 to 32.0) | 60.5 (47.9 to 82.6) | 84.1 (69.2 to 113.7) | 19.2 (10.5 to 28.4) | 46.4 (23.9 to 71.0) |
| S, P + loops up to t0 | 24.1 (18.9 to 34.5) | 68.5 (53.9 to 95.9) | 98.1 (79.9 to 135.0) | 16.4 (8.8 to 23.6) | 34.5 (18.8 to 53.7) |
| hindsight (ceiling) | 45.7 (35.7 to 65.7) | 120.0 (95.3 to 170.0) | 163.0 (131.1 to 227.2) | 6.0 (3.4 to 9.0) | 12.5 (6.8 to 19.4) |

| paired difference (points of all future delay) | top 1% | top 5% | top 10% |
|---|---|---|---|
| S - L | 15.4 (11.4 to 23.3) | 40.8 (30.0 to 60.0) | 53.6 (40.7 to 79.4) |
| S - P | 14.1 (10.4 to 21.1) | 34.0 (24.4 to 51.0) | 47.5 (35.2 to 70.6) |
| S - Q | 1.7 (-0.2 to 4.2) | 8.0 (5.0 to 13.6) | 14.0 (9.3 to 21.6) |

| inputs | precision asked (on CHOOSE) | flagged | precision | recall | flagged a day | share of all future delay |
|---|---|---|---|---|---|---|
| L | 90% | not reached on CHOOSE | | | | |
| L | 80% | not reached on CHOOSE | | | | |
| P | 90% | not reached on CHOOSE | | | | |
| P | 80% | not reached on CHOOSE | | | | |
| S | 90% | 28 | 92.9 (81.8 to 100.0) | 1.7 (1.1 to 2.3) | 0.46 (0.30 to 0.66) | 3.2 (1.9 to 5.0) |
| S | 80% | 100 | 83.0 (75.0 to 89.8) | 5.3 (4.2 to 6.4) | 1.64 (1.25 to 2.05) | 10.2 (7.4 to 14.6) |

| decision time | newest known step | L top 5% | P top 5% | Q top 5% | S top 5% | hindsight | S - P | S - Q | S at 90%: flagged a day, recall | S at 80%: flagged a day, recall |
|---|---|---|---|---|---|---|---|---|---|---|
| log + 5 min | the one before the log minute | 26.7 (22.5 to 34.7) | 32.4 (26.9 to 43.1) | 59.6 (47.5 to 81.2) | 64.5 (51.4 to 89.7) | 118.8 (94.4 to 168.0) | 32.1 (23.8 to 47.8) | 4.9 (2.6 to 9.3) | 0.66 (0.43 to 0.93); 2.3 (1.5 to 3.3) | 1.23 (0.85 to 1.64); 4.1 (3.0 to 5.3) |
| log + 10 min | the one holding the log minute | 27.7 (22.8 to 36.9) | 34.5 (28.4 to 45.6) | 60.5 (47.9 to 82.6) | 68.5 (53.9 to 95.9) | 120.0 (95.3 to 170.0) | 34.0 (24.4 to 51.0) | 8.0 (5.0 to 13.6) | 0.46 (0.30 to 0.66); 1.7 (1.1 to 2.3) | 1.64 (1.25 to 2.05); 5.3 (4.2 to 6.4) |
| log + 20 min | two after it | 29.8 (24.3 to 39.7) | 36.1 (28.9 to 49.1) | 67.1 (53.5 to 94.6) | 78.8 (61.9 to 112.5) | 126.3 (99.5 to 181.6) | 42.7 (32.3 to 65.0) | 11.7 (7.2 to 19.5) | 0.80 (0.52 to 1.11); 2.9 (1.8 to 3.9) | 2.28 (1.84 to 2.74); 7.0 (5.9 to 8.1) |

## 6. 2026: the frozen models on the product's own days

| stage | count |
|---|---|
| log entries | 7,878 |
| collision entries | 3,301 |
| collision entries with route and direction in the road text | 2,057 |
| placed on the route by coordinates | 2,051 |
| incidents after grouping | 1,692 |
| incidents on a chain with sensors | 1,658 |
| incidents logged where the state has step K and the three hours after | 622 |
| incidents that have the sensors at t0 | 267 |

Log first seen 2026-12-29 18:08:00 to 2026-12-31 16:21:00; sensor state: 2 day files, 29 hours with data. Minutes from the logged minute to the collector first seeing the entry (collisions seen from 30 Dec): 25% 3, median 4, 75% 6, 90% 7; seen within 10 minutes: 96%.

**nine districts**: 267 incidents with sensors, logged in 19 different hours (by district: 3: 31, 5: 19, 6: 24, 7: 67, 8: 33, 10: 18, 11: 17, 12: 58); major by the frozen 2024 cut (423 vehicle-hours): 3; queue visible at t0: 12%; first seen by log + 10 min: 99%. Future net delay: -2,712 vehicle-hours in all (mean -10 (-33 to 12) per incident), positive part 8,085.

| ranking | mean future delay of its top 5% (vehicle-hours) | of its top 10% | share of the positive delay in its top 5% | in its top 10% | places of the major incidents in the ranking |
|---|---|---|---|---|---|
| L, log only | 59 (-106 to 301) | 70 (-35 to 219) | 20.6 (0.6 to 43.4) | 34.4 (11.2 to 50.1) | 10, 17, 68 of 267 |
| P, log + place and clock | 72 (-57 to 322) | 45 (-91 to 191) | 18.2 (2.9 to 31.3) | 40.7 (19.0 to 58.2) | 4, 16, 21 of 267 |
| Q, delay already measured | 66 (-60 to 187) | 52 (-27 to 128) | 19.2 (6.9 to 34.4) | 31.2 (16.8 to 48.2) | 12, 52, 239 of 267 |
| S, P + loops up to t0 | 99 (-18 to 246) | 76 (15 to 127) | 21.8 (9.3 to 36.5) | 31.7 (19.2 to 46.4) | 12, 43, 72 of 267 |
| hindsight (ceiling) | 352 (212 to 515) | 229 (145 to 373) | 56.5 (33.7 to 71.3) | 73.6 (61.2 to 80.2) | 1, 2, 3 of 267 |

S classifier at the 80% threshold: 0 flagged. Top 5% = 13 incidents, top 10% = 26.

**the eight districts of 2024**: 250 incidents with sensors, logged in 19 different hours (by district: 3: 31, 5: 19, 6: 24, 7: 67, 8: 33, 10: 18, 12: 58); major by the frozen 2024 cut (423 vehicle-hours): 3; queue visible at t0: 13%; first seen by log + 10 min: 99%. Future net delay: -2,656 vehicle-hours in all (mean -11 (-34 to 12) per incident), positive part 7,695.

| ranking | mean future delay of its top 5% (vehicle-hours) | of its top 10% | share of the positive delay in its top 5% | in its top 10% | places of the major incidents in the ranking |
|---|---|---|---|---|---|
| L, log only | 66 (-117 to 343) | 71 (-36 to 222) | 21.6 (0.6 to 45.6) | 35.7 (11.0 to 52.3) | 10, 17, 66 of 250 |
| P, log + place and clock | 106 (-5 to 327) | 33 (-107 to 186) | 19.1 (3.1 to 32.3) | 40.7 (19.4 to 57.8) | 4, 16, 21 of 250 |
| Q, delay already measured | 45 (-73 to 172) | 47 (-34 to 126) | 15.9 (4.5 to 32.8) | 30.7 (15.9 to 49.5) | 12, 51, 231 of 250 |
| S, P + loops up to t0 | 106 (-19 to 283) | 76 (10 to 128) | 22.8 (9.2 to 39.6) | 32.3 (18.1 to 49.9) | 12, 43, 72 of 250 |
| hindsight (ceiling) | 367 (217 to 584) | 228 (143 to 364) | 57.3 (33.2 to 71.6) | 74.2 (59.7 to 81.4) | 1, 2, 3 of 250 |

S classifier at the 80% threshold: 0 flagged. Top 5% = 12 incidents, top 10% = 25.


## 7. Description on CHOOSE (not a test)

S's top 5% holds 42.3% of the future delay on CHOOSE. Shuffling one group of inputs among the incidents (mean of 5 shuffles) lowers it by:

| group of inputs | inputs | points lost |
|---|---|---|
| gross delay already measured (s_g*) | 4 | 22.2 |
| scene zone (-0.5 to 1 mile) | 17 | 5.5 |
| log line (L inputs) | 20 | 3.3 |
| upstream 3-5 and 5-10 miles (demand) | 32 | 3.1 |
| downstream and capacity (s_dn_*, s_cap_*, s_thru) | 20 | 1.6 |
| place, clock, which sensors work (P inputs) | 28 | 1.5 |
| upstream 1-3 miles | 16 | 1.5 |
| queue reach, slow stations, growth | 7 | -0.1 |

Ranking by one number alone, top 5% on CHOOSE:

| number | share of future delay held |
|---|---|
| gross delay at the newest step (Q) | 33.3% |
| queue reach, miles | 26.6% |
| slow stations in the queue (fuse: queue length) | 26.6% |
| lowest speed / usual at the scene (fuse: slow, very slow) | 24.0% |
| highest occupancy at the scene | 14.2% |
| lowest speed at the scene (fuse: blocked) | 14.2% |


Rankings other than the planned one, on CHOOSE (top 5%): the S classifier's probability 42.5%, a regression on the
delay itself instead of its logarithm 43.0%, the planned S 42.3%.

## 8. What could not be measured

- **Cause.** The outcome is excess delay at a place after a log entry, not delay caused by the collision. Placebo
  moments reach the "major" cut 1.7% of the time against 4.5% for collisions. A collision logged inside a queue that
  something else made is credited that queue; the split between overlapping incidents is an equal split, not a cause.
- **The other half.** 47% of logged freeway collisions have no measuring sensors at t0 (63% in district 7). Their delay
  is unknown, and so is whether they are the same kind of incident.
- **Delay off the stretch**: beyond 5 miles upstream (N = 10 gives totals within 2% of N = 5, with more noise), after
  three hours (7% of first-hour queues are not back to usual by then), on ramps, connectors, surface streets and
  diversion routes, and in the opposite direction.
- **The type text at the log minute, 2024.** The 2024 file holds one type per incident, perhaps its last. In the
  product's 2026 log (type at first sight; collision entries with a route and a direction) 22% say "No Inj" and 53%
  "Unkn Inj"; in the 2024 file 31% and 37%. If types were revised after the log minute, L and P are flattered here,
  which makes S's gain over them look smaller, not larger.
- **What the dispatcher's free text would add** (lanes blocked, overturned vehicle, big rig, fire). Neither the 2024
  file nor the product keeps it. This is the most likely source of information about the collisions that turn major
  from free flow, and it was not testable.
- **The measuring flag of 2024** is a classifier (96% of what it calls measured is measured; 80% in district 8), not the
  true % observed. Estimated values let through look like usual traffic and hide delay.
- **The 5-minute lag.** Step i is taken as known 5 minutes after it ends (measured on one day of product files: 0.5 to
  4.5 minutes, one file 58 minutes late). Days when the feed is late or a district is dark were not simulated.
- **January-21 March 2024** (no usual profile), **district 11 in 2024** (no data), districts 1, 2, 9 (no sensors).
- **2026**: 29 hours around New Year's Eve, no district 4, three major incidents. Nothing about 2026 is measured beyond
  "the code runs on the product's own arrays and gives no contradiction".
- **Use.** Nothing here shows that an operator with the list does anything different, or that it helps.

## 9. Files

`plan.md`, `STATE.md`, `handover.md`, `figure.png`; scripts `01_events.py` .. `11_describe.py`, `tr.py`, `core.py` (the
extraction, shared by 2024 and 2026), `feat.py` (outcome and inputs), `meas.py` (measures); `work/frozen.json` (settings,
thresholds, CHOOSE numbers), `models/*.pkl`, `work/test.json` (every TEST number), `work/step1_*.md`,
`work/y26/test26.json`, `work/describe_choose.md`.
