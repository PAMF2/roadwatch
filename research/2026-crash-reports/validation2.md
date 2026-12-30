# Round two: validation numbers (22-25 and 30 Nov 2026; 26-29 Nov left out)

Share of in-range collisions detected at the threshold that gives at most 1 false alarm per station per day / week / month **on the same nine days** (so optimistic). `k` = consecutive steps (or k of n). Rows on different district sets are not comparable with each other. Written by `06_valmd.py` from `validation.json`; scores in `work/scv_<name>.npy` (new variants) and `work/sc_<name>.dat` (baselines).

| detector | districts | collisions in range | 1 per day: share (rate, k) | 1 per week | 1 per month | inputs | train rows (positive) |
|---|---|---|---|---|---|---|---|
| `R1` classic rule R1: 1 - speed / usual | 3 4 5 6 7 8 10 11 12 | 717 | **27.3%** (0.781, k=2) | **12.7%** (0.125, k=1) | **5.4%** (0.033, k=2) |  |  |
| `R2` classic rule R2: 10-min fall, downstream not falling | 3 4 5 6 7 8 10 11 12 | 717 | **22.6%** (0.949, k=1) | **10.9%** (0.130, k=1) | **5.2%** (0.031, k=1) |  |  |
| `CA` California algorithm (basic) | 3 4 5 6 7 8 10 11 12 | 717 | **24.1%** (0.999, k=1) | **9.9%** (0.131, k=1) | **5.3%** (0.031, k=2) |  |  |
| `GB17` 2017 profile model, thresholds set again on these days | 3 4 5 6 7 8 10 11 12 | 717 | **31.7%** (0.821, k=1) | **17.0%** (0.143, k=1) | **8.5%** (0.030, k=2) |  |  |
| `PF17` 2017 profile-free model, thresholds set again on these days | 3 4 5 6 7 8 10 11 12 | 717 | **32.6%** (0.661, k=1) | **19.2%** (0.137, k=1) | **10.5%** (0.030, k=2) |  |  |
| `noD` new: without lanes (D) | 3 4 5 6 7 8 10 11 12 | 717 | **34.4%** (0.747, k=1) | **25.5%** (0.134, k=1) | **17.0%** (0.032, k=1) | 188 | None (None) |
| `noD_pers` new: without lanes (D) + persistence choice | 3 4 5 6 7 8 10 11 12 | 717 | **34.4%** (0.747, k=1) | **25.5%** (0.134, k=1) | **17.0%** (0.032, k=1) |  |  |
| `SEQ` sequence model (1-D convolution, 12 steps) | 3 4 5 6 7 8 10 11 12 | 717 | **33.6%** (0.541, k=1) | **22.7%** (0.141, k=2) | **13.8%** (0.030, k=1) |  | 640912 (41612) |
| `noD_rise1`  | 3 4 5 6 7 8 10 11 12 | 717 | **39.1%** (0.997, k=2) | **24.4%** (0.130, k=2) | **16.3%** (0.029, k=2) |  |  |
| `noD_plus1SEQ`  | 3 4 5 6 7 8 10 11 12 | 717 | **32.8%** (0.598, k=1) | **24.8%** (0.132, k=1) | **17.6%** (0.032, k=1) |  |  |
| `noD_rise3`  | 3 4 5 6 7 8 10 11 12 | 717 | **37.2%** (0.959, k=1) | **23.3%** (0.137, k=2) | **14.9%** (0.030, k=2) |  |  |
| `noD_plus0.5SEQ`  | 3 4 5 6 7 8 10 11 12 | 717 | **32.9%** (0.535, k=1) | **24.8%** (0.134, k=2) | **17.6%** (0.032, k=1) |  |  |
