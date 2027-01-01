# Results, the longer account

Every table below is copied from the results file named above it (file and section). Nothing is re-typed or rounded.
Section headings are the originals; only their level changed. Study folders are under `research/`.
The short version, the limits and the list of what did not help are in `README.md`.
Sections 11 to 17 were added on 2026-12-31, sections 18 to 20 on 2027-01-01. Where only some rows of a long table are shown, the line under the
heading says so; the whole table is in the file named there.

Words used in all studies:

- **Found / detected**: an alarm starts at a station near the collision inside a time window around its recorded time. The window and the distance differ between studies and are stated in each table.
- **Levels**: thresholds set on earlier days so that a station gives about one false alarm per day, per week or per month. The rate obtained on the sealed days is printed next to each share.
- **False alarm**: an alarm with no recorded collision (2017, 2026) or no logged incident (2024) within 3 km and 90 minutes. "Strict" counts every alarm that found nothing at that station.
- **No skill**: the same alarms scored against the same places and clock times on other weeks, or the same number of alarms at random times.
- **Sealed**: the period was scored once, after the model and thresholds were frozen in a file. There is one opening mark per test and no version history; the evidence is file times and hashes.


## 1. First version, June 2017 (`research/2017-first-version`)

325 Bay Area sensors (PEMS-BAY, speed only), police crash reports of 2017. Thresholds fixed on May 2017, June 2017 opened once. Checked by: the study's own scripts only; no independent audit.


#### Table (June 2017, D = 800 m, 334 collisions in range; 251 at 400 m, 362 at 1600 m)

Source: `research/2017-first-version/results.md`, section "Table (June 2017, D = 800 m, 334 collisions in range; 251 at 400 m, 362 at 1600 m)".

| | 1 false alarm per sensor per **day** | per **week** | per **month** |
|---|---|---|---|
| **Model (gradient boosting, GB)**: share detected (95% interval) | **41.3%** (36.2-46.4) | **23.4%** (19.2-27.8) | **15.3%** (11.7-19.5) |
| – false alarms per sensor per day actually obtained in June | 0.81 | 0.142 | 0.031 |
| – median delay after the recorded time, minutes (interval) | 10 (5-10) | 10 (10-15) | 13 (10-18) |
| – share of the visibly slowed collisions detected | 66.2% (58.0-73.7) | 42.6% (34.3-50.8) | 28.7% (21.2-36.3) |
| – alarms in June that matched a recorded collision | 206 of 9,541 (2.2%) | 107 of 1,827 (5.9%) | 61 of 479 (12.7%) |
| **No skill (a2)**: the model's alarms against the same places and times on other weeks | 15.9% | 3.4% | 1.3% |
| **No skill (a1)**: same number of alarms at random times | 6.9% | 1.4% | 0.4% |
| **Classic rule R1** (speed under a fixed fraction of usual) | 30.5% (26.0-35.6) | 12.0% (8.7-15.9) | 6.9% (4.2-9.9) |
| **Classic rule R2** (fall over 10 min, downstream not falling) | 31.1% (26.6-36.2) | 12.3% (9.0-15.9) | 5.1% (3.0-7.8) |
| Model minus R1, paired (interval) | +10.8 (5.7-15.9) | +11.4 (6.9-15.9) | +8.4 (4.2-12.6) |
| Model, rush hour / other hours (no skill a2) | 47% / 35% (24% / 8%) | 21% / 26% (4% / 3%) | 14% / 17% (2% / 1%) |
| Model, day / night (no skill a2) | 45% / 25% (20% / 1%) | 25% / 18% (4% / 0%) | 15% / 16% (2% / 0%) |
| **Learned alarm policy (RL)** at its own obtained rate | 45.5% (40.1-50.9) at 0.90 | 18.6% (14.7-22.8) at 0.125 | 9.6% (6.6-12.9) at 0.024 |

Other models: GB without neighbours 35.6% / 18.6% / 7.8%; 1-D convolutional network 30.8% / 17.7% / 10.2%.
The model with neighbours (GB) was chosen on May and stayed the best in June.


#### Reinforcement-learning stage (when to raise the alarm)

Source: `research/2017-first-version/results.md`, section "Reinforcement-learning stage (when to raise the alarm)".

Fitted Q-iteration with gradient-boosted trees on January-April, one sensor per 6-hour episode, actions
silent / alarm with 30 minutes of forced silence, reward +1 falling to +0.2 over the 30 minutes after the
collision, −c for an alarm in a clear zone, six values of c. State includes the GB score (cross-fitted on the
train months), the neighbours' scores and the time since the sensor's last alarm. Settings chosen on May.
Compared with the same GB score used with a plain threshold and with a tuned "k of the last n steps" rule
(May chose k = n = 1, the plain threshold, at the daily and weekly rates, and 2 of 4 at the monthly rate).

| allowed false alarms per sensor | policy | tuned threshold / persistence | difference, paired (95% interval) | verdict by the rule of plan section 11 |
|---|---|---|---|---|
| 1 per day | 45.5% at 0.90 per day | 41.3% at 0.81 per day | +4.2 (−0.3 to +8.4) | **no difference shown** (and the policy used 11% more false alarms) |
| 1 per week | 18.6% at 0.125 | 23.4% at 0.142 | −4.8 (−8.1 to −1.5) | **policy loses** |
| 1 per month | 9.6% at 0.024 | 12.6% at 0.030 (persistence); 15.3% at 0.031 (plain) | −3.0 (−6.0 to 0.0); −5.7 (−9.0 to −2.7) | **no difference shown** against persistence; **loses** against the plain threshold |

Median delay: the same (10 / 10 / 15 minutes against 10 / 10 / 13-15).
**The learned policy does not beat the tuned threshold. It loses at the weekly rate and is nowhere shown to be
better.** In the figure its points lie on or under the model's curve up to one false alarm per sensor per day.
Beyond that the policy's curve keeps rising (73% at 5 false alarms per sensor per day) only because it may
alarm again every 35 minutes; no skill gives 53% there. Likely reason for no gain (**not tested**): the traffic
does not react to alarms, so the only thing left to learn beyond the score is when *not* to repeat an alarm,
and the "start of a run" rule already does that.


## 2. Crash reports 2026, round one (`research/2026-crash-reports`)

Open PeMS 5-minute archive (speed, flow, occupancy), districts 4, 7, 12; police crash reports of 2026. Fit 1-21 Nov, thresholds 22-30 Nov, 1-14 Dec 2026 opened once. Checked by: the CPU-network study re-scored the same days and got the same row (section 7 below); no independent audit of this round.


#### Main table: share of collisions detected within 30 minutes

Source: `research/2026-crash-reports/results.md`, section "Main table: share of collisions detected within 30 minutes".

Intervals: wider of two bootstraps (resampling days; resampling stations), 2000 resamples.

| detector | 1 false alarm per station per **day** | per **week** | per **month** |
|---|---|---|---|
| **New model (2026)** | **40.0%** (36.9% to 43.2%) at 1.368/day | **28.6%** (25.9% to 31.5%) at 0.238/day | **17.3%** (14.6% to 19.9%) at 0.049/day |
| New model without lane inputs (the one that runs live) | 39.7% (36.6% to 42.7%) at 1.177/day | 28.7% (25.9% to 31.6%) at 0.230/day | 16.3% (13.4% to 19.1%) at 0.044/day |
| 2017 profile model, thresholds re-set on Nov 2026 | 34.3% (31.3% to 37.5%) at 1.339/day | 18.5% (15.5% to 21.6%) at 0.215/day | 11.7% (9.4% to 14.7%) at 0.048/day |
| 2017 profile-free model, thresholds re-set on Nov 2026 | 34.1% (31.2% to 37.1%) at 1.220/day | 20.8% (16.9% to 25.1%) at 0.248/day | 12.0% (9.1% to 15.4%) at 0.056/day |
| Classic rule R1 (speed under usual) | 30.3% (27.5% to 33.4%) at 1.652/day | 19.3% (16.7% to 21.6%) at 0.320/day | 8.6% (6.6% to 10.4%) at 0.084/day |
| Classic rule R2 (10-min fall, downstream not falling) | 28.7% (25.8% to 31.6%) at 1.213/day | 12.6% (10.6% to 15.2%) at 0.198/day | 5.8% (4.5% to 7.2%) at 0.045/day |
| California algorithm (occupancy up/down) | 29.2% (26.4% to 32.2%) at 1.359/day | 15.1% (12.1% to 18.3%) at 0.200/day | 7.9% (5.6% to 10.2%) at 0.054/day |
| 2017 profile model, 2017 thresholds as they are | 33.5% (30.5% to 36.4%) at 0.939/day | 16.3% (13.6% to 19.2%) at 0.131/day | 8.9% (6.9% to 11.5%) at 0.022/day |
| 2017 profile-free model, 2017 thresholds as they are | 35.9% (33.0% to 38.9%) at 1.042/day | 20.3% (16.6% to 24.5%) at 0.232/day | 12.5% (9.5% to 16.3%) at 0.061/day |
| No skill: the new model's alarms on other weeks (same place and clock) | 15.8% | 3.3% | 1.0% |
| No skill: same number of alarms at random times | 10.3% | 2.6% | 0.7% |
| New model, false alarms per station per day obtained (interval by day) / allowed | 1.368 (1.136 to 1.608) / 1.000 | 0.238 (0.193 to 0.278) / 0.143 | 0.049 (0.040 to 0.057) / 0.033 |
| New model, median delay after the recorded time, min | 10 | 10 | 15 |
| New model, alarms that detect a recorded collision | 599 of 43040 (1.4%) | 461 of 9029 (5.1%) | 272 of 2250 (12.1%) |
| New model, strict rate (every non-detecting alarm per measuring station-day) | 1.587 | 0.320 | 0.074 |
| New model, share of the visibly changed collisions detected | 52.6% (48.7% to 56.9%) | 42.6% (38.5% to 47.1%) | 27.1% (22.7% to 31.6%) |
| First version on June 2017 (325 Bay Area sensors), for reference | 41.3% | 23.4% | 15.3% |


#### Ceiling: collisions that visibly change traffic (window: 5 min before to 30 min after)

Source: `research/2026-crash-reports/results.md`, section "Ceiling: collisions that visibly change traffic (window: 5 min before to 30 min after)".

Signs: speed <= 0.8 x usual; occupancy >= 1.5 x usual and 0.03 above; flow <= 0.7 x usual. 'Other weeks' = same place and clock, 7 days earlier or later.

| where | sign | collisions with the sign (interval) | other weeks | sign started in the window | other weeks |
|---|---|---|---|---|---|
| nearest | speed | 47.8% (43.1% to 52.1%) | 22.9% | 25.8% | 9.7% |
| nearest | occupancy | 42.8% (37.6% to 47.9%) | 22.8% | 27.1% | 12.4% |
| nearest | flow | 29.9% (26.8% to 33.5%) | 9.5% | 26.3% | 6.8% |
| nearest | any | 62.3% (58.1% to 66.0%) | 34.9% | 34.9% | 16.8% |
| nearest or neighbours | speed | 62.3% (57.4% to 66.3%) | 34.6% | 42.8% | 19.5% |
| nearest or neighbours | occupancy | 60.4% (54.7% to 65.8%) | 36.5% | 46.9% | 25.0% |
| nearest or neighbours | flow | 36.7% (33.6% to 40.9%) | 15.6% | 32.0% | 11.8% |
| nearest or neighbours | any | 75.0% (71.4% to 78.0%) | 51.5% | 52.6% | 32.5% |

Any sign at the nearest station, by group (other weeks): rush 66.9% (42.8%); other 58.1% (27.6%); day 64.0% (37.4%); night 60.4% (32.1%).


#### By district (district of the nearest station)

Source: `research/2026-crash-reports/results.md`, section "By district (district of the nearest station)".

| district | collisions in range | 1 per day: share [other weeks] at rate | 1 per week | 1 per month | 2017 profile model (re-set), 1 per week |
|---|---|---|---|---|---|
| 4 | 705 | 38.2% [13.6%] at 1.061 | 27.5% [2.3%] at 0.187 | 18.0% [0.7%] at 0.036 | 19.4% at 0.210 |
| 7 | 254 | 41.7% [21.9%] at 2.734 | 30.7% [5.1%] at 0.451 | 15.4% [2.1%] at 0.116 | 16.1% at 0.353 |
| 12 | 183 | 44.8% [16.7%] at 1.507 | 30.1% [5.1%] at 0.268 | 16.9% [0.7%] at 0.048 | 18.0% at 0.147 |


## 3. Crash reports 2026, round two (`research/2026-crash-reports`)

The model that ships. Fit 1-21 Nov on nine districts, thresholds 22-25 and 30 Nov, then 1-14 Dec 2026 on districts 3, 5, 6, 8, 10, 11. Their December had not been scored; their November was in the fit and in the thresholds. `results2.md` here carries the wording fixes of the audit (the numbers are the original ones). Checked by: an independent audit that rebuilt the measures from raw files (verdict: headline confirmed, no leak found).


#### Verdict under the rule fixed in advance (plan section 10)

Source: `research/2026-crash-reports/results2.md`, section "Verdict under the rule fixed in advance (plan section 10)".

**Better at some levels** (S1-S4 hold at: 1 per week, 1 per month). S3 is pooled over the six districts: districts 8 and 11 are at 2.2 to 2.5 times the allowed rate at the weekly and monthly levels (audit; see the district table).

| level | S1 beats every classic rule | S2 beats both 2017 models (thresholds re-set) | S3 false-alarm rate <= 1.5 x target | S4 at least twice no-skill | all |
|---|---|---|---|---|---|
| 1 per day | no | no | yes (0.721 vs 1.000) | yes (33.8% vs 12.7%, on the 790 collisions with a valid other-week move; 33.6% on all 839) | **no** |
| 1 per week | yes | yes | yes (0.126 vs 0.143) | yes (26.3% vs 3.3%) | **yes** |
| 1 per month | yes | yes | yes (0.030 vs 0.033) | yes (18.0% vs 0.8%, on the 790 collisions with a valid other-week move; 17.5% on all 839) | **yes** |

Usable collision alarm at the weekly level (at least half of the collisions that visibly change traffic are detected): **no** (44.0%, interval 38.9% to 48.8%).


#### Main table: share of collisions detected from 5 minutes before to 30 minutes after the recorded time, among the 839 collisions in range of 1275 near a station

Source: `research/2026-crash-reports/results2.md`, section "Main table: share of collisions detected from 5 minutes before to 30 minutes after the recorded time, among the 839 collisions in range of 1275 near a station".

Intervals: wider of two bootstraps (resampling days; resampling stations), 2000 resamples.

| detector | 1 false alarm per station per **day** | per **week** | per **month** |
|---|---|---|---|
| **Round-two model (noD)** | **33.6%** (30.0% to 37.0%) at 0.721/day | **26.3%** (23.2% to 29.6%) at 0.126/day | **17.5%** (14.7% to 20.5%) at 0.030/day |
| 2017 profile model, thresholds re-set on 22-25, 30 Nov 2026 | 33.7% (30.2% to 37.3%) at 0.943/day | 19.9% (16.6% to 23.0%) at 0.139/day | 12.0% (9.5% to 14.6%) at 0.026/day |
| 2017 profile-free model, thresholds re-set on 22-25, 30 Nov 2026 | 31.7% (28.3% to 35.1%) at 0.793/day | 20.4% (17.0% to 23.9%) at 0.157/day | 12.5% (9.8% to 15.5%) at 0.033/day |
| Classic rule R1 (speed under usual) | 30.5% (26.9% to 33.9%) at 1.392/day | 18.6% (15.5% to 21.7%) at 0.150/day | 9.1% (6.9% to 11.3%) at 0.038/day |
| Classic rule R2 (10-min fall, downstream not falling) | 30.5% (27.2% to 33.9%) at 1.182/day | 14.7% (12.2% to 17.3%) at 0.169/day | 7.3% (5.4% to 9.3%) at 0.042/day |
| California algorithm (occupancy up/down) | 26.9% (23.7% to 30.3%) at 1.026/day | 16.7% (13.8% to 19.6%) at 0.140/day | 8.7% (6.5% to 11.0%) at 0.035/day |
| 2017 profile model, 2017 thresholds as they are | 31.5% (27.9% to 35.0%) at 0.597/day | 17.2% (13.7% to 20.5%) at 0.087/day | 10.1% (7.5% to 13.0%) at 0.018/day |
| 2017 profile-free model, 2017 thresholds as they are | 31.9% (28.7% to 35.3%) at 0.669/day | 19.2% (16.0% to 22.6%) at 0.129/day | 13.1% (10.3% to 15.9%) at 0.033/day |
| No skill: the new model's alarms on other weeks (same place and clock) | 12.7% | 3.3% | 0.8% |
| No skill: same number of alarms at random times | 6.8% | 1.7% | 0.5% |
| No skill (added by the audit, `audit/audit.md`): same alarms 45 minutes before the recorded time | 15.9% | 6.0% | 1.4% |
| New model, false alarms per station per day obtained (interval by day) / allowed | 0.721 (0.559 to 0.903) / 1.000 | 0.126 (0.092 to 0.171) / 0.143 | 0.030 (0.023 to 0.039) / 0.033 |
| New model, median delay after the recorded time, min (a value counts as known 5 minutes after its stamp; delay of the feed not included; recorded times are often rounded to 5 minutes) | 8 | 10 | 11 |
| New model, alarms that detect a recorded collision | 388 of 34432 (1.1%) | 323 of 6992 (4.6%) | 214 of 1905 (11.2%) |
| New model, strict rate (every non-detecting alarm per measuring station-day) | 0.826 | 0.162 | 0.041 |
| New model, share of the visibly changed collisions detected | 49.2% (44.1% to 55.9%) | 44.0% (38.9% to 48.8%) | 30.6% (25.9% to 35.8%) |
| First version on June 2017 (325 Bay Area sensors), for reference | 41.3% | 23.4% | 15.3% |


#### By district (district of the nearest station)

Source: `research/2026-crash-reports/results2.md`, section "By district (district of the nearest station)".

| district | collisions in range | 1 per day: share [other weeks] at rate | 1 per week | 1 per month | 2017 profile model (re-set), 1 per week |
|---|---|---|---|---|---|
| 3 | 210 | 31.4% [17.9%] at 0.625 | 30.5% [5.8%] at 0.117 | 20.5% [0.5%] at 0.032 | 30.5% at 0.146 |
| 5 | 79 | 25.3% [6.3%] at 0.263 | 24.1% [1.3%] at 0.045 | 20.3% [1.3%] at 0.013 | 25.3% at 0.076 |
| 6 | 108 | 31.5% [11.2%] at 0.452 | 15.7% [0.9%] at 0.050 | 7.4% [0.9%] at 0.012 | 8.3% at 0.102 |
| 8 | 168 | 33.3% [9.5%] at 1.917 | 26.8% [3.2%] at 0.351 | 11.9% [1.6%] at 0.079 | 13.1% at 0.239 |
| 10 | 118 | 42.4% [14.4%] at 0.543 | 31.4% [2.5%] at 0.057 | 23.7% [0.0%] at 0.008 | 24.6% at 0.149 |
| 11 | 156 | 35.9% [11.1%] at 1.257 | 25.0% [3.3%] at 0.314 | 20.5% [0.7%] at 0.077 | 14.7% at 0.153 |


#### High-precision ("confirmed") level: alarm events on the six test districts

Source: `research/2026-crash-reports/results2.md`, section "High-precision ("confirmed") level: alarm events on the six test districts".

An event = confirmed alarms on the same route and direction within 2 miles and 15 minutes. Strict: a recorded freeway collision within 800 m, alarm from 5 min before to 30 min after its recorded time. Wide: any recorded crash within 3 km, alarm from 30 min before to 60 min after. Thresholds and rules were set on 22-25 and 30 Nov (`hp_validation.md`). Intervals: wider of exact binomial and bootstrap over days.

| target (validation) | setting | events (per day) | strict precision (interval) | wide precision (interval) | share of in-range collisions found (interval) | median delay, min |
|---|---|---|---|---|---|---|
| 90% | with confirmation rules: **not reached on validation, nothing frozen** | | | | | |
| 90% | score only: **not reached on validation, nothing frozen** | | | | | |
| 80% | with confirmation rules: **not reached on validation, nothing frozen** | | | | | |
| 80% | score only: **not reached on validation, nothing frozen** | | | | | |
| 70% | with confirmation rules: **not reached on validation, nothing frozen** | | | | | |
| 70% | score only: **not reached on validation, nothing frozen** | | | | | |
| 50% (validation 50%, 32 events) | with confirmation rules: score >= 3.78, k=1, rules v=0.6, s=0.05 | 51 (3.6) | **27%** (16% to 42%) | 45% (28% to 63%) | 1.8% (0.9% to 2.9%) | 11 |
| 50% | score only: **not reached on validation, nothing frozen** | | | | | |

Score only, one step, over thresholds (the curve of the figure's right panel):

| threshold | events per day | strict precision | wide precision | share of collisions found |
|---|---|---|---|---|
| 0.60 | 270.8 | 5% | 21% | 26.3% |
| 1.09 | 140.4 | 9% | 26% | 23.2% |
| 1.59 | 77.6 | 13% | 31% | 18.2% |
| 2.14 | 43.6 | 19% | 35% | 14.2% |
| 2.69 | 25.1 | 23% | 41% | 9.8% |
| 3.20 | 13.9 | 28% | 46% | 6.8% |
| 3.66 | 7.9 | 30% | 45% | 4.2% |
| 4.00 | 4.6 | 38% | 54% | 3.2% |
| 4.25 | 2.6 | 42% | 50% | 1.9% |
| 4.48 | 1.4 | 58% | 68% | 1.4% |


#### All nine districts together (partly seen: districts 4, 7, 12 were opened in round one), 1980 collisions in range

Source: `research/2026-crash-reports/results2.md`, section "All nine districts together (partly seen: districts 4, 7, 12 were opened in round one), 1980 collisions in range".

| detector | 1 per day | 1 per week | 1 per month |
|---|---|---|---|
| **Round-two model (noD)** | 36.0% (33.6% to 38.2%) at 1.038/day | 29.3% (27.3% to 31.6%) at 0.189/day | 19.6% (17.7% to 21.5%) at 0.045/day |
| Classic rule R1 (speed under usual) | 30.7% (28.4% to 33.1%) at 1.420/day | 18.3% (15.8% to 20.5%) at 0.189/day | 8.1% (6.3% to 9.8%) at 0.051/day |
| Classic rule R2 (10-min fall, downstream not falling) | 27.5% (25.3% to 29.7%) at 1.077/day | 11.9% (10.4% to 13.5%) at 0.147/day | 5.2% (4.1% to 6.3%) at 0.035/day |
| California algorithm (occupancy up/down) | 28.3% (26.2% to 30.5%) at 1.088/day | 14.8% (12.9% to 16.9%) at 0.147/day | 7.8% (6.4% to 9.3%) at 0.038/day |
| 2017 profile model, thresholds re-set on 22-25, 30 Nov 2026 | 34.2% (31.9% to 36.4%) at 1.072/day | 19.1% (17.2% to 21.2%) at 0.168/day | 11.2% (9.7% to 13.0%) at 0.033/day |
| 2017 profile-free model, thresholds re-set on 22-25, 30 Nov 2026 | 33.9% (31.6% to 36.1%) at 0.936/day | 21.8% (19.2% to 24.7%) at 0.205/day | 13.1% (11.0% to 15.7%) at 0.051/day |


#### 2. Recomputed table beside the claimed one (six districts, 1-14 Dec)

Source: `research/2026-crash-reports/audit/audit.md`, section "2. Recomputed table beside the claimed one (six districts, 1-14 Dec)".

| measure | `results2.md` | recomputed here | difference, cause |
|---|---|---|---|
| mainline stations / measuring per day | 4800 / about 2943 | 4800 / 2943.2 | none |
| collisions near a station | 1275 | 1275 | none |
| collisions in range | 839 | 838 | one record, direction written before the route (finding 7) |
| found, 1 per day / week / month | 33.6 / 26.3 / 17.5% (282 / 221 / 147) | 33.7 / 26.4 / 17.5% (282 / 221 / 147 of 838) | same collisions found; divisor 838 |
| false alarms per station per day | 0.721 / 0.126 / 0.030 | 0.7208 / 0.1264 / 0.0300 | none (28001 / 4910 / 1166 false alarms, 38849.1 clear measuring station-days) |
| alarms | 34432 / 6992 / 1905 | 34432 / 6992 / 1905 | none |
| alarms detecting a recorded collision | 388 / 323 / 214 = 1.1 / 4.6 / 11.2% | 388 / 323 / 214 = 1.1 / 4.6 / 11.2% | none |
| strict rate | 0.826 / 0.162 / 0.041 | 0.826 / 0.162 / 0.041 | none |
| no skill, other weeks | 12.7 / 3.3 / 0.8% | 12.7 / 3.3 / 0.8% (789 collisions with a move) | none |
| median delay, min | 8 / 10 / 11 | 8 / 10 / 11 | none |
| interval of the share (mine: days only) | 30.0-37.0 / 23.2-29.6 / 14.7-20.5 | 30.3-36.7 / 23.7-29.0 / 14.7-20.3 | theirs is the wider of two bootstraps |
| 2017 profile model, re-set | 33.7 / 19.9 / 12.0% at 0.943 / 0.139 / 0.026 | 283 / 167 / 101 found; 0.943 / 0.139 / 0.026 | none |
| 2017 profile-free model, re-set | 31.7 / 20.4 / 12.5% at 0.793 / 0.157 / 0.033 | 266 / 171 / 105 found; 0.794 / 0.157 / 0.033 | none |
| rule R1 | 30.5 / 18.6 / 9.1% at 1.392 / 0.150 / 0.038 | 256 / 156 / 76 found; 1.392 / 0.150 / 0.038 | none |
| rule R2 | 30.5 / 14.7 / 7.3% at 1.182 / 0.169 / 0.042 | 256 / 123 / 61 found; 1.182 / 0.169 / 0.042 | none |
| California algorithm | 26.9 / 16.7 / 8.7% at 1.026 / 0.140 / 0.035 | 226 / 140 / 73 found; 1.026 / 0.140 / 0.035 | none |
| nine districts, new model | 36.0 / 29.3 / 19.6% at 1.038 / 0.189 / 0.045, 1980 in range | 712 / 581 / 388 of 1979; 1.038 / 0.189 / 0.045 | same one record |
| "confirmed" tier, frozen setting | 51 events, 27% strict, 45% wide | 55 alarms, 51 events, 14 strict (27%), 23 wide (45%) | none |

What "rebuilt by me" covers (observed): station table parsed from `vds_config.xml.gz` (equal to `stations.csv` on id,
district, route, direction, postmile, coordinates); "% observed" read from the 84 raw daily files of the six districts
(19,353,600 cells: equal to `obs.dat`; 16,077 cells have no row in the raw file and are 0 there); crash table from
`crashes_2026.csv` (8,313 rows with coordinates on 1-14 Dec, same rows as theirs; route read differently in 4,
direction in 46); pairs within 800 m, same route, direction when known (haversine); buffer of 3 km and 90 min (equal
cell by cell to `buffer.dat`); alarm = first flagged step after 30 minutes without a flag; window 5 min before to 30
min after; in range = a near station measuring on at least 4 steps of the window. Not rebuilt for the nine-district
row: measuring flags (their `obs.dat`).

Side numbers a reader will ask for (observed): with "in range = any measuring step in the window" 847 collisions,
33.3 / 26.1 / 17.4%. False alarms per *scorable* clear station-day (the model scores 99.36% of measuring steps):
0.725 / 0.127 / 0.030. Alarms per day on the six districts: 2459 / 499 / 136. Crash rows of 1-14 Dec without usable
coordinates: 1,485 of 9,798 (15%); they can neither be found nor excuse an alarm. Of about 1,590 freeway-flagged
crashes whose nearest mainline station (within 5 km) is in these six districts, 839 are in range (my rough count,
no district field was used).


#### 3. Leak hunt

Source: `research/2026-crash-reports/audit/audit.md`, section "3. Leak hunt".

| check | result | evidence (observed) |
|---|---|---|
| (a) usual profile uses only earlier days | **pass** | For a day from 22 Nov on the code takes the same weekday 7, 14, 21 days before. I rebuilt the profile of all 14 test days and the 5 threshold days for the 4800 stations reading only those three earlier days: 26,265,600 cells per field, all equal to the saved `u_*.dat` except 629-721 cells (finding 8, missing past data). For district 5 on 8 Dec I rebuilt it from the raw files of 1 Dec, 24 Nov, 17 Nov: equal. The "51 days" of `profile.log` are the days (1 Nov to 21 Dec) that *have* a profile in an early run for districts 4, 7, 12, not days pooled into one profile. Train days (1-21 Nov) do use later November days (up to 28 Nov; 11 Nov uses 3, 17, 24 Nov: equal), as the plan says; that touches the fit only, traffic values only, never December. |
| (b) no input after the scored step | **pass** | Direct test with my own input code from the raw file, district 5, 8 Dec: everything after a cut step replaced by random values marked as measured, profile from earlier raw days only; score at the cut step against the saved score: largest difference 2.4e-07 at cuts 05:00, 08:20, 12:30, 16:40, 20:50, 23:45 (375-378 stations each). Same test on the research code (district 8, 4 Dec; every array garbled after the cut, neighbours and profile included): 2.4e-07 at 5 cuts and on 4000 earlier station-steps each; control with the scored step itself garbled: difference 5.3, so the test can fail. No centred window, no backward fill; neighbours enter at the same or earlier steps. |
| (c) thresholds and choices before the opening | **pass, with the caveat of finding 1** | File times (UTC): model 20:26:15; validation curve of `noD` 20:37:32; last validation entry 20:52:50; `frozen2.json` 20:53:46; opening mark 20:53:47 holding the hash of today's `frozen2.json`; first test-day score flag created 20:53:57; scores done 21:04:15; `results2.json` 21:06:19. The frozen thresholds are the best points of that 20:37 curve; my own measures on 22-25 and 30 Nov at those thresholds give 0.747 / 0.134 / 0.032 (715 collisions by my reading, 717 by theirs). Model file hash = hash in `frozen2.json`. Train rows end on 21 Nov, validation rows on 30 Nov. Every code file used by the test was last changed before the opening; `09_report.py` (21:09:56) and `results2.md` (21:10:15) were changed after, numbers unchanged against `results2.json`. No git: file times and job logs are all the history there is. |
| (d) six districts not scored before | **pass, as far as files can show** | Round-one score files `sc_NEW.dat`, `sc_NEWLIVE.dat`: no value for the six districts on 1-14 Dec (0 of 19.4 million cells; 7.7 million in districts 4, 7, 12). Job logs before the opening: comparators scored days 20-29 Nov only for the six districts; round-one test jobs list districts 4, 7, 12 only. The comparator job that ran after the opening scored all 84 district-days of the six districts itself (it skips days already done, and skipped none). Other agents: `cpu-network-and-thresholds` and `program-search` test districts 4, 7, 12 or 4; `2024-dispatch-log` opened at 21:07, after. The December profiles (traffic only) of the six districts were built at 19:57, which the plan allows. A deleted earlier run cannot be excluded without version history. |
| (e) imputed values left out the same way everywhere | **pass** | Alarms on steps under 50% observed: 0 for every detector, with my own flags. Denominator = measuring and clear steps, one for all detectors. Inputs: my rebuild hides non-measuring values of the station and its neighbours and matches the saved scores; the profile uses measuring values only. The flag does separate copies: among busy steps, speed, flow and occupancy all equal to the same step 7 days earlier in 35.6% of non-measuring steps and 0.02% of measuring steps. Comparators only: the 2017 models and R2 read imputed past values; 1.2 / 2.7 / 5.7% of R2 alarms start from an imputed value, a small handicap for R2, none for R1. |
| (f) no-skill baseline | **fair for clock and place; add one row** | Reproduced (12.7 / 3.3 / 0.8%). Harder rows: 45 min before, same day and stations 15.9 / 6.0 / 1.4%; 60 min before 14.5 / 4.2 / 1.3%; the day before or after 9.6 / 3.7 / 1.1%. The "random times" row is weaker than all of these. |

Task 3 (saved scores come from the stated inputs), **observed**: district 5, 8 Dec, from the raw daily files only
(the day, the three earlier Tuesdays, 1-21 Nov for the "good station" flag), with my own neighbour chains, profile
and 188 inputs, and scikit-learn's own scoring: 89,580 station-steps (steps 04:00 to 23:45, the 397 of 439 stations
whose neighbour chain stays inside the district); largest difference to `sc_NEW2.dat` 2.4e-07; flags at the three
thresholds identical (1045 / 132 / 51). Raw values equal the saved arrays on 30 district-days checked (0 cells
differ in speed, flow, occupancy, % observed).


## 4. Transfer check: the 2017 models on November 2026 (`research/2026-crash-reports/transfer.md`)

The frozen 2017 models, unchanged, scored on November 2026, districts 4, 7, 12. Not a sealed test of the new model.


#### (a) 2017 thresholds as they are, 1-30 November 2026

Source: `research/2026-crash-reports/transfer.md`, section "(a) 2017 thresholds as they are, 1-30 November 2026".

| detector | level | false alarms per station per day: obtained (interval) / allowed | detected / in range | share (interval, wider of day and station bootstrap) | June 2017 share | no skill, other weeks | no skill, uniform | detected minus other weeks (interval) | median delay, min | alarms that detect a recorded collision | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2017 profile model (GB) | 1 per day | 0.777 (0.679 to 0.882) / 1.000 | 720 / 2188 | **32.9%** (30.3% to 35.4%) | 41.3% | 9.6% | 6.3% | 23.8% (20.8% to 26.4%) | 10 | 1010 of 48713 (2.1%) | holds, below 2017 |
| 2017 profile model (GB) | 1 per week | 0.108 (0.095 to 0.122) / 0.143 | 340 / 2188 | **15.5%** (13.3% to 17.6%) | 23.4% | 1.1% | 1.0% | 14.6% (12.4% to 16.8%) | 15 | 478 of 7510 (6.4%) | holds, below 2017 |
| 2017 profile model (GB) | 1 per month | 0.020 (0.017 to 0.022) / 0.033 | 175 / 2188 | **8.0%** (6.4% to 9.6%) | 15.3% | 0.2% | 0.2% | 7.9% (6.3% to 9.5%) | 17 | 234 of 1578 (14.8%) | holds, below 2017 |
| 2017 profile-free model (PFff) | 1 per day | 0.851 (0.739 to 0.971) / 1.000 | 723 / 2188 | **33.0%** (30.6% to 35.3%) | 41.6% | 10.1% | 6.9% | 23.2% (21.0% to 25.4%) | 10 | 1011 of 52844 (1.9%) | holds, below 2017 |
| 2017 profile-free model (PFff) | 1 per week | 0.189 (0.153 to 0.230) / 0.143 | 454 / 2188 | **20.7%** (17.9% to 23.7%) | 24.9% | 2.9% | 1.9% | 18.1% (15.4% to 20.6%) | 15 | 628 of 12569 (5.0%) | holds, below 2017 |
| 2017 profile-free model (PFff) | 1 per month | 0.047 (0.034 to 0.064) / 0.033 | 288 / 2188 | **13.2%** (10.9% to 15.5%) | 15.0% | 0.7% | 0.6% | 12.6% (10.5% to 14.8%) | 15 | 383 of 3466 (11.1%) | holds and matches 2017 |
| classic rule R1 | 1 per day | 0.880 (0.743 to 1.024) / 1.000 | 615 / 2188 | **28.1%** (25.4% to 30.7%) | 30.5% | 8.2% | 6.3% | 20.4% (17.0% to 23.5%) | 10 | 785 of 52786 (1.5%) | holds and matches 2017 |
| classic rule R1 | 1 per week | 0.129 (0.099 to 0.162) / 0.143 | 309 / 2188 | **14.1%** (12.2% to 16.3%) | 12.0% | 2.1% | 1.2% | 12.3% (10.2% to 14.6%) | 15 | 356 of 8966 (4.0%) | holds and matches 2017 |
| classic rule R1 | 1 per month | 0.029 (0.022 to 0.037) / 0.033 | 125 / 2188 | **5.7%** (4.3% to 7.1%) | 6.9% | 0.6% | 0.3% | 5.2% (3.8% to 6.7%) | 20 | 139 of 2288 (6.1%) | holds and matches 2017 |


## 5. Dispatch log 2024 (`research/2024-dispatch-log`)

XTraffic 2024 (PeMS 5-minute sensors of 8 districts plus the highway patrol dispatch log; CC BY-NC 4.0, not redistributed here). Train 22 Sep-31 Oct, thresholds on November, December 2024 opened once. The window here is 15 minutes before to 30 minutes after the logged minute, wider than in the crash-report studies. Checked by: the study's own scripts only; no independent audit.


#### Main table (December 2024, collisions in range, wide window; 95% interval by day in brackets)

Source: `research/2024-dispatch-log/results.md`, section "Main table (December 2024, collisions in range, wide window; 95% interval by day in brackets)".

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


#### Ceiling: how many collisions leave a mark at all

Source: `research/2024-dispatch-log/results.md`, section "Ceiling: how many collisions leave a mark at all".

| mark at a near sensor in the wide window | collisions | same places and clock, other weeks | started in the window | other weeks, started |
|---|---|---|---|---|
| speed 20% under usual | 35.4% (32.5-38.2) | 16.4% | 23.7% (21.7-25.6) | 9.7% |
| speed, occupancy or flow away from usual | 54.1% (52.1-55.9) | 34.3% | 37.4% (35.9-38.9) | 20.7% |


#### High-precision level (plan addition 3; settings frozen on November, `frozen_precision.json`)

Source: `research/2024-dispatch-log/results.md`, section "High-precision level (plan addition 3; settings frozen on November, `frozen_precision.json`)".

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


## 6. GPU round on the dispatch log, July 2024 (`research/2024-dispatch-log/gpu-round`)

Same data and split as study 5, run on a rented GPU session: an XGBoost booster, a corridor network (9 stations x 90 minutes) and a stack of both (0.25 network + 0.75 booster, chosen on November). July 2024 opened once. These are the printed tables of the run; the study's own account, written later with the same numbers, is `research/2024-dispatch-log/gpu_notes.md`. Checked by: nobody else; the three headline rows were compared by hand with `results_sealed.json` when this file was written. A second network with its own sealed month (May 2024) is section 13.


Source: `research/2024-dispatch-log/gpu-round/colab_log_2026-12-30.txt` (printed by `xt_gpu.py`; the same numbers are in `validation.json` and `results_sealed.json`). Lines of the `queue10` tier are removed: that tier is void (a pairing bug in the code).


November 2024 (thresholds are chosen on these days, so the shares are optimistic):

```
NOVEMBER, all three (thresholds chosen here)
  model level  found %  interval  narrow 0..30 %  no skill a2 %  a1 %  false/sensor/day  strict/sensor/day  alarms matched %  delay median
booster   day     32.7 30.9-34.2            25.8           14.8  10.6             0.703              0.995               2.4           6.0
booster  week     23.9 22.1-25.7            20.9            4.6   3.3             0.140              0.248               6.1           8.0
booster month     14.8 13.6-15.9            13.5            1.2   0.9             0.030              0.064              12.5          10.0
network   day     31.7 30.1-33.4            25.7           12.1   9.7             0.868              1.092               2.0           7.0
network  week     20.9 19.7-22.2            18.5            2.6   2.1             0.120              0.188               6.5          11.0
network month     14.2 13.2-15.2            13.2            1.0   0.8             0.032              0.061              11.6          16.0
  stack   day     33.5 31.7-35.0            26.8           13.5   9.5             0.598              0.871               2.7           6.0
  stack  week     25.1 23.2-26.9            21.9            4.3   3.2             0.141              0.250               6.4           8.0
  stack month     15.7 14.6-16.7            14.2            1.1   0.9             0.030              0.065              13.0          10.0
```


July 2024, sealed, opened once (2026-12-30 22:05:09 UTC), 8,863 collisions in range of 14,459 logged:

```
SEALED MONTH, three levels (thresholds from November)
  model level  found %  interval  narrow 0..30 %  no skill a2 %  a1 %  false/sensor/day  strict/sensor/day  alarms matched %  delay median
booster   day     33.1 31.5-34.6            26.3           15.2  10.7             0.669              0.942               2.2           5.0
booster  week     24.6 22.8-26.2            21.8            4.4   3.3             0.133              0.233               6.1           8.0
booster month     15.6 14.3-16.6            14.3            1.2   1.0             0.032              0.067              11.6          10.0
network   day     33.7 32.2-35.0            27.6           13.5  10.9             0.956              1.183               1.8           7.0
network  week     23.2 21.8-24.3            20.6            3.5   2.7             0.150              0.232               5.3          10.0
network month     15.6 14.6-16.5            14.4            1.2   1.0             0.044              0.079               9.3          15.0
  stack   day     34.8 32.9-36.5            27.8           14.1  10.0             0.600              0.866               2.5           6.0
  stack  week     26.4 24.6-28.1            23.3            4.6   3.4             0.145              0.254               6.1           8.0
  stack month     16.8 15.5-17.9            15.4            1.3   1.0             0.034              0.073              11.6          10.0
```


```
network / stack minus booster, points (interval by day): {'network': {'day': [0.6, -0.6, 1.8], 'week': [-1.4, -2.2, -0.5], 'month': [0.0, -0.5, 0.7]}, 'stack': {'day': [1.7, 0.9, 2.5], 'week': [1.8, 1.3, 2.4], 'month': [1.2, 0.8, 1.6]}}
```


Precision tiers, settings frozen on November ("reached Nov = False" means the target was not reached on November and the highest precision seen was kept):

```
SEALED MONTH, high-precision tiers (settings from November)
  model         tier  reached Nov  Nov prec %  events  per day  precision % interval  chance %  collisions found %  incidents found %  delay median
booster       any_90        False        81.9     171      5.5         79.5    74-85      14.9                1.28               0.54          16.0
booster       any_80         True        81.2     247      8.0         73.7    67-80      15.4                1.65               0.72          14.0
booster       any_70         True        70.0     908     29.3         68.6    66-71      18.3                5.35               2.54          13.0
booster       any_50         True        50.8    4805    155.0         51.0    49-53      16.8               13.76               8.47           8.0
booster collision_90        False        74.4     171      5.5         69.6    63-76       7.0                1.28               0.44          17.0
booster collision_80        False        74.4     171      5.5         69.6    63-76       7.0                1.28               0.44          17.0
booster collision_70         True        71.4     282      9.1         66.3    61-71       7.5                2.04               0.71          17.0
booster collision_50         True        52.8    1327     42.8         48.8    46-52       8.0                6.76               2.34          14.0
booster    strict_90        False        40.6     171      5.5         36.3    30-43       0.9                0.58               0.20          18.0
booster    strict_80        False        40.6     171      5.5         36.3    30-43       0.9                0.58               0.20          18.0
booster    strict_70        False        40.6     171      5.5         36.3    30-43       0.9                0.58               0.20          18.0
booster    strict_50        False        40.6     171      5.5         36.3    30-43       0.9                0.58               0.20          18.0
network       any_90        False        71.1     166      5.4         69.3    62-77      16.0                1.05               0.49          14.0
network       any_80        False        71.1     166      5.4         69.3    62-77      16.0                1.05               0.49          14.0
network       any_70         True        71.1     166      5.4         69.3    62-77      16.0                1.05               0.49          14.0
network       any_50         True        50.2    3432    110.7         47.5    45-50      15.5               10.80               5.95          12.0
network collision_90        False        58.5     166      5.4         59.0    51-67       6.8                1.05               0.36          16.0
network collision_80        False        58.5     166      5.4         59.0    51-67       6.8                1.05               0.36          16.0
network collision_70        False        58.5     166      5.4         59.0    51-67       6.8                1.05               0.36          16.0
network collision_50         True        51.5    1039     33.5         46.3    43-50       7.8                5.05               1.75          18.0
network    strict_90        False        25.2     166      5.4         23.5    18-29       1.0                0.37               0.13          16.0
network    strict_80        False        25.2     166      5.4         23.5    18-29       1.0                0.37               0.13          16.0
network    strict_70        False        25.2     166      5.4         23.5    18-29       1.0                0.37               0.13          16.0
network    strict_50        False        25.2     166      5.4         23.5    18-29       1.0                0.37               0.13          16.0
  stack       any_90        False        84.2     148      4.8         83.8    78-90      16.3                1.28               0.54          19.0
  stack       any_80         True        80.4     210      6.8         76.7    70-83      16.3                1.57               0.67          16.0
  stack       any_70         True        70.3    1071     34.5         66.8    64-70      17.6                6.06               2.86          13.0
  stack       any_50         True        51.0    5263    169.8         50.6    49-53      16.5               15.01               9.27           9.0
  stack collision_90        False        74.1     148      4.8         75.0    66-83       7.0                1.28               0.44          20.0
  stack collision_80        False        74.1     148      4.8         75.0    66-83       7.0                1.28               0.44          20.0
  stack collision_70         True        70.8     210      6.8         66.2    59-73       7.0                1.57               0.54          16.0
  stack collision_50         True        52.8    1559     50.3         48.0    45-51       7.8                7.63               2.65          14.0
  stack    strict_90        False        38.0     126      4.1         34.9    28-44       0.5                0.42               0.15          16.0
  stack    strict_80        False        38.0     126      4.1         34.9    28-44       0.5                0.42               0.15          16.0
  stack    strict_70        False        38.0     126      4.1         34.9    28-44       0.5                0.42               0.15          16.0
  stack    strict_50        False        38.0     126      4.1         34.9    28-44       0.5                0.42               0.15          16.0
```


## 7. Program search (`research/program-search`)

A loop of 22 candidate detector programs under one fixed evaluator, district 4, same data as study 2. One candidate frozen on validation, 1-14 Dec 2026 scored once. Checked by: the study's own scripts only.


#### 3. Sealed days 1-14 Dec, scored once, thresholds from validation

Source: `research/program-search/results.md`, section "3. Sealed days 1-14 Dec, scored once, thresholds from validation".

705 collisions in range, district 04. Intervals: bootstrap by day and by station, the wider of the two.

**1 false alarm per station per day** (target 1.000 per station-day)

| model | share detected | interval | false alarms per station-day | no skill, other weeks | no skill, uniform | median delay (min) | difference to boosting seed |
|---|---|---|---|---|---|---|---|
| EVOLVE frozen (c_013) | 36.9% (260 of 705) | 32.4% to 41.3% | 1.292 (1.035 to 1.546) | 15.8% | 9.2% | 10.0 | +3.5 (+0.0 to +6.9) |
| boosting seed (baseline's inputs) | 33.3% (235 of 705) | 29.9% to 37.1% | 1.277 (1.076 to 1.475) | 13.0% | 8.9% | 10.0 | - |
| rule R1 (1 - speed / usual) | 29.5% (208 of 705) | 25.5% to 34.4% | 1.379 (1.098 to 1.685) | 14.2% | 8.5% | 10.0 | -3.8 (-7.3 to -0.2) |
| rule R2 (10-minute fall, downstream quiet) | 33.6% (237 of 705) | 29.5% to 38.6% | 1.309 (1.123 to 1.478) | 12.9% | 7.7% | 10.0 | +0.3 (-3.5 to +4.1) |
| California algorithm | 28.7% (202 of 705) | 25.0% to 32.6% | 1.432 (1.239 to 1.606) | 13.8% | 9.0% | 10.0 | -4.7 (-8.8 to -0.6) |

**1 false alarm per station per week** (target 0.143 per station-day)

| model | share detected | interval | false alarms per station-day | no skill, other weeks | no skill, uniform | median delay (min) | difference to boosting seed |
|---|---|---|---|---|---|---|---|
| EVOLVE frozen (c_013) | 25.4% (179 of 705) | 21.5% to 29.4% | 0.208 (0.162 to 0.252) | 4.6% | 2.2% | 15.0 | -2.4 (-5.2 to +0.4) |
| boosting seed (baseline's inputs) | 27.8% (196 of 705) | 24.2% to 31.4% | 0.191 (0.151 to 0.226) | 3.0% | 2.1% | 10.5 | - |
| rule R1 (1 - speed / usual) | 19.3% (136 of 705) | 15.7% to 22.8% | 0.324 (0.251 to 0.400) | 4.6% | 2.5% | 15.0 | -8.5 (-11.9 to -5.1) |
| rule R2 (10-minute fall, downstream quiet) | 17.7% (125 of 705) | 14.7% to 20.8% | 0.227 (0.184 to 0.268) | 3.3% | 1.7% | 15.0 | -10.1 (-13.8 to -6.3) |
| California algorithm | 15.9% (112 of 705) | 12.5% to 19.9% | 0.200 (0.157 to 0.242) | 1.6% | 1.6% | 10.0 | -11.9 (-15.4 to -8.5) |

**1 false alarm per station per month** (target 0.033 per station-day)

| model | share detected | interval | false alarms per station-day | no skill, other weeks | no skill, uniform | median delay (min) | difference to boosting seed |
|---|---|---|---|---|---|---|---|
| EVOLVE frozen (c_013) | 15.6% (110 of 705) | 12.8% to 18.7% | 0.038 (0.031 to 0.044) | 0.7% | 0.5% | 15.0 | -2.6 (-4.6 to -0.5) |
| boosting seed (baseline's inputs) | 18.2% (128 of 705) | 15.2% to 21.3% | 0.042 (0.034 to 0.049) | 0.9% | 0.6% | 13.0 | - |
| rule R1 (1 - speed / usual) | 9.9% (70 of 705) | 7.8% to 12.3% | 0.104 (0.077 to 0.134) | 1.6% | 0.8% | 18.0 | -8.2 (-11.2 to -5.3) |
| rule R2 (10-minute fall, downstream quiet) | 7.8% (55 of 705) | 5.4% to 10.6% | 0.046 (0.037 to 0.055) | 0.1% | 0.4% | 15.0 | -10.4 (-13.6 to -7.0) |
| California algorithm | 7.9% (56 of 705) | 5.3% to 10.8% | 0.044 (0.033 to 0.055) | 0.7% | 0.4% | 16.0 | -10.2 (-13.3 to -7.3) |

Paired differences of the frozen candidate (same collisions; positive = frozen candidate finds more):

| level | minus boosting seed | minus best classic rule | false-alarm rate obtained / target | words of the plan |
|---|---|---|---|---|
| day | +3.5 (+0.0 to +6.9) | +3.3 (-1.8 to +8.0) vs c_001 | 1.29 | not shown to be better than boosting |
| week | -2.4 (-5.2 to +0.4) | +6.1 (+2.9 to +9.3) vs c_000 | 1.45 | not shown to be better than boosting |
| month | -2.6 (-4.6 to -0.5) | +5.7 (+2.9 to +8.5) vs c_000 | 1.15 | worse than boosting |

Mean over the three levels: EVOLVE frozen (c_013) 25.96; boosting seed (baseline's inputs) 26.43; rule R1 (1 - speed / usual) 19.57; rule R2 (10-minute fall, downstream quiet) 19.72; California algorithm 17.49.


#### 4. High-precision report (added to the plan before the sealed score)

Source: `research/program-search/results.md`, section "4. High-precision report (added to the plan before the sealed score)".

Alarm event = alarms of neighbouring stations at most 15 minutes apart, merged. True = a recorded collision
(any road, with coordinates) within 3 km of a station of the event, event time from 30 minutes before to 60
minutes after the recorded time. Threshold and confirmation rule chosen on validation (22-30 Nov) for each
target precision; sealed days 1-14 Dec scored once with them. District 04.

Precision of chance (random measuring station-steps): validation 4.3%, sealed days 4.6%.

| target precision | rule | threshold | validation: precision (events, per day) | validation: share found | sealed: precision (interval by day) | sealed: events (true), per day | sealed: share found |
|---|---|---|---|---|---|---|---|
| 90.0% | not reached on validation with at least 20 events (best: 71.4%) | | | | | | |
| 80.0% | not reached on validation with at least 20 events (best: 71.4%) | | | | | | |
| 70.0% | 2 consecutive steps | 2.739 | 71.4% (21, 2.3 per day) | 5.7% | 77.0% (67.7% to 87.5%) | 61 (47), 4.4 per day | 7.2% of 705 |
| 50.0% | 2 consecutive steps | 1.911 | 51.0% (49, 5.4 per day) | 9.3% | 61.2% (55.6% to 66.7%) | 152 (93), 10.9 per day | 12.8% of 705 |

Share found = share of the in-range collisions of the main measure that have such an event (within 3 km,
event time from 30 min before to 60 min after the recorded time). Validation precision is optimistic: the
thresholds were chosen on it. About 20% of collisions are missing from the crash file, so some events
counted false are real; and in dense traffic a collision within 3 km and 90 minutes can be a coincidence
(see the precision of chance).


## 8. CPU corridor network and rolling thresholds (`research/cpu-network-and-thresholds`)

A small corridor network stacked with the booster of study 2, and thresholds that follow the last 7 days. Districts 4, 7, 12, 1-14 Dec 2026 scored once with the frozen choice. Its base-booster row reproduces study 2. Checked by: the study's own scripts only.


#### Sealed test, 1-14 Dec 2026, districts [4, 7, 12]: 1142 collisions in range (2478 near a station), 23913 clear measuring station-days

Source: `research/cpu-network-and-thresholds/results.md`, section "Sealed test, 1-14 Dec 2026, districts [4, 7, 12]: 1142 collisions in range (2478 near a station), 23913 clear measuring station-days".

Opened 2026-12-30 21:27:35 UTC (starts of the scoring: 1; a start that died before saving its scores produced no number); model and thresholds frozen 2026-12-30 21:23:09 UTC (`frozen.json`). Settings are the validation ones. Intervals: bootstrap by day and by station, the wider one (base's `Ev.boot`).

**1 false alarm per station per day** (target 1.000 per station-day)

| detector | thresholds | detected | share (interval) | no skill, other weeks | false alarms per station-day (interval) | obtained / target | median delay, min | validation share (rate) | NEXT minus it (interval) |
|---|---|---|---|---|---|---|---|---|---|
| **NEXT (frozen)** | RM7 | 417 of 1142 | 36.5% (33.5% to 39.6%) | 14.3% | 1.208 (0.902 to 1.566) | 1.21 | 10 | 31.6% (0.797) |  |
| Base booster score, same threshold method as NEXT | RM7 | 446 of 1142 | 39.1% (36.1% to 42.2%) | 14.4% | 1.176 (0.897 to 1.501) | 1.18 | 10 | 34.1% (0.787) | -2.5 (-4.3 to -0.9) |
| Base booster, its own frozen thresholds (reproduces the base's sealed run) | fixed | 457 of 1142 | 40.0% (36.9% to 43.2%) | 15.8% | 1.368 (1.136 to 1.608) | 1.37 | 10 | 34.1% (0.817) | -3.5 (-6.0 to -1.1) |
| NEXT's score with fixed validation thresholds | fixed | 431 of 1142 | 37.7% (34.4% to 41.1%) | 10.4% | 0.727 (0.590 to 0.850) | 0.73 | 10 | 32.4% (0.376) | -1.2 (-3.5 to +1.1) |
| Corridor network alone, same method | RM7 | 384 of 1142 | 33.6% (30.7% to 36.8%) | 9.6% | 0.850 (0.634 to 1.090) | 0.85 | 11 | 30.1% (0.486) | +2.9 (+0.0 to +5.7) |
| Rule R1, fixed validation thresholds | fixed | 346 of 1142 | 30.3% (27.5% to 33.4%) | 13.8% | 1.652 (1.319 to 1.987) | 1.65 | 10 | 28.9% (0.852) | +6.2 (+3.6 to +8.9) |

**1 false alarm per station per week** (target 0.143 per station-day)

| detector | thresholds | detected | share (interval) | no skill, other weeks | false alarms per station-day (interval) | obtained / target | median delay, min | validation share (rate) | NEXT minus it (interval) |
|---|---|---|---|---|---|---|---|---|---|
| **NEXT (frozen)** | RM7 | 323 of 1142 | 28.3% (25.5% to 31.1%) | 3.4% | 0.241 (0.181 to 0.313) | 1.69 | 10 | 25.3% (0.131) |  |
| Base booster score, same threshold method as NEXT | RM7 | 322 of 1142 | 28.2% (25.4% to 31.0%) | 3.2% | 0.235 (0.175 to 0.311) | 1.64 | 10 | 24.5% (0.134) | +0.1 (-0.7 to +0.9) |
| Base booster, its own frozen thresholds (reproduces the base's sealed run) | fixed | 327 of 1142 | 28.6% (25.9% to 31.5%) | 3.3% | 0.238 (0.193 to 0.278) | 1.66 | 10 | 25.9% (0.138) | -0.4 (-1.9 to +1.3) |
| NEXT's score with fixed validation thresholds | fixed | 325 of 1142 | 28.5% (25.6% to 31.3%) | 2.5% | 0.220 (0.180 to 0.253) | 1.54 | 10 | 25.1% (0.126) | -0.2 (-1.4 to +1.2) |
| Corridor network alone, same method | RM7 | 259 of 1142 | 22.7% (20.0% to 25.4%) | 3.1% | 0.214 (0.163 to 0.265) | 1.50 | 20 | 19.9% (0.112) | +5.6 (+3.2 to +8.0) |
| Rule R1, fixed validation thresholds | fixed | 220 of 1142 | 19.3% (16.7% to 21.6%) | 4.9% | 0.320 (0.247 to 0.393) | 2.24 | 15 | 14.8% (0.136) | +9.0 (+5.4 to +12.8) |

**1 false alarm per station per month** (target 0.033 per station-day)

| detector | thresholds | detected | share (interval) | no skill, other weeks | false alarms per station-day (interval) | obtained / target | median delay, min | validation share (rate) | NEXT minus it (interval) |
|---|---|---|---|---|---|---|---|---|---|
| **NEXT (frozen)** | RM7 | 215 of 1142 | 18.8% (16.4% to 21.5%) | 0.8% | 0.057 (0.045 to 0.071) | 1.73 | 15 | 17.4% (0.031) |  |
| Base booster score, same threshold method as NEXT | RM7 | 209 of 1142 | 18.3% (15.4% to 21.4%) | 1.0% | 0.056 (0.043 to 0.071) | 1.69 | 15 | 16.3% (0.031) | +0.5 (-0.4 to +1.5) |
| Base booster, its own frozen thresholds (reproduces the base's sealed run) | fixed | 197 of 1142 | 17.3% (14.6% to 19.9%) | 1.0% | 0.049 (0.040 to 0.057) | 1.48 | 15 | 16.5% (0.033) | +1.6 (+0.5 to +2.7) |
| NEXT's score with fixed validation thresholds | fixed | 202 of 1142 | 17.7% (15.3% to 20.2%) | 0.8% | 0.047 (0.040 to 0.054) | 1.43 | 15 | 16.3% (0.029) | +1.1 (+0.3 to +2.0) |
| Corridor network alone, same method | RM7 | 171 of 1142 | 15.0% (12.7% to 17.3%) | 0.7% | 0.054 (0.046 to 0.063) | 1.65 | 15 | 12.6% (0.029) | +3.9 (+2.2 to +5.6) |
| Rule R1, fixed validation thresholds | fixed | 98 of 1142 | 8.6% (6.6% to 10.4%) | 1.7% | 0.084 (0.065 to 0.105) | 2.57 | 20 | 6.3% (0.031) | +10.2 (+7.6 to +13.4) |

Reading. (1) Detection: NEXT is not better than the base's booster. With the same threshold method on both, the stack loses 2.5 points at the day level (interval below 0) and is level at week and month. Against the base's own frozen run it finds fewer collisions at the day level (at a lower false-alarm rate), the same at the week level, and 1.6 points more at the month level at a higher false-alarm rate (0.057 against 0.049), so that gain is not at equal cost. (2) The base's row here reproduces its published sealed numbers (40.0 / 28.6 / 17.3% at 1.368 / 0.238 / 0.049), which checks that both runs score the same collisions the same way. (3) The network alone, fitted on one district, is 3 to 6 points below the stack. (4) All detectors stay far above no-skill.

### Why the rolling thresholds did not hold (`97_mechanism.py`, measured without labels)

RM-7 aims at a fixed rate r of the detector's own alarms per scored station-day, read on the 7 days before. The table gives the rate it actually produced on the days it was applied to, divided by r.

| score | span | day level: all-alarm rate obtained / r aimed (r) | week level | month level |
|---|---|---|---|---|
| NEXT | validation 22-30 Nov | 0.78 (1.250) | 0.69 (0.279) | 0.68 (0.080) |
| NEXT | test 1-14 Dec | 1.15 (1.250) | 1.22 (0.279) | 1.18 (0.080) |
| base booster score | validation 22-30 Nov | 0.77 (1.250) | 0.70 (0.279) | 0.66 (0.080) |
| base booster score | test 1-14 Dec | 1.13 (1.250) | 1.20 (0.279) | 1.18 (0.080) |

Observed: on the validation days the rule delivered only about 0.7 of the rate it aimed at; r was chosen on those days, so it came out about 1.4 times too high. In December the rule delivered about 1.2 times its aim. The product (about 1.5 to 1.8) is the overrun seen. Likely reason for the 0.7, not measured separately: the validation days are the Thanksgiving week (and few stations measure 26-30 Nov), quieter than the 7 days before them. Per day at the week level (`results.json`): 4.1 times the target on 1 Dec (its 7 days before are the holiday week), then 1.4 to 2.5 on working days and 0.4 to 1.3 on weekend days; the daily threshold rose during the first week and then stayed flat. So this rolling rule removed neither the bias of a holiday tuning span nor the weekday / weekend swing. Not tested (would need a new sealed span): setting r from the target and a fixed ratio instead of tuning it on a holiday week; a same-weekday history.


## 9. Inputs taken from recent papers (`research/arxiv-inputs`)

Four new input groups added to the booster of study 2. Validation only (22-30 Nov 2026, districts 4, 7, 12, 522 collisions); no sealed period was used, so these are screening numbers.


#### 1. New input groups added to the base booster

Source: `research/arxiv-inputs/results.md`, section "1. New input groups added to the base booster".

| variant | inputs | 1 per day | 1 per week | 1 per month | minus base: day | week | month | CPU microseconds per station-step |
|---|---|---|---|---|---|---|---|---|
| `BASE` base booster refit (groups A B C E F, 188 inputs) | 188 | 34.9% (0.572) | 25.5% (0.142) | 15.7% (0.031) |  |  |  |  |
| `Q` + Q fundamental diagram | 206 | 36.4% (0.892) | 25.7% (0.142) | 15.9% (0.031) | +1.5 (-2.0 to +5.0) | +0.2 (-1.7 to +2.1) | +0.2 (-1.0 to +1.5) | 0.38 |
| `H` + H change point | 208 | 35.4% (0.742) | 25.7% (0.138) | 16.9% (0.032) | +0.6 (-2.4 to +3.6) | +0.2 (-2.7 to +2.4) | +1.1 (-0.4 to +2.7) | 2.22 |
| `S` + S shock wave | 203 | 33.7% (0.476) | 24.1% (0.137) | 16.9% (0.032) | -1.1 (-3.9 to +1.9) | -1.3 (-3.6 to +0.7) | +1.1 (+0.0 to +2.3) | 0.46 |
| `R` + R recurrent part removed | 201 | 35.2% (0.571) | 23.2% (0.133) | 14.9% (0.032) | +0.4 (-2.8 to +3.6) | -2.3 (-4.8 to +0.0) | -0.8 (-2.4 to +0.8) | 2.45 |
| `ALLX` + Q H S R together | 254 | 34.7% (0.600) | 24.9% (0.134) | 16.9% (0.032) | -0.2 (-3.6 to +2.6) | -0.6 (-3.8 to +2.5) | +1.1 (-0.7 to +3.2) | 5.51 |

Station constants (once per station, from train traffic): 0.46 microseconds per station-step of the span they are fitted on.
CPU = process time of the feature code on one thread / (stations x steps), November, all three districts.


#### Summary: how far from the budget (geometric mean of max(ratio, 1/ratio) over 3 detectors x 3 levels x 2 spans; 1.00 = perfect)

Source: `research/arxiv-inputs/results.md`, section "Summary: how far from the budget (geometric mean of max(ratio, 1/ratio) over 3 detectors x 3 levels x 2 spans; 1.00 = perfect)".

| transform | A (normal -> later weeks) | B (holiday week -> normal weeks) | worst single ratio A | worst single ratio B |
|---|---|---|---|---|
| none | 1.48 | 1.50 | 0.50 | 2.01 |
| state_rank | 1.30 | 1.24 | 1.80 | 1.79 |
| budget_tracker | 1.24 | 1.20 | 0.59 | 0.52 |
| budget_tracker_state | not run | not run |  |  |

CPU: state_rank 0.758, budget_tracker 0.072 microseconds per station-step.


## 10. Blind camera check (`research/camera-blind-check`)

187 alarm events of the morning of 2026-12-30 with a roadside camera within 2 km. A vision model (Claude) judged four stills per event without knowing the label; judgments were hashed before the label key was opened. One morning, rain, one judge. No image is published here.


#### Precision, group A (187 alarm events, daylight)

Source: `research/camera-blind-check/results.md`, section "Precision, group A (187 alarm events, daylight)".

| rule | alarms kept | precision against collision | precision against any incident |
|---|---|---|---|
| alarm alone | 187 | 27 of 187 = 14% (10 to 20%) | 46 of 187 = 25% (19 to 31%) |
| alarm AND camera says incident visible | 1 | 1 of 1 (21 to 100%) | 1 of 1 (21 to 100%) |
| alarm AND camera says incident or congestion | 33 | 6 of 33 = 18% (9 to 34%) | 10 of 33 = 30% (17 to 47%) |

Intervals are Wilson 95%.

- The second rule keeps 6 of the 27 collisions (22%) and 10 of the 46 incidents (22%). It throws away 78% of the real ones
  for no shown gain in precision.
- Where the collisions went: of the 27 alarms with a logged collision the camera said normal 20 times, congestion 5,
  incident 1, cannot tell 1. Of the 141 with nothing logged it said congestion 23 times.
- Settled events only (162): alarm alone 24 of 162 = 15%; incident or congestion 4 of 27 = 15% (6 to 32%) for collision,
  7 of 27 = 26% for any incident; incident visible kept none.
- Stricter alarms only (month level or stricter, 22 events): alarm alone 8 of 22 = 36%; incident or congestion
  3 of 8 = 38% (14 to 69%). Same picture, 8 cases.
- Label without the route test (any logged incident within 3 km): alarm alone 39 of 187 = 21% collision, 36% any;
  incident or congestion 7 of 33 = 21%, 14 of 33 = 42%. Same picture.
- A rule I tried after opening the key (incident, or congestion that is new against the reference; not in the plan):
  4 of 20 = 20%. No better. It is not a result.


#### Group B (not alarms)

Source: `research/camera-blind-check/results.md`, section "Group B (not alarms)".

| | n | incident visible | incident or congestion | cannot tell |
|---|---|---|---|---|
| day, logged collision within 500 m | 20 | 1 | 5 = 25% (11 to 47%) | 0 |
| day, calm twin | 20 | 0 | 2 = 10% (3 to 30%) | 0 |
| night, logged collision within 500 m | 20 | 2 | 3 = 15% (5 to 36%) | 7 |
| night, calm twin | 20 | 0 | 3 = 15% (5 to 36%) | 7 |

Even with a collision logged within 500 m of the camera, the stills looked normal in 15 of 20 cases by day.
By night the camera calls are the same for collisions and twins.


## 11. The default model since 2026-12-31, and the research booster on 2026 data (`research/model-integration`)

Three refits of the product's model type and two boosters of the autoresearch study (section 12) were scored on 1-14 December 2026 against the model that shipped until then (called CUR in the tables; `--model r2`). The plan, with the rule for changing the default, was written before any of them was scored (`plan.md`). REFIT (30 November days instead of 21, 600 trees of 63 leaves instead of 200 of 31) met the rule and is the default. **This is not a sealed test**: the same 14 days were the sealed test of CUR, so several models had been scored on them before; one fit, one random seed. Each candidate is held to CUR's own false-alarm rates. Truth: crash reports (CCRS). Checked by: the study's own scripts only; no audit.

#### Nine districts, 1,980 collisions: each candidate at the previous default's false-alarm rates

Source: `research/model-integration/measure.md`, section "All nine districts (primary): 1980 collisions in range", part "At the current model's own false-alarm rates (candidate may not exceed them)".

| model | daily level | weekly level | monthly level | mean of the three differences |
|---|---|---|---|---|
| CUR, frozen thresholds | 36.0% (33.7 to 38.1) at 1.038/day | 29.3% (27.7 to 31.0) at 0.189/day | 19.6% (17.9 to 21.3) at 0.045/day | |
| XT | 31.6% at 1.038/day; difference -4.4 (-6.0 to -2.7) | 29.1% at 0.189/day; difference -0.2 (-1.3 to +0.9) | 19.2% at 0.045/day; difference -0.4 (-2.3 to +1.4) | -1.65 (-2.58 to -0.72) |
| XT40 | 28.3% at 1.038/day; difference -7.6 (-9.9 to -5.2) | 27.6% at 0.189/day; difference -1.8 (-3.2 to -0.3) | 17.5% at 0.045/day; difference -2.1 (-4.4 to +0.0) | -3.84 (-4.84 to -2.77) |
| REFIT | 36.8% at 1.038/day; difference +0.9 (-1.1 to +2.8) | 30.2% at 0.189/day; difference +0.9 (+0.1 to +1.6) | 21.1% at 0.045/day; difference +1.5 (+0.5 to +2.6) | +1.08 (+0.53 to +1.72) |
| REFIT_DAYS | 35.3% at 1.038/day; difference -0.7 (-2.1 to +0.8) | 29.9% at 0.189/day; difference +0.6 (-0.3 to +1.5) | 19.7% at 0.045/day; difference +0.1 (-0.8 to +0.9) | -0.00 (-0.69 to +0.72) |
| BIG21 | 35.2% at 1.038/day; difference -0.8 (-2.7 to +1.1) | 28.9% at 0.189/day; difference -0.5 (-1.4 to +0.4) | 21.0% at 0.045/day; difference +1.4 (+0.2 to +2.6) | +0.07 (-0.92 to +0.97) |

XT = the research booster (203 days of XTraffic 2024, `--model xt203`); XT40 = the 40-day booster of the same study; REFIT_DAYS = 30 days at the old size; BIG21 = the old 21 days at the larger size.

#### Nine districts: between candidates

Source: `research/model-integration/measure.md`, section "All nine districts (primary): 1980 collisions in range", part "Between candidates, both at the current model's false-alarm rates (difference in points, day-bootstrap interval)".

| pair | day | week | month | mean of the three |
|---|---|---|---|---|
| XT minus XT40 | +3.2 (+1.3 to +5.3) | +1.6 (+0.6 to +2.6) | +1.8 (+0.9 to +2.6) | +2.2 (+1.6 to +2.9) |
| REFIT minus REFIT_DAYS | +1.5 (+0.1 to +3.0) | +0.3 (-0.4 to +1.0) | +1.4 (+0.8 to +2.0) | +1.1 (+0.5 to +1.6) |
| REFIT minus BIG21 | +1.6 (+0.3 to +3.2) | +1.3 (+0.6 to +2.1) | +0.1 (-0.4 to +0.7) | +1.0 (+0.4 to +1.8) |
| XT minus REFIT | -5.3 (-6.8 to -3.5) | -1.1 (-2.2 to +0.0) | -1.9 (-3.3 to -0.5) | -2.7 (-3.5 to -1.9) |

#### Six districts of the previous default's own test, 839 collisions

Source: `research/model-integration/measure.md`, section "Six districts of the product's own test (3, 5, 6, 8, 10, 11): 839 collisions in range", part "At the current model's own false-alarm rates (candidate may not exceed them)".

| model | daily level | weekly level | monthly level | mean of the three differences |
|---|---|---|---|---|
| CUR, frozen thresholds | 33.6% (30.3 to 36.6) at 0.721/day | 26.3% (23.8 to 28.9) at 0.126/day | 17.5% (14.8 to 20.1) at 0.030/day | |
| XT | 29.6% at 0.721/day; difference -4.1 (-6.0 to -2.1) | 28.4% at 0.126/day; difference +2.0 (-0.2 to +4.2) | 18.1% at 0.030/day; difference +0.6 (-1.9 to +3.0) | -0.48 (-2.22 to +1.14) |
| XT40 | 26.3% at 0.721/day; difference -7.3 (-9.7 to -5.0) | 25.5% at 0.126/day; difference -0.8 (-3.4 to +1.9) | 17.2% at 0.030/day; difference -0.4 (-3.2 to +2.3) | -2.82 (-4.38 to -1.20) |
| REFIT | 35.6% at 0.721/day; difference +2.0 (+0.4 to +3.7) | 28.4% at 0.126/day; difference +2.0 (+1.0 to +3.4) | 19.9% at 0.030/day; difference +2.4 (+1.4 to +3.7) | +2.15 (+1.31 to +3.04) |
| REFIT_DAYS | 33.5% at 0.721/day; difference -0.1 (-1.6 to +1.5) | 27.2% at 0.126/day; difference +0.8 (-0.2 to +2.0) | 17.9% at 0.030/day; difference +0.4 (-0.3 to +1.1) | +0.36 (-0.31 to +1.17) |
| BIG21 | 33.7% at 0.721/day; difference +0.1 (-1.9 to +2.1) | 26.9% at 0.126/day; difference +0.6 (-0.4 to +1.7) | 19.8% at 0.030/day; difference +2.3 (+0.9 to +3.8) | +0.99 (+0.12 to +2.02) |

#### Nine districts: thresholds as shipped, and with the budget tracker

Source: `research/model-integration/measure.md`, section "All nine districts (primary): 1980 collisions in range", part "Thresholds as shipped, and with the budget tracker (7 days before, the current model's flagged shares)".

| model, thresholds | day: found, false alarms per station per day (allowed 1.000) | week (0.143) | month (0.033) |
|---|---|---|---|
| CUR, fixed (manifest) | 36.0%, 1.038 (0.827 to 1.270) | 29.3%, 0.189 (0.144 to 0.248) | 19.6%, 0.045 (0.036 to 0.056) |
| CUR, budget tracker | 36.8%, 0.948 (0.713 to 1.218) | 28.6%, 0.185 (0.126 to 0.273) | 18.8%, 0.045 (0.032 to 0.063) |
| XT, fixed (freeze.json, set on November 2024) | 35.6%, 0.622 (0.488 to 0.760) | 27.6%, 0.149 (0.119 to 0.184) | 17.3%, 0.038 (0.031 to 0.045) |
| XT, budget tracker | 34.9%, 0.732 (0.559 to 0.923) | 27.2%, 0.158 (0.113 to 0.224) | 17.4%, 0.040 (0.030 to 0.055) |
| XT40, fixed (freeze.json, set on November 2024) | 34.5%, 0.560 (0.428 to 0.688) | 25.5%, 0.153 (0.118 to 0.191) | 16.2%, 0.036 (0.028 to 0.043) |
| XT40, budget tracker | 34.7%, 0.745 (0.560 to 0.930) | 25.9%, 0.168 (0.118 to 0.239) | 17.0%, 0.042 (0.031 to 0.059) |

#### Nine districts: strictest thresholds, score only

Source: `research/model-integration/measure.md`, section "All nine districts (primary): 1980 collisions in range", part "Strictest thresholds, score only (alarms, not merged events; an alarm counts when it finds a reported crash within 800 m; interval of that share: Wilson, alarms taken as independent)".

| model, threshold | alarms in 14 days | alarms that found a crash | collisions found | false alarms per station per day |
|---|---|---|---|---|
| CUR, score at least 3.78 (its confirmed tier without the extra rules) | 344 | 102 (29.7%, 25.1 to 34.7) | 88 of 1980 (4.4%) | 0.0023 |
| XT, score at least 5.84 (about 5 events a day on November 2024) | 61 | 35 (57.4%, 44.9 to 69.0) | 35 of 1980 (1.8%) | 0.0001 |
| CUR at the threshold with as many alarms (4.49) | 61 | 28 (45.9%, 34.0 to 58.3) | 26 of 1980 (1.3%) | 0.0002 |
| XT, score at least 5.08 (about 20 events a day on November 2024) | 289 | 110 (38.1%, 32.7 to 43.8) | 82 of 1980 (4.1%) | 0.0015 |
| CUR at the threshold with as many alarms (3.89) | 289 | 93 (32.2%, 27.1 to 37.8) | 82 of 1980 (4.1%) | 0.0019 |
| XT40, score at least 5.38 (about 5 events a day on November 2024) | 54 | 29 (53.7%, 40.6 to 66.3) | 28 of 1980 (1.4%) | 0.0001 |
| CUR at the threshold with as many alarms (4.53) | 54 | 27 (50.0%, 37.1 to 62.9) | 25 of 1980 (1.3%) | 0.0002 |
| XT40, score at least 4.67 (about 20 events a day on November 2024) | 236 | 93 (39.4%, 33.4 to 45.8) | 73 of 1980 (3.7%) | 0.0011 |
| CUR at the threshold with as many alarms (3.97) | 236 | 83 (35.2%, 29.4 to 41.5) | 72 of 1980 (3.6%) | 0.0014 |

#### The default model at the thresholds it ships with

Source: `research/model-integration/handover.md`, the table under the line that starts "The new default at the thresholds it ships with".

| set | daily | weekly | monthly |
|---|---|---|---|
| six districts | 35.9% (32.5 to 39.4) at 0.726 false alarms per station per day | 28.5% (25.1 to 31.8) at 0.118 | 19.4% (16.5 to 22.5) at 0.029 |
| nine districts | 36.7% (34.4 to 39.0) at 1.053 | 30.2% (28.0 to 32.4) at 0.180 | 20.8% (18.8 to 22.7) at 0.043 |

These thresholds were placed without crash labels (same share of flagged steps on those days as the previous default's thresholds), but on the scores of the very days the table is read on. A clean test needs crash reports for days after 14 December; none was scored. Its strictest tier: 24 of 57 events had a recorded collision within 800 m on six districts (42%, interval 28 to 56%), 61 of 153 on nine (40%, 32 to 48%) (`research/model-integration/handover.md`, "The measurement").


## 12. Autoresearch loop on the dispatch log, sealed February 2024 (`research/autoresearch-loop`)

49 experiments in 4 batches on a rented GPU, each under a 6-minute budget, all scored by one fixed function, proposed by a bandit over idea families and by the owner's list. Data: XTraffic 2024 (CC BY-NC 4.0). Search slice 1-15 November 2024 (thresholds chosen there, so its numbers are optimistic), confirmation slice 16-30 November, February 2024 opened once after three models were frozen. M = mean of the shares found at the three levels; Meq = the same mean when the experiment may not exceed the false-alarm rates of the bar (the booster on 40 days). Checked by: the study's own scripts only; one seed everywhere; no audit.

#### Sealed month: February 2024 (opened once, after the freeze below)

Source: `research/autoresearch-loop/results.md`, section "Sealed month: February 2024 (opened once, after the freeze below)".

Freeze written 2026-12-31 03:32:50 (thresholds of each model from the search slice; `inbox/final.txt`).

| model | collisions in range | M | day / week / month (interval by day) | no skill a2 | skill | false alarms per sensor per day obtained | dM against the bar (interval) | P5 any / collision (events per day) | P20 any / collision (events per day) |
|---|---|---|---|---|---|---|---|---|---|
| e01_bar | 10161 | 22.14 | 31.40 (29.4-33.2) / 21.71 (20.1-23.2) / 13.31 (11.8-14.8) | 10.60 / 3.32 / 0.92 | 17.20 | 0.506 / 0.129 / 0.028 | - | 76.5 / 63.6 (4.5) | 68.1 / 55.0 (19.0) |
| e51_days203_big | 10161 | 23.77 | 33.39 (31.7-34.8) / 23.42 (21.9-24.8) / 14.51 (12.9-16.1) | 11.47 / 3.29 / 0.96 | 18.53 | 0.586 / 0.123 / 0.027 | +1.63 (+1.16 to +2.15) | 77.4 / 73.4 (4.3) | 69.5 / 55.9 (19.7) |
| e43_stack_203d | 10161 | 21.63 | 34.08 (31.9-35.9) / 18.94 (17.0-20.7) / 11.85 (10.4-13.3) | 15.32 / 2.94 / 0.85 | 15.25 | 0.902 / 0.140 / 0.036 | -0.52 (-0.87 to -0.18) | 69.0 / 60.9 (6.0) | 64.5 / 52.6 (20.5) |

`e01_bar` = booster on 40 days; `e51_days203_big` = booster on 203 days with 900 rounds and 127 leaves; `e43_stack_203d` = a booster stacked with the 13-station corridor network. The rule fixed in advance had named the stack the winner on confirmed M; on the sealed month it is below the bar.

#### Confirmation slice (16-30 Nov 2024, 4,844 collisions; thresholds frozen on the search slice; used once per batch)

Source: `research/autoresearch-loop/results.md`, section "Confirmation slice (16-30 Nov 2024, 4,844 collisions; thresholds frozen on the search slice; used once per batch)".

| batch file | experiment | M | day / week / month | dM against the bar (interval) | skill | P5 (events) | P20 (events) |
|---|---|---|---|---|---|---|---|
| batch_1.txt | e01_bar | 21.46 | 29.89 / 21.49 / 12.99 | - | 16.77 | 82.0 (61) | 76.3 (253) |
| batch_1.txt | e12_days203 | 22.38 | 31.73 / 22.19 / 13.21 | +0.92 (+0.32 to +1.54) | 17.01 | 87.7 (73) | 77.8 (248) |
| batch_3.txt | e01_bar | 21.46 | 29.89 / 21.49 / 12.99 | - | 16.77 | 82.0 (61) | 76.3 (253) |
| batch_3.txt | e51_days203_big | 22.74 | 31.96 / 22.30 / 13.96 | +1.28 (+0.66 to +1.94) | 17.93 | 88.1 (67) | 80.1 (246) |
| batch_3.txt | e54_days203_history | 22.25 | 31.83 / 21.88 / 13.03 | +0.79 (+0.26 to +1.29) | 17.04 | 87.3 (63) | 76.0 (250) |
| batch_4.txt | e01_bar | 21.46 | 29.89 / 21.49 / 12.99 | - | 16.77 | 82.0 (61) | 76.3 (253) |
| batch_4.txt | e42_cnn13_203d | 24.24 | 39.86 / 19.90 / 12.94 | +2.78 (+2.26 to +3.23) | 18.18 | 77.8 (63) | 74.6 (236) |
| batch_4.txt | e43_stack_203d | 24.99 | 39.62 / 21.86 / 13.48 | +3.53 (+2.85 to +4.14) | 18.38 | 80.0 (85) | 74.3 (288) |

#### Search slice, batch 4: the corridor network on 203 days (Meq = at the bar's false-alarm rates)

Source: `research/autoresearch-loop/results.md`, section "Batch 4", rows chosen by first column; the other rows are in the file.

| experiment | family | status | s | M | day / week / month | dM (interval) | a2 | skill | P5 / P20 any | P5 / P20 collision | Meq | PF2 | PF5 (events per day) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| e01_bar | control | ok | 30 | 25.01 | 34.75 / 25.02 / 15.25 | - | 7.17 | 17.84 | 81.3 / 71.7 | 73.3 / 57.3 | 25.01 | 77.4 | 71.0 (26.2) |
| e42_cnn13_203d | seed network | ok | 251 | 28.49 | 46.01 / 24.47 / 14.99 | +3.48 (+2.64 to +4.30) | 9.55 | 18.94 | 74.7 / 70.0 | 65.3 / 56.7 | 26.78 | 71.4 | 67.6 (27.8) |
| e43_stack_203d | seed network | ok | 202 | 28.30 | 44.19 / 25.21 / 15.50 | +3.29 (+2.59 to +4.00) | 10.04 | 18.26 | 82.7 / 67.0 | 68.0 / 55.3 | 26.26 | 71.0 | 69.8 (25.8) |
| e45_verifier_net203 | verifier | ok | 225 | 27.16 | 43.51 / 23.56 / 14.40 | +2.15 (+1.20 to +3.09) | 8.34 | 18.81 | 80.0 / 74.3 | 70.7 / 59.3 | 25.30 | 80.3 | 71.4 (25.7) |
| e43_stack_203d | network_alone | 27.01 | 42.77 / 23.90 / 14.36 | +2.00 | 80.0 / 67.3 | 25.52 | 64.8 |
| e43_stack_203d | booster_alone | 25.01 | 34.75 / 25.02 / 15.25 | +0.00 | 81.3 / 71.7 | 25.01 | 71.0 |
| e45_verifier_net203 | head_collision_window | 28.46 | 43.53 / 25.19 / 16.67 | +3.46 | 72.0 / 72.7 | 26.43 | 71.3 |
| e45_verifier_net203 | first_stage_plain | 28.27 | 46.27 / 23.77 / 14.76 | +3.26 | 80.0 / 66.0 | 26.63 | 66.5 |

#### Search slice, batch 3: more days, a larger booster, the network on 40 days

Source: `research/autoresearch-loop/results.md`, section "Batch 3", rows chosen by first column; the other rows are in the file.

| experiment | family | status | s | M | day / week / month | dM (interval) | a2 | skill | P5 / P20 any | P5 / P20 collision | Meq | PF2 | PF5 (events per day) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| e01_bar | control | ok | 29 | 25.01 | 34.75 / 25.02 / 15.25 | - | 7.17 | 17.84 | 81.3 / 71.7 | 73.3 / 57.3 | 25.01 | 77.4 | 71.0 (26.2) |
| e12_days203 | data size | ok | 81 | 25.66 | 35.43 / 25.98 / 15.56 | +0.65 (+0.01 to +1.25) | 7.38 | 18.28 | 78.7 / 73.0 | 72.0 / 59.7 | 25.24 | 78.7 | 71.1 (25.8) |
| e51_days203_big | data size | ok | 173 | 26.09 | 35.71 / 26.40 / 16.16 | +1.08 (+0.39 to +1.74) | 7.22 | 18.87 | 81.3 / 74.7 | 72.0 / 58.7 | 26.07 | 82.1 | 74.0 (24.6) |
| e44_verifier_booster | verifier | ok | 53 | 24.98 | 35.07 / 25.04 / 14.82 | -0.03 (-0.56 to +0.54) | 7.38 | 17.60 | 86.7 / 71.7 | 69.3 / 56.7 | 24.89 | 78.5 | 70.2 (26.1) |
| e35_hov_ramps | new measurement | ok | 35 | 24.77 | 34.29 / 24.79 / 15.25 | -0.23 (-0.76 to +0.28) | 7.62 | 17.15 | 78.7 / 70.3 | 62.7 / 56.3 | 24.90 | 74.3 | 67.3 (27.9) |
| e41_cnn13_40d | seed network | ok | 241 | 26.58 | 42.73 / 23.71 / 13.32 | +1.58 (+0.64 to +2.37) | 9.60 | 16.98 | 72.0 / 65.3 | 58.7 / 50.7 | 24.63 | 69.8 | 60.0 (33.3) |
| e44_verifier_booster | head_collision_window | 25.42 | 35.07 / 25.42 / 15.75 | +0.41 | 80.0 / 73.3 | 25.47 | 72.5 |
| e44_verifier_booster | first_stage_plain | 24.77 | 35.07 / 23.96 / 15.27 | -0.24 | 76.0 / 70.3 | 24.78 | 68.1 |

#### What did not move anything (M against the bar, noise floor 0.30; details in `journal.md`)

Source: `research/autoresearch-loop/results.md`, section "What did not move anything (M against the bar, noise floor 0.30; details in `journal.md`)".

- New measurements in the 5-minute base: HOV-lane and ramp detectors -0.23.
- Labels: impact-based -1.07; other incident types as positives -0.23; duration weights -0.54; footprint
  (queue upstream) -3.57; self-training -0.93; synthetic positives by physics injection -1.76, by conditional
  GAN -0.20.
- Representation: JEPA latent surprise +0.01 (alone M 4.35; the value-forecast control alone 16.45), frozen
  embedding -0.23, fine-tuning +0.1 over training from scratch; counterfactual forecast error -0.14;
  GANomaly-like score -0.25.
- Decision layers: fire / wait / dismiss by fitted Q iteration -3.1 against the same model with a threshold;
  per-state thresholds +0.21; verifier on the booster's candidates 0.0 on M.
- Sampling and loss: bandit sampler of negatives -0.37 (all 11 strata have negative reward); 4 x negatives +0.08.
- Inputs: longer history +0.28; location prior +0.02; vehicle conservation -0.71 (implementation suspect).
- Graph attention with cross-carriageway edges: 17.92 against 20.41 for the same network on the corridor.


### The 30-second per-lane check (`research/autoresearch-loop/ls30_*`)

Before the loop: does the raw 30-second per-lane feed of PeMS show collisions that 5-minute data hides? Districts 12 and 8, 15 and 12 midweek days of November 2026, crash reports as truth, placebo windows = the same stations and clock on other days. The rule fixed in advance asked for 8 points more collisions visible; it was not met.

#### District 12, 297 collisions: share visible when the threshold lets through 16% / 5% / 1% of placebo windows

Source: `research/autoresearch-loop/ls30_ceiling_d12.md`, the table under the line that starts "Share of collisions visible when the threshold".

| statistic | data | AUC | visible at 16% | at 5% | at 1% |
|---|---|---|---|---|---|
| A2_speed_fall | 5 min station | 0.692 | 41.1% (36-47) | 15.2% (12-21) | 4.0% (2-8) |
| B_occ_rise | 5 min station | 0.670 | 42.4% (36-47) | 16.5% (11-21) | 2.7% (1-5) |
| C_flow_short | 5 min station | 0.669 | 45.8% (39-51) | 20.2% (16-26) | 1.0% (0-3) |
| D_lane_spread5 | 5 min lanes | 0.582 | 26.9% (22-32) | 8.8% (6-13) | 1.7% (0-3) |
| E_lane_share5 | 5 min lanes | 0.643 | 34.3% (30-40) | 13.8% (9-19) | 2.0% (1-4) |
| F_blocked_lane30 | 30 s lanes | 0.598 | 30.3% (26-37) | 7.7% (5-10) | 1.7% (1-3) |
| G_stopped30 | 30 s lanes | 0.548 | 18.2% (14-23) | 11.1% (7-15) | 1.3% (0-4) |
| H_lane_spread30 | 30 s lanes | 0.596 | 30.0% (25-35) | 15.8% (12-21) | 3.4% (1-6) |
| I1_flow_drop30 | 30 s lanes | 0.642 | 38.7% (34-44) | 21.9% (18-26) | 10.4% (5-14) |
| I2_occ_jump30 | 30 s lanes | 0.657 | 38.4% (34-44) | 23.2% (18-28) | 5.1% (2-8) |
| J_lane_chi30 | 30 s lanes | 0.653 | 40.4% (36-47) | 13.5% (10-18) | 2.4% (1-5) |
| **combined: 5min_station** | logistic, out of fold | 0.710 | 47.1% (42-53) | 23.2% (18-28) | 8.8% (4-12) |
| **combined: 5min_lanes** | logistic, out of fold | 0.716 | 48.8% (43-54) | 26.6% (21-32) | 9.4% (6-14) |
| **combined: 30s** | logistic, out of fold | 0.694 | 43.4% (38-49) | 25.3% (20-30) | 11.1% (8-15) |
| **combined: all** | logistic, out of fold | 0.730 | 48.1% (43-54) | 32.3% (27-38) | 11.4% (7-18) |

Source: `research/autoresearch-loop/ls30_ceiling_d12.md`.

Paired difference, all statistics minus the 5-minute ones (station + lanes), points (95% interval):

- at 16% placebo: -0.7 (-4.4 to +4.0); against 5-minute station only: +1.0 (-3.4 to +5.4)
- at 5% placebo: +5.7 (+1.7 to +10.1); against 5-minute station only: +9.1 (+4.0 to +13.8)
- at 1% placebo: +2.0 (-1.3 to +7.7); against 5-minute station only: +2.7 (-1.0 to +8.8)

Source: `research/autoresearch-loop/ls30_ceiling_d08.md` (district 8, 245 collisions).

Paired difference, all statistics minus the 5-minute ones (station + lanes), points (95% interval):

- at 16% placebo: +4.5 (-0.8 to +7.8); against 5-minute station only: +4.9 (-1.2 to +8.2)
- at 5% placebo: +3.3 (-3.3 to +9.8); against 5-minute station only: +0.4 (-4.9 to +9.0)
- at 1% placebo: +3.7 (-2.0 to +9.4); against 5-minute station only: +2.4 (-2.9 to +9.0)


## 13. GPU round, third file: a changed corridor network, sealed May 2024 (`research/2024-dispatch-log/gpu-round/may-2024`)

Same data as study 6. A larger corridor network (13 stations x 120 minutes, about six training months, three seeds) and its stack with the frozen booster of study 6; May 2024 opened once. **The daily row compares unequal false-alarm rates (0.959 against 0.722 per sensor per day), so its +9.3 points must not be quoted alone.** No report by the study exists; the tables were printed from the stored JSON by `table.py` when this file was written. Checked by: nobody.

#### Three levels

Source: `research/2024-dispatch-log/gpu-round/may-2024/results.md`, section "Three levels".

| model | level | found % (interval by day) | false alarms per sensor per day | November: found %, false alarms | no skill % | minus booster, points (interval) |
|---|---|---|---|---|---|---|
| booster | day | 35.5 (33.8-37.0) | 0.722 | 32.7, 0.703 | 15.9 |  |
| booster | week | 26.2 (24.7-27.7) | 0.147 | 23.9, 0.140 | 4.8 |  |
| booster | month | 16.9 (15.5-18.1) | 0.032 | 14.8, 0.030 | 1.3 |  |
| network | day | 44.9 (42.8-46.7) | 0.959 | 42.2, 0.949 | 19.2 | +9.3 (+7.9 to +10.8) |
| network | week | 27.1 (25.8-28.5) | 0.146 | 24.0, 0.139 | 3.6 | +1.0 (-0.0 to +2.0) |
| network | month | 17.8 (16.6-19.3) | 0.032 | 15.4, 0.031 | 1.1 | +1.0 (+0.1 to +1.9) |
| stack | day | 42.9 (41.0-44.5) | 1.003 | 39.7, 0.966 | 21.0 | +7.4 (+6.2 to +8.4) |
| stack | week | 27.4 (26.1-28.8) | 0.141 | 24.6, 0.132 | 4.0 | +1.2 (+0.5 to +2.0) |
| stack | month | 18.3 (17.2-19.5) | 0.033 | 16.1, 0.031 | 1.2 | +1.5 (+0.9 to +2.1) |

#### Read this before quoting the daily row

Source: `research/2024-dispatch-log/gpu-round/may-2024/results.md`, section "Read this before quoting the daily row".

- **The daily row is not a like-for-like comparison.** The network found 44.9% against the booster's 35.5%, but
  it raised 0.959 false alarms per sensor per day against 0.722. Its November threshold already sat at 0.949
  against 0.703, so this was fixed before May was opened: the rule that picks the daily threshold let the network
  spend more of the daily allowance. The printed difference of +9.3 points is therefore partly bought with a
  third more false alarms.
- **At the weekly and monthly levels the rates are equal** (0.146 against 0.147, 0.032 against 0.032) and the
  network alone is ahead by 1.0 point at each (intervals -0.0 to +2.0 and +0.1 to +1.9); the stack by 1.2 and
  1.5 points (+0.5 to +2.0, +0.9 to +2.1).
- **No equal-rate number with an interval was computed for the daily level of this run.** The only thing stored
  is each model's curve of 24 points. Read off those curves at the booster's own rates (last block of
  `table.py`; a straight line between two stored points, no interval, not checked by anyone):

```
  day level, 0.722 per sensor per day: booster 35.0%, network 41.0%, stack 41.3%
  week level, 0.147 per sensor per day: booster 26.0%, network 27.2%, stack 27.4%
  month level, 0.032 per sensor per day: booster 16.8%, network 17.7%, stack 18.1%

```

- **The comparison that was made under an equal-rate rule is in `../../../autoresearch-loop/results.md`**: the same
  network design trained for 200 seconds on 203 days, scored on 1-15 November 2024 at the 40-day
  booster's own false-alarm rates, found 39.3 / 25.8 / 15.3% against 34.8 / 25.0 / 15.3% (+4.5 / +0.7 / 0.0
  points; +1.77 on the mean of the three). So the gain sits at the daily level.
- **The stack built on that network then failed on a sealed month** (February 2024, same file): 0.52 points
  below the 40-day booster on the mean of the three levels (interval -0.87 to -0.18), with 0.90 false alarms per
  sensor per day against 0.51. That stack is not the one scored here (shorter training, one seed, weight 0.5),
  but it is the only sealed test of this network family whose result was compared at the mean of the three
  levels, and it is the reason no corridor network is in the product.

#### Precision tiers on May (settings frozen on November)

Source: `research/2024-dispatch-log/gpu-round/may-2024/results.md`, section "Precision tiers on May (settings frozen on November)".

"reached on November: no" = the target was not reached there; the most precise setting seen was kept.
`any` = any logged incident, `collision` = a collision, within 3 km on the same route from 30 minutes before to
60 after the event.

| model | tier | reached on November (precision there) | May events (per day) | May precision % (interval) | chance % | logged collisions matched % |
|---|---|---|---|---|---|---|
| booster | any_90 | no (81.9) | 190 (6.1) | 80.0 (75.1-85.1) | 16.4 | 1.60 |
| booster | any_80 | yes (81.2) | 258 (8.3) | 78.3 (74.5-81.9) | 17.3 | 2.00 |
| booster | collision_90 | no (74.4) | 190 (6.1) | 73.2 (67.7-78.5) | 8.8 | 1.60 |
| network | any_90 | no (80.8) | 207 (6.7) | 76.8 (70.3-83.1) | 19.6 | 1.69 |
| network | any_80 | yes (80.8) | 207 (6.7) | 76.8 (70.3-83.1) | 19.6 | 1.69 |
| network | collision_90 | no (69.9) | 207 (6.7) | 67.1 (60.9-73.7) | 10.9 | 1.69 |
| stack | any_90 | no (83.7) | 239 (7.7) | 82.4 (77.7-87.2) | 18.8 | 1.98 |
| stack | any_80 | yes (83.7) | 239 (7.7) | 82.4 (77.7-87.2) | 18.8 | 1.98 |
| stack | collision_90 | no (73.6) | 128 (4.1) | 78.9 (73.7-84.0) | 10.1 | 1.13 |

90% was not reached on November by any model and was not measured on May by any model: the most precise tier is
the stack's 82.4% (interval 77.7 to 87.2) at 7.7 events per day, matching 1.98% of the logged collisions.


## 14. Second-stage verifier for precision, sealed August 2024 (`research/precision-verifier`)

A second model looks only at the steps the first model already scores high ("candidate steps") and decides whether to fire. Data: XTraffic 2024 (CC BY-NC 4.0), 8 districts; trained on 22 September-31 October and July 2024, thresholds set on November 2024, August 2024 opened once. Truth: the highway patrol dispatch log. (a) = any logged incident on the route within 3 km from 30 minutes before to 60 after the event; (b) = a collision, same window; (c) = a collision within 800 m, event from 5 minutes before to 30 after its log; (d) = an incident up to 10 km downstream of the head of the queue, 120 minutes before to 60 after. "Coverable" = a measuring sensor of the route within 3 km. Chance = the same events against the log moved by whole weeks. **90% is not established: the strictest setting did not reach 90% on November (84.7%) and then measured 90.3% (84.4 to 95.6) on August.** Checked by: the study's own scripts only; one sealed month; no audit.

#### August, sealed: targets under (a), verifier head (a)

Source: `research/precision-verifier/results.md`, section "August, sealed: targets under (a), verifier head (a)".

| target (set on November) | reached on November | November: (a) / (b) / (a or d); events | events per day, 8 districts | (a) any incident | chance (a) | (b) collision | chance (b) | (c) strict | (d) queue | (a) or (d) | chance (a or d) | collisions found: coverable / all logged | traffic-affecting found (coverable) | any incident found (coverable) | delay to the collision log, min (quartiles) | fired before the collision was logged | (a)-true events already in the log when fired |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 90% under (a) | **no** (highest kept) | 84.7% / 73.4% / 88.7%; 4.1 per day | 4.6 [3.7-5.5] | 90.3% [84.4-95.6] | 23.8% | 79.2% [72.7-85.4] | 13.9% | 41.0% [34.4-47.9] | 77.8% [72.5-83.1] | 93.1% [88.3-97.1] | 46.2% | 1.90% [1.55-2.24] / 1.44% | 1.46% [1.18-1.74] | 0.88% [0.70-1.07] | 8 / 12 / 17 | 12.3% | 94.6% |
| 80% under (a) | yes | 80.2% / 64.3% / 86.8%; 15.7 per day | 18.3 [15.6-20.8] | 79.5% [75.8-82.7] | 20.9% | 65.1% [61.2-68.9] | 10.3% | 30.2% [26.8-34.1] | 73.0% [69.5-76.3] | 87.3% [83.7-90.4] | 40.9% | 5.62% [4.89-6.28] / 4.26% | 4.41% [3.80-4.94] | 2.77% [2.37-3.11] | 6 / 11 / 16 | 13.3% | 92.5% |
| 70% under (a) | yes | 71.0% / 53.1% / 80.6%; 43.0 per day | 48.9 [44.1-53.1] | 73.1% [70.6-75.3] | 20.4% | 51.2% [48.9-53.4] | 9.8% | 20.0% [17.7-22.5] | 66.5% [64.0-69.2] | 82.0% [79.6-84.1] | 39.6% | 11.03% [10.16-11.84] / 8.37% | 9.06% [8.34-9.70] | 6.16% [5.67-6.58] | 4 / 9 / 15 | 14.7% | 88.6% |
| 50% under (a) | yes | 50.7% / 32.1% / 66.2%; 186.4 per day | 188.8 [174.2-201.1] | 52.6% [50.9-54.1] | 19.1% | 31.1% [29.8-32.4] | 8.5% | 9.0% [8.2-9.9] | 52.6% [51.1-54.1] | 67.7% [66.4-68.9] | 37.2% | 21.42% [19.95-22.67] / 16.25% | 18.86% [17.61-19.91] | 14.33% [13.48-15.05] | 0 / 7 / 14 | 24.4% | 78.9% |

#### August, sealed: targets under (b), verifier head (b)

Source: `research/precision-verifier/results.md`, section "August, sealed: targets under (b), verifier head (b)".

| target (set on November) | reached on November | November: (a) / (b) / (a or d); events | events per day, 8 districts | (a) any incident | chance (a) | (b) collision | chance (b) | (c) strict | (d) queue | (a) or (d) | chance (a or d) | collisions found: coverable / all logged | traffic-affecting found (coverable) | any incident found (coverable) | delay to the collision log, min (quartiles) | fired before the collision was logged | (a)-true events already in the log when fired |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 90% under (b) | **no** (highest kept) | 91.4% / 85.7% / 92.9%; 2.3 per day | 2.7 [2.1-3.3] | 88.1% [81.0-93.8] | 22.8% | 84.5% [77.4-90.5] | 13.7% | 47.6% [38.9-57.6] | 78.6% [71.2-85.9] | 91.7% [85.9-96.7] | 42.1% | 1.10% [0.82-1.38] / 0.84% | 0.81% [0.60-1.01] | 0.47% [0.35-0.59] | 11 / 15 / 19 | 8.5% | 97.3% |
| 80% under (b) | yes | 85.7% / 81.0% / 86.5%; 4.2 per day | 5.2 [4.2-6.3] | 88.3% [83.7-92.4] | 20.5% | 79.6% [73.2-85.3] | 11.0% | 38.9% [33.3-44.4] | 77.2% [71.8-82.7] | 93.2% [89.5-96.3] | 39.5% | 1.99% [1.60-2.40] / 1.51% | 1.51% [1.20-1.82] | 0.91% [0.72-1.12] | 9 / 13 / 18 | 7.0% | 93.0% |
| 70% under (b) | yes | 81.8% / 71.1% / 87.0%; 10.3 per day | 12.6 [10.5-14.8] | 85.4% [82.3-88.5] | 20.8% | 74.4% [70.7-78.4] | 11.1% | 35.5% [31.5-40.1] | 76.5% [73.0-80.1] | 90.0% [87.2-92.8] | 39.1% | 4.55% [3.86-5.19] / 3.45% | 3.50% [2.96-4.00] | 2.11% [1.77-2.44] | 8 / 13 / 16 | 9.6% | 94.0% |
| 50% under (b) | yes | 65.5% / 50.2% / 76.9%; 63.7 per day | 67.4 [61.1-73.0] | 68.2% [66.1-70.2] | 19.1% | 49.8% [47.6-51.5] | 8.9% | 17.8% [16.7-19.0] | 61.3% [59.2-63.3] | 78.2% [76.1-80.2] | 36.8% | 13.97% [12.82-15.03] / 10.60% | 11.38% [10.44-12.20] | 7.53% [6.90-8.08] | 3 / 9 / 15 | 16.3% | 85.7% |

#### The first stage alone at its own November thresholds (the bar the verifier is compared with)

Source: `research/precision-verifier/results.md`, section "August, sealed: the first stage alone at its own November thresholds (the bar)", rows chosen by first column; the other rows are in the file.

| target (set on November) | reached on November | November: (a) / (b) / (a or d); events | events per day, 8 districts | (a) any incident | chance (a) | (b) collision | chance (b) | (c) strict | (d) queue | (a) or (d) | chance (a or d) | collisions found: coverable / all logged | traffic-affecting found (coverable) | any incident found (coverable) | delay to the collision log, min (quartiles) | fired before the collision was logged | (a)-true events already in the log when fired |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 90% under (a) | **no** (highest kept) | 86.4% / 81.8% / 88.6%; 2.9 per day | 3.7 [3.0-4.5] | 75.0% [67.7-82.9] | 18.2% | 69.8% [61.7-79.3] | 10.1% | 42.2% [34.1-50.8] | 69.0% [62.0-75.5] | 84.5% [78.2-90.6] | 34.9% | 1.20% [0.95-1.47] / 0.91% | 0.88% [0.71-1.07] | 0.50% [0.40-0.60] | 12 / 15 / 18 | 9.9% | 95.4% |
| 80% under (a) | yes | 80.1% / 67.5% / 84.4%; 7.7 per day | 8.8 [7.7-9.9] | 76.6% [70.7-82.6] | 17.3% | 65.6% [59.7-72.3] | 8.4% | 38.1% [33.6-43.0] | 72.2% [67.0-77.2] | 86.4% [81.4-91.0] | 36.6% | 2.64% [2.28-3.04] / 2.00% | 2.00% [1.73-2.29] | 1.22% [1.07-1.38] | 9 / 14 / 18 | 10.1% | 90.9% |
| 70% under (a) | yes | 70.1% / 56.2% / 78.5%; 31.2 per day | 35.7 [32.6-38.6] | 67.5% [63.8-70.5] | 17.5% | 51.4% [48.5-54.2] | 7.7% | 26.7% [24.5-29.0] | 64.3% [61.3-67.2] | 76.9% [73.7-80.0] | 36.5% | 8.11% [7.38-8.81] / 6.15% | 6.46% [5.87-7.01] | 4.21% [3.85-4.56] | 5 / 10 / 17 | 13.9% | 90.1% |
| 50% under (a) | yes | 52.0% / 34.7% / 66.9%; 143.6 per day | 154.4 [141.8-165.3] | 50.8% [48.7-52.8] | 17.1% | 32.4% [30.6-34.0] | 7.6% | 12.6% [11.8-13.3] | 52.7% [51.2-54.1] | 66.3% [64.5-68.1] | 34.6% | 18.87% [17.65-19.86] / 14.31% | 16.05% [14.97-16.96] | 11.50% [10.84-12.04] | 1 / 8 / 15 | 21.4% | 80.4% |
| 90% under (b) | **no** (highest kept) | 86.2% / 83.8% / 88.8%; 2.7 per day | 3.3 [2.5-4.1] | 74.8% [67.4-82.3] | 18.8% | 69.9% [61.9-78.7] | 10.2% | 44.7% [35.9-53.8] | 71.8% [65.2-78.6] | 86.4% [79.8-92.6] | 35.4% | 1.08% [0.81-1.35] / 0.82% | 0.77% [0.59-0.96] | 0.44% [0.34-0.53] | 12 / 15 / 18 | 11.1% | 94.8% |
| 80% under (b) | yes | 86.4% / 81.8% / 88.6%; 2.9 per day | 3.7 [3.0-4.5] | 75.0% [67.7-82.9] | 18.2% | 69.8% [61.7-79.3] | 10.1% | 42.2% [34.1-50.8] | 69.0% [62.0-75.5] | 84.5% [78.2-90.6] | 34.9% | 1.20% [0.95-1.47] / 0.91% | 0.88% [0.71-1.07] | 0.50% [0.40-0.60] | 12 / 15 / 18 | 9.9% | 95.4% |
| 70% under (b) | yes | 83.5% / 70.9% / 88.0%; 5.3 per day | 6.0 [5.2-6.8] | 76.8% [70.3-83.5] | 17.0% | 68.1% [61.3-75.5] | 8.7% | 39.5% [34.2-44.9] | 71.4% [66.2-76.6] | 87.0% [81.7-92.2] | 35.8% | 1.85% [1.56-2.15] / 1.40% | 1.41% [1.18-1.63] | 0.82% [0.69-0.94] | 11 / 15 / 18 | 8.7% | 93.0% |
| 50% under (b) | yes | 66.3% / 51.1% / 76.1%; 44.5 per day | 50.8 [46.4-55.2] | 64.4% [61.4-67.1] | 17.7% | 46.9% [44.1-49.4] | 8.0% | 23.8% [21.8-25.8] | 61.6% [58.9-64.1] | 74.7% [71.9-77.1] | 36.2% | 10.26% [9.25-11.16] / 7.78% | 8.32% [7.54-9.02] | 5.47% [5.01-5.90] | 4 / 10 / 16 | 14.2% | 88.0% |

#### Precision at fixed found shares of coverable collisions (1% / 2% / 5% / 10%)

Source: `research/precision-verifier/results.md`, section "Precision at fixed found shares of coverable collisions (1% / 2% / 5% / 10%)".

| | (a) | (b) | (a) or (d) |
|---|---|---|---|
| November, first stage | 86.3% / 80.2% / 71.1% / 62.6% | 81.7% / 67.7% / 59.9% / 46.3% | 88.6% / 84.7% / 80.2% / 73.9% |
| November, verifier head (a) (frozen) | 83.6% / 82.9% / 77.7% / 68.6% | 71.4% / 72.0% / 61.2% / 50.4% | 88.2% / 87.0% / 83.9% / 79.0% |
| November, verifier head (b) (frozen) | 89.3% / 81.7% / 76.6% / 67.5% | 84.1% / 76.0% / 64.8% / 52.7% | 92.3% / 86.2% / 84.0% / 78.3% |
| November, verifier head (a or d) (frozen) | 62.6% / 64.3% / 59.7% / 53.0% | 53.5% / 54.6% / 47.9% / 38.3% | 87.0% / 89.9% / 85.6% / 77.1% |
| August, first stage | 78.0% / 77.6% / 68.8% / 64.6% | 73.6% / 67.4% / 54.9% / 47.1% | 86.8% / 86.9% / 78.6% / 74.8% |
| August, verifier head (a) | 91.6% / 90.7% / 80.9% / 73.7% | 84.7% / 79.6% / 66.2% / 52.6% | 94.4% / 93.8% / 87.8% / 83.0% |
| August, verifier head (b) | 86.9% / 88.3% / 84.6% / 74.9% | 83.3% / 79.7% / 74.1% / 58.7% | 90.8% / 93.2% / 89.5% / 83.2% |
| August, verifier head (a or d) | 63.6% / 64.6% / 67.6% / 59.7% | 54.8% / 52.3% / 51.1% / 42.8% | 94.6% / 91.8% / 91.2% / 84.1% |

August, verifier minus first stage at 5% found (points, paired day-bootstrap): head (a) under (a) +12.2 [+7.8, +16.2]; head (b) under (b) +19.2 [+12.6, +23.1]; head (a or d) under (a or d) +12.6 [+8.5, +15.1]. At 2% found: +13.1 [+7.7, +19.9]; +12.3 [+5.7, +19.6]; +4.9 [+0.9, +9.5].

#### What each technique added (November, precision at 5% of coverable collisions found, points)

Source: `research/precision-verifier/results.md`, section "What each technique added (November, precision at 5% of coverable collisions found, points)".

| technique | compared with | (a) | (b) | kept |
|---|---|---|---|---|
| second-stage verifier, all inputs, 40 training days | first stage | +5.0 [+1.1, +9.3] | +4.3 [-0.9, +8.7] (head b) | yes |
| second-stage verifier without clock and place inputs, 40 days | first stage | +1.9 [-2.1, +5.9] | +1.3 [-3.5, +5.7] (head b) | second line |
| July added to the training rows (71 days instead of 40) | the same verifier on 40 days | +1.6 [-1.3, +4.4] | +0.6 [-3.1, +4.4] (head b) | yes (rule of addition 2) |
| **frozen verifier** (main variant, 71 days) | first stage | +6.6 [+2.9, +10.6] | +5.0 [-0.8, +10.2] (head b) | yes |
| hard-negative mining, round 1 (the highest-scored negatives added, 113,706 in all) | round 0 (a random tenth of the negatives) | -30.5 [-34.6, -26.6] | -27.5 [-31.8, -22.6] | no (rounds stopped) |
| round 0 of the mining (a random tenth of the negatives) | all negatives at once | -0.6 [-3.7, +2.5] | +0.2 [-3.4, +3.9] | no: all negatives kept |
| synthetic incidents (best of 3 variants: synthetic positives, weight 0.3) | verifier on real steps only | -0.1 [-2.3, +2.6] | +0.6 [-1.7, +3.4] | no |
| stopping policy (fitted Q iteration) | best simple rule (k = 2) on the same episodes | -0.7 [-2.7, +1.4] | -3.2 [-5.6, -0.7] | no |
| 2 steps in a row | 1 step, same episodes | +0.2 [-1.9, +2.2] | | no |
| 3 steps in a row | 1 step, same episodes | -2.4 [-4.9, -0.0] | | no |

Mining rounds (November): round 0 (56,853 negatives) (a) at 5% found 75.5%; round 1 (113,706 negatives) (a) at 5% found 45.0%; all 568,536 negatives at once 76.1%. Details: `verifier.md`.

Synthetic incidents: generator version 1: a classifier tells synthetic from real positive steps with AUC 0.999; generator version 2: a classifier tells synthetic from real positive steps with AUC 0.986. 902 of 8,000 drawn sites gave a positive candidate step. Details: `synth.md`.

Choice of the main variant (November, skill (a) = (precision - chance) / (1 - chance) at 5% found): all inputs 71.6%, without clock and place inputs 69.4%, first stage 64.6%. Main: **all sensor inputs**.

Learning curve (November, precision (a) at 5% found, verifier fitted on a part of the 40 days): all 40 days 76.1%; first 20 days 72.6%; last 20 days 76.0%; every other day (20 days) 73.2%. Half the days cost about 2 points, so July was added.


## 15. Where the detector works and where it does not (`research/where-it-works`)

22 hypotheses written before the numbers, read on two bases: the 2026 round-two model on crash reports (discovery 22-30 November 2026, confirmation 1-14 December 2026, 1,980 collisions in range) and the 2024 model on the dispatch log (discovery November 2024, confirmation December 2024, 9,774). No model was changed. **The confirmation periods had been opened before by the studies above; this is confirmation on an already-opened period, not a blind test.** "Found" is at the weekly level unless said. Checked by: the study's own scripts only.

#### The three answers

Source: `research/where-it-works/results.md`, section "The three answers".

**1. Where and when it is strong.** There is no domain in which it reaches a high found share together with
high precision. What moves the found share (confirmation, weekly level):

| factor | weak end | strong end |
|---|---|---|
| traffic in the 30 min before (2024 / 2026) | sparse 5% / 14%; free 13% / 21% | dense flowing 28% / 37%; already congested 35% / 34% (no skill there 7%) |
| severity | no injury 17% (2024), 23% (2026); hit and run 12% / 18% | ambulance en route 34% (2024); injured 41%, tow away 44%, both 49% (2026) |
| distance to the nearest measuring station | 600-800 m: 11% / 20%; 0.8-1.5 km 15%, 1.5-3 km 10% (2026) | 0-400 m: 24% / 31%; slope -1.7 pts per 100 m (2024) |
| measuring stations within 800 m | one: 13% / 24% | two or more: 27% / 35% |
| clock | 00-05 h 7% / 20%; 19-24 h 12% / 22% | rush hour 28% / 34% |
| collision type (2026) | sideswipe 20%, hit object 27% | rear end 36% |
| visible change at the sensor (2024) | none (46% of collisions): 4% found | visible (54%): 39% found |

Best frozen domains on confirmation: **wide road, flowing traffic, two sensors near** (2026: 19% of collisions)
finds **49%** (43-55) at 0.95 false alarms per station-day and 37% (32-43) at 0.25; the rest finds 32% and 27%
(at 0.72 and 0.14 false alarms per station-day, the frozen thresholds).
**Tow-away collisions on roads of 4+ lanes in non-sparse traffic** (16% of collisions; known only afterwards)
are found **54%** (47-62) against 25% for the others. **Do not trust**: light traffic on roads of 3 lanes or
fewer (2026: 16% of collisions, 11% found) and light traffic at night (2024: 18% of collisions, 8% found).
Precision stays low everywhere: at the weekly level 5-10% of alarm events match a recorded collision inside or
outside the domains; the most it reaches is about 45% (38-53) for the 6 strongest events a day (2% of the
collisions, 2026) and 31% for the 45 strongest a day (2024).

**2. What explains misses and false alarms.** Misses: 57% (2024) to 67% (2026) of the missed collisions show no
visible change at the sensor at all; a collision that does change traffic is found 39-50% of the time.
False alarms: recurring bottleneck hours are 5% of station time and give 26% (2026) to 40% (2024) of them (rate
x7 to x13); the worst 5% of stations of one period give 18% (2026) to 27% (2024) of the next period's; partly
observed sensors x1.65; district rates differ x13 and keep their order (rank correlation 0.92). Holidays have a
third of the false alarms of an ordinary weekday, the opposite of what I predicted. Rain, planned works, the
side of the sensor and spillback from downstream are not established.

**3. What an alarm predicts beyond its collision (2024, complete log).** In the 30-60 minutes after a
weekly-level alarm, 3.5 collisions per 100 alarms are logged 0.5-5 miles upstream against 2.2 at the same place
and clock in other weeks (x1.58, 1.34-1.82), also when the alarm itself matched no collision (x1.54). Of the
alarms with nothing logged within 3 km in the 90 minutes before (56% of alarms), 19.4% are followed by a logged
incident within an hour against 13.3% by chance (x1.46); the median lead is 24 minutes. The score does not rank
the logged duration (rank correlation 0.06) but it ranks the queue that follows (0.60) and the severity mix:
from under the weekly threshold to the top band the share with an ambulance en route goes from 16% to 33%
(2024) and the share with injuries from 30% to 59% (2026).

Note of 1 January 2027: the 24 minutes are the time from the alarm to the entry, not a lead over the first call; see section 18.

**Fixes.** None of the gates or exclusions beats simply moving the single threshold: each lowers false alarms
but loses more collisions than the unchanged detector loses at the same false-alarm rate. Tables below.

#### Fixes, base 2026, confirmation (weekly level)

Source: `research/where-it-works/results.md`, section "Fixes, base 2026, confirmation (weekly level)".

"Frozen curve at the same rate" = what the unchanged detector finds when its single threshold is moved to give the same false-alarm rate (read from its confirmation curve). A fix is worth having only if it finds more than that.

| fix (defined on discovery) | found (interval) | change, pts (interval) | false alarms per station-day (change) | frozen curve at the same rate | fix minus curve, pts | event precision, events per day | severe found |
|---|---|---|---|---|---|---|---|
| frozen detector, weekly level | 29.3% (27.7% to 31.1%) | +0.0 (+0.0 to +0.0) | 0.189 (+0%) | 29.2% | +0.2 | 6.0%, 645 | 41.1% |
| drop the worst 5% stations | 26.2% (24.4% to 28.0%) | -3.2 (-4.2 to -2.3) | 0.155 (-18%) | 28.0% | -1.8 | 6.2%, 560 | 37.2% |
| worst 5% stations at the monthly threshold | 28.6% (26.7% to 30.5%) | -0.8 (-1.4 to -0.1) | 0.163 (-14%) | 28.3% | +0.3 | 6.6%, 575 | 40.7% |
| gate: no alarm in a recurring bottleneck hour | 22.9% (21.5% to 24.5%) | -6.4 (-7.6 to -5.2) | 0.141 (-26%) | 27.4% | -4.5 | 5.9%, 509 | 32.3% |
| gate: no alarm when already congested before | 20.1% (18.2% to 21.9%) | -9.3 (-10.7 to -7.5) | 0.126 (-33%) | 26.7% | -6.7 | 5.7%, 455 | 28.7% |
| gate: no alarm when congested before in a bottleneck hour | 24.8% (23.2% to 26.3%) | -4.5 (-5.7 to -3.4) | 0.155 (-18%) | 28.0% | -3.2 | 5.9%, 551 | 35.6% |
| show only alarms inside the traffic domain X2 (frozen weekly threshold) | 14.3% (12.2% to 16.5%) | -15.1 (-16.9 to -12.8) | 0.096 (-49%) | 25.0% | -10.7 | 5.3%, 351 | 20.6% |
| only inside X2, at its own weekly threshold | 14.0% (11.9% to 16.2%) | -15.4 (-17.1 to -13.3) | 0.088 (-53%) | 24.4% | -10.4 | 5.7%, 322 | 20.1% |
| two tiers: X2 at its own weekly threshold, elsewhere the monthly threshold | 23.2% (21.3% to 25.1%) | -6.1 (-7.4 to -4.8) | 0.108 (-43%) | 25.7% | -2.5 | 7.9%, 384 | 35.0% |
| require a neighbour over the threshold within 15 min | 22.7% (21.1% to 24.5%) | -6.7 (-8.1 to -5.6) | 0.122 (-36%) | 26.5% | -3.8 | 10.0%, 299 | 32.1% |
| neighbour rule and drop the worst 5% stations | 20.2% (18.5% to 22.0%) | -9.1 (-10.5 to -8.0) | 0.101 (-46%) | 25.3% | -5.1 | 9.7%, 275 | 29.3% |
| thresholds per district (1 per station-week in each, set on discovery) | 29.2% (27.3% to 31.2%) | -0.1 (-0.9 to +0.6) | 0.231 (+22%) | 30.7% | -1.5 | 5.2%, 750 | 41.2% |

#### Score as a severity rank, base 2026, confirmation: collisions in range by the highest score in their window

Source: `research/where-it-works/results.md`, section "Score as a severity rank, base 2026, confirmation: collisions in range by the highest score in their window".

| score band | collisions | injured or killed | tow away | minutes slow at the nearest station in the next 90 |
|---|---|---|---|---|
| under the weekly threshold | 1351 | 29.9% | 24.4% | 16 |
| weekly to monthly | 234 | 41.9% | 37.2% | 38 |
| monthly to monthly + 1 | 164 | 54.9% | 47.6% | 46 |
| above monthly + 1 | 231 | 58.9% | 52.8% | 47 |

#### Refuted, undecided, and things that did not work

Source: `research/where-it-works/results.md`, section "Refuted, undecided, and things that did not work".

- **Refuted**: H12 as predicted (holidays have x0.34 the false alarms, not more); H16 as predicted (score against
  logged duration, rank correlation 0.06; it does rank the later queue and the severity mix).
- **Undecided after correction**: H4 lanes (+8.4 pts, raw p 0.026, Holm 0.13; the 2024 width proxy gives +7.3
  pts as a secondary read); H6 rain on false alarms (x0.90 in 2024, x2.8 with a wide interval in 2026); H8 the
  notification time is not a better clock (-0.7 pts, interval -1.4 to +0.1; it is a median 4 minutes later than
  the recorded time and the spread of alarm delays is the same, interquartile range 15 min for both); H11
  planned works (x1.72, raw p 0.012, Holm 0.07; live day with the closure list: x1.0 on 9 to 38 alarms); H17
  the side of the sensor (+0.4 pts; what matters is having sensors on both sides, +13 pts); H22 spillback
  (+3.5 pts in 2026, Holm 0.28; +3.4 pts in 2024 as a secondary read).
- **Smaller than predicted**: H1 (dense flowing against all other states +8.2 pts, not +10, because already
  congested traffic is found as often: the secondary prediction "dense above congested" fails in 2024, -6.5
  pts); H9 (worst 5% of stations: 18% of the next period's false alarms in 2026, not 25%); H13 (x1.65, not x2);
  H15 (x1.46, not x1.5); H18 (57% of misses invisible, not 60%).
- **No fix beats the threshold.** Per-district thresholds, the bottleneck-hour gate, the congested-state gate,
  showing only the strong domain, dropping the worst stations and requiring a neighbour all find fewer
  collisions than the unchanged detector does when its threshold is moved to the same false-alarm rate (2026:
  -1.5 to -10.7 pts). The only neutral one is to put the worst 5% of stations on the monthly threshold: 14%
  (2026) to 21% (2024) fewer false alarms for -0.8 to -1.1 pts, as good as the threshold move (+0.3 / +0.4
  pts). The neighbour rule raises event precision (6.0% to 10.0% in 2026, 8.8% to 14.4% in 2024). In 2026 the
  plain score reaches the same precision at the same number of events (10.1% at 318 events a day, finding 24.4%
  against 22.7% with the rule); in 2024 the rule is somewhat better than the plain score (14.4% at 318 events a
  day finding 19.5%, against 14.5% at 269 a day finding 16.6%).
- **The strong traffic domain does not raise precision**: inside it the events match a collision as rarely as
  outside (5-6% weekly, 13% monthly in 2026).


## 16. Camera model trained on roadside stills (`research/camera-model`)

Stills of 335 Caltrans roadside cameras collected on 29 and 30 December 2026, labelled by the loop sensors within 1 km ("congested" or "free") and by the highway patrol log. Stage A: one still, congested or free. Stage B ("confirmer"): stills before and after, logged collision or calm moment. Stage C: does a sensor alarm that the camera confirms reach high precision? Frozen image models (DINOv2, ResNet18) with small trained heads, on a CPU. Split: later hours of the same day, and cameras never used in training ("held-out"). AUC = the chance that the model ranks a random positive above a random negative; 0.5 is a coin. **One day, daylight only, no still is published. The camera does not confirm collisions.** Checked by: the study's own scripts only.

#### Short answers

Source: `research/camera-model/results.md`, section "Short answers".

- **Stage A, can one still tell congested from free?** Held-out cameras, later hours: AUC **0.72** (95% 0.40-0.99) on 717 stills of 44 cameras, 65 congested stills on 5 cameras. Seen cameras, later hours: AUC 0.96 (0.94-0.98). No-skill on the headline cell: shuffled labels 0.39, time of day 0.54, camera or route share 0.72, image statistics 0.71.
- **Stage B, can stills before and after tell a logged collision from a calm moment?**
  - **held-out cameras, collector sequences (headline)**: 26 test collisions against 32 twins: AUC 0.72 (95% 0.58-0.84); time of day only 0.58, 'congested' alone 0.71, shuffled 0.50. **Fewer than 30 test collisions: not settled by the plan's rule.**
  - **seen cameras, collector sequences**: 59 test collisions against 76 twins: AUC 0.62 (95% 0.50-0.73); time of day only 0.69, 'congested' alone 0.74, shuffled 0.58. Count rule met (30 or more).
  - **held-out cameras, monitor sequences**: 7 test collisions against 260 twins: AUC 0.62 (95% 0.41-0.80); time of day only 0.37, 'congested' alone 0.56, shuffled 0.35. **Fewer than 30 test collisions: not settled by the plan's rule.**
  - **seen cameras, monitor sequences**: 26 test collisions against 635 twins: AUC 0.70 (95% 0.55-0.83); time of day only 0.48, 'congested' alone 0.74, shuffled 0.52. **Fewer than 30 test collisions: not settled by the plan's rule.**
- **Stage C, does 'alarm AND camera confirms' reach 90%?** **Not reached.** Sensor alarm events of the test span with a scored camera: 61; logged collision for 30%, any incident for 38%. No pre-fixed camera threshold gave 90% on 20 or more kept events; the table below shows every threshold.

#### Stage C, test span, alarms of the live product: every camera threshold

Source: `research/camera-model/results.md`, the table under the line that starts "**test | all cameras**".

| camera rule | events kept | with a logged collision | precision, collision (95%) | with any incident | precision, any incident (95%) |
|---|---|---|---|---|---|
| alarm alone (camera in reach, scored) | 61 | 18 | 30% (20%-42%) | 23 | 38% (27%-50%) |
| confirmer score in the top 50% of calm twins | 54 | 14 | 26% (16%-39%) | 19 | 35% (24%-49%) |
| confirmer score in the top 20% of calm twins | 31 | 12 | 39% (24%-56%) | 14 | 45% (29%-62%) |
| confirmer score in the top 10% of calm twins | 20 | 9 | 45% (26%-66%) | 10 | 50% (30%-70%) |
| confirmer score in the top 5% of calm twins | 8 | 4 | 50% (22%-78%) | 4 | 50% (22%-78%) |
| confirmer score in the top 2% of calm twins | 5 | 3 | 60% (23%-88%) | 3 | 60% (23%-88%) |
| stage A congested, highest still above recall50 | 39 | 13 | 33% (21%-49%) | 15 | 38% (25%-54%) |
| stage A congested, highest still above recall80 | 51 | 17 | 33% (22%-47%) | 22 | 43% (31%-57%) |

#### Reading of the numbers, in plain words

Source: `research/camera-model/results.md`, section "Reading of the numbers, in plain words".

- **Stage A works on cameras it has seen and is unproven on new ones.** Later hours, seen cameras: AUC 0.96, well above the camera's own usual share (0.92), time of day (0.53) and image statistics (0.66). Held-out cameras: 0.72 with an interval from 0.40 to 0.99, because only 5 of the 44 held-out cameras had any congestion in the 95 minutes of test; image statistics (0.71) and the route's share (0.72) do as well there. On held-out cameras in the training span (17 with congestion) it was 0.73 (0.60 to 0.86).
- **The confirmer does not confirm collisions; it sees traffic.** Its AUC against calm twins (0.72 held-out, 0.62 and 0.70 seen) is matched or beaten by stage A's "congested" score alone (0.71, 0.74, 0.74), and against congestion without an incident it is at 0.41, chance or worse. The headline cell has 26 collisions, under the 30 of the count rule.
- **Stage C: the camera lifts precision a little and far from 90%.** 61 alarm events with a camera: 30% had a logged collision. The strictest thresholds reach 45% on 20 events and 60% on 5; all intervals overlap the 30%.
- **Reverse use**: a seen camera beats the estimated station (0.97 against 0.89); a new camera does not (0.72 against 0.89).
- **Usable view**: the head's score did not rank held-out cameras (rank correlation 0.05, interval -0.29 to 0.38). By the head, 16 of 44 held-out and 75 of 151 training cameras with sensors count as usable; stage A was better on those (0.79 against 0.51 on held-out cameras).
- The owner's expectation, "the camera can confirm if trained right", is **not supported by this day of stills with frozen backbones, and not refuted**: fine-tuning on a GPU, video, and more days are untested here.

## 17. Which logged collisions hold the delay: a ranking at log + 10 minutes, sealed November-December 2024 (`research/impact-triage`)

Question: of the collisions the highway patrol has logged, which ones will hold the delay of the next three hours, and can they be told apart 10 minutes after the log? Data: the 2024 highway patrol dispatch log and the 2024 sensor arrays of XTraffic (Gou et al., TraffiDent / XTraffic; CC BY-NC 4.0, not redistributed here; the numbers below are derived statistics of that dataset). Spans: FIT 22 March-31 August 2024, CHOOSE September-October, TEST November-December 2024, opened once after the models and thresholds were frozen (2026-12-31 20:16:44; opened 20:19:34). "Delay" = net vehicle-hours on the measuring sensors from 0.5 mile downstream of the logged place to 5 miles upstream, after taking out the same place and clock of other weeks; "future delay" = the 170 minutes after the decision. Every interval is a 95% interval from 2,000 resamples of calendar days. The rankings: **L** = the log entry only; **P** = L + the place and the clock; **Q** = the delay the loops measure at the newest known step, no model; **S** = P + what the loops measured up to the decision, a gradient-boosting model; **hindsight** = ranking by the outcome itself (a ceiling that also picks up noise, hence shares above 100%). The product builds Q only (`roadwatch/triage.py`; the sort of the fused list). The S models were fitted on CC BY-NC data and are not in this repository. **Nothing of this is confirmed on 2026 data**: see "2026: not confirmed" below.

#### TEST, 1 November-31 December 2024, logged collisions, decision at log + 10 minutes: share of all future delay held by the top of each ranking, and the list length for 50% and 80% of it

Source: `research/impact-triage/results.md`, section "4. TEST, 1 Nov-31 Dec 2024, logged collisions, decision at log + 10 minutes", first line, and section "4.1 Share of all future delay held by the top of each ranking".

13,297 incidents with sensors on 61 days (218 a day); future net delay 9960 (7532 to 12556) vehicle-hours a day; major (frozen cut): 4.5% (9.8 a day).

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

#### Who has the sensors for this

Source: `research/impact-triage/results.md`, "Summary", point 7.

**7. Coverage.** Of 117,786 logged freeway collisions (after grouping, 22 Mar-31 Dec 2024) 61,906 (53%) have the
sensors at t0; 58% inside the eight districts with 2024 sensor data. District 12: 82%, 10: 75%, 4: 72%, 5: 68%, 6: 63%,
3: 61%, 8: 58%, **7: 37%**. All numbers above are about these; for the other half nothing can be said.

#### What is persistence and what is new

Source: `research/impact-triage/results.md`, "Summary", point 5.

**5. What is persistence and what is new.** On TEST a queue was already visible at t0 (a slow station at the scene) for
24% of collisions; they hold 77% (72 to 87) of the future delay and 62% of the major ones. Of the major collisions
with a visible queue, S's top 5% holds 56% (51 to 61), Q's 50% (45 to 55), P's 23%. Of the major collisions **without**
a visible queue (38% of the major ones) S's top 5% holds **7% (4 to 10)**, Q's 6%, P's 18%, L's 17%. So nearly all of
what the loops add is reading a queue that is already there; the collisions that become major from free flow are not
found by anything tried here. At placebo moments (same place and clock, two weeks earlier, nothing logged) 3.5% score
above Q's top-5% cut and 2.1% above S's, where 5% of true collisions do: the rankings read the state of the road more
than they read the collision. Shuffling inputs on CHOOSE: the gross delay already measured carries 22 of S's 42
points, the scene zone 5.5, the log line 3.3, demand upstream 3.1, flow past the scene and capacity 1.6.

#### Limits: what could not be measured

Source: `research/impact-triage/results.md`, section "8. What could not be measured".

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

#### 2026: not confirmed

Source: `research/impact-triage/results.md`, "Summary", point 9.

**9. 2026.** The product's stored log (first seen 29 Dec 18:08 to 31 Dec 16:21) does not overlap the prepared 2026
arrays (they end 28 Dec). It overlaps the product's own sensor state of 30 and 31 Dec: 29 hours with data. 267 logged
collisions have the sensors there (none in district 4: the live feed reports 0% observed for every district-4 station
from 30 Dec about 10:30 on). Three are major by the frozen cut. Their total net delay is below zero (New Year's week
against the four weeks before), so shares of the total have no meaning. Mean future delay of each ranking's top 5% (13
incidents): S 99 vehicle-hours (-18 to 246), P 72, Q 66, L 59, hindsight 352; no ranking is told apart from another.
**The 2026 check neither confirms nor contradicts 2024.**

What the product does differently from the study's Q, all of it untested: it ranks every log entry on its own (the study merged entries of one collision within 2 miles and 30 minutes), it works out the position along the road from the entry's coordinates (the 2024 log gave a postmile), its usual speed is the median of three earlier same weekdays, and it reads the true % observed of the live feed where the 2024 arrays carry a classifier's flag. Since this study the product stores what a 2026 test needs: one row per logged collision at log + 10 minutes (`data/triage.jsonl`), 60 days of day arrays, and the dispatcher's lines as codes without their text (`data/incident_details.jsonl`; the study could not test them); see `docs/PRODUCT.md`.


## 18. Alarms with nothing logged nearby: are the sensors first? Levels fixed on November, reported on December 2024 (`research/sensors-first`)

Question: when a strong sensor alarm fires and the highway patrol log has nothing nearby, how often is an incident logged at that place afterwards, how long afterwards, and how far above chance is that? The product counted such alarms ("unexplained, strong") and how many "got an incident logged later", which read as if the sensors had been first. Data: the 2024 highway patrol dispatch log and the 2024 sensor arrays of XTraffic (Gou et al., TraffiDent / XTraffic; CC BY-NC 4.0, not redistributed here; the numbers below are derived statistics of that dataset), 8 districts; the boosting model and the alarm levels of study 5, unchanged. November 2024 for every choice of this study, December 2024 reported with everything frozen (December had been opened once by study 5 for other measures; these quantities were never computed on it). Silent = no log entry of any type within 3 km on any road from 90 minutes before the alarm to 5 minutes after. Followed = an entry within 800 m on the same route and direction in the 60 minutes after. Chance A = the same station and clock 1, 2 and 3 weeks before and after, where the log was silent too; chance B = the same station on another day, equally slow against usual, log silent, not flagged by the model. Intervals: 95%, resampling whole days. Checked by: the study's own scripts only; the event counts and the matched counts of study 5 are reproduced exactly; no independent audit.

#### Short answer

Source: `research/sensors-first/results.md`, section "Short answer".

- **The log is almost always first.** At the strict levels 72% to 92% of alarms already have an entry within 3 km when they fire. What is left silent in December 2024: **100 alarms a day** at the month level (48% of that level), 6.8 a day at p70, about 1 a day at p80 and p90, 0.2 a day at the strictest level (8 districts).
- **Few silent alarms are followed.** Month level, December: an entry of any type within 800 m on the same route and direction in the next 60 minutes for **2.9% (2.3 to 3.4)** of silent alarms (89 of 3100); a collision for 1.4% (1.0 to 1.7).
- **That is above chance, by about one point.** Same station and clock on other weeks: 1.6%; difference +1.3 points (+0.7 to +1.9), lift 1.8 (1.5 to 2.3). Equally slow moments the model did not flag: 2.0%; difference +0.9 (+0.3 to +1.4), lift 1.4 (1.2 to 1.7). For collisions: lift 1.9 (1.3 to 2.6) over other weeks, 1.1 (0.8 to 1.5) over equally slow moments (not separable from 1).
- **No level comes near one half.** Best of 142 settings on November: 11.8% (8 of 68). Frozen and applied to December: **0 of 43** (exact interval 0 to 8.2%). The strictest level: 2 of 18 in November, 0 of 7 in December. The level with the clearest excess is p70: 5.7% (2.4 to 9.0) followed in December against 0.8% and 1.3% by chance, 6.8 silent alarms a day, so **about one followed silent alarm every two to three days statewide**, median 22 minutes from the alarm to that entry in the archive (not a lead over the first call).
- **Verdict.** There is no class of alerts where the sensors are reliably first. A silent strong alarm is followed by an entry at its place 3 to 6 times in 100; chance gives 1 to 2 (section 2). The excess is real and small. By the rule fixed in the plan this is a null at the month level (the excess is clear but the lift is under 2) and a measurable but unusable signal at p70 (lift well over 2, 6% followed).

#### Any type, within 60 minutes, 800 m, same route and direction

Source: `research/sensors-first/results.md`, section "2. What follows a silent alarm", first table. Levels: day, week, month = one false alarm per sensor per day, week, month (study 5); p70, p80, p90, pc = the high-precision settings of study 5; op = the setting with the highest November share among 142, frozen before December was computed.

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

#### The silent alarms that are never followed (no entry at the place in 120 minutes), first rule that applies

Source: `research/sensors-first/results.md`, section "4. The silent alarms that are never followed".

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

#### Against the rule fixed in the plan (December, month level, 60 minutes)

Source: `research/sensors-first/results.md`, section "7. Against the rule fixed in the plan (December, month level, 60 minutes)".

| | any type | collision |
|---|---|---|
| R1: difference over other weeks excludes 0 **and** lift at least 2 | difference +1.3 (+0.7 to +1.9): yes; lift 1.8 (1.5 to 2.3): **under 2. Not met** | difference +0.7 (+0.2 to +1.0); lift 1.9 (1.3 to 2.6): **not met** |
| R2: difference over equally slow, not flagged, excludes 0 | +0.9 (+0.3 to +1.4): met | +0.2 (-0.3 to +0.6): **not met** |
| R3: a level frozen on November with at least half followed in December | 0 of 43: **not met** | 0 of 43: **not met** |

By the plan's wording the month level is a **null** (R1 fails on the size of the lift, not on its existence). At p70 R1 and R2 hold in December for any type (lift 7.1 (2.7 to 22.0) and 4.4 (2.0 to 9.0)) and for collisions (lift 15.0 (4.6 to 65.0) and 4.7 (2.0 to 11.5)); in November R1 holds and R2 does not (difference over equally slow moments +1.9, -1.5 to +5.7). R3 fails everywhere, by a wide margin.

#### 2026: the product's own count, under these rules (description of 33 hours, not a test)

Source: `research/sensors-first/results.md`, section "6. 2026 live check (description only)".

**The product's own stored tier** (`events.json`, built 2026-12-31 18:20, last 24 hours): 32 "unexplained, strong" events, 16 with an incident logged later, 10 of them collisions, median 35.5 minutes (the count that prompted this study, 13 of 29 with a median of 44 minutes, is presumably an earlier build of the same file). The 33 such events in the file under this study's rules: 24 are silent (the others had an entry within 3 km in the 90 minutes before, on another road or older than the product's 30 minutes); an entry within 800 m on the same route and direction within 60 minutes: **0**; within 90 minutes: 3; within 3 km on the same route within 90 minutes: 12 (36%). The product's 16 come from its wider rules: 10 by "3 km, same route" and 6 by "up to 10 km downstream of the queue head", median distance 2.3 km, up to 90 minutes later. Other stations at the same minutes reach 11% under the 3 km, 90-minute rule without any alarm. So **the product's "half are logged later" rests on the width of its rule: at the place itself, within the hour, none of the 33 was followed**.

Study 15 (`research/where-it-works`, point 3) had already measured a wider form of the same thing at the weekly level: 19.4% of the alarms with nothing logged within 3 km were followed by a logged incident within an hour, against 13.3% by chance. This study adds the place itself (800 m, same route and direction), the second baseline, the strict levels, the split of what follows and of what does not, and the reading of 30 cases (6 looked like an event the sensors saw first).

What changed in the product because of it (`roadwatch/explain.py`, the page, `docs/PRODUCT.md`): the "unexplained, strong" tier is described as "nothing logged nearby when the alarm came out", no longer as candidates for something nobody has reported; beside the wide-rule count the scoreboard shows the count at the place (800 m, same route and direction, 10 to 60 minutes after the alarm) the wide count under its 3 km part alone, and what that part and the count at the place give without an alarm (other stations at the same minutes; the same stations at the same clock time on other stored days; in both only where the station was measuring and had no alarm in the hour before); the "minutes of lead" became the minutes from the alarm to the next entry under the wide rule. On a copy of the product's data of 31 December 2026: 32 such events, 16 followed under the wide rule, 12 under its 3 km part alone, 0 at the place; without an alarm 10.1% under the 3 km part and 1.1% at the place at other stations (104,802 moments), and 11 moments on other days, too few for a share. The product's tier is not the study's "silent" (the product looks on the same route and allows 10 minutes; the study looked within 3 km on any road and allowed 5), and the live reference is not the study's baseline; neither has been tested on 2026.

Not measured: whether a never-followed alarm was a real event (the log is the only truth here); stalled vehicles and debris as types of their own (not in the 2024 file); roadwork from lane closures (no such field in 2024); weather (a proxy only); the strictest levels with any precision (7 to 35 silent alarms a month; March to August 2024 were not scored); 2026 beyond 33 hours of two storm days (a test needs about 1,500 such alarms and three weeks of stored log before them).


## 19. Beside the delay: road state, message signs and dispatcher codes on a logged collision (small samples, 2027-01-01)

Unlike the sections above, this one is not a sealed study and its tables are not copied from a results file in this repository. The numbers come from two working reports of 2027-01-01 that are not published here (a hunt for open dispatch sources, and a scan of other ways to frame the product), and from one count made with the product's own rule. **Everything measured on 2026-2027 data rests on two to three days of this installation's collection, in a holiday week, over New Year's night, in a storm: small samples, rules looked at after the data, no intervals. They are reasons to store data and show a cautious marker, not results.** The 2024 numbers are derived statistics of the XTraffic dataset (Gou et al., TraffiDent / XTraffic; CC BY-NC 4.0, not redistributed here), from the impact-triage study (section 17): its test span, November and December 2024, where a table says so, otherwise all its months of 2024 (22 March to 31 December).

#### When the log closes and when the road is clear (2024, logged collisions with a queue in the first hour)

"Queue": a measuring station between 0.5 mile downstream and 2 miles upstream of the collision at 80% of its usual speed or less. "Back to usual": the first 15 minutes without one.

| | |
|---|---|
| collisions with a queue in the first hour (all spans of the study, 22 March to 31 December 2024; the rows below are about these) | 29,279 |
| the log entry closes within 10 minutes of the loops' back to usual | 18% |
| the log closes 10 minutes or more before the queue is gone | 54% (median 37 minutes early) |
| the log closes 10 minutes or more after | 27.5% (median 36 minutes late) |
| not back to usual in 3 hours | 7.5% |
| rank correlation of the two durations | 0.15 |
| a queue by the same rule at moments with nothing logged / at collisions | 26% / 47%: about half of the queues at collisions are background traffic |

| queue visible 10 minutes after the log (test span, 2,545 collisions): minutes after the log | 30 | 60 | 90 | 120 |
|---|---|---|---|---|
| still slow | 70% | 46% | 28% | 18% |

A model for the minutes to clear (fit 6,833, test 2,518): mean error 37.7 minutes with the loops against 42.4 for "always the median". Incident duration from the log entry alone (13,116 test collisions): mean error 37.0 minutes against 37.5 for the median; and sorting by the true duration puts 7.5% (5.7 to 9.8) of the future delay in the first 5%, below the log alone (16.8%). So duration is neither predictable here nor a stand-in for impact.

#### Caltrans message signs as a second source (30 December 2026 14:02 to 1 January 2027 11:18, 45 hours)

80 sign texts with CRASH, COLLISION, ACCIDENT or INCIDENT were seen (51 in district 4, 24 in district 7, 5 in district 6); 75 have a known start.

| | loose match of the first report (same route or a route named in the text, within 25 km, any direction, the latest collision logged up to 120 minutes before) | strict rule of the product (`fuse.match_signs`: same route and direction, sign 0 to 10 km upstream, text first seen from 10 minutes before to 120 after the log, no other road named in the text, one text for one collision) |
|---|---|---|
| sign texts matched | 72 of 75 | |
| collisions with a sign | 46 (about 25 a day) | 25 (2 / 18 / 5 on 30 December / 31 December / 1 January; about 13 a day) |
| sign first seen after the log, median | 15 minutes (quartiles 6 to 26); 10 of 72 before the log | 22 minutes (quartiles 11 to 30); none before the log |
| with no working sensor | 16 of 18 in the last 24 hours | 17 of 25; 1.3% of the 1,334 collisions without a sensor (with sensors: 8 of 909) |
| text names blocked lanes | | 20 of 25 |
| the same rule with the sign times moved one day earlier / later | | 1 collision (8 without the move) / 1 (16 without) |

Of the 46 loosely matched collisions the strict rule keeps 15 and drops 31 (14: sign for the other direction; 5: farther than 10 km; 4: sign downstream; 3: the sign went to a nearer collision; 2: another route; 2: not on a stretch with stations; 1: no direction in the log); it marks 10 that the loose rule had not. With 8 km instead of 10 the strict rule gives 24 collisions, with 13 to 16 km 28. Whether a sign marks a heavier collision could not be measured: 2 sign-matched collisions had a loop outcome (0.0 and 3.4 vehicle-hours); by the dispatcher's lines 5 of 11 were major against 239 of 1,196.

#### Dispatcher codes of the first 5 minutes (31 December 2026 17:20 to 1 January 2027 07:45, one night)

1,196 logged collisions; 819 had a coded line within 5 minutes; 319 had a loop outcome (delay since the log; "heavy" = the top tenth, at least 7.7 vehicle-hours, 32 collisions).

| | |
|---|---|
| first "blocking" line, minutes after the log | median 2 (367 of 458 within 5 minutes) |
| first ambulance code | median 3 (42 of 60 within 5 minutes) |
| SigAlert | median 22 (0 of 7 within 5 minutes) |
| "blocking" in the first 5 minutes: heavy | 17 of 103 (16.5%), against 15 of 216 (6.9%) without |
| share of collisions / of delay held by those with early "blocking" | 32% / 50% |
| blocking of 2 or more lanes: heavy | 3 of 11 |
| no signal on this sample | type "ambulance en route" 6 of 78; 6 or more lines in 5 minutes 10 of 129; overturned 0 of 11; big rig 0 of 8 |
| early "blocking" and a loop delay of at least 0.5 vehicle-hours at log + 10 | 6 of 8 heavy against 8 of 16 for the loops alone (n = 132; threshold picked after looking; at 1 vehicle-hour or more, 1 of 3) |
| "lanes open" after "blocking" | 38 of 390 collisions: the log tells when lanes reopened for about one in ten |

No rule on these lines, alone or with the loops, reached 90% precision for a heavy collision.

All counts of this table were made before the product's reading of "blocking" was tightened (2027-01-01): a line that denies or doubts it ("not blocking", "no lanes blocked", "unk if blkg", "not sure if blocking") no longer counts, and "blkd" now does. The stored rows hold no text, so the table could not be made again. On the one copy of the feed kept with its text (83 collisions logged 31 December 20:06 to 1 January 10:42): 43 lines had the code before and 42 after (3 lost, 2 gained); collisions with "blocking" at any time 27 before, 26 after; with the 5-minute marker 18 before, 16 after (2 lost, none gained).

#### Other findings of the two reports

- No open real-time source was found that is earlier than the highway patrol log. San Francisco fire calls (public domain licence, published daily, so not live): 5 of 24 logged collisions in the city matched, each call received 0.4 to 3.2 minutes after the log entry. The product first sees a log entry a median of 5 minutes after its logged minute (3,580 collisions; the feed itself lags 2 to 3 minutes).
- Live, 79% of 1,202 collisions got a coded line, 71% within 10 minutes; 19.5% changed type, a median of 14 minutes after the log.

What changed in the product because of it (`roadwatch/collect.py`, `triage.py`, `fuse.py`, the page, `docs/PRODUCT.md`, "Beside the impact"): the time a log entry leaves the feed and its last type are stored (`data/incident_closes.jsonl`), with when five codes were first written; the row of a logged collision shows whether the entry is open, "still slow" or "flowing again" from the loops (kept after the entry closes), a sign matched by the strict rule, and "blocking reported in the first 5 minutes", which is a second sort key among the collisions with no working sensor only. The survival table is shown as a note, not as a clock per collision.

Not measured: anything about log-close times on 2026 data (stored from 1 January 2027; a check needs about 30 days); whether the blocking marker or a sign improves the order (the first report asks for 10 to 14 ordinary days with the rule fixed first, about 350 sign-matched collisions); the strict sign rule against any truth (the shifted-time count is the only check).


## 20. Travel times on message signs where no loop measures: stored and shown, not tested (one holiday, 2027-01-01; plan in `research/sign-times`)

Like section 19, this is not a sealed study and its tables are not copied from a results file in this repository. The first two tables come from a working report of 2027-01-01 that is not published here (a hunt for open speed or delay sources where the loops are dead). The third is a dry run of the product's own code on a copy of its data, and the fourth an independent review of the first version of that code. **Everything here was observed on 1 January 2027, a public holiday, between 10:43 and 13:45 Pacific, with little congestion: every count is small, every comparison is underpowered, and whether the sign minutes say anything about a collision is untested.** They are the reason to store the minutes and show them as a plain reading; they are not a result. The test is written down and has not been run: [`research/sign-times/plan.md`](research/sign-times/plan.md).

Why it was looked for: two facts from the product's own day arrays and the PeMS file listing, same day.

| | |
|---|---|
| district 4 (Bay Area) | an outage, not a gap in the network: 55% of its stations measured until 10:25 Pacific on 30 December 2026, none after; the 30-second folder of the feed ends at that minute; the 5-minute files still come, with 0% observed |
| district 8 (San Bernardino / Riverside) | seen in the dry run below: no station measuring since 1 January 01:40 Pacific, and only scattered 5-minute steps since 31 December 18:15 |
| district 7 (Los Angeles) | the lasting hole: 267 of 1,928 mainline stations measuring on 1 January; 11.7% on 10 November 2026 17:00 to 18:00 |
| collisions with no working sensor, 24 hours | 681; district 7: 300, district 8: 210, district 4: 111 |
| directional freeway miles with no measuring station (estimate from the station spacing) | 3,949 of 6,904; district 4: 1,239, district 7: 848, district 8: 643 |

#### What the signs showed (the report: 60 readings of the sign feed over 118 minutes, 10:43 to 12:41 Pacific; holiday)

Stretch of a sign in the report: the free-flow minutes times 65 mph along its route; "low" uses the nearest destination of each sign, "high" the farthest.

| | |
|---|---|
| signs showing travel times / sign-destination series | 68 / 170 (district 4: 40 signs, district 8: 14, district 3: 13, district 7: 1) |
| how often a series changed | about once per series-hour |
| miles with no measuring station on a stretch (low to high) | 438 to 707, that is 11 to 18%; district 4: 332 to 552 of 1,239; district 7: 6 to 19 of 848 |
| collisions with no working sensor on a stretch (low to high) | 72 to 107 of 681 (10.6 to 15.7%); district 4: 31 to 54 of 111; district 8: 40 to 51 of 210; district 7: 1 to 2 of 300 |
| signs on stretches with no station at all | 4 |
| **response to a collision: untested in effect.** Collisions on a stretch with sign minutes before and after | 33; a rise of 2 minutes or more in 4 (12%), against 10.8% of 1,001 moments with no collision. No effect shown; underpowered |
| the other way: rises of 3 minutes or more and 15% or more | 6; a collision had been logged on the stretch in the hour before for 3 |
| one case | I-15 south, sign at Yermo, destination D St: 38 to 77 minutes between 11:30 and 11:54, after 8 collisions logged on the stretch from 11:00 to 11:49; no station on that stretch |
| agreement with loops | 20 series had enough measuring loops (mostly district 3): levels within about 1 minute, but the length of the stretch was inferred from the minutes, so this is partly circular; no congestion where both existed (no excess of 3 minutes or more), so agreement in time is untested |
| limits | whole minutes over 4 to 40 miles; a sign shows times only while its operators do not use it for something else; district 7 showed one sign; weekday peaks not seen |

Terms of the feed, as the report read them: https://cwwp2.dot.ca.gov/changeable-message-signs.html "These files are available for integration into your application ... There is no charge for the use for this data."; https://dot.ca.gov/conditions-of-use "information presented on this website, unless otherwise indicated, is considered in the public domain."

#### Dry run of the product's code (copy of its data; 2 readings of the feed, 13:43 to 13:45 Pacific; holiday)

Stretch in the product (`fuse.stretch_end`): to the junction when the destination names a route whose stations stand within 2.5 km of the sign's road; otherwise the lowest minutes times 65 mph. "Lowest" was the lowest of two readings here; in service it is the lowest of 14 days. The numbers are those of the code as committed, after the review below; the first version was run at 12:55 to 13:04 and its counts are given where they differ in kind.

| | |
|---|---|
| signs / series | 65 / 164 (district 4: 34 signs, district 8: 17, district 3: 13, district 7: 1); 21 changes in 2 minutes |
| end of the stretch | junction: 25 series; minutes: 131; none (no station of that road and direction, or none within 5 km of the sign): 8 |
| collisions of the last 24 hours with no working sensor, on a stretch | 136 of 688; district 4: 54 of 108; district 8: 80 of 217; district 7: 2 of 304; districts 3, 5, 6, 10, 11, 12: 0 of 59 |
| the others (a station measuring near them), on a stretch | 85 of 765; district 8: 60 of 162; district 3: 13 of 41; district 7: 4 of 229; district 10: 4; districts 5 and 12: 2 each |
| of the 136, at most 3 hours old with the sign showing a time | 33 (district 8: 30, district 4: 3). The first version showed all of them in the row (41 at its own run, 12:55 to 13:04) |
| of those 33, shown by the rule of the review (below) | 13, all in district 8, all ending at a junction. No sign had been read on 5 days, so no stretch by the minutes was shown |
| the same with every sign taken as read on 5 days | 14 of the 33 (12 junction, 2 minutes); over 24 hours 47 of the 136 (district 4: 14 of 54; district 8: 31 of 80; district 7: 2 of 2) |
| known wrong matches that remain in the data, not shown | a named place reached over another road: collisions on I-10 west in Los Angeles County matched "Devore" on a sign 32 miles before them |

#### Independent review of the first version (1 January 2027; small sample; geography judged by hand)

A second agent reviewed the first version of this change the same day and judged by hand, on the map, whether each matched collision lay on the road between the sign and its destination. The sample is one holiday afternoon and the judgment is one reader's.

| stretch ended by | collisions with no working sensor, 24 hours: judged / wrong road | all matches, 24 hours: judged / wrong road |
|---|---|---|
| a junction | 28 / 0 | 61 / 0 |
| the minutes | 106 / 15 | 170 / 38 |
| all | 134 / 15 (11.2%) | 231 / 38 (16.5%) |

Rows the first version showed on the page: 44, of which 3 on the wrong road (6.8%), all by the minutes. Re-review of the committed code: with the display rule below, 72 rows shown over 24 hours, none on the wrong road; with none in 72 the share can still be as high as 5.1% (upper 95% bound).

What followed from it:

- **Display rule.** The page shows a stretch that ends at a junction, or one by the minutes only when the sign stands at most 5 miles before the collision and its lowest minutes have seen 5 days. Cost: about a third of the rows are kept (13 of 33 on the first day; 47 of 136 over 24 hours once the signs have been read on 5 days). The stored rows stay broad, with `end_by`, `miles_before`, `lowest_days` and `shown`, so that the later test can filter.
- **"Usually" was the wrong word.** The number beside the minutes is the lowest of 14 days. It is named so (`lowest`), hidden until the sign has been read on 5 days, and the row says "not tested" in its visible text.
- **Order of several matches.** On one sign the nearest end came first, which took the third line of the three-line signs of district 4, often a place on another road. Now: the junction first, then the destination the sign names first.
- **Sign identity.** Every one of the 67 signs of district 12 carries the index "1", and four of district 11 share one; the reader knew a sign by its index alone. Signs are told apart by district, index, route, direction and name.
- **Direction on three routes.** The product took postmiles to grow north and east. In its station table they grow westward on I-580 (correlation of postmile and longitude -0.999, 178 stations) and I-780 (-1.000, 6 stations) and southward on SR-71 (-0.999, 56 stations), so "upstream" was the wrong side there, for signs and for the delay of section 17's order (older than this change). The sense is now read from the table (`explain.reversed_routes`). Before and after on the copy of the data, same arrays, same log:

| collision (30 December 2026, list built at 10:20, district 4 still measuring) | delay now, vehicle-hours | delay since the log | stations used | place in the list |
|---|---|---|---|---|
| I-580 east at Grant Line Rd, logged 09:21 | 1.06 -> 17.38 | 3.8 -> 45.7 | 2 -> 3 | 30 -> 2 |
| I-580 east at Airway Blvd, 09:54 | 6.75 -> 4.72 | 76.8 -> 35.1 | 8 -> 13 | 8 -> 10 |
| I-580 east at S Vasco Rd, 09:58 | 26.93 -> 5.98 | 92.7 -> 66.1 | 3 -> 7 | 1 -> 9 |
| I-580 west at Altamont Pass Rd, 09:59 | 7.41 -> 14.73 | 36.5 -> 55.3 | 7 -> 3 | 6 -> 4 |

  108 collisions in that list, 44 ranked before and after. The other 5 on I-580 did not change. The 99 on other routes kept every value; 24 of them moved in rank because the four above did. In the list built at the newest step of the copy (1 January 12:40; 1,453 collisions, 80 ranked) no loop measures on these routes, no ranked row changed and the order is the same; 10 collisions on SR-71 logged on 31 December changed their delay since the log (for example 41.1 -> 156.5 and 89.2 -> none), and the 1,426 on other routes are identical, rank included. The explanations of the alarms on these routes use the same sense and changed too: the reviewer found 13 of 15 alarm events there changed, the count of "nothing logged nearby, strong" went from 12 to 11 and the class counts moved by 1 or 2, and checked them against the coordinates. SR-70 is signed east and west where it runs north: its sense cannot be read this way and is left as it was.
- **Parser.** A road number written against 100 minutes or more was misread or lost the page ("I-15105 MIN", "I-15100 MIN", "US-395100 MIN"); the digits are now cut where a road number ends. "EXPECT 20 MIN", "UP TO 30 MIN" and "1 HR 20 MIN" are not travel times.
- **Outage label.** One step at 0% is not an outage (districts 6 and 8 had 20 to 30 minutes of it on days they measured): the three latest steps that have a file must all be at 0, and a newest step more than 30 minutes old is written with its age.

What changed in the product because of it (`roadwatch/context.py`, `fuse.py`, `explain.py`, `detect.py`, the page, `docs/PRODUCT.md`, "Sign travel time"): every change of a sign-destination series is stored with the lowest minutes of 14 days (`data/sign_times/`, kept 60 days); a logged collision with no working sensor on a sign's stretch shows "sign travel time, not tested: N min to X" with the lowest of 14 days and the change since the logged minute, under the display rule above, and the API carries every match; it moves no rank and no class; the row stored at log + 10 minutes holds the sign minutes and the lowest minutes for every such collision, with and without loops; and the top line of the page gives the share of stations measuring per district, so that an outage reads as an outage. One older fault was found on the way: the reader of the sign feed took a sign as in service only when the feed wrote "true", and districts 3, 8, 11 and 12 write "True", so their incident texts (section 19) had never been read; both spellings count now.

Not measured: whether a rise in sign minutes ranks the delay of a collision (the plan: the minutes above the lowest at log + 10 against the loop delay of the next 170 minutes, where loops exist; 10 ordinary weekdays; at least 150 collisions, 15 of them with a rise of 3 minutes or more; a pass is 35% of the delay in the top fifth with the interval above 20%); agreement of signs and loops in time; anything on a weekday peak; the display rule itself (its 5 miles and 5 days were set from the review above, not tested). With districts 4 and 8 dark, only district 3 has signs and loops in the same place.
