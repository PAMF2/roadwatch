# Hypothesis lab: where and when the collision detector is strong

Written 2026-12-30 before any number of this folder was computed. Only documents of the two bases were read
before writing (`DATA.md`, `results2.md`, `c26.py`, `ev26.py`, `hp26.py`, `common.py`, `evalx.py`, the head of
the 2024 `results.md`, file headers). **Already seen by me in those documents** (so not blind): on 1-14 Dec 2026
the round-two model found 32.1% of rush-hour collisions against 20.8% in other hours at the weekly level, day
28.3% against night 24.2%, and the weekly false-alarm rate by district ranged from 0.045 (district 5) to 0.351
(district 8). H5 and H19 are therefore marked "direction known in advance on base A".

## 1. Bases, periods, operating point

| | base A (2026, live model) | base B (2024, dispatch log) |
|---|---|---|
| detector, thresholds | round-two booster `noD`, `frozen2.json` (day -0.820, week 0.602, month 1.644, one step) | `GB`, `frozen.json` (day 0.468, week 1.622, month 1.958 two steps) |
| truth | crash reports `crashes_2026.csv` (75-80% complete, with severity, type, weather, notification time) | complete CHP dispatch log (type text, duration); no lane field, no injuries count |
| DISCOVERY | 22-30 Nov 2026, nine districts (`scv_r2_noD.npy`); 9 days, 26-29 Nov is the Thanksgiving break | November 2024 (`score_GB_val.f16`), 30 days |
| CONFIRMATION | 1-14 Dec 2026, nine districts (`sc_NEW2.dat`), 14 days | December 2024 (`score_GB_test.f16`), 31 days |
| definitions | `ev26.Ev`: collision in range = a measuring station within 800 m on the same route (and direction when known); found = alarm on such a station from 5 min before to 30 min after the recorded time; false alarm = alarm with no crash of any road within 3 km and 90 min; rate per clear measuring station-day | `evalx`: found = alarm from 15 min before to 30 min after the logged minute; false alarm = no incident of any type within 3 km and 90 min |

**The confirmation periods are not sealed any more.** 1-14 Dec 2026 was opened on 2026-12-30 for round one
(districts 4, 7, 12) and round two (the other six); December 2024 was opened on 2026-12-30 for the 2024 result.
Their headline numbers are published in the two result files. Here each hypothesis is read on them **once**, with
groups and cut points frozen from this plan or from discovery; this is confirmation on an already-opened period,
not a blind test. The thresholds of both models were chosen on the discovery periods, so found shares on
discovery are slightly optimistic; confirmation numbers are the ones to quote.

Main operating point: the **weekly** level (1 false alarm per station per week). Day and month are reported in
the domain tables.

## 2. Statistics

- Estimate: found share (or rate) per group and one **primary contrast** per hypothesis, named below, read on the
  named primary base. Other reads are secondary and reported without a decision.
- Interval: percentile bootstrap over **days**, 2000 resamples. Base A has 9 discovery and 14 confirmation days,
  so its intervals are coarse.
- p value: two-sided, from estimate / bootstrap standard error against a Student t with (days - 1) degrees of
  freedom (base A) or 30 (base B). Raw p and Holm-adjusted p over all primary contrasts (22).
- Decision on confirmation: **supported** = predicted sign, Holm-adjusted p < 0.05, and the "refuted if" measure
  not met; **refuted** = the "refuted if" measure is met (interval excludes the predicted minimum effect, or the
  sign is opposite); otherwise **undecided**.
- No domain claim from a group with fewer than 100 collisions; such groups are printed as "n < 100".
- Discovery is used to check direction, to freeze cut points that this plan leaves open, and to define the
  domain. A hypothesis that looks wrong on discovery is still read once on confirmation.

## 3. Shared definitions (frozen here)

- **Traffic state before** a collision or alarm, from the nearest measuring station (its own station for an alarm):
  mean speed `v` and mean occupancy `o` over six 5-minute steps (at least 3 measuring). For a collision recorded
  at `tc`: the six steps that end at least 5 minutes before `tc`. For an alarm with alarm time `a`: the six steps
  ending 15 minutes before `a` (the median alarm comes 8-11 minutes after the recorded time, so this is the same
  period). Classes: **sparse** `v >= 50 mph, o < 0.03`; **free** `v >= 50, 0.03 <= o < 0.07`; **dense flowing**
  `v >= 50, o >= 0.07`; **congested** `v < 50`; unknown otherwise.
- **Recurring bottleneck hour** of a station: usual speed of that weekday and clock <= 0.8 x the station's free
  speed (90th percentile of its usual speed over the period).
- **Slow now**: speed <= 0.8 x usual (the bases' own "visible" rule).
- **Holiday days**: A discovery 26-27 Nov 2026 (Thanksgiving, day after); A confirmation: none; B discovery 11, 28,
  29 Nov 2024; B confirmation 24, 25, 26, 31 Dec 2024. Compared with the other weekdays (Mon-Fri) of the period.
- **Wet hour**: Open-Meteo archive hourly precipitation >= 0.1 mm in that hour or one of the two before, at the
  grid point of the 0.5 degree cell of the station (if the archive cannot be reached: NOAA; if neither, H6's
  false-alarm part is "not run"). Base A also has the report's own weather and road-condition fields.
- Upstream = against the direction of travel (smaller postmile for N and E).

## 4. Hypotheses

Primary base in bold. "pts" = percentage points of found share at the weekly level.

**Detection depends on**

| # | hypothesis | prediction (primary contrast) | refuted if | primary / secondary |
|---|---|---|---|---|
| H1 | traffic state before the crash | dense flowing minus all other states >= +10 pts; order dense > free > sparse; dense > congested | interval upper end < +5 pts | **B**; A |
| H2 | severity | "1179 ambulance en route" minus "1182 no injury" >= +5 pts. Secondary: longest third of durations vs shortest; a SIG alert or traffic break logged within 3 km and 90 min after; A: injured or killed vs none, tow away vs not, hit and run vs not | interval upper end < +2 pts | **B**; A |
| H3 | distance to the nearest measuring station | linear slope of found share on distance (0-800 m) < 0, about -1 pt per 100 m. Secondary (A): collisions 800-3000 m from the nearest measuring station on their route, found by that station | slope interval lies above -0.25 pt per 100 m | **B**; A |
| H4 | lanes and road type | nearest station with 4+ lanes minus 2-3 lanes >= +5 pts. Secondary (B): urbanized vs not | interval upper end < +2 pts | **A**; B |
| H5 | clock | rush hour (Mon-Fri 6-10, 15-19) minus other hours >= +5 pts; secondary day vs night (expected small). Direction known in advance on A | interval upper end < +2 pts | **B**; A |
| H6 | weather | (a) primary: false alarms per clear station-day in wet hours / dry hours >= 1.5; (b) secondary: found share wet vs dry (B by archive rain, A by the report's "raining" or wet road), expected lower when wet by a few pts | ratio interval upper end < 1.2 | **B**; A |
| H7 | collision type | rear end minus hit object >= +5 pts; sideswipe, broadside, overturned listed | interval upper end < +2 pts | **A** only |
| H8 | dispatch notification time is the better clock | among collisions with a notification time: found share with the window (-5..+30 min) anchored on the notification time minus the same anchored on the recorded time > 0 (paired); secondary: interquartile range of (first alarm in +-60 min) minus clock is smaller for the notification clock | paired difference <= 0 with interval below 0, or interval within +-1 pt | **A** only |

**False alarms depend on** (weekly-level alarms; rate per clear station-day)

| # | hypothesis | prediction (primary contrast) | refuted if | primary / secondary |
|---|---|---|---|---|
| H9 | station identity | the 5% of stations with most false alarms in discovery give >= 25% of the false alarms of confirmation (their share of clear station-days is about 5%). Also: concentration curve; effect of dropping or re-thresholding them | share interval upper end < 15% | **A**; B |
| H10 | recurring bottleneck hours | rate in recurring bottleneck hours / rate elsewhere >= 3 | ratio interval upper end < 1.5 | **A**; B |
| H11 | planned lane closures | B: rate of alarms that match no collision at sensors within 3 km of an open "Assist with Construction / Maintenance" log, divided by the rate at the same sensors and clock in other weeks, >= 2. Live day 30 Dec 2026 with `closures.json`: described only (one day, no confirmation possible) | ratio interval upper end < 1.3 | **B**; live day (descriptive) |
| H12 | holidays and unusual days | false-alarm rate on holiday days / other weekdays >= 1.3 (the usual profile is wrong on those days) | ratio interval inside 0.77-1.3, or below 1 | **B**; A discovery only (no holiday in A confirmation) |
| H13 | sensor health | rate at steps with 50-99% observed / rate at 100% observed >= 2. Secondary: precision of alarms whose two neighbours are both not slow ("neighbours disagree") vs the rest | ratio interval upper end < 1.3 | **A** only |

**What alarms predict**

| # | hypothesis | prediction (primary contrast) | refuted if | primary / secondary |
|---|---|---|---|---|
| H14 | secondary crashes | collisions logged 30 to 60 min after a weekly-level alarm, 0.5 to 5 miles upstream on the same route and direction, per alarm, divided by the same count at the same station and clock shifted by whole weeks (+-1, 2, 3 inside the period): ratio > 1.5. Split: alarms with / without a logged collision near them before. Secondary: 10 to 30 min; A | ratio interval upper end < 1.2 | **B**; A |
| H15 | alarms with nothing logged | weekly alarms with no incident of any type within 3 km in the 90 min before the alarm: share followed by a logged incident within 3 km in the next 60 min, divided by the same at shifted weeks: ratio > 1.5; report the minutes of lead (median, quartiles) | ratio interval upper end < 1.2 | **B** only |
| H16 | score as a measure of impact | Spearman correlation, over collisions in range, of the highest score in the window with the logged duration >= 0.15. Secondary: with the queue that follows (slow station-steps at the nearest station and two upstream, 30 to 120 min after the log) >= 0.3 | correlation interval upper end < 0.10 | **B** only |

**Added hypotheses**

| # | hypothesis | prediction (primary contrast) | refuted if | primary / secondary |
|---|---|---|---|---|
| H17 | which side the station is on | collisions whose reporting sensors within 800 m are all upstream of them (the queue reaches the sensor) minus those with all sensors downstream >= +5 pts | interval upper end < +2 pts | **B** only (postmile of the incident in the log) |
| H18 | misses are collisions that do not change traffic | at least 60% of the missed collisions show no visible change (the base's own rule: speed, occupancy or flow sign at the nearest station in the window) | share interval upper end < 50% | **B**; A |
| H19 | district differences persist | rank correlation between the district false-alarm rates of discovery and confirmation at the common weekly threshold >= 0.7 (so thresholds per district are worth setting). Direction known in advance on A | correlation < 0.3 | **A** (9 districts, exact permutation p); B |
| H20 | number of measuring stations in range | collisions with 2+ measuring stations within 800 m minus those with exactly 1 >= +5 pts | interval upper end < +2 pts | **B**; A |
| H21 | corroboration by a neighbour | share of weekly alarms that match a recorded collision (800 m, -5..+30 min) when a neighbour station (up or down) is also over the weekly threshold within 15 min, divided by the share for isolated alarms >= 1.5 | ratio interval upper end < 1.2 | **A**; B |
| H22 | spillback | share of false alarms whose downstream neighbour was already slow in the 15 min before the alarm minus the same share for alarms that detect a collision > 0 (false alarms are queues arriving from downstream) | difference <= 0 with interval below 0 | **A** only |

## 5. Synthesis (after the tables)

1. From the hypotheses supported on discovery, define the **strong domain** with things known at alarm time only
   (traffic state before, station properties, clock, sensor health, bottleneck hour, station false-alarm record),
   on discovery data, with the rule: among candidate conjunctions of at most three conditions that hold at least
   20% of the discovery collisions, the one with the largest found share at the weekly level whose false-alarm
   rate inside is not above the overall rate. A **do-not-trust** domain is defined the same way (lowest found
   share, at least 15% of collisions). Both are frozen in `domain.json` before confirmation is read.
2. Confirmation: found share at day / week / month inside, outside and in the do-not-trust domain (global frozen
   thresholds, and thresholds re-set on discovery inside the domain to give 1 per day / week / month there);
   false alarms per station-day of domain time; event precision (events as in `hp26`: same route and direction,
   2 miles, 15 min; strict = recorded freeway collision within 800 m, -5..+30 min); share of all collisions and
   of severe collisions (injury or death in A; ambulance en route in B) that the domain holds.
3. Fixes, each defined on discovery and measured on confirmation: (a) exclusion of the worst 5% stations, and
   station thresholds for them; (b) the traffic-state gate; (c) thresholds per district; (d) a severity-ranked
   alert (score as rank, if H16 holds). Effect = change of found share and of false-alarm rate against the
   frozen detector.

## 6. Limits known before starting

- Base A discovery is 9 days with a holiday break inside; small groups will be noisy there.
- Base B's log has no "lanes blocked" wording (its description is the type code only); lane blocking is proxied
  by a SIG alert or traffic break logged near the collision.
- Planned closures exist only for the live day; H11 uses construction-assist logs of 2024 as the proxy.
- Severity is not known at alarm time; it describes what the domain holds, it cannot gate alarms.
- Machine: at most 2 threads and 2 GB; arrays are read one day or one month at a time.

## 7. Amendment written during discovery (2026-12-30, before any confirmation table was read)

- The rule of section 5.1, applied to the November 2026 days, chose a domain made only of the collision's
  position ("within 400 m of a measuring station, 2 or more stations in range"): no traffic condition gave a
  higher found share at a false-alarm rate not above the overall one. That domain cannot gate alarms. It is kept
  and reported as **X (rule of the plan)**.
- A second domain **X2 (amended rule)** is added: among conjunctions of at most three conditions that restrict
  alarms (traffic state, bottleneck hour, worst stations, lanes, clock, percent observed; optionally with the two
  position conditions) and hold at least 20% of the discovery collisions, the one with the largest found share
  at a threshold re-set on discovery to give at most 1 false alarm per station-week **inside the domain**. This
  compares domains at the same false-alarm level, which the first rule did not.
- Both definitions and their thresholds are frozen in `domain_A.json` / `domain_B.json` before confirmation.
- The extraction scripts were run on the confirmation periods while the discovery analysis was written (they
  print the already published headline shares); no group table of confirmation was opened before the freeze.
- p values use a Student t with (days - 1) degrees of freedom in both bases (section 2 said 30 for base B: 29
  and 30 are used).
- Also added on discovery: **X3**, a description of which collisions are found (cannot gate alarms): the
  conjunction of at most three collision-side conditions (severity, tow away, rear end, traffic state before,
  lanes, stations in range, distance, clock) holding at least 10% of the discovery collisions and at least 100
  of them, with the largest found share at the weekly level, all alarms counted.
