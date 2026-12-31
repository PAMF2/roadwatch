# 30-second per-lane data against 5-minute data: district 12, 15 midweek days of November 2026

Collisions with data both ways: **297**; placebo windows (same stations and clock, other days, no recorded crash): 3915.
Old ceiling rule (speed 20% under usual at a near station, 5-minute data): collisions 47.5%, placebo 21.9%.

Share of collisions visible when the threshold lets through 16% / 5% / 1% of placebo windows (95% interval over collisions):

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

Paired difference, all statistics minus the 5-minute ones (station + lanes), points (95% interval):

- at 16% placebo: -0.7 (-4.4 to +4.0); against 5-minute station only: +1.0 (-3.4 to +5.4)
- at 5% placebo: +5.7 (+1.7 to +10.1); against 5-minute station only: +9.1 (+4.0 to +13.8)
- at 1% placebo: +2.0 (-1.3 to +7.7); against 5-minute station only: +2.7 (-1.0 to +8.8)

Any single 5-minute statistic over its 5% placebo threshold: collisions 39.7%, placebo 17.6%. Any single 30-second statistic: collisions 49.2%, placebo 21.4%. Hidden from every 5-minute statistic but shown by a 30-second one: collisions 19.5%, placebo 12.9%.
