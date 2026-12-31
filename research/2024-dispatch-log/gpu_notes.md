## GPU round: sealed July 2024 (`colab/xt_gpu.py`, run on a Colab T4 by the main agent; files in `colab/out_gpu/`)

Frozen on November at 2026-12-30 21:53:42 UTC (`freeze.json`), July opened once at 2026-12-30 22:05:09 UTC; run time 33 minutes. July 2024: 14459 collisions logged, **8863 in range**, 215532 sensor-days. Same preparation, split and definitions as above. Booster = XGBoost on the same inputs (the December model was LightGBM). Network = temporal convolution over 9 stations x 90 minutes, multiple-instance bags, focal loss, hard-negative mining; round 1 of 3 was kept (November weekly level after rounds 1/2/3: see the log; the second mining round collapsed). Stack = 0.75 x booster + 0.25 x network (standardized scores), weight chosen on November. November weekly shares: booster 23.9%, network 20.9%, stack 25.1%.

| model | 1 per sensor per day | per week | per month | week: no skill a2 | week minus booster, paired (interval) |
|---|---|---|---|---|---|
| booster | 33.1% (31.5-34.6); false 0.669, strict 0.942 | 24.6% (22.8-26.2); false 0.133, strict 0.233 | 15.6% (14.3-16.6); false 0.032, strict 0.067 | 4.4% |  |
| network | 33.7% (32.2-35.0); false 0.956, strict 1.183 | 23.2% (21.8-24.3); false 0.150, strict 0.232 | 15.6% (14.6-16.5); false 0.044, strict 0.079 | 3.5% | -1.4 (-2.2 to -0.5) |
| stack | 34.8% (32.9-36.5); false 0.600, strict 0.866 | 26.4% (24.6-28.1); false 0.145, strict 0.254 | 16.8% (15.5-17.9); false 0.034, strict 0.073 | 4.6% | +1.8 (1.3 to 2.4) |

Share found = in-range collisions with an alarm from 15 min before to 30 min after the log (interval by day); false = alarms with no incident within 3 km and 90 min per sensor per day; strict = alarms with no collision within 800 m and 30 min.

**High-precision tiers on July** (settings frozen on November; "not reached" = no November setting with 100 events reached the target, the highest-precision setting was frozen instead). `queue10` of this run is void (pairing bug) and is not shown.

| model | tier | reached on November (November precision) | July events (per day) | July precision (interval) | chance | logged collisions matched | delay quartiles, min |
|---|---|---|---|---|---|---|---|
| booster | any_90 | **no** (81.9%) | 171 (5.5) | **79.5%** (74-85) | 14.9% | 1.28% | 11 / 16 / 22 |
| booster | any_80 | yes (81.2%) | 247 (8.0) | **73.7%** (67-80) | 15.4% | 1.65% | 7 / 14 / 20 |
| booster | any_70 | yes (70.0%) | 908 (29.3) | **68.6%** (66-71) | 18.3% | 5.35% | 4 / 13 / 18 |
| booster | any_50 | yes (50.8%) | 4805 (155.0) | **51.0%** (49-53) | 16.8% | 13.76% | -1 / 8 / 16 |
| booster | collision_90 | **no** (74.4%) | 171 (5.5) | **69.6%** (63-76) | 7.0% | 1.28% | 12 / 17 / 22 |
| booster | collision_80 (same setting as above) | **no** (74.4%) | 171 (5.5) | **69.6%** (63-76) | 7.0% | 1.28% | 12 / 17 / 22 |
| booster | collision_70 | yes (71.4%) | 282 (9.1) | **66.3%** (61-71) | 7.5% | 2.04% | 12 / 17 / 22 |
| booster | collision_50 | yes (52.8%) | 1327 (42.8) | **48.8%** (46-52) | 8.0% | 6.76% | 9 / 14 / 19 |
| booster | strict_90 | **no** (40.6%) | 171 (5.5) | **36.3%** (30-43) | 0.9% | 0.58% | 15 / 18 / 23 |
| booster | strict_80 (same setting as above) | **no** (40.6%) | 171 (5.5) | **36.3%** (30-43) | 0.9% | 0.58% | 15 / 18 / 23 |
| booster | strict_70 (same setting as above) | **no** (40.6%) | 171 (5.5) | **36.3%** (30-43) | 0.9% | 0.58% | 15 / 18 / 23 |
| booster | strict_50 (same setting as above) | **no** (40.6%) | 171 (5.5) | **36.3%** (30-43) | 0.9% | 0.58% | 15 / 18 / 23 |
| network | any_90 | **no** (71.1%) | 166 (5.4) | **69.3%** (62-77) | 16.0% | 1.05% | 8 / 14 / 19 |
| network | any_80 (same setting as above) | **no** (71.1%) | 166 (5.4) | **69.3%** (62-77) | 16.0% | 1.05% | 8 / 14 / 19 |
| network | any_70 (same setting as above) | yes (71.1%) | 166 (5.4) | **69.3%** (62-77) | 16.0% | 1.05% | 8 / 14 / 19 |
| network | any_50 | yes (50.2%) | 3432 (110.7) | **47.5%** (45-50) | 15.5% | 10.80% | 0 / 12 / 19 |
| network | collision_90 | **no** (58.5%) | 166 (5.4) | **59.0%** (51-67) | 6.8% | 1.05% | 12 / 16 / 20 |
| network | collision_80 (same setting as above) | **no** (58.5%) | 166 (5.4) | **59.0%** (51-67) | 6.8% | 1.05% | 12 / 16 / 20 |
| network | collision_70 (same setting as above) | **no** (58.5%) | 166 (5.4) | **59.0%** (51-67) | 6.8% | 1.05% | 12 / 16 / 20 |
| network | collision_50 | yes (51.5%) | 1039 (33.5) | **46.3%** (43-50) | 7.8% | 5.05% | 12 / 18 / 23 |
| network | strict_90 | **no** (25.2%) | 166 (5.4) | **23.5%** (18-29) | 1.0% | 0.37% | 13 / 16 / 22 |
| network | strict_80 (same setting as above) | **no** (25.2%) | 166 (5.4) | **23.5%** (18-29) | 1.0% | 0.37% | 13 / 16 / 22 |
| network | strict_70 (same setting as above) | **no** (25.2%) | 166 (5.4) | **23.5%** (18-29) | 1.0% | 0.37% | 13 / 16 / 22 |
| network | strict_50 (same setting as above) | **no** (25.2%) | 166 (5.4) | **23.5%** (18-29) | 1.0% | 0.37% | 13 / 16 / 22 |
| stack | any_90 | **no** (84.2%) | 148 (4.8) | **83.8%** (78-90) | 16.3% | 1.28% | 13 / 19 / 22 |
| stack | any_80 | yes (80.4%) | 210 (6.8) | **76.7%** (70-83) | 16.3% | 1.57% | 9 / 16 / 20 |
| stack | any_70 | yes (70.3%) | 1071 (34.5) | **66.8%** (64-70) | 17.6% | 6.06% | 5 / 13 / 18 |
| stack | any_50 | yes (51.0%) | 5263 (169.8) | **50.6%** (49-53) | 16.5% | 15.01% | 0 / 9 / 16 |
| stack | collision_90 | **no** (74.1%) | 148 (4.8) | **75.0%** (66-83) | 7.0% | 1.28% | 16 / 20 / 24 |
| stack | collision_80 (same setting as above) | **no** (74.1%) | 148 (4.8) | **75.0%** (66-83) | 7.0% | 1.28% | 16 / 20 / 24 |
| stack | collision_70 | yes (70.8%) | 210 (6.8) | **66.2%** (59-73) | 7.0% | 1.57% | 12 / 16 / 20 |
| stack | collision_50 | yes (52.8%) | 1559 (50.3) | **48.0%** (45-51) | 7.8% | 7.63% | 8 / 14 / 18 |
| stack | strict_90 | **no** (38.0%) | 126 (4.1) | **34.9%** (28-44) | 0.5% | 0.42% | 15 / 16 / 19 |
| stack | strict_80 (same setting as above) | **no** (38.0%) | 126 (4.1) | **34.9%** (28-44) | 0.5% | 0.42% | 15 / 16 / 19 |
| stack | strict_70 (same setting as above) | **no** (38.0%) | 126 (4.1) | **34.9%** (28-44) | 0.5% | 0.42% | 15 / 16 / 19 |
| stack | strict_50 (same setting as above) | **no** (38.0%) | 126 (4.1) | **34.9%** (28-44) | 0.5% | 0.42% | 15 / 16 / 19 |

The repaired `queue10` tier (`colab/xt_gpu2.py`) had not reached this folder when this was written.

**Reading.**
- The booster repeats on a second sealed month: July 33.1% / 24.6% / 15.6% against December 31.4% / 22.5% / 14.9% (other software, same inputs).
- The corridor network alone does not beat the booster (weekly 23.2%); the **stack does, by a little and reliably**: 34.8% / 26.4% / 16.8%, weekly +1.8 points (interval 1.3 to 2.4).
- High precision is unchanged in kind: 90% is still not reached; the best tier is the stack's 83.8% (any incident) at 4.8 events per day, 1.28% of the logged collisions. The `strict` definition (a collision within 800 m, same direction, within 30 min) stays under 40% at any setting.
- A changed network (more months, bigger corridor, stable mining, three seeds) is a new candidate with its own sealed month, May 2024: `colab/xt_gpu3.py`. It has no result in this file unless a section says so.

