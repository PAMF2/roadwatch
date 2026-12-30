# Profile-free model on June 2017 — a SECOND use of June

June 2017 was opened once for the first models (`results.md`). The profile-free model was designed after that, so these June numbers are a second use: its thresholds come from May only, but the decision to build it was taken knowing the June results of the profile model. Mainline sensors only (323 of 325); **334** collisions in range.

| detector | allowed false alarms per sensor | rate obtained, per sensor per day (interval) | detected / in range | share detected (interval) | no skill, other weeks | no skill, uniform | detected minus other weeks (interval) | share of the visibly slowed detected (interval) | median delay, min (interval) |
|---|---|---|---|---|---|---|---|---|---|
| GB (profile model, first use of June) | 1 per day | 0.811 (0.670 to 0.937) | 138 / 334 | **41.3%** (36.2% to 46.4%) | 15.9% | 6.9% | 25.4% (19.9% to 30.8%) | 66.2% (58.0% to 73.7%) | 10 (5 to 10) |
| GB (profile model, first use of June) | 1 per week | 0.143 (0.123 to 0.164) | 78 / 334 | **23.4%** (19.2% to 27.8%) | 3.4% | 1.4% | 19.9% (15.4% to 24.8%) | 42.6% (34.3% to 50.8%) | 10 (10 to 15) |
| GB (profile model, first use of June) | 1 per month | 0.031 (0.026 to 0.037) | 51 / 334 | **15.3%** (11.7% to 19.5%) | 1.3% | 0.4% | 13.9% (10.2% to 18.0%) | 28.7% (21.2% to 36.3%) | 13 (10 to 18) |
| PFff (profile-free, runs live; second use of June) | 1 per day | 0.896 (0.742 to 1.030) | 139 / 334 | **41.6%** (36.5% to 46.7%) | 17.4% | 7.4% | 24.3% (19.1% to 29.6%) | 64.0% (56.1% to 72.3%) | 6 (5 to 10) |
| PFff (profile-free, runs live; second use of June) | 1 per week | 0.143 (0.122 to 0.166) | 83 / 334 | **24.9%** (20.4% to 29.6%) | 3.5% | 1.6% | 21.3% (16.9% to 26.1%) | 40.4% (32.6% to 48.9%) | 10 (10 to 15) |
| PFff (profile-free, runs live; second use of June) | 1 per month | 0.033 (0.026 to 0.040) | 50 / 334 | **15.0%** (11.4% to 18.9%) | 1.2% | 0.5% | 13.7% (10.1% to 17.6%) | 25.0% (18.3% to 32.6%) | 10 (10 to 15) |
| PF60 (profile-free; second use of June) | 1 per day | 0.972 (0.809 to 1.119) | 140 / 334 | **41.9%** (36.8% to 47.3%) | 19.6% | 7.9% | 22.4% (17.1% to 27.9%) | 65.4% (57.2% to 73.7%) | 5 (5 to 10) |
| PF60 (profile-free; second use of June) | 1 per week | 0.136 (0.116 to 0.157) | 74 / 334 | **22.2%** (18.0% to 26.9%) | 3.4% | 1.5% | 18.7% (14.3% to 23.4%) | 37.5% (29.8% to 46.0%) | 10 (10 to 15) |
| PF60 (profile-free; second use of June) | 1 per month | 0.034 (0.026 to 0.041) | 51 / 334 | **15.3%** (11.7% to 19.2%) | 1.2% | 0.5% | 14.0% (10.4% to 18.1%) | 25.7% (18.7% to 33.6%) | 15 (10 to 15) |

## Profile-free minus profile model (paired over collisions)

| allowed | profile-free (live model) | profile model GB | difference (interval) |
|---|---|---|---|
| 1 per day | 41.6% | 41.3% | 0.3% (-3.9% to 4.8%) |
| 1 per week | 24.9% | 23.4% | 1.5% (-2.1% to 5.1%) |
| 1 per month | 15.0% | 15.3% | -0.3% (-3.3% to 2.7%) |

Frozen for the live run (`frozen_live.json`): 1 per day: score >= -1.9395 for 1 step(s) (May: 38.3% detected at 0.869 per station per day); 1 per week: score >= -0.6109 for 1 step(s) (May: 21.4% detected at 0.138 per station per day); 1 per month: score >= 0.3123 for 1 step(s) (May: 15.1% detected at 0.031 per station per day).
