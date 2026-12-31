# Handover to the product (`../..`): rules and numbers

From the hypothesis lab (`results.md`, `tables.md`, `domains.md`). Every number is from the confirmation periods
(1-14 Dec 2026 for the live model `model_r2_noD`, nine districts, 1,980 collisions in range; December 2024 for
the dispatch-log base), with rules frozen on the November days. Those periods had been opened before, so read
the numbers as confirmation, not as a blind test. Frozen thresholds of the live model: day -0.820, week 0.602,
month 1.644.

## 1. Do not add gates. Keep the single threshold.

Measured on 1-14 Dec 2026 at the weekly level (frozen detector: 29.3% found, 0.189 false alarms per station-day,
6.0% of events match a recorded collision). "Same-rate" = what the unchanged detector finds when its threshold
is simply raised to the same false-alarm rate.

| change | found | false alarms per station-day | unchanged detector at the same rate | verdict |
|---|---|---|---|---|
| worst 5% of stations use the monthly threshold | 28.6% (-0.8 pts, -1.4 to -0.1) | 0.163 (-14%) | 28.3% | neutral: optional |
| drop the worst 5% of stations | 26.2% (-3.2) | 0.155 (-18%) | 28.0% | worse: no |
| no alarm in a recurring bottleneck hour | 22.9% (-6.4) | 0.141 (-26%) | 27.4% | worse: no |
| no alarm when already congested before | 20.1% (-9.3) | 0.126 (-33%) | 26.7% | worse: no |
| show only the strong traffic domain | 14.3% (-15.1) | 0.096 (-49%) | 25.0% | worse: no |
| strong domain at its own threshold, monthly threshold elsewhere | 23.2% (-6.1) | 0.108 (-43%) | 25.7% | worse: no |
| require a neighbour station over the threshold within 15 min | 22.7% (-6.7) | 0.122 (-36%) | 26.5% | worse as a gate; use as a tag (section 3) |
| thresholds per district | 29.2% (-0.1) | 0.231 (+22%) | 30.7% | worse: no |

The 2024 base gives the same order (`domains.md`). If fewer alarms are wanted, raise the threshold.

Optional rule (the only one that costs nothing): the 270 stations of `worst_stations_2026.csv` (5% of stations,
most false alarms on 22-30 Nov) alarm only at score >= 1.644. They gave 17.8% of the false alarms of 1-14 Dec
with 4.7% of the station time (0.72 against 0.16 per station-day). Rebuild the list every month from the last
month's false alarms; do not delete the stations.

## 2. Labels to show with each alarm (labels, not filters)

Traffic state of the alarming station **before** the alarm: mean speed `v` and mean occupancy `o` over the six
5-minute steps that end 15 minutes before the alarm time (steps i-8 to i-3 for an alarm at step i), using steps
with at least 50% observed, at least 3 of them.

| label | exact rule | what was measured there (1-14 Dec 2026) |
|---|---|---|
| **strong domain** | station has 4 or more lanes AND `v >= 50 mph` | collisions with 2+ measuring stations within 800 m in this state: 19% of all collisions; found 49% (43-55) at threshold -0.315 (0.95 false alarms per station-day inside), 37% (32-43) at 0.667 (0.25), 24% (19-29) at 1.772 (0.06). With the frozen thresholds: 51% / 37% / 27%. Events match a collision as rarely as elsewhere (5% weekly, 13% monthly) |
| **low trust** | station has 3 lanes or fewer AND `v >= 50 mph` AND `o < 0.07` | 16% of all collisions (14% of those with injuries) happen here; found 20% (daily level), 11% (weekly), 7% (monthly). Half of all station time is in this state: silence here says little |
| recurring bottleneck hour | usual speed of this weekday and clock <= 0.8 x the station's 90th percentile of usual speed | 4.5% of station time, 26% of all false alarms; false-alarm rate x7.2 (6.0-8.8). Collisions here are still found (31%), so tag, do not hide |
| partly observed | percent observed 50-99 | false-alarm rate x1.65 (1.58-1.75) against fully observed |
| corroborated | a neighbour station (up or down, same route and direction) also at score >= 0.602 within 15 min | 5.9% of such alarms match a recorded collision against 2.4% of isolated ones (x2.5, 2.0-3.0); two thirds of alarms are corroborated |

The second half of the strong domain ("two or more measuring stations within 800 m of the collision") was applied
to collisions. For an alarm the nearest equivalent, "another measuring station within 1 mile on the same route
and direction", was **not** tested.

By position (no traffic condition; 39% of collisions): within 400 m of a measuring station with two or more in
range, found 45% / 36% / 25% at 0.77 / 0.25 / 0.05 false alarms per station-day; elsewhere 34% / 28% / 18% at
the same rates. Beyond the 800 m rule: 15% at 0.8-1.5 km and 10% at 1.5-3 km from the nearest measuring station
(weekly level). Found share falls about 1.2 to 1.7 points per 100 m.

## 3. Severity rank: order alerts by score

Collisions in range, by the highest score in their window (frozen thresholds as band edges):

| band | 2026: collisions | injured or killed | tow away | minutes slow in the next 90 | 2024: ambulance en route | median logged duration |
|---|---|---|---|---|---|---|
| under 0.602 (no weekly alarm) | 1351 | 30% | 24% | 16 | 16% | 28 min |
| 0.602 to 1.644 | 234 | 42% | 37% | 38 | 17% | 30 min |
| 1.644 to 2.644 | 164 | 55% | 48% | 46 | 23% | 34 min |
| 2.644 and above | 231 | 59% | 53% | 47 | 33% | 42 min |

Use: sort by score; text for the top two bands: "if this is a crash, about 1 in 2 chance of injury or tow".
The score follows the queue that comes after (rank correlation 0.60 with slow station-time 30-120 min later,
2024) but not the logged duration (0.06): do not show it as "expected duration".
Event precision against the score, everywhere (2026): 6% at 0.67, 10% at 1.16, 14% at 1.65, 19% at 2.14, 23%
at 2.63, 28% at 3.15, 34% at 3.75, 39% (32-46) at 4.05 (11 events a day), 45% (38-53) at 4.35 (6 a day, 2% of
collisions). No domain does better. A "confirmed" tier above about 45% is not available.

## 4. What an alarm can be used for besides its own collision (2024 base, complete dispatch log)

- **Queue warning**: in the 30-60 min after a weekly-level alarm, 3.5 collisions per 100 alarms are logged
  0.5-5 miles upstream on the same route and direction, against 2.2 at the same place and clock in other weeks
  (x1.58, 1.34-1.82); 10-30 min after: 2.85 against 1.55 (x1.83). The same holds for alarms that matched no
  collision (x1.54). On the 2026 crash reports the ratio is x1.22 (0.86-2.0): not established on 14 days.
  Product wording: "slow traffic ahead: collisions in the queue are about 1.6 times as frequent in the next
  hour" (2024 evidence only).
- **Alarm before the log**: 56% of weekly alarms have no incident logged within 3 km in the 90 min before. Of
  these, 19.4% are followed by a logged incident within 60 min (chance: 13.3%; x1.46, 1.36-1.56) and 11.0% by a
  logged collision (chance 6.4%; x1.72). Median lead 24 min (quartiles 11 to 41; chance 28). When the
  scoreboard reports "incident logged later", compare with a chance level of about 13%, not with zero.

## 5. Thresholds, calendar, clock

- Holidays: false alarms are a third of an ordinary weekday's (x0.34, 0.28-0.41, Christmas week 2024; x0.31 on
  26-27 Nov 2026). Never set thresholds on a period that holds holidays: thresholds re-set on 22-30 Nov 2026
  gave 0.25 false alarms per station-day in December against the 0.14 aimed at.
- Districts keep their order (rank correlation 0.92 between November and December; 0.045 per station-day in
  district 5 to 0.60 in district 7 at the weekly threshold), but per-district thresholds did not find more.
- Keep the recorded crash time as the clock for scoring. The dispatch notification time is a median 4 minutes
  later and gives no sharper match (found share -0.7 pts, -1.4 to +0.1; same spread of alarm delays).
- Rain: no established effect on false alarms (x0.90 in Dec 2024; x2.8 with interval 0.6-4.1 in Dec 2026).
  Planned works: alarms x1.7 (1.1-2.6) near open construction-assist logs in 2024, not significant after
  correction; on the live day 30 Dec 2026, 9 of 882 weekly-or-stronger alarms were within 3 km of an active
  closure of `closures.json`, exactly the share of stations near one (1.0%).

## 6. Sentences the product may show

- "On roads of 4 or more lanes with traffic flowing at 50 mph or more and two sensors in range, it finds about
  half of the recorded collisions (49%, 43-55) at 1 false alarm per station per day and 37% at 1 per 4 days;
  elsewhere 32% and 27%."
- "In light traffic on roads of up to 3 lanes it finds 1 in 5 (daily level) to 1 in 9 (weekly level). No alarm
  there does not mean no crash."
- "An alarm is a slowdown, not a confirmed crash: 1 in 17 weekly-level events matches a recorded collision, 1 in
  7 at the monthly level, at most about 4 in 10 of the few strongest."
- "It finds 41% of the collisions with injuries and 49% of those with injuries and a tow, against 18% of those
  with neither (weekly level)."

## 7. Do not claim

- A high-precision or "confirmed" tier, in any domain.
- That severity, tow away or collision type can be used live: they are known only from the report.
- Any number for groups under 100 collisions (SIG alert or traffic break near the collision: 77; broadside,
  overturned; district 5 in 2026).

Files: `domain_A.json` (domain definitions, thresholds inside, per-district thresholds tried),
`worst_stations_2026.csv`, `frozen_disc.json` (station ranks), `domain_A_conf.json` (all numbers above).
