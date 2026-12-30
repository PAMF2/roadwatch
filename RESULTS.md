# Results, the longer account

Every table below is copied from the results file named above it (file and section). Nothing is re-typed or rounded.
Section headings are the originals; only their level changed. Study folders are under `research/`.
The short version, the limits and the list of what did not help are in `README.md`.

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

Same data and split as study 5, run on a rented GPU session: an XGBoost booster, a corridor network (9 stations x 90 minutes) and a stack of both (0.25 network + 0.75 booster, chosen on November). July 2024 opened once. No written report by the study exists yet; these are the printed tables of the run. Checked by: nobody else; the three headline rows were compared by hand with `results_sealed.json` when this file was written.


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
