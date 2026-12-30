# Validation numbers (22-30 Nov 2026)

Share of in-range collisions detected at the threshold that gives at most 1 false alarm per station per day / week / month **on the same nine days** (so optimistic). `k` = consecutive steps (or k of n). Rows on different district sets are not comparable with each other. Written by `06_valmd.py` from `validation.json`; scores in `work/scv_<name>.npy` (new variants) and `work/sc_<name>.dat` (baselines).

| detector | districts | collisions in range | 1 per day: share (rate, k) | 1 per week | 1 per month | inputs | train rows (positive) |
|---|---|---|---|---|---|---|---|
| `ALL` new: all input groups A-F | 4 7 12 | 522 | **34.1%** (0.817, k=1) | **25.9%** (0.138, k=1) | **16.5%** (0.033, k=1) | 229 | 371658 (21659) |
| `noD` new: without lanes (D) | 4 7 12 | 522 | **36.0%** (0.690, k=1) | **24.5%** (0.134, k=1) | **15.9%** (0.028, k=1) | 188 | 371658 (21659) |
| `R1` classic rule R1: 1 - speed / usual | 4 7 12 | 522 | **28.9%** (0.852, k=1) | **14.8%** (0.136, k=1) | **6.3%** (0.031, k=1) |  |  |
| `R2` classic rule R2: 10-min fall, downstream not falling | 4 7 12 | 522 | **23.2%** (0.935, k=1) | **11.1%** (0.136, k=1) | **7.1%** (0.031, k=2) |  |  |
| `CA` California algorithm (basic) | 4 7 12 | 522 | **24.9%** (0.947, k=1) | **9.8%** (0.139, k=1) | **5.7%** (0.032, k=2) |  |  |
| `GB17` 2017 profile model, thresholds set again on these days | 4 7 12 | 522 | **32.6%** (0.825, k=1) | **17.4%** (0.135, k=1) | **10.0%** (0.033, k=1) |  |  |
| `PF17` 2017 profile-free model, thresholds set again on these days | 4 7 12 | 522 | **33.7%** (0.735, k=1) | **18.6%** (0.139, k=1) | **10.0%** (0.032, k=1) |  |  |
