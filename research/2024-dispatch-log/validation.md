# Validation (1-30 November 2024)

Collisions logged in the span: 16030; with a mainline sensor within 800 m on the same route and direction: 12399; **in range** (a near sensor reporting): **9562**. Second-label incidents in range: 12964.
Sensor-days with a speed value: 203834; clear (no incident of any type within 3 km and 90 min): 164816 (81%).

Share of in-range collisions detected, wide window (-15 to +30 min); in brackets the narrow window (0 to +30). Thresholds chosen here; `fa` = false alarms per sensor per day by the main definition, `strict` = alarms without a near collision per sensor per day.

| detector | level | share wide (narrow) | no skill a2 | no skill a1 | fa | strict | setting |
|---|---|---|---|---|---|---|---|
| GB | day | 32.6% (25.9%) | 14.6% | 10.4% | 0.682 | 0.971 | th=0.468, k=1 |
| GB | week | 23.4% (20.5%) | 4.2% | 3.1% | 0.130 | 0.234 | th=1.622, k=1 |
| GB | month | 14.9% (13.8%) | 1.3% | 1.1% | 0.032 | 0.069 | th=1.958, k=2 |
| GBnf | day | 31.7% (25.5%) | 13.7% | 9.7% | 0.609 | 0.878 | th=0.557, k=1 |
| GBnf | week | 23.0% (19.8%) | 4.9% | 3.3% | 0.142 | 0.247 | th=1.525, k=1 |
| GBnf | month | 13.3% (12.2%) | 1.3% | 0.9% | 0.029 | 0.061 | th=1.946, k=2 |
| R1 | day | 26.3% (19.5%) | 11.9% | 9.6% | 0.954 | 1.148 | th=0.151, k=1 |
| R1 | week | 11.2% (9.7%) | 3.0% | 2.0% | 0.139 | 0.196 | th=0.482, k=1 |
| R1 | month | 4.7% (4.0%) | 0.8% | 0.5% | 0.033 | 0.050 | th=0.684, k=1 |
| R2 | day | 21.9% (16.5%) | 9.8% | 8.1% | 0.861 | 1.005 | th=10.281, k=1 |
| R2 | week | 8.2% (6.7%) | 2.0% | 1.5% | 0.141 | 0.174 | th=21.609, k=1 |
| R2 | month | 2.7% (2.3%) | 0.3% | 0.3% | 0.030 | 0.037 | th=31.031, k=1 |
| CA | day | 20.7% (16.0%) | 10.9% | 7.9% | 0.964 | 1.068 | T=[0.03, 0.3, -9.0] |
| CA | week | 10.1% (8.1%) | 3.1% | 1.7% | 0.130 | 0.171 | T=[0.15, 0.3, -9.0] |
| CA | month | 4.8% (3.9%) | 0.9% | 0.4% | 0.029 | 0.041 | T=[0.1, 0.5, 0.4] |

**The model** (most validation collisions at the weekly level among ['GB', 'GBnf']): **GB**.

Ceiling on validation: speed 20% under usual at a near sensor in the wide window for 35.4% of in-range collisions (same places and clock on other weeks: 17.7%); any of speed, occupancy, flow away from usual: 54.3% (other weeks 34.3%).

