# Transfer check: the frozen 2017 models on November 2026

Built 2026-12-30 20:05 UTC. Districts with a complete November so far: **4, 7, 12** (5281 mainline stations, 1466 measuring-and-clear station-days per day). Models, code and thresholds of the first version, unchanged (`v1/`). The profile model gets the rolling usual speed of `plan.md` section 3 (three other weeks) instead of its four-month 2017 profile. Stations are scored only where % observed >= 50. December is not touched.

Collisions 1-30 Nov near a mainline station of these districts (800 m, same route, direction when known): 5371; **in range** (a near station was measuring): **2188**.

## (a) 2017 thresholds as they are, 1-30 November 2026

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

## (b) Same scores, thresholds set again on 1-21 Nov 2026 and applied to 22-30 Nov 2026

This compares the detectors at (nearly) equal false-alarm rates. Collisions in range on 22-30 Nov: 522. Thanksgiving (26-27 Nov) is inside these nine days.

| detector | level | rate obtained 22-30 Nov (allowed) | detected / in range | share (interval) | no skill, other weeks | detected minus other weeks (interval) | median delay, min |
|---|---|---|---|---|---|---|---|
| 2017 profile model (GB) | 1 per day | 0.619 (1.000) | 154 / 522 | **29.5%** (25.4% to 33.5%) | 9.5% | 21.8% (14.5% to 29.0%) | 10 |
| 2017 profile model (GB) | 1 per week | 0.091 (0.143) | 70 / 522 | **13.4%** (9.7% to 17.2%) | 1.9% | 10.9% (6.1% to 16.4%) | 15 |
| 2017 profile model (GB) | 1 per month | 0.024 (0.033) | 47 / 522 | **9.0%** (5.7% to 12.4%) | 0.9% | 8.5% (4.7% to 14.0%) | 15 |
| 2017 profile-free model (PFff) | 1 per day | 0.580 (1.000) | 169 / 522 | **32.4%** (26.8% to 37.8%) | 6.6% | 26.5% (18.7% to 34.7%) | 10 |
| 2017 profile-free model (PFff) | 1 per week | 0.078 (0.143) | 75 / 522 | **14.4%** (11.3% to 17.6%) | 0.0% | 13.3% (7.4% to 19.6%) | 15 |
| 2017 profile-free model (PFff) | 1 per month | 0.022 (0.033) | 43 / 522 | **8.2%** (5.0% to 12.1%) | 0.0% | 7.1% (3.0% to 13.6%) | 15 |
| classic rule R1 | 1 per day | 0.509 (1.000) | 123 / 522 | **23.6%** (19.8% to 28.3%) | 4.3% | 22.7% (16.3% to 29.9%) | 13 |
| classic rule R1 | 1 per week | 0.057 (0.143) | 51 / 522 | **9.8%** (7.3% to 13.2%) | 0.9% | 9.0% (4.7% to 13.7%) | 15 |
| classic rule R1 | 1 per month | 0.017 (0.033) | 18 / 522 | **3.4%** (1.7% to 5.7%) | 0.0% | 4.7% (2.0% to 7.7%) | 20 |

Paired difference, 2017 model minus R1, 22-30 Nov (interval): GB17 1 per day: 5.9% (2.7% to 9.2%); GB17 1 per week: 3.6% (0.4% to 6.9%); GB17 1 per month: 5.6% (2.3% to 9.0%); PF17 1 per day: 8.8% (5.0% to 12.7%); PF17 1 per week: 4.6% (1.5% to 7.9%); PF17 1 per month: 4.8% (1.7% to 8.3%).

## (a) by district of the nearest station, 2017 profile-free model

| district | collisions in range | 1 per day | 1 per week | 1 per month |
|---|---|---|---|---|
| 4 | 1214 | 31.5% (other weeks 8.8%) | 19.8% (other weeks 2.6%) | 13.4% (other weeks 0.6%) |
| 7 | 535 | 33.5% (other weeks 11.6%) | 23.4% (other weeks 3.9%) | 13.6% (other weeks 1.3%) |
| 12 | 439 | 36.9% (other weeks 11.7%) | 20.3% (other weeks 2.6%) | 11.8% (other weeks 0.5%) |
