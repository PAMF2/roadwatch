# 2026 hold-out: 1 to 14 December 2026, crash reports (CCRS) as truth

Built 2026-12-31 05:39 UTC by `measure.py` (rule and candidates fixed before in `plan.md`). Found = an alarm on a measuring station within 800 m on the same route, from 5 minutes before to 30 minutes after the reported time. False alarm = no reported crash within 3 km and 90 minutes; rate per measuring station per day. Intervals: 95%, resampling the 14 days (2,000 resamples).

CUR = the product's model at its frozen thresholds. XT = the research booster trained on XTraffic 2024 (203 days, larger). XT40 = the 40-day booster of the same study. REFIT = the product's model type refitted on 1-30 November with 600 trees and 63 leaves; REFIT_DAYS = 30 days, old size; BIG21 = old 21 days, larger size.

## All nine districts (primary): 1980 collisions in range

### At the current model's own false-alarm rates (candidate may not exceed them)

| model | daily level | weekly level | monthly level | mean of the three differences |
|---|---|---|---|---|
| CUR, frozen thresholds | 36.0% (33.7 to 38.1) at 1.038/day | 29.3% (27.7 to 31.0) at 0.189/day | 19.6% (17.9 to 21.3) at 0.045/day | |
| XT | 31.6% at 1.038/day; difference -4.4 (-6.0 to -2.7) | 29.1% at 0.189/day; difference -0.2 (-1.3 to +0.9) | 19.2% at 0.045/day; difference -0.4 (-2.3 to +1.4) | -1.65 (-2.58 to -0.72) |
| XT40 | 28.3% at 1.038/day; difference -7.6 (-9.9 to -5.2) | 27.6% at 0.189/day; difference -1.8 (-3.2 to -0.3) | 17.5% at 0.045/day; difference -2.1 (-4.4 to +0.0) | -3.84 (-4.84 to -2.77) |
| REFIT | 36.8% at 1.038/day; difference +0.9 (-1.1 to +2.8) | 30.2% at 0.189/day; difference +0.9 (+0.1 to +1.6) | 21.1% at 0.045/day; difference +1.5 (+0.5 to +2.6) | +1.08 (+0.53 to +1.72) |
| REFIT_DAYS | 35.3% at 1.038/day; difference -0.7 (-2.1 to +0.8) | 29.9% at 0.189/day; difference +0.6 (-0.3 to +1.5) | 19.7% at 0.045/day; difference +0.1 (-0.8 to +0.9) | -0.00 (-0.69 to +0.72) |
| BIG21 | 35.2% at 1.038/day; difference -0.8 (-2.7 to +1.1) | 28.9% at 0.189/day; difference -0.5 (-1.4 to +0.4) | 21.0% at 0.045/day; difference +1.4 (+0.2 to +2.6) | +0.07 (-0.92 to +0.97) |

### Between candidates, both at the current model's false-alarm rates (difference in points, day-bootstrap interval)

| pair | day | week | month | mean of the three |
|---|---|---|---|---|
| XT minus XT40 | +3.2 (+1.3 to +5.3) | +1.6 (+0.6 to +2.6) | +1.8 (+0.9 to +2.6) | +2.2 (+1.6 to +2.9) |
| REFIT minus REFIT_DAYS | +1.5 (+0.1 to +3.0) | +0.3 (-0.4 to +1.0) | +1.4 (+0.8 to +2.0) | +1.1 (+0.5 to +1.6) |
| REFIT minus BIG21 | +1.6 (+0.3 to +3.2) | +1.3 (+0.6 to +2.1) | +0.1 (-0.4 to +0.7) | +1.0 (+0.4 to +1.8) |
| XT minus REFIT | -5.3 (-6.8 to -3.5) | -1.1 (-2.2 to +0.0) | -1.9 (-3.3 to -0.5) | -2.7 (-3.5 to -1.9) |

### Each model read at exactly 1 false alarm per station per day / week / month on these days (description)

| model | day | week | month |
|---|---|---|---|
| CUR | 37.0% (35.1 to 39.0) | 27.6% (25.8 to 29.5) | 17.5% (15.9 to 19.2) |
| XT | 32.2% (30.3 to 34.2) | 27.2% (25.7 to 28.9) | 16.5% (14.7 to 18.2) |
| XT40 | 28.9% (28.1 to 29.7) | 24.9% (23.0 to 26.9) | 15.8% (13.9 to 17.7) |
| REFIT | 37.0% (34.7 to 39.2) | 28.8% (27.3 to 30.4) | 18.9% (17.5 to 20.3) |
| REFIT_DAYS | 35.7% (34.0 to 37.6) | 27.5% (26.1 to 28.9) | 18.2% (16.7 to 19.7) |
| BIG21 | 35.2% (33.2 to 37.0) | 27.6% (25.8 to 29.7) | 17.9% (16.7 to 19.1) |

### Thresholds as shipped, and with the budget tracker (7 days before, the current model's flagged shares)

| model, thresholds | day: found, false alarms per station per day (allowed 1.000) | week (0.143) | month (0.033) |
|---|---|---|---|
| CUR, fixed (manifest) | 36.0%, 1.038 (0.827 to 1.270) | 29.3%, 0.189 (0.144 to 0.248) | 19.6%, 0.045 (0.036 to 0.056) |
| CUR, budget tracker | 36.8%, 0.948 (0.713 to 1.218) | 28.6%, 0.185 (0.126 to 0.273) | 18.8%, 0.045 (0.032 to 0.063) |
| XT, fixed (freeze.json, set on November 2024) | 35.6%, 0.622 (0.488 to 0.760) | 27.6%, 0.149 (0.119 to 0.184) | 17.3%, 0.038 (0.031 to 0.045) |
| XT, budget tracker | 34.9%, 0.732 (0.559 to 0.923) | 27.2%, 0.158 (0.113 to 0.224) | 17.4%, 0.040 (0.030 to 0.055) |
| XT40, fixed (freeze.json, set on November 2024) | 34.5%, 0.560 (0.428 to 0.688) | 25.5%, 0.153 (0.118 to 0.191) | 16.2%, 0.036 (0.028 to 0.043) |
| XT40, budget tracker | 34.7%, 0.745 (0.560 to 0.930) | 25.9%, 0.168 (0.118 to 0.239) | 17.0%, 0.042 (0.031 to 0.059) |

### Strictest thresholds, score only (alarms, not merged events; an alarm counts when it finds a reported crash within 800 m; interval of that share: Wilson, alarms taken as independent)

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

## Six districts of the product's own test (3, 5, 6, 8, 10, 11): 839 collisions in range

### At the current model's own false-alarm rates (candidate may not exceed them)

| model | daily level | weekly level | monthly level | mean of the three differences |
|---|---|---|---|---|
| CUR, frozen thresholds | 33.6% (30.3 to 36.6) at 0.721/day | 26.3% (23.8 to 28.9) at 0.126/day | 17.5% (14.8 to 20.1) at 0.030/day | |
| XT | 29.6% at 0.721/day; difference -4.1 (-6.0 to -2.1) | 28.4% at 0.126/day; difference +2.0 (-0.2 to +4.2) | 18.1% at 0.030/day; difference +0.6 (-1.9 to +3.0) | -0.48 (-2.22 to +1.14) |
| XT40 | 26.3% at 0.721/day; difference -7.3 (-9.7 to -5.0) | 25.5% at 0.126/day; difference -0.8 (-3.4 to +1.9) | 17.2% at 0.030/day; difference -0.4 (-3.2 to +2.3) | -2.82 (-4.38 to -1.20) |
| REFIT | 35.6% at 0.721/day; difference +2.0 (+0.4 to +3.7) | 28.4% at 0.126/day; difference +2.0 (+1.0 to +3.4) | 19.9% at 0.030/day; difference +2.4 (+1.4 to +3.7) | +2.15 (+1.31 to +3.04) |
| REFIT_DAYS | 33.5% at 0.721/day; difference -0.1 (-1.6 to +1.5) | 27.2% at 0.126/day; difference +0.8 (-0.2 to +2.0) | 17.9% at 0.030/day; difference +0.4 (-0.3 to +1.1) | +0.36 (-0.31 to +1.17) |
| BIG21 | 33.7% at 0.721/day; difference +0.1 (-1.9 to +2.1) | 26.9% at 0.126/day; difference +0.6 (-0.4 to +1.7) | 19.8% at 0.030/day; difference +2.3 (+0.9 to +3.8) | +0.99 (+0.12 to +2.02) |

### Between candidates, both at the current model's false-alarm rates (difference in points, day-bootstrap interval)

| pair | day | week | month | mean of the three |
|---|---|---|---|---|
| XT minus XT40 | +3.2 (+1.2 to +5.3) | +2.9 (+1.3 to +4.4) | +1.0 (+0.1 to +1.9) | +2.3 (+1.7 to +3.1) |
| REFIT minus REFIT_DAYS | +2.1 (+0.6 to +3.5) | +1.2 (-0.2 to +2.8) | +2.0 (+0.8 to +3.4) | +1.8 (+1.0 to +2.5) |
| REFIT minus BIG21 | +1.9 (+0.1 to +3.6) | +1.4 (+0.5 to +2.4) | +0.1 (-0.8 to +1.0) | +1.2 (+0.5 to +1.9) |
| XT minus REFIT | -6.1 (-7.6 to -4.3) | +0.0 (-1.9 to +2.0) | -1.8 (-3.9 to +0.3) | -2.6 (-4.0 to -1.4) |

### Each model read at exactly 1 false alarm per station per day / week / month on these days (description)

| model | day | week | month |
|---|---|---|---|
| CUR | 30.9% (27.7 to 33.7) | 27.1% (24.5 to 29.5) | 18.6% (16.0 to 21.2) |
| XT | 26.3% (24.5 to 28.4) | 29.3% (26.2 to 32.5) | 18.6% (15.5 to 21.9) |
| XT40 | 25.0% (22.5 to 27.3) | 26.1% (22.6 to 29.7) | 18.1% (14.9 to 21.5) |
| REFIT | 33.3% (30.2 to 36.3) | 28.8% (26.0 to 32.0) | 20.4% (17.8 to 22.9) |
| REFIT_DAYS | 32.9% (29.4 to 36.4) | 28.1% (25.3 to 30.9) | 18.4% (15.7 to 21.2) |
| BIG21 | 31.2% (28.1 to 34.6) | 28.2% (25.3 to 31.5) | 20.0% (17.5 to 22.6) |

### Thresholds as shipped, and with the budget tracker (7 days before, the current model's flagged shares)

| model, thresholds | day: found, false alarms per station per day (allowed 1.000) | week (0.143) | month (0.033) |
|---|---|---|---|
| CUR, fixed (manifest) | 33.6%, 0.721 (0.559 to 0.903) | 26.3%, 0.126 (0.092 to 0.171) | 17.5%, 0.030 (0.023 to 0.039) |
| CUR, budget tracker | 32.2%, 0.874 (0.650 to 1.134) | 28.0%, 0.187 (0.122 to 0.283) | 20.4%, 0.050 (0.031 to 0.079) |
| XT, fixed (freeze.json, set on November 2024) | 32.5%, 0.406 (0.309 to 0.509) | 26.2%, 0.098 (0.074 to 0.127) | 16.6%, 0.026 (0.019 to 0.034) |
| XT, budget tracker | 29.9%, 0.626 (0.478 to 0.788) | 29.4%, 0.145 (0.102 to 0.208) | 19.7%, 0.040 (0.027 to 0.058) |
| XT40, fixed (freeze.json, set on November 2024) | 30.3%, 0.362 (0.267 to 0.458) | 24.3%, 0.101 (0.074 to 0.133) | 16.1%, 0.024 (0.017 to 0.032) |
| XT40, budget tracker | 28.2%, 0.612 (0.456 to 0.775) | 27.1%, 0.153 (0.105 to 0.218) | 18.6%, 0.041 (0.027 to 0.062) |

### Strictest thresholds, score only (alarms, not merged events; an alarm counts when it finds a reported crash within 800 m; interval of that share: Wilson, alarms taken as independent)

| model, threshold | alarms in 14 days | alarms that found a crash | collisions found | false alarms per station per day |
|---|---|---|---|---|
| CUR, score at least 3.78 (its confirmed tier without the extra rules) | 121 | 40 (33.1%, 25.3 to 41.8) | 32 of 839 (3.8%) | 0.0015 |
| XT, score at least 5.84 (about 5 events a day on November 2024) | 21 | 14 (66.7%, 45.4 to 82.8) | 12 of 839 (1.4%) | 0.0001 |
| CUR at the threshold with as many alarms (4.48) | 21 | 12 (57.1%, 36.5 to 75.5) | 11 of 839 (1.3%) | 0.0002 |
| XT, score at least 5.08 (about 20 events a day on November 2024) | 102 | 44 (43.1%, 33.9 to 52.8) | 31 of 839 (3.7%) | 0.0011 |
| CUR at the threshold with as many alarms (3.90) | 102 | 37 (36.3%, 27.6 to 45.9) | 30 of 839 (3.6%) | 0.0012 |
| XT40, score at least 5.38 (about 5 events a day on November 2024) | 19 | 10 (52.6%, 31.7 to 72.7) | 10 of 839 (1.2%) | 0.0002 |
| CUR at the threshold with as many alarms (4.48) | 19 | 11 (57.9%, 36.3 to 76.9) | 10 of 839 (1.2%) | 0.0002 |
| XT40, score at least 4.67 (about 20 events a day on November 2024) | 75 | 34 (45.3%, 34.6 to 56.6) | 25 of 839 (3.0%) | 0.0008 |
| CUR at the threshold with as many alarms (4.04) | 75 | 30 (40.0%, 29.7 to 51.3) | 26 of 839 (3.1%) | 0.0009 |
