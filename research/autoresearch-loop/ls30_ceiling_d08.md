# 30-second per-lane data against 5-minute data: district 8, 12 midweek days of November 2026

Collisions with data both ways: **245**; placebo windows (same stations and clock, other days, no recorded crash): 2258.
Old ceiling rule (speed 20% under usual at a near station, 5-minute data): collisions 46.1%, placebo 25.0%.

Share of collisions visible when the threshold lets through 16% / 5% / 1% of placebo windows (95% interval over collisions):

| statistic | data | AUC | visible at 16% | at 5% | at 1% |
|---|---|---|---|---|---|
| A2_speed_fall | 5 min station | 0.662 | 35.1% (29-41) | 20.0% (15-26) | 4.9% (2-9) |
| B_occ_rise | 5 min station | 0.648 | 39.6% (33-45) | 16.7% (12-22) | 4.9% (2-8) |
| C_flow_short | 5 min station | 0.672 | 43.3% (38-51) | 30.6% (26-38) | 9.0% (5-16) |
| D_lane_spread5 | 5 min lanes | 0.531 | 20.4% (16-26) | 11.8% (8-15) | 2.0% (0-5) |
| E_lane_share5 | 5 min lanes | 0.597 | 31.4% (26-36) | 9.8% (7-16) | 1.2% (0-3) |
| F_blocked_lane30 | 30 s lanes | 0.585 | 34.7% (29-41) | 17.1% (11-24) | 2.4% (1-6) |
| G_stopped30 | 30 s lanes | 0.555 | 29.4% (12-36) | 5.7% (3-11) | 1.2% (0-3) |
| H_lane_spread30 | 30 s lanes | 0.483 | 19.2% (15-24) | 5.3% (3-8) | 2.4% (0-4) |
| I1_flow_drop30 | 30 s lanes | 0.609 | 36.7% (31-44) | 22.4% (19-29) | 10.2% (6-14) |
| I2_occ_jump30 | 30 s lanes | 0.628 | 36.3% (31-43) | 13.5% (9-19) | 5.3% (2-9) |
| J_lane_chi30 | 30 s lanes | 0.659 | 38.4% (31-46) | 14.3% (9-20) | 0.4% (0-4) |
| **combined: 5min_station** | logistic, out of fold | 0.691 | 47.3% (42-55) | 30.2% (21-37) | 7.3% (4-11) |
| **combined: 5min_lanes** | logistic, out of fold | 0.689 | 47.8% (42-55) | 27.3% (20-36) | 6.1% (3-11) |
| **combined: 30s** | logistic, out of fold | 0.681 | 47.3% (40-53) | 23.3% (18-30) | 9.0% (5-13) |
| **combined: all** | logistic, out of fold | 0.713 | 52.2% (45-58) | 30.6% (25-37) | 9.8% (4-16) |

Paired difference, all statistics minus the 5-minute ones (station + lanes), points (95% interval):

- at 16% placebo: +4.5 (-0.8 to +7.8); against 5-minute station only: +4.9 (-1.2 to +8.2)
- at 5% placebo: +3.3 (-3.3 to +9.8); against 5-minute station only: +0.4 (-4.9 to +9.0)
- at 1% placebo: +3.7 (-2.0 to +9.4); against 5-minute station only: +2.4 (-2.9 to +9.0)

Any single 5-minute statistic over its 5% placebo threshold: collisions 47.3%, placebo 14.6%. Any single 30-second statistic: collisions 43.7%, placebo 19.3%. Hidden from every 5-minute statistic but shown by a 30-second one: collisions 12.2%, placebo 10.9%.
