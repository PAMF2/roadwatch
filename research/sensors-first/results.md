# Alarms that fire while the log is silent: results

Plan: `plan.md` (written before any number; one dated addition before December was computed). Numbers: `work/meas_nov.json`, `work/meas_dec.json`, `work/split_*.json`, `work/live.json`; this file is written by `04_report.py` from them. Every interval is 95%, from 2,000 resamples of whole days, unless marked "exact" (binomial, alarms counted as independent; given because a resample of days cannot move a count of 0).

## Short answer

- **The log is almost always first.** At the strict levels 72% to 92% of alarms already have an entry within 3 km when they fire. What is left silent in December 2024: **100 alarms a day** at the month level (48% of that level), 6.8 a day at p70, about 1 a day at p80 and p90, 0.2 a day at the strictest level (8 districts).
- **Few silent alarms are followed.** Month level, December: an entry of any type within 800 m on the same route and direction in the next 60 minutes for **2.9% (2.3 to 3.4)** of silent alarms (89 of 3100); a collision for 1.4% (1.0 to 1.7).
- **That is above chance, by about one point.** Same station and clock on other weeks: 1.6%; difference +1.3 points (+0.7 to +1.9), lift 1.8 (1.5 to 2.3). Equally slow moments the model did not flag: 2.0%; difference +0.9 (+0.3 to +1.4), lift 1.4 (1.2 to 1.7). For collisions: lift 1.9 (1.3 to 2.6) over other weeks, 1.1 (0.8 to 1.5) over equally slow moments (not separable from 1).
- **No level comes near one half.** Best of 142 settings on November: 11.8% (8 of 68). Frozen and applied to December: **0 of 43** (exact interval 0 to 8.2%). The strictest level: 2 of 18 in November, 0 of 7 in December. The level with the clearest excess is p70: 5.7% (2.4 to 9.0) followed in December against 0.8% and 1.3% by chance, 6.8 silent alarms a day, so **about one followed silent alarm every two to three days statewide**, median 22 minutes from the alarm to that entry in the archive (not a lead over the first call).
- **Verdict.** There is no class of alerts where the sensors are reliably first. A silent strong alarm is followed by an entry at its place 3 to 6 times in 100; chance gives 1 to 2 (section 2). The excess is real and small. By the rule fixed in the plan this is a null at the month level (the excess is clear but the lift is under 2) and a measurable but unusable signal at p70 (lift well over 2, 6% followed).

## 1. Silent alarms: how many, what share

Silent = no entry of any type within 3 km on any road from 90 minutes before the alarm to 5 minutes after. Alarm = alarm event (neighbouring stations merged).

| span | level | setting | alarms a day | silent a day | silent share of the level |
|---|---|---|---|---|---|
| November | day | score >= 0.47, 1 step(s), none | 2694 (2390 to 2989) | 1952 (1744 to 2150) | 72.5% (71.6 to 73.5) |
| November | week | score >= 1.62, 1 step(s), none | 734 (619 to 843) | 442 (370 to 511) | 60.2% (58.9 to 61.5) |
| November | month | score >= 1.96, 2 step(s), none | 228 (193 to 260) | 109 (92 to 126) | 48.0% (46.0 to 49.9) |
| November | p70 | score >= 4.42, 1 step(s), none | 28.6 (24.8 to 31.9) | 8.03 (6.63 to 9.43) | 28.1% (25.4 to 30.9) |
| November | p80 | score >= 4.91, 2 step(s), none | 6.67 (5.40 to 7.93) | 1.17 (0.70 to 1.67) | 17.5% (11.8 to 23.5) |
| November | p90 | score >= 4.42, 2 step(s), sig | 5.17 (3.97 to 6.40) | 0.83 (0.50 to 1.20) | 16.1% (10.7 to 21.2) |
| November | pc (strictest) | score >= 4.91, 3 step(s), nb | 3.50 (2.77 to 4.20) | 0.60 (0.30 to 0.93) | 17.1% (9.5 to 24.5) |
| November | op (frozen on November) | score >= 4.00, 2 step(s), sig | 9.50 (7.83 to 11.03) | 2.27 (1.60 to 2.93) | 23.9% (19.2 to 28.1) |
| December | day | score >= 0.47, 1 step(s), none | 2469 (2171 to 2755) | 1807 (1594 to 2012) | 73.2% (72.4 to 74.2) |
| December | week | score >= 1.62, 1 step(s), none | 636 (538 to 733) | 383 (322 to 444) | 60.2% (59.2 to 61.2) |
| December | month | score >= 1.96, 2 step(s), none | 206 (174 to 237) | 100 (84 to 116) | 48.4% (46.9 to 50.0) |
| December | p70 | score >= 4.42, 1 step(s), none | 24.3 (21.2 to 27.3) | 6.77 (5.77 to 7.87) | 27.9% (24.8 to 31.1) |
| December | p80 | score >= 4.91, 2 step(s), none | 6.06 (5.03 to 7.06) | 1.10 (0.77 to 1.45) | 18.1% (13.3 to 23.3) |
| December | p90 | score >= 4.42, 2 step(s), sig | 4.39 (3.58 to 5.19) | 0.87 (0.55 to 1.23) | 19.9% (13.2 to 26.9) |
| December | pc (strictest) | score >= 4.91, 3 step(s), nb | 2.97 (2.29 to 3.71) | 0.23 (0.06 to 0.42) | 7.6% (2.5 to 15.3) |
| December | op (frozen on November) | score >= 4.00, 2 step(s), sig | 7.48 (6.06 to 8.94) | 1.39 (0.97 to 1.84) | 18.5% (13.3 to 24.4) |

The looser the level, the more of its alarms are silent (73% at the day level, 18% at p80): loose alarms fire on ordinary traffic where nothing is ever logged.

**Minutes of grace after the alarm (0, 5, 10).** Month level, share followed within 60 minutes (any type), with chance A beside it:

| span | grace | silent alarms | followed | share | chance A | difference (95%) |
|---|---|---|---|---|---|---|
| November | 0 min | 3361 | 119 | 3.5% (3.0 to 4.1) | 2.3% | +1.2 (+0.6 to +1.9) |
| November | 5 min | 3279 | 102 | 3.1% (2.6 to 3.6) | 2.0% | +1.1 (+0.6 to +1.7) |
| November | 10 min | 3204 | 89 | 2.8% (2.3 to 3.3) | 1.9% | +0.9 (+0.3 to +1.5) |
| December | 0 min | 3189 | 108 | 3.4% (2.7 to 4.0) | 1.7% | +1.7 (+1.0 to +2.3) |
| December | 5 min | 3100 | 89 | 2.9% (2.3 to 3.4) | 1.6% | +1.3 (+0.7 to +1.9) |
| December | 10 min | 3039 | 75 | 2.5% (1.9 to 3.0) | 1.4% | +1.0 (+0.4 to +1.5) |

With no grace the share is higher (entries written in the 5 minutes after the alarm count as 'followed'); with 10 minutes it is lower. The excess over chance stays between about 1 and 2 points in every case. A quarter to a third of the alarms that count as followed with no grace owe it to an entry written within 10 minutes of the alarm, too soon to be of use. Five minutes is also what the product can know: its stored log shows an entry a median of 4 minutes after its logged minute (2 to 7 for the middle 80% of 8387 entries).

## 2. What follows a silent alarm

Chance A = the same station and clock 1, 2 and 3 weeks before and after, where the log was silent too (found for 99% to 100% of silent alarms). Chance B = the same station on another day of the month, speed over usual within 0.05 of the alarm's, log silent, model not flagging (found for 70% to 100%). Differences and lifts use the alarms that have a control, so they can differ slightly from share minus chance. A lift is "n/a" when chance is 0 in the sample.

### Any type, within 60 minutes, 800 m, same route and direction

| span | level | silent alarms | followed | share (95%) | exact interval | chance A: other weeks | difference, points | lift | chance B: equally slow, not flagged | difference, points | lift |
|---|---|---|---|---|---|---|---|---|---|---|---|
| November | day | 58557 | 1058 | 1.8% (1.6 to 2.0) | 1.7 to 1.9 | 1.7% | +0.1 (-0.1 to +0.3) | 1.1 (1.0 to 1.2) | 1.4% | +0.4 (+0.2 to +0.6) | 1.3 (1.2 to 1.4) |
| November | week | 13263 | 350 | 2.6% (2.4 to 2.8) | 2.4 to 2.9 | 2.0% | +0.6 (+0.3 to +0.8) | 1.3 (1.1 to 1.4) | 2.0% | +0.6 (+0.4 to +0.9) | 1.3 (1.2 to 1.4) |
| November | month | 3279 | 102 | 3.1% (2.6 to 3.6) | 2.5 to 3.8 | 2.0% | +1.1 (+0.6 to +1.7) | 1.6 (1.3 to 1.9) | 2.4% | +0.7 (+0.2 to +1.2) | 1.3 (1.1 to 1.6) |
| November | p70 | 241 | 13 | 5.4% (2.6 to 8.4) | 2.9 to 9.0 | 1.4% | +4.0 (+1.4 to +6.7) | 3.8 (2.0 to 7.6) | 3.8% | +1.9 (-1.5 to +5.7) | 1.5 (0.7 to 3.0) |
| November | p80 | 35 | 3 | 8.6% (0.0 to 18.5) | 1.8 to 23.1 | 0.0% | +8.6 (+0.0 to +18.5) | n/a | 3.2% | +3.2 (-7.1 to +14.7) | 2.0 (0.0 to 5.0) |
| November | p90 | 25 | 2 | 8.0% (0.0 to 21.9) | 1.0 to 26.0 | 0.0% | +8.0 (+0.0 to +21.9) | n/a | 7.4% | -7.4 (-14.8 to +0.0) | 0.0 (0.0 to 0.0) |
| November | pc (strictest) | 18 | 2 | 11.1% (0.0 to 33.3) | 1.4 to 34.7 | 0.0% | +11.1 (+0.0 to +33.3) | n/a | 0.0% | +6.2 (+0.0 to +22.2) | n/a |
| November | op (frozen on November) | 68 | 8 | 11.8% (4.8 to 19.3) | 5.2 to 21.9 | 1.3% | +10.5 (+4.2 to +17.7) | 9.2 (3.8 to 40.0) | 6.0% | +5.5 (-3.5 to +14.7) | 1.9 (0.6 to 12.5) |
| December | day | 56029 | 1065 | 1.9% (1.7 to 2.0) | 1.8 to 2.0 | 1.5% | +0.4 (+0.2 to +0.6) | 1.3 (1.1 to 1.4) | 1.5% | +0.4 (+0.2 to +0.6) | 1.3 (1.1 to 1.4) |
| December | week | 11885 | 290 | 2.4% (2.1 to 2.8) | 2.2 to 2.7 | 1.8% | +0.6 (+0.2 to +1.0) | 1.3 (1.1 to 1.6) | 2.0% | +0.4 (-0.0 to +0.9) | 1.2 (1.0 to 1.4) |
| December | month | 3100 | 89 | 2.9% (2.3 to 3.4) | 2.3 to 3.5 | 1.6% | +1.3 (+0.7 to +1.9) | 1.8 (1.5 to 2.3) | 2.0% | +0.9 (+0.3 to +1.4) | 1.4 (1.2 to 1.7) |
| December | p70 | 210 | 12 | 5.7% (2.4 to 9.0) | 3.0 to 9.8 | 0.8% | +4.9 (+1.6 to +8.4) | 7.1 (2.7 to 22.0) | 1.3% | +4.5 (+1.3 to +7.8) | 4.4 (2.0 to 9.0) |
| December | p80 | 34 | 0 | 0.0% (0.0 to 0.0) | 0.0 to 10.3 | 2.0% | -2.0 (-4.3 to +0.0) | 0.0 (0.0 to 0.0) | 0.6% | -0.6 (-2.0 to +0.0) | 0.0 (0.0 to 0.0) |
| December | p90 | 27 | 0 | 0.0% (0.0 to 0.0) | 0.0 to 12.8 | 2.5% | -2.5 (-5.2 to +0.0) | 0.0 (0.0 to 0.0) | 1.1% | -1.1 (-2.9 to +0.0) | 0.0 (0.0 to 0.0) |
| December | pc (strictest) | 7 | 0 | 0.0% (0.0 to 0.0) | 0.0 to 41.0 | 2.9% | -2.9 (-10.0 to +0.0) | 0.0 (0.0 to 0.0) | 0.0% | +0.0 (+0.0 to +0.0) | n/a |
| December | op (frozen on November) | 43 | 0 | 0.0% (0.0 to 0.0) | 0.0 to 8.2 | 2.3% | -2.3 (-4.8 to -0.4) | 0.0 (0.0 to 0.0) | 2.4% | -2.4 (-4.9 to +0.0) | 0.0 (0.0 to 0.0) |

### Collision, within 60 minutes

| span | level | silent alarms | followed | share (95%) | exact interval | chance A: other weeks | difference, points | lift | chance B: equally slow, not flagged | difference, points | lift |
|---|---|---|---|---|---|---|---|---|---|---|---|
| November | day | 58557 | 549 | 0.9% (0.8 to 1.0) | 0.9 to 1.0 | 0.9% | +0.1 (-0.0 to +0.2) | 1.1 (1.0 to 1.2) | 0.7% | +0.2 (+0.1 to +0.3) | 1.4 (1.2 to 1.5) |
| November | week | 13263 | 186 | 1.4% (1.2 to 1.6) | 1.2 to 1.6 | 1.1% | +0.3 (+0.1 to +0.5) | 1.3 (1.1 to 1.5) | 1.1% | +0.3 (+0.1 to +0.5) | 1.3 (1.1 to 1.5) |
| November | month | 3279 | 54 | 1.6% (1.3 to 2.0) | 1.2 to 2.1 | 1.1% | +0.6 (+0.2 to +1.0) | 1.5 (1.2 to 2.0) | 1.1% | +0.5 (+0.1 to +0.9) | 1.4 (1.1 to 1.9) |
| November | p70 | 241 | 6 | 2.5% (0.8 to 4.4) | 0.9 to 5.3 | 0.6% | +1.9 (+0.3 to +3.5) | 4.0 (1.6 to 11.7) | 1.9% | +0.7 (-1.7 to +3.3) | 1.4 (0.3 to 4.3) |
| November | p80 | 35 | 0 | 0.0% (0.0 to 0.0) | 0.0 to 10.0 | 0.0% | +0.0 (+0.0 to +0.0) | n/a | 0.0% | +0.0 (+0.0 to +0.0) | n/a |
| November | p90 | 25 | 0 | 0.0% (0.0 to 0.0) | 0.0 to 13.7 | 0.0% | +0.0 (+0.0 to +0.0) | n/a | 6.3% | -6.3 (-13.8 to +0.0) | 0.0 (0.0 to 0.0) |
| November | pc (strictest) | 18 | 0 | 0.0% (0.0 to 0.0) | 0.0 to 18.5 | 0.0% | +0.0 (+0.0 to +0.0) | n/a | 0.0% | +0.0 (+0.0 to +0.0) | n/a |
| November | op (frozen on November) | 68 | 5 | 7.4% (1.8 to 13.1) | 2.4 to 16.3 | 1.0% | +6.4 (+1.5 to +11.4) | 7.5 (4.0 to 20.0) | 2.3% | +7.3 (-0.8 to +15.8) | 4.2 (0.7 to 35.0) |
| December | day | 56029 | 589 | 1.1% (0.9 to 1.2) | 1.0 to 1.1 | 0.8% | +0.3 (+0.1 to +0.4) | 1.3 (1.1 to 1.5) | 0.8% | +0.3 (+0.2 to +0.4) | 1.3 (1.2 to 1.5) |
| December | week | 11885 | 162 | 1.4% (1.1 to 1.6) | 1.2 to 1.6 | 0.9% | +0.4 (+0.2 to +0.7) | 1.5 (1.2 to 1.8) | 1.1% | +0.3 (-0.1 to +0.5) | 1.2 (1.0 to 1.5) |
| December | month | 3100 | 42 | 1.4% (1.0 to 1.7) | 1.0 to 1.8 | 0.7% | +0.7 (+0.2 to +1.0) | 1.9 (1.3 to 2.6) | 1.3% | +0.2 (-0.3 to +0.6) | 1.1 (0.8 to 1.5) |
| December | p70 | 210 | 11 | 5.2% (2.2 to 8.7) | 2.6 to 9.2 | 0.3% | +4.9 (+1.7 to +8.3) | 15.0 (4.6 to 65.0) | 1.1% | +4.2 (+1.1 to +7.5) | 4.7 (2.0 to 11.5) |
| December | p80 | 34 | 0 | 0.0% (0.0 to 0.0) | 0.0 to 10.3 | 1.0% | -1.0 (-3.3 to +0.0) | 0.0 (0.0 to 0.0) | 0.6% | -0.6 (-2.0 to +0.0) | 0.0 (0.0 to 0.0) |
| December | p90 | 27 | 0 | 0.0% (0.0 to 0.0) | 0.0 to 12.8 | 0.0% | +0.0 (+0.0 to +0.0) | n/a | 0.0% | +0.0 (+0.0 to +0.0) | n/a |
| December | pc (strictest) | 7 | 0 | 0.0% (0.0 to 0.0) | 0.0 to 41.0 | 0.0% | +0.0 (+0.0 to +0.0) | n/a | 0.0% | +0.0 (+0.0 to +0.0) | n/a |
| December | op (frozen on November) | 43 | 0 | 0.0% (0.0 to 0.0) | 0.0 to 8.2 | 0.0% | +0.0 (+0.0 to +0.0) | n/a | 1.8% | -1.8 (-3.7 to +0.0) | 0.0 (0.0 to 0.0) |

Reading: at the day level a silent alarm is followed no more often than the same place and clock on another week in November (lift 1.1) and slightly more in December (1.3). From the week level up the excess is steady, about half a point to one point. Only p70 shows a lift clearly over 2 in both months against other weeks; against equally slow moments it holds in December and not in November. At p80, p90, pc and the frozen operating level December has no followed alarm at all.

### The two months together, strict levels (the levels were not chosen on this measure)

| level | silent alarms, Nov + Dec | followed within 60 min, any type | share | exact interval | collision | share | exact interval |
|---|---|---|---|---|---|---|---|
| p70 | 451 | 25 | 5.5% | 3.6 to 8.1 | 17 | 3.8% | 2.2 to 6.0 |
| p80 | 69 | 3 | 4.3% | 0.9 to 12.2 | 0 | 0.0% | 0.0 to 5.2 |
| p90 | 52 | 2 | 3.8% | 0.5 to 13.2 | 0 | 0.0% | 0.0 to 6.8 |
| pc (strictest) | 25 | 2 | 8.0% | 1.0 to 26.0 | 0 | 0.0% | 0.0 to 13.7 |

Even the upper ends are far from one half.

### By window (month level and p70, any type)

| span | level | 15 min | 30 min | 60 min | 120 min | chance A at 15 / 30 / 60 / 120 |
|---|---|---|---|---|---|---|
| November | month | 0.7% (0.4 to 1.0) | 1.8% (1.4 to 2.3) | 3.1% (2.6 to 3.6) | 5.6% (4.8 to 6.5) | 0.4% / 0.9% / 2.0% / 4.0% |
| November | p70 | 1.7% (0.4 to 3.3) | 3.7% (1.7 to 6.1) | 5.4% (2.6 to 8.4) | 9.1% (5.8 to 12.3) | 0.5% / 0.9% / 1.4% / 2.7% |
| December | month | 0.9% (0.6 to 1.2) | 1.9% (1.4 to 2.3) | 2.9% (2.3 to 3.4) | 4.8% (3.9 to 5.5) | 0.3% / 0.7% / 1.6% / 3.3% |
| December | p70 | 1.9% (0.4 to 3.7) | 4.3% (1.5 to 7.4) | 5.7% (2.4 to 9.0) | 6.2% (2.9 to 9.7) | 0.1% / 0.4% / 0.8% / 1.4% |

Lift over other weeks at the month level, by window: November 2.1 / 2.0 / 1.6 / 1.4; December 3.6 / 2.5 / 1.8 / 1.4. What the alarm adds comes early and fades by two hours.

### By type (month level, within 60 minutes; an alarm can count in more than one)

| type | November: alarms followed | share | chance A | December: alarms followed | share | chance A |
|---|---|---|---|---|---|---|
| collision | 54 | 1.65% (1.30 to 2.03) | 1.06% | 42 | 1.35% (0.97 to 1.71) | 0.71% |
| hazard | 36 | 1.10% (0.77 to 1.49) | 0.79% | 40 | 1.29% (0.84 to 1.78) | 0.66% |
| animal | 2 | 0.06% (0.00 to 0.15) | 0.03% | 2 | 0.06% (0.00 to 0.17) | 0.06% |
| debris | 0 | 0.00% (0.00 to 0.00) | 0.00% | 0 | 0.00% (0.00 to 0.00) | 0.01% |
| fire | 4 | 0.12% (0.03 to 0.24) | 0.07% | 0 | 0.00% (0.00 to 0.00) | 0.10% |
| closure | 3 | 0.09% (0.00 to 0.20) | 0.04% | 2 | 0.06% (0.00 to 0.16) | 0.00% |
| roadwork | 3 | 0.09% (0.00 to 0.19) | 0.03% | 2 | 0.06% (0.00 to 0.16) | 0.02% |
| weather | 0 | 0.00% (0.00 to 0.00) | 0.00% | 0 | 0.00% (0.00 to 0.00) | 0.00% |
| other | 3 | 0.09% (0.00 to 0.20) | 0.04% | 1 | 0.03% (0.00 to 0.10) | 0.03% |

Collisions and "traffic hazard" make up nearly all of it. **Stalled vehicle and debris cannot be given:** the 2024 file has no such types; both are inside "1125-Traffic Hazard" and the detail text is not in the file. Fire, closure and roadwork after a silent alarm are too rare to tell from chance (0 to 4 alarms a month).

### Minutes from the alarm to the first entry

| span | level | followed within 60 min | quartile, median, quartile | median (95%) | followed within 120 min | quartile, median, quartile |
|---|---|---|---|---|---|---|
| November | day | 1058 | 18, 30, 45 | 29 to 31 | 2058 | 29, 59, 88 |
| November | week | 350 | 16, 29, 46 | 25 to 32 | 633 | 26, 55, 86 |
| November | month | 102 | 16, 27, 42 | 22 to 32 | 185 | 25, 54, 90 |
| November | p70 | 13 | 11, 19, 34 | 11 to 28 | 22 | 18, 36, 93 |
| December | day | 1065 | 18, 32, 46 | 31 to 33 | 2041 | 31, 57, 87 |
| December | week | 290 | 13, 28, 42 | 26 to 31 | 560 | 27, 59, 87 |
| December | month | 89 | 14, 25, 37 | 19 to 29 | 149 | 22, 43, 79 |
| December | p70 | 12 | 15, 22, 29 | 16 to 30 | 13 | 15, 23, 33 |

About 25 minutes at the month level, about 20 at p70. A pure coincidence inside a 5-to-60-minute window would have a median near 32; the day level shows exactly that (30 to 32). These are archive times: live, the 5-minute file reached the product a median of 7 minutes after the end of its interval (3 to 17 for the middle 80% of 2634 files fetched live), which comes off the lead.

### Wider rule: 3 km on the same route, either direction (secondary; close to the product's)

| span | level | silent | followed within 60 | share | chance A | lift | chance B | lift | within 90: share | chance A |
|---|---|---|---|---|---|---|---|---|---|---|
| November | month | 3279 | 461 | 14.1% (12.5 to 15.5) | 11.1% | 1.3 (1.1 to 1.4) | 11.3% | 1.2 (1.1 to 1.4) | 18.9% (17.1 to 20.5) | 16.3% |
| November | p70 | 241 | 40 | 16.6% (11.1 to 22.3) | 8.7% | 1.9 (1.4 to 2.5) | 11.3% | 1.5 (1.0 to 2.1) | 19.9% (13.5 to 26.8) | 13.2% |
| November | p80 | 35 | 9 | 25.7% (11.1 to 40.9) | 8.4% | 3.1 (1.2 to 6.3) | 10.6% | 2.4 (0.9 to 7.0) | 31.4% (15.4 to 47.8) | 12.7% |
| November | p90 | 25 | 6 | 24.0% (10.0 to 39.1) | 11.2% | 2.1 (0.7 to 5.7) | 17.3% | 1.2 (0.4 to 3.5) | 28.0% (13.6 to 46.4) | 13.8% |
| November | pc (strictest) | 18 | 5 | 27.8% (8.3 to 53.8) | 9.4% | 3.0 (1.1 to 8.0) | 7.5% | 3.3 (0.8 to 12.5) | 33.3% (15.0 to 55.6) | 14.1% |
| November | op_wide | 35 | 9 | 25.7% (11.1 to 40.9) | 8.4% | 3.1 (1.2 to 6.3) | 10.6% | 2.4 (0.9 to 7.0) | 31.4% (15.4 to 47.8) | 12.7% |
| December | month | 3100 | 425 | 13.7% (12.4 to 14.9) | 10.2% | 1.3 (1.2 to 1.5) | 11.7% | 1.2 (1.1 to 1.3) | 19.2% (17.7 to 20.6) | 15.5% |
| December | p70 | 210 | 36 | 17.1% (11.5 to 22.4) | 9.9% | 1.7 (1.0 to 2.7) | 8.5% | 2.1 (1.4 to 2.8) | 21.0% (15.1 to 26.3) | 14.2% |
| December | p80 | 34 | 4 | 11.8% (2.9 to 22.2) | 12.7% | 0.9 (0.2 to 2.4) | 5.9% | 2.0 (0.4 to 5.0) | 17.6% (6.7 to 29.6) | 17.6% |
| December | p90 | 27 | 6 | 22.2% (8.6 to 38.9) | 17.3% | 1.3 (0.5 to 2.9) | 20.6% | 1.0 (0.2 to 2.5) | 25.9% (12.1 to 40.9) | 20.7% |
| December | pc (strictest) | 7 | 2 | 28.6% (0.0 to 60.0) | 12.9% | 2.2 (0.0 to 10.0) | 14.3% | 2.0 (0.0 to 5.0) | 42.9% (0.0 to 77.8) | 20.0% |
| December | op_wide | 34 | 4 | 11.8% (2.9 to 22.2) | 12.7% | 0.9 (0.2 to 2.4) | 5.9% | 2.0 (0.4 to 5.0) | 17.6% (6.7 to 29.6) | 17.6% |

With 3 km and 90 minutes a fifth to two fifths of silent strong alarms are "followed", but so are 13% to 21% of the same places on other weeks. The rule is wide enough to catch an entry by chance; the excess is 3 to 4 points at the month level and not separable from 0 at the strictest levels in December.

### Road rule (added after November was seen; no verdict attached)

Road-silent = silent, and nothing on the same route and direction from 1 km upstream to 10 km downstream in the 120 minutes before. Followed = an entry in that stretch afterwards.

| span | level | road-silent alarms | a day | followed within 60, any | share | chance A | lift | collision: share | chance A |
|---|---|---|---|---|---|---|---|---|---|
| November | month | 2603 | 86.8 | 280 | 10.8% (9.6 to 12.0) | 8.9% | 1.2 (1.0 to 1.4) | 5.6% (4.6 to 6.7) | 4.6% |
| November | p70 | 202 | 6.7 | 25 | 12.4% (8.8 to 15.7) | 7.8% | 1.6 (1.1 to 2.2) | 6.9% (4.3 to 9.4) | 4.3% |
| November | p80 | 31 | 1.0 | 3 | 9.7% (0.0 to 21.1) | 4.7% | 2.1 (0.0 to 8.2) | 0.0% (0.0 to 0.0) | 3.5% |
| November | pc (strictest) | 15 | 0.5 | 2 | 13.3% (0.0 to 38.5) | 5.8% | 2.3 (0.0 to 8.0) | 0.0% (0.0 to 0.0) | 5.8% |
| December | month | 2435 | 78.5 | 282 | 11.6% (10.3 to 12.8) | 7.9% | 1.5 (1.3 to 1.7) | 5.8% (4.8 to 6.8) | 3.8% |
| December | p70 | 167 | 5.4 | 23 | 13.8% (9.1 to 18.3) | 8.0% | 1.7 (1.0 to 2.8) | 9.0% (4.5 to 13.9) | 3.2% |
| December | p80 | 29 | 0.9 | 0 | 0.0% (0.0 to 0.0) | 11.7% | 0.0 (0.0 to 0.0) | 0.0% (0.0 to 0.0) | 9.4% |
| December | pc (strictest) | 6 | 0.2 | 0 | 0.0% (0.0 to 0.0) | 16.7% | 0.0 (0.0 to 0.0) | 0.0% (0.0 to 0.0) | 16.7% |

Looking 10 km down the road raises the share to 11-14% and the chance level to 8-9%: the same picture.

## 3. Same event or coincidence

Rule (plan section 6): the nearest measuring station on each side of the later entry, at the alarm step; slow = speed at most 80% of usual.

| class | November, month | December, month | November, p70 | December, p70 |
|---|---|---|---|---|
| cannot tell | 3: 3% (0 to 7) | 0: 0% (0 to 0) | 0: 0% (0 to 0) | 0: 0% (0 to 0) |
| head at the entry, fresh | 17: 17% (10 to 24) | 16: 18% (10 to 26) | 3: 23% (0 to 55) | 6: 50% (17 to 81) |
| head at the entry, standing | 7: 7% (3 to 12) | 8: 9% (3 to 15) | 1: 8% (0 to 23) | 0: 0% (0 to 0) |
| inside the queue of an incident already logged farther on | 5: 5% (1 to 8) | 5: 6% (1 to 10) | 1: 8% (0 to 19) | 0: 0% (0 to 0) |
| inside a queue, head farther downstream, nothing logged there | 20: 20% (15 to 25) | 11: 12% (7 to 18) | 3: 23% (0 to 50) | 1: 8% (0 to 31) |
| at the tail | 4: 4% (1 to 8) | 6: 7% (1 to 13) | 0: 0% (0 to 0) | 0: 0% (0 to 0) |
| no slowdown at the place | 46: 45% (36 to 54) | 43: 48% (38 to 60) | 5: 38% (10 to 67) | 5: 42% (11 to 75) |
| **followed alarms** | 102 | 89 | 13 | 12 |

- **Head at the entry** (slow before it, free after it: what a blockage there looks like): 24 of 89 in December (27%), 24 of 102 in November (24%).
- **No slowdown at the entry's place at all: 45% to 48%.** The alarm fired on something else and an entry happened to come.
- Inside a queue or at its tail: a quarter. The later entry is a crash or a hazard in traffic that was already queued; in 5% the queue belongs to an incident already logged 3 to 15 km farther on.
- At p70 the followed alarms are few (13 and 12); in December 6 of the 12 have a fresh head at the entry, in November 3 of 13.
- Rule-free check: chance alone accounts for 54% (other weeks) to 69% (equally slow) of the followed alarms in December, 64% to 77% in November. So the part that can be the same event is 23% to 46% of the followed alarms.

### 30 cases read one by one (month level, December, seed 1; the series, and the date, place and sensor of each case, are not published: they would name entries of the dispatch log)

| # | later entry | rule class | what the series shows | reading |
|---|---|---|---|---|
| 1 | hazard +25 min, 0.4 km down | no slowdown | station was leaving a queue (36 -> 47 mph, usual 55); alarm on the wobble of the recovery; free flow when the hazard is logged | **coincidence** |
| 2 | hit and run +47, 0.2 km up | inside queue, logged farther on | morning queue arriving early and hard (64 -> 22) at both stations; an incident was already logged farther down; the hit and run comes 47 min into the queue | **crash inside a queue** |
| 3 | defective signals +15, 0.6 km down | no slowdown | speed stuck at 15 mph for 90 min, occupancy drops to 0: stuck values in the usual queue | **sensor fault** |
| 4 | collision +59, 0.6 km down | at the tail | slow (21-34 against usual 48) for the whole 90 min, from before the alarm; downstream stuck at 20; collision logged an hour later | **crash inside a queue** |
| 5 | traffic break +12, 0.4 km down | head, standing | 15 mph under usual for over an hour, downstream free; back to 60 mph half an hour after the traffic break | **same event likely** |
| 6 | hazard +55, 0.5 km down | no slowdown | alarm station falls 44 -> 28 for 50 min; the two stations just past the entry stay at 54-58: the slow stretch ends at the entry's place (the rule takes the station 0.2 km past the entry as 'upstream' and misses it) | **same event likely** |
| 7 | collision +6, 0.7 km up | head, standing | station upstream of the entry at 18-22 mph (usual 44) from 30 min before; alarm station past it faster than usual; queue standing long before the call | **same place, cause or result unclear** |
| 8 | animal +12, 0.2 km up | inside queue, logged farther on | stop and go at 5-12 mph where usual is 12: the daily queue | **coincidence** |
| 9 | collision +30, 0.7 km up (log open 2 h) | inside queue, nothing logged | station upstream of the entry collapses 64 -> 9 mph from 10 min before the alarm; alarm station past the entry only 61 -> 46; fresh blockage at the entry's place (the rule calls the 46 'slow') | **same event likely** |
| 10 | hazard +31, 0.8 km up | no slowdown | 60-64 mph against usual 67, occupancy jumping between 0 and 10: nothing | **coincidence** |
| 11 | collision +29, 0.1 km up | no slowdown | 42 mph where usual is 34: faster than usual | **coincidence** |
| 12 | collision +7, 0.3 km down | head, fresh | 66 -> 28 -> 10 mph, occupancy 5 -> 50, downstream free at 52; starts 15 min before the log | **same event likely** |
| 13 | collision +26, 0.3 km down | inside queue, logged farther on | speed jumping 19-51 for an hour, downstream at 4-8 mph since before; an animal hazard was logged there earlier | **crash inside a queue** |
| 14 | hazard +17, 0.1 km up | no slowdown | 59-64 mph, as usual | **coincidence** |
| 15 | collision +15, 0.5 km down | no slowdown | rush-hour queue clearing early: 24 -> 33 -> 46 where usual is 25; alarm on the recovery | **coincidence** |
| 16 | hazard +43, 0.5 km down | no slowdown | 58 against usual 64: a small dip | **coincidence** |
| 17 | collision +19, 0.4 km down (log open 80 min) | head, fresh | 60 -> 27 mph from 20 min before the alarm, downstream free at 67; speed is already recovering when the collision is logged | **same place, cause or result unclear** |
| 18 | closure +9, 0.7 km down | head, fresh | three stations drop together 59 -> 30 (one to 14) for 15 min and recover: traffic held for a short closure at night | **same event likely** |
| 19 | hazard +16, 0.4 km down | no slowdown | second wave of a midday slowdown passing both stations (64 -> 41), already slow 30 min before | **coincidence** |
| 20 | collision +18, 0.8 km down (log open 0 min) | at the tail | alarm as an unlogged queue dissolves (11 -> 36 -> 55 mph); free flow when the collision is logged | **coincidence** |
| 21 | collision +18, 0.5 km up | inside queue, nothing logged | both stations slow from 30 min before (37-40, usual 58); upstream gets worse after the collision (26 -> 14) | **crash inside a queue** |
| 22 | hazard +9, 0.3 km up | no slowdown | 44 against usual 48; nothing | **coincidence** |
| 23 | collision +55, 0.5 km up | head, fresh | rush hour: station before the entry at 19-31 (usual 49) for an hour before the collision; alarm station past it at usual speed | **same place, cause or result unclear** |
| 24 | hazard +15, 0.3 km down | no slowdown | speed 18 and occupancy 27 without change for 90 min, neighbours flat at 16: stuck or filled-in values | **sensor fault** |
| 25 | hit and run +28, 0.1 km up | head, standing | evening queue lasting longer than usual and clearing at the alarm (14 -> 33), then stuck values | **coincidence** |
| 26 | hazard +29, 0.2 km down | no slowdown | speed 14 and occupancy 41 without change for 90 min: stuck values | **sensor fault** |
| 27 | hazard +34, 0.1 km down (log open 0 min) | head, standing | 7-10 mph against usual 58 for more than 90 min, from 30 min before; next station 2 km on nearly free; Friday before Christmas | **same place, cause or result unclear** |
| 28 | hazard +57, 0.1 km down | no slowdown | 59 mph where usual is 30 at the alarm; speed falls only 25 min later | **coincidence** |
| 29 | hazard +27, 0.2 km up | no slowdown | 56 -> 25 mph in 20 min (usual 42), the next station follows 20 min later; hazard logged as speeds bottom | **same event likely** |
| 30 | hit and run +14, 0.4 km down (log open 63 min) | no slowdown | 57-65 mph at the alarm; both stations fall only after the hit and run is logged | **coincidence** |

| reading by eye | cases of 30 |
|---|---|
| coincidence | 13 |
| same event likely | 6 |
| crash inside a queue | 4 |
| same place, cause or result unclear | 4 |
| sensor fault | 3 |

Six of 30 (20%) look like the event the sensors saw first, four more share the place but the queue was standing long before the call (a crash in the queue, or a late call: the data cannot say), four are crashes inside a queue that started elsewhere, thirteen are plain coincidences (no slowdown, an alarm on a recovery, the daily queue) and three are stuck sensors. The mechanical rule and the eye agree on the share (a quarter) but not always on the case: of the 8 cases the rule calls "head at the entry" 3 read as the same event and 4 as unclear; 3 cases it calls otherwise read as the same event (a station just past the entry taken as its upstream side; the 80% cut applied at the single alarm step).

Put together: of 100 silent month-level alarms a day, about 3 are followed within the hour, and **about 1 a day statewide, or fewer, is an event the sensors had first**.

## 4. The silent alarms that are never followed

Never followed = no entry of any type within 800 m on the same route and direction in the next 120 minutes: 94% to 95% of silent alarms at the month level. First rule that applies (plan section 6):

| class | November, month | December, month | December, p70 | Nov + Dec, pc (strictest) |
|---|---|---|---|---|
| logged, but not at this place | 48.4% (45.9 to 50.8) | 50.5% (48.1 to 52.7) | 51.8% (45.4 to 58.1) | 9 of 23 |
| roadwork or closure in the log | 3.0% (2.4 to 3.6) | 3.7% (2.7 to 4.7) | 3.6% (1.5 to 6.0) | 0 of 23 |
| sensor fault: flat or impossible values | 0.9% (0.6 to 1.3) | 0.7% (0.4 to 0.9) | 0.5% (0.0 to 1.7) | 0 of 23 |
| sensor fault: one station alone | 2.6% (1.9 to 3.2) | 2.3% (1.5 to 3.3) | 0.0% (0.0 to 0.0) | 0 of 23 |
| weather or a wide slowdown | 9.0% (6.8 to 11.2) | 8.3% (5.7 to 11.0) | 5.6% (2.2 to 9.2) | 4 of 23 |
| tail of usual congestion | 18.4% (16.9 to 19.9) | 18.1% (15.9 to 20.3) | 13.2% (8.4 to 18.6) | 6 of 23 |
| brief dip | 8.0% (6.5 to 10.0) | 8.2% (6.9 to 9.8) | 15.2% (9.9 to 20.8) | 4 of 23 |
| sustained slowdown starting here, nothing logged | 4.6% (3.7 to 5.4) | 4.0% (3.3 to 5.0) | 7.1% (3.0 to 12.0) | 0 of 23 |
| other | 5.2% (4.4 to 6.1) | 4.3% (3.4 to 5.4) | 3.0% (0.6 to 6.1) | 0 of 23 |
| **alarms** | 3094 | 2951 | 197 | 23 |

Inside "logged, but not at this place" (December, month level; description added later), as a share of all never-followed alarms:

- farther along the same road (up to 15 km downstream), logged in the 2 hours before the alarm: 806 (27.3%)
- farther along the same road, logged in the hour after: 255 (8.6%)
- within 3 km on another road or direction or beyond 800 m, in the 2 hours after: 430 (14.6%)

Reading:

- **Half have a log entry, just not here.** For 27% an incident was already logged farther down the same road before the alarm: the station was in the queue of that incident, which the log had first. The silence radius of 3 km is shorter than a queue.
- **A fifth are the tail of usual congestion** (the same slowness at that clock in earlier weeks, or a queue already standing at the next station).
- 8% are brief dips gone within 15 minutes; 8% fall at a moment when the whole district is unusually slow or a weather entry is near (proxy only: there is no weather data here).
- Roadwork or a closure is in the log near 3% to 4%. **The 2024 file has no lane-closure field**, so roadwork the patrol did not log is inside the other classes.
- Sensor faults by these rules: 3% (one station alone 2.3%, flat or impossible values 0.7%); the 30 cases suggest stuck values are more common than the rule catches.
- **118 alarms in December (4.0% (3.3 to 5.0); about 4 a day) are a sustained slowdown that starts at the station with a free road ahead and no entry within 3 km for two hours after, nor on the 15 km of road ahead.** These look like events the log never got. Whether they are cannot be checked with these data.

## 5. Operating point for the product

Rule (plan section 7): on November, among settings with at least 30 silent alarms, the one where at least half are followed within 60 minutes. **No setting qualifies.** Of 142 settings (97 with 30 or more silent alarms) the three highest November shares are 11.8% (8 of 68; score >= 4.00, k = 2, sig); 10.7% (11 of 103; score >= 4.00, k = 2, drop); 10.0% (4 of 40; score >= 4.91, k = 1, slow). The first was frozen as the operating level before December was computed.

| level | span | alarms a day | silent a day | followed within 60, any | share | exact interval | collision | chance A | chance B | wide rule (3 km), share | median minutes to the entry |
|---|---|---|---|---|---|---|---|---|---|---|---|
| op (frozen on November) | November (chosen here) | 9.5 (7.8 to 11.0) | 2.27 (1.60 to 2.93) | 8 of 68 | 11.8% (4.8 to 19.3) | 5.2 to 21.9 | 5 (7.4%) | 1.3% | 6.0% | 23.5% (15.6 to 30.4) | 16 min |
| op (frozen on November) | December | 7.5 (6.1 to 8.9) | 1.39 (0.97 to 1.84) | 0 of 43 | 0.0% (0.0 to 0.0) | 0.0 to 8.2 | 0 (0.0%) | 2.3% | 2.4% | 18.6% (7.7 to 33.3) | none followed |
| pc (strictest) | November | 3.5 (2.8 to 4.2) | 0.60 (0.30 to 0.93) | 2 of 18 | 11.1% (0.0 to 33.3) | 1.4 to 34.7 | 0 (0.0%) | 0.0% | 0.0% | 27.8% (8.3 to 53.8) | 14 min |
| pc (strictest) | December | 3.0 (2.3 to 3.7) | 0.23 (0.06 to 0.42) | 0 of 7 | 0.0% (0.0 to 0.0) | 0.0 to 41.0 | 0 (0.0%) | 2.9% | 0.0% | 28.6% (0.0 to 60.0) | none followed |
| p70 | November | 28.6 (24.8 to 31.9) | 8.03 (6.63 to 9.43) | 13 of 241 | 5.4% (2.6 to 8.4) | 2.9 to 9.0 | 6 (2.5%) | 1.4% | 3.8% | 16.6% (11.1 to 22.3) | 19 min |
| p70 | December | 24.3 (21.2 to 27.3) | 6.77 (5.77 to 7.87) | 12 of 210 | 5.7% (2.4 to 9.0) | 3.0 to 9.8 | 11 (5.2%) | 0.8% | 1.3% | 17.1% (11.5 to 22.4) | 22 min |

The November share of the chosen setting was the best of many and did not repeat: 8 of 68, then 0 of 43. The strictest level has a silent alarm every two to four days and 2 followed in two months. p70 is the only level with enough silent alarms to measure and a steady share (5.4% and 5.7%).

## 6. 2026 live check (description only)

Stored alarms: 2026-12-30 09:35 to 2026-12-31 18:15 (33 hours, 9849 station alarms); stored log from 29 Dec 07:00, 8440 entries, of which 5250 carry a route and 4451 a direction (an entry without a route cannot satisfy the 800 m same-route rule; "any road" is given beside). Events rebuilt with the product's merging rule. Files read 2027-01-01 00:10 machine clock (UTC-4); the product keeps collecting. Intervals here are exact binomial over events of two stormy days: description, not a test.

| tier | events | a day | silent (this study's rule) | silent a day | followed 60 min, 800 m same route and direction | 800 m any road | 3 km same route, 60 min | 3 km same route, 90 min |
|---|---|---|---|---|---|---|---|---|
| strong (confirmed or month) | 261 | 192 | 77 (30%) | 57 | 3: 3.9% (0.8 to 11.0) | 7: 9.1% (3.7 to 17.8) | 20: 26.0% (16.6 to 37.2) | 27: 35.1% (24.5 to 46.8) |
| week | 554 | 407 | 262 (47%) | 192 | 9: 3.4% (1.6 to 6.4) | 12: 4.6% (2.4 to 7.9) | 43: 16.4% (12.1 to 21.5) | 59: 22.5% (17.6 to 28.1) |
| day | 2552 | 1875 | 1605 (63%) | 1179 | 33: 2.1% (1.4 to 2.9) | 94: 5.9% (4.8 to 7.1) | 224: 14.0% (12.3 to 15.7) | 326: 20.3% (18.4 to 22.4) |

Control, other stations at the same minutes (no alarm in the hour before, log silent; 90850 station-moments at 77 alarm times): followed within 60 minutes 1.2% (800 m same route and direction), 7.4% (3 km same route), 10.9% within 90 minutes. This control keeps the clock and the storm but not the place; busy places alarm more and are logged more, so it flatters the alarms.

Strong tier, silent: 3 of 77 followed at the place within 60 minutes (3.9%; control 1.2%); lead of the 27 followed under the 3 km, 90-minute rule: median 46 minutes (quartiles 18 and 62). At the place this is the order of 2024 (2.9%); under the wide rule it is higher than 2024 (35% against 19% at 90 minutes), and so is the gap to its control, on two days of storm.

**The product's own stored tier** (`events.json`, built 2026-12-31 18:20, last 24 hours): 32 "unexplained, strong" events, 16 with an incident logged later, 10 of them collisions, median 35.5 minutes (the count that prompted this study, 13 of 29 with a median of 44 minutes, is presumably an earlier build of the same file). The 33 such events in the file under this study's rules: 24 are silent (the others had an entry within 3 km in the 90 minutes before, on another road or older than the product's 30 minutes); an entry within 800 m on the same route and direction within 60 minutes: **0**; within 90 minutes: 3; within 3 km on the same route within 90 minutes: 12 (36%). The product's 16 come from its wider rules: 10 by "3 km, same route" and 6 by "up to 10 km downstream of the queue head", median distance 2.3 km, up to 90 minutes later. Other stations at the same minutes reach 11% under the 3 km, 90-minute rule without any alarm. So **the product's "half are logged later" rests on the width of its rule: at the place itself, within the hour, none of the 33 was followed**.

**Days needed for a real test.** With the 2024 sizes at the month level (2.9% against 1.6% at the place; 13.7% against 10.2% under the 3 km rule), 3.9 other-week moments per alarm and day-to-day scatter no larger than binomial (true in 2024), an excess is shown with 80% power by about **1,459 silent strong alarms** at the place, or 927 under the 3 km rule. At the 57 silent strong alarms a day seen so far that is **26 days of alarms** (16 for the 3 km rule). The other-week baseline also needs the log (and the alarms) stored without gaps for 3 weeks before the first tested alarm: **about 7 weeks from 29 December**, so mid-February 2027, if only earlier weeks are used. Two days, both in a storm, test nothing.

## 7. Against the rule fixed in the plan (December, month level, 60 minutes)

| | any type | collision |
|---|---|---|
| R1: difference over other weeks excludes 0 **and** lift at least 2 | difference +1.3 (+0.7 to +1.9): yes; lift 1.8 (1.5 to 2.3): **under 2. Not met** | difference +0.7 (+0.2 to +1.0); lift 1.9 (1.3 to 2.6): **not met** |
| R2: difference over equally slow, not flagged, excludes 0 | +0.9 (+0.3 to +1.4): met | +0.2 (-0.3 to +0.6): **not met** |
| R3: a level frozen on November with at least half followed in December | 0 of 43: **not met** | 0 of 43: **not met** |

By the plan's wording the month level is a **null** (R1 fails on the size of the lift, not on its existence). At p70 R1 and R2 hold in December for any type (lift 7.1 (2.7 to 22.0) and 4.4 (2.0 to 9.0)) and for collisions (lift 15.0 (4.6 to 65.0) and 4.7 (2.0 to 11.5)); in November R1 holds and R2 does not (difference over equally slow moments +1.9, -1.5 to +5.7). R3 fails everywhere, by a wide margin.

## 8. What could not be measured

- **Whether a never-followed alarm was a real event.** The log is the only truth here and it misses events. About 4 silent month-level alarms a day look like one (section 4). Cameras could settle it; the archive has none.
- **Stalled vehicle and debris** as separate types: not in the 2024 file.
- **Roadwork from lane closures**: the 2024 set has no lane-closure field; only what the patrol logged.
- **Weather**: no weather data on this machine; only a proxy (weather entries in the log, district-wide slowness).
- **The strictest levels with any precision**: 7 to 35 silent alarms a month. March to August 2024 exist as sensor files but were not scored (three hours of a shared machine; no verdict could change: the upper ends of the intervals are already far under one half).
- **The moment of the event.** The logged minute is the call. An alarm 10 minutes before the entry may be the event's true start or a slow call.
- **Live lead.** Archive values are taken as known 5 minutes after their stamp; live they came a median of 7 minutes later.
- **2026**: two days of alarms, both stormy; no other-week baseline possible yet.
- **District 11** (San Diego) is not in the 2024 set; December 2024 had been opened once by the earlier study for other measures.

## 9. Files

`plan.md`, `frozen_first.json` (levels and the operating level, written by the November run), `lib.py`, `01_measure.py` (sections 1, 2, 5), `02_split.py` (sections 3, 4), `03_live.py` (section 6), `04_report.py`, `work/` (per-alarm tables `al_<span>_<level>.npz`, `grid_nov.json`, `cases_nov.md`, `cases_dec.md`), `handover.md`, `STATE.md`.
