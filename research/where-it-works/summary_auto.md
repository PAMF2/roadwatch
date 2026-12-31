## Verdicts on the confirmation periods (22 primary contrasts, Holm-adjusted)

Found shares are at the weekly level (1 false alarm per station per week). pts = percentage points; x = ratio of rates. Interval: bootstrap over days.

| # | primary contrast (base) | predicted | discovery | **confirmation** (95% interval) | raw p | Holm p | verdict |
|---|---|---|---|---|---|---|---|
| H1 | dense minus other states (2024) | >= +10 pts | +5.0 | **+8.2 (+5.8 to +10.5) pts** | < 0.0001 | < 0.0001 | **supported**, smaller than predicted |
| H2 | ambulance en route minus no injury (2024) | >= +5 pts | +14.3 | **+16.9 (+12.8 to +21.0) pts** | < 0.0001 | < 0.0001 | **supported** |
| H3 | slope of found share per 100 m (0-800 m) (2024) | about -1 pt per 100 m | -1.43 | **-1.68 (-2.17 to -1.18) pts per 100 m** | < 0.0001 | < 0.0001 | **supported** |
| H4 | 4+ lanes minus 2-3 lanes (2026) | >= +5 pts | +12.4 | **+8.4 (+1.6 to +14.9) pts** | 0.026 | 0.129 | undecided |
| H5 | rush hour minus other hours (2024) | >= +5 pts | +10.7 | **+10.0 (+7.2 to +12.8) pts** | < 0.0001 | < 0.0001 | **supported** |
| H6 | false-alarm rate, wet hours / dry hours (2024) | >= x1.5 | x1.36 | **x0.90 (x0.49 to x1.35)** | 0.695 | 1.000 | undecided |
| H7 | rear end minus hit object (2026) | >= +5 pts | +8.6 | **+9.3 (+4.4 to +14.5) pts** | 0.0027 | 0.019 | **supported** |
| H8 | found share, window on the notification time minus window on the recorded time (paired) (2026) | > 0 | -1.3 | **-0.7 (-1.4 to +0.1) pts** | 0.070 | 0.278 | undecided |
| H9 | share of false alarms from the discovery worst 5% of stations (2026) | >= 25% | 33.4% | **17.8% (16.3% to 19.4%)** | < 0.0001 | < 0.0001 | **supported**, smaller than predicted |
| H10 | false-alarm rate, bottleneck hours / elsewhere (2026) | >= x3 | x8.55 | **x7.25 (x5.99 to x8.79)** | < 0.0001 | < 0.0001 | **supported** |
| H11 | alarms matching no collision, near an open construction or maintenance log / same sensors and clock in other weeks (2024) | >= x2 | x2.40 | **x1.72 (x1.14 to x2.59)** | 0.012 | 0.073 | undecided |
| H12 | false-alarm rate, holiday days / other weekdays (2024) | >= x1.3 | x0.29 | **x0.34 (x0.28 to x0.41)** | < 0.0001 | < 0.0001 | **refuted** (opposite direction) |
| H13 | false-alarm rate, 50-99% observed / 100% observed (2026) | >= x2 | x1.54 | **x1.65 (x1.58 to x1.75)** | < 0.0001 | < 0.0001 | **supported**, smaller than predicted |
| H14 | collisions 0.5-5 mi upstream, 30-60 min after an alarm / same place and clock in other weeks (2024) | > x1.5 | x1.49 | **x1.58 (x1.34 to x1.82)** | < 0.0001 | < 0.0001 | **supported** |
| H15 | alarms with nothing logged before: followed by a logged incident within 3 km and 60 min / other weeks (2024) | > x1.5 | x1.40 | **x1.46 (x1.36 to x1.56)** | < 0.0001 | < 0.0001 | **supported**, smaller than predicted |
| H16 | rank correlation of the highest score in the window with the logged duration (2024) | rho >= 0.15 | 0.06 | **0.06 (0.03 to 0.08)** | < 0.0001 | 0.0003 | **refuted** |
| H17 | only upstream minus only downstream (2024) | >= +5 pts | -0.3 | **+0.4 (-2.3 to +3.2) pts** | 0.770 | 1.000 | undecided |
| H18 | share of missed collisions with no visible change (2024) | >= 60% | 56.9% | **57.0% (54.5% to 59.6%)** | < 0.0001 | < 0.0001 | **supported**, smaller than predicted |
| H19 | rank correlation of district false-alarm rates, discovery against confirmation (2026) | rho >= 0.7 | n/a | **0.92** | 0.0018 | 0.014 | **supported** |
| H20 | 2+ stations minus 1 (2024) | >= +5 pts | +13.4 | **+14.3 (+12.5 to +16.1) pts** | < 0.0001 | < 0.0001 | **supported** |
| H21 | share of alarms matching a collision: corroborated / isolated (2026) | >= x1.5 | x3.01 | **x2.49 (x2.02 to x3.04)** | < 0.0001 | < 0.0001 | **supported** |
| H22 | downstream already slow: false alarms minus matching alarms (2026) | > 0 | +9.4 | **+3.5 (-0.2 to +6.9) pts** | 0.074 | 0.278 | undecided |

## Domains, base 2026 (frozen on discovery, read on confirmation: 1980 collisions in range, 728 with injury or death)

- **X (rule of the plan)**: collision within 400 m of a measuring station; 2 or more measuring stations within 800 m.
- **X2 (traffic domain, amended rule; can gate alarms)**: not congested before (speed >= 50 mph); 4 or more lanes; 2 or more measuring stations within 800 m.
- **X3 (which collisions; cannot gate)**: not sparse (occupancy >= 3% or speed < 50 mph); tow away; 4 or more lanes.
- **Z (do not trust)**: light traffic before (speed >= 50 mph, occupancy < 7%); 3 lanes or fewer.

| domain | level | collisions (share of all / of severe) | found, alarms of the domain (interval) | found, discovery | false alarms per station-day inside (interval) | event precision (interval), events per day |
|---|---|---|---|---|---|---|
| everywhere | day | 1980 | 36.0% (33.9% to 38.2%) | 33.7% | 1.038 (0.825 to 1.275) | 1.6% (1.4% to 1.8%), 3004 |
| everywhere | week | 1980 | 29.3% (27.7% to 31.1%) | 24.5% | 0.189 (0.143 to 0.248) | 6.0% (5.3% to 6.9%), 645 |
| everywhere | month | 1980 | 19.6% (17.8% to 21.3%) | 16.5% | 0.045 (0.036 to 0.056) | 14.2% (12.9% to 15.7%), 178 |
| X, frozen thresholds | day | 777 (39.2% / 39.8%) | 40.9% (37.6% to 44.4%) | 41.7% | 1.038 (0.825 to 1.275) | 1.6% (1.4% to 1.8%), 3004 |
| X, frozen thresholds | week | 777 (39.2% / 39.8%) | 34.4% (32.0% to 36.9%) | 29.0% | 0.189 (0.143 to 0.248) | 6.0% (5.3% to 6.9%), 645 |
| X, frozen thresholds | month | 777 (39.2% / 39.8%) | 24.2% (21.8% to 26.4%) | 21.2% | 0.045 (0.036 to 0.056) | 14.2% (12.9% to 15.7%), 178 |
| X, thresholds re-set inside on discovery | day | 777 (39.2% / 39.8%) | 44.5% (40.3% to 48.5%) | 42.2% | 0.765 (0.597 to 0.952) | 2.3% (2.0% to 2.5%), 2266 |
| X, thresholds re-set inside on discovery | week | 777 (39.2% / 39.8%) | 36.2% (33.0% to 39.6%) | 29.8% | 0.246 (0.186 to 0.322) | 5.0% (4.4% to 5.8%), 823 |
| X, thresholds re-set inside on discovery | month | 777 (39.2% / 39.8%) | 25.1% (23.1% to 26.9%) | 21.5% | 0.053 (0.041 to 0.067) | 13.1% (11.8% to 14.6%), 206 |
| outside X, frozen thresholds (any alarm) | day | 1203 (60.8% / 60.2%) | 32.8% (29.6% to 35.8%) | 28.9% | 1.038 | 1.6%, 3004 |
| outside X, frozen thresholds (any alarm) | week | 1203 (60.8% / 60.2%) | 26.1% (24.3% to 28.1%) | 21.8% | 0.189 | 6.0%, 645 |
| outside X, frozen thresholds (any alarm) | month | 1203 (60.8% / 60.2%) | 16.6% (14.8% to 18.4%) | 13.7% | 0.045 | 14.2%, 178 |
| outside X, its own confirmation curve read at exactly 1 per day / week / month (description) | | | 33.3% / 24.5% / 14.5% | | | |
| outside X, read at the rates obtained inside with the re-set thresholds (day / week / month; description) | | | 33.5% / 28.0% / 17.8% | | | |
| X + a neighbour also over the weekly threshold | week | | 28.1% (25.3% to 30.5%) | 23.6% | 0.120 | 10.3% (8.6% to 12.2%), 286 |
| X + a neighbour also over the weekly threshold | month | | 22.7% (20.3% to 25.2%) | 20.2% | 0.041 | 15.4% (13.7% to 17.4%), 154 |
| X, highest-precision setting of discovery (score >= 4.05, plain; discovery precision 48.9% on 47 events) | | | 3.3% (2.6% to 4.1%) of all collisions | | | 39.1% (32.0% to 45.9%), 11.1 (156 events) |
| X2, frozen thresholds | day | 372 (18.8% / 19.4%) | 51.1% (44.7% to 57.1%) | 45.0% | 1.618 (1.277 to 2.040) | 1.5% (1.3% to 1.7%), 1730 |
| X2, frozen thresholds | week | 372 (18.8% / 19.4%) | 37.4% (32.1% to 42.8%) | 33.3% | 0.271 (0.201 to 0.379) | 5.3% (4.4% to 6.6%), 351 |
| X2, frozen thresholds | month | 372 (18.8% / 19.4%) | 27.2% (21.6% to 32.6%) | 21.7% | 0.070 (0.056 to 0.088) | 12.7% (11.0% to 15.0%), 101 |
| X2, thresholds re-set inside on discovery | day | 372 (18.8% / 19.4%) | 48.7% (42.8% to 54.9%) | 46.7% | 0.954 (0.733 to 1.253) | 2.3% (2.0% to 2.6%), 1096 |
| X2, thresholds re-set inside on discovery | week | 372 (18.8% / 19.4%) | 37.1% (31.6% to 42.6%) | 32.9% | 0.248 (0.183 to 0.347) | 5.7% (4.6% to 7.0%), 322 |
| X2, thresholds re-set inside on discovery | month | 372 (18.8% / 19.4%) | 24.2% (19.1% to 29.4%) | 20.4% | 0.060 (0.049 to 0.075) | 13.3% (11.8% to 15.6%), 89 |
| outside X2, frozen thresholds (any alarm) | day | 1608 (81.2% / 80.6%) | 32.0% (29.8% to 34.3%) | 29.5% | 0.717 | 1.5%, 1634 |
| outside X2, frozen thresholds (any alarm) | week | 1608 (81.2% / 80.6%) | 27.3% (26.0% to 28.6%) | 21.7% | 0.144 | 6.0%, 382 |
| outside X2, frozen thresholds (any alarm) | month | 1608 (81.2% / 80.6%) | 17.5% (16.0% to 19.0%) | 14.4% | 0.031 | 14.0%, 101 |
| X2 + a neighbour also over the weekly threshold | week | | 29.8% (25.9% to 34.4%) | 26.7% | 0.178 | 8.1% (6.5% to 10.3%), 176 |
| X2 + a neighbour also over the weekly threshold | month | | 24.5% (19.4% to 30.1%) | 20.0% | 0.064 | 13.5% (11.6% to 16.1%), 88 |
| X2, highest-precision setting of discovery (score >= 3.90, plain; discovery precision 41.7% on 36 events) | | | 2.0% (1.3% to 2.6%) of all collisions | | | 32.1% (23.1% to 43.0%), 8.0 (112 events) |
| Z do not trust (any alarm) | day | 309 (15.6% / 14.0%) | 19.7% (16.1% to 24.2%) | 16.7% | 0.181 | 1.3%, 379 |
| Z do not trust (any alarm) | week | 309 (15.6% / 14.0%) | 10.7% (8.0% to 14.2%) | 10.0% | 0.022 | 4.1%, 56 |
| Z do not trust (any alarm) | month | 309 (15.6% / 14.0%) | 6.8% (3.7% to 10.9%) | 5.7% | 0.004 | 11.4%, 13 |
| X3 (any alarm) | day | 326 (16.5%) | 53.1% (45.3% to 60.9%) | 51.9% | | rest of the collisions: 32.6% (29.8% to 35.3%) |
| X3 (any alarm) | week | 326 (16.5%) | 54.0% (47.4% to 61.7%) | 50.4% | | rest of the collisions: 24.5% (22.6% to 26.1%) |
| X3 (any alarm) | month | 326 (16.5%) | 39.9% (36.6% to 44.1%) | 35.3% | | rest of the collisions: 15.6% (13.6% to 17.4%) |

### Fixes, base 2026, confirmation (weekly level)

"Frozen curve at the same rate" = what the unchanged detector finds when its single threshold is moved to give the same false-alarm rate (read from its confirmation curve). A fix is worth having only if it finds more than that.

| fix (defined on discovery) | found (interval) | change, pts (interval) | false alarms per station-day (change) | frozen curve at the same rate | fix minus curve, pts | event precision, events per day | severe found |
|---|---|---|---|---|---|---|---|
| frozen detector, weekly level | 29.3% (27.7% to 31.1%) | +0.0 (+0.0 to +0.0) | 0.189 (+0%) | 29.2% | +0.2 | 6.0%, 645 | 41.1% |
| drop the worst 5% stations | 26.2% (24.4% to 28.0%) | -3.2 (-4.2 to -2.3) | 0.155 (-18%) | 28.0% | -1.8 | 6.2%, 560 | 37.2% |
| worst 5% stations at the monthly threshold | 28.6% (26.7% to 30.5%) | -0.8 (-1.4 to -0.1) | 0.163 (-14%) | 28.3% | +0.3 | 6.6%, 575 | 40.7% |
| gate: no alarm in a recurring bottleneck hour | 22.9% (21.5% to 24.5%) | -6.4 (-7.6 to -5.2) | 0.141 (-26%) | 27.4% | -4.5 | 5.9%, 509 | 32.3% |
| gate: no alarm when already congested before | 20.1% (18.2% to 21.9%) | -9.3 (-10.7 to -7.5) | 0.126 (-33%) | 26.7% | -6.7 | 5.7%, 455 | 28.7% |
| gate: no alarm when congested before in a bottleneck hour | 24.8% (23.2% to 26.3%) | -4.5 (-5.7 to -3.4) | 0.155 (-18%) | 28.0% | -3.2 | 5.9%, 551 | 35.6% |
| show only alarms inside the traffic domain X2 (frozen weekly threshold) | 14.3% (12.2% to 16.5%) | -15.1 (-16.9 to -12.8) | 0.096 (-49%) | 25.0% | -10.7 | 5.3%, 351 | 20.6% |
| only inside X2, at its own weekly threshold | 14.0% (11.9% to 16.2%) | -15.4 (-17.1 to -13.3) | 0.088 (-53%) | 24.4% | -10.4 | 5.7%, 322 | 20.1% |
| two tiers: X2 at its own weekly threshold, elsewhere the monthly threshold | 23.2% (21.3% to 25.1%) | -6.1 (-7.4 to -4.8) | 0.108 (-43%) | 25.7% | -2.5 | 7.9%, 384 | 35.0% |
| require a neighbour over the threshold within 15 min | 22.7% (21.1% to 24.5%) | -6.7 (-8.1 to -5.6) | 0.122 (-36%) | 26.5% | -3.8 | 10.0%, 299 | 32.1% |
| neighbour rule and drop the worst 5% stations | 20.2% (18.5% to 22.0%) | -9.1 (-10.5 to -8.0) | 0.101 (-46%) | 25.3% | -5.1 | 9.7%, 275 | 29.3% |
| thresholds per district (1 per station-week in each, set on discovery) | 29.2% (27.3% to 31.2%) | -0.1 (-0.9 to +0.6) | 0.231 (+22%) | 30.7% | -1.5 | 5.2%, 750 | 41.2% |

### Score as a severity rank, base 2026, confirmation: collisions in range by the highest score in their window

| score band | collisions | injured or killed | tow away | minutes slow at the nearest station in the next 90 |
|---|---|---|---|---|
| under the weekly threshold | 1351 | 29.9% | 24.4% | 16 |
| weekly to monthly | 234 | 41.9% | 37.2% | 38 |
| monthly to monthly + 1 | 164 | 54.9% | 47.6% | 46 |
| above monthly + 1 | 231 | 58.9% | 52.8% | 47 |

### Event precision against the score, base 2026, confirmation

| score threshold | everywhere: events per day | precision | found | inside X2: events per day | precision | found (of all collisions) |
|---|---|---|---|---|---|---|
| 0.67 | 590.4 | 6.4% (5.6% to 7.5%) | 28.6% | 321.9 | 5.7% (4.6% to 7.0%) | 14.0% |
| 0.91 | 425.8 | 8.2% (7.0% to 9.5%) | 26.5% | 232.4 | 7.2% (5.8% to 9.0%) | 12.9% |
| 1.16 | 317.7 | 10.1% (8.6% to 11.7%) | 24.4% | 174.6 | 9.0% (7.3% to 11.1%) | 12.1% |
| 1.40 | 235.8 | 12.1% (10.7% to 13.7%) | 21.7% | 130.4 | 10.7% (9.0% to 12.9%) | 10.7% |
| 1.65 | 176.9 | 14.3% (13.0% to 15.9%) | 19.6% | 100.2 | 12.8% (11.1% to 15.1%) | 10.0% |
| 1.90 | 138.2 | 16.5% (15.0% to 18.1%) | 17.5% | 80.9 | 14.0% (12.5% to 15.9%) | 8.7% |
| 2.14 | 109.6 | 18.6% (16.4% to 20.7%) | 15.4% | 63.9 | 15.2% (13.0% to 17.7%) | 7.4% |
| 2.39 | 85.6 | 20.2% (17.5% to 23.3%) | 13.0% | 48.8 | 16.3% (13.5% to 19.8%) | 5.9% |
| 2.63 | 67.5 | 23.2% (20.0% to 27.1%) | 11.7% | 37.6 | 18.4% (14.7% to 22.6%) | 5.1% |
| 2.88 | 54.4 | 24.4% (20.8% to 28.7%) | 10.1% | 30.2 | 19.4% (15.7% to 23.9%) | 4.4% |
| 3.15 | 41.2 | 27.9% (24.2% to 32.4%) | 8.7% | 21.7 | 22.0% (17.3% to 27.1%) | 3.6% |
| 3.45 | 28.4 | 32.2% (27.8% to 37.0%) | 7.0% | 14.4 | 27.7% (21.6% to 34.7%) | 3.0% |
| 3.75 | 18.2 | 33.7% (27.6% to 39.4%) | 4.7% | 9.8 | 27.7% (19.8% to 36.4%) | 2.1% |
| 4.05 | 11.1 | 39.1% (32.0% to 45.9%) | 3.3% | 6.1 | 33.7% (23.6% to 44.4%) | 1.6% |
| 4.35 | 6.1 | 44.7% (37.5% to 52.9%) | 2.1% | 3.4 | 44.7% (34.9% to 54.2%) | 1.2% |
| 4.65 | 2.2 | 45.2% (27.3% to 63.6%) | 0.8% | 1.3 | 44.4% (10.0% to 73.3%) | 0.5% |

## Domains, base 2024 (frozen on discovery, read on confirmation: 9774 collisions in range, 1785 with an ambulance en route)

- **X (rule of the plan)**: collision within 400 m of a measuring station; 2 or more measuring stations within 800 m.
- **X2 (traffic domain, amended rule; can gate alarms)**: 05:00-19:00; collision within 400 m of a measuring station; 2 or more measuring stations within 800 m.
- **X3 (which collisions; cannot gate)**: ambulance en route (1179); not sparse (occupancy >= 3% or speed < 50 mph); 05:00-19:00.
- **Z (do not trust)**: light traffic before (speed >= 50 mph, occupancy < 7%); 19:00-05:00.

| domain | level | collisions (share of all / of severe) | found, alarms of the domain (interval) | found, discovery | false alarms per station-day inside (interval) | event precision (interval), events per day |
|---|---|---|---|---|---|---|
| everywhere | day | 9774 | 31.4% (29.6% to 33.1%) | 32.6% | 0.622 (0.534 to 0.716) | 3.7% (3.5% to 3.9%), 2409 |
| everywhere | week | 9774 | 22.5% (20.7% to 24.3%) | 23.4% | 0.112 (0.091 to 0.132) | 8.8% (8.3% to 9.3%), 629 |
| everywhere | month | 9774 | 14.9% (13.4% to 16.4%) | 14.9% | 0.029 (0.024 to 0.034) | 16.6% (15.4% to 17.8%), 205 |
| X, frozen thresholds | day | 5682 (58.1% / 56.5%) | 37.2% (35.2% to 39.0%) | 38.0% | 0.622 (0.534 to 0.716) | 3.7% (3.5% to 3.9%), 2409 |
| X, frozen thresholds | week | 5682 (58.1% / 56.5%) | 27.6% (25.3% to 29.8%) | 27.9% | 0.112 (0.091 to 0.132) | 8.8% (8.3% to 9.3%), 629 |
| X, frozen thresholds | month | 5682 (58.1% / 56.5%) | 19.0% (17.1% to 20.7%) | 17.6% | 0.029 (0.024 to 0.034) | 16.6% (15.4% to 17.8%), 205 |
| X, thresholds re-set inside on discovery | day | 5682 (58.1% / 56.5%) | 37.1% (35.0% to 39.1%) | 38.0% | 0.604 (0.517 to 0.697) | 3.8% (3.6% to 4.0%), 2349 |
| X, thresholds re-set inside on discovery | week | 5682 (58.1% / 56.5%) | 27.5% (25.3% to 29.8%) | 27.9% | 0.111 (0.091 to 0.131) | 8.8% (8.3% to 9.3%), 626 |
| X, thresholds re-set inside on discovery | month | 5682 (58.1% / 56.5%) | 19.1% (17.3% to 20.9%) | 17.5% | 0.027 (0.023 to 0.032) | 16.8% (15.7% to 17.9%), 205 |
| outside X, frozen thresholds (any alarm) | day | 4092 (41.9% / 43.5%) | 23.3% (21.4% to 25.1%) | 25.0% | 0.622 | 3.7%, 2409 |
| outside X, frozen thresholds (any alarm) | week | 4092 (41.9% / 43.5%) | 15.6% (14.0% to 17.0%) | 17.1% | 0.112 | 8.8%, 629 |
| outside X, frozen thresholds (any alarm) | month | 4092 (41.9% / 43.5%) | 9.2% (7.8% to 10.6%) | 11.1% | 0.029 | 16.6%, 205 |
| outside X, its own confirmation curve read at exactly 1 per day / week / month (description) | | | n/a / 17.0% / 9.9% | | | |
| outside X, read at the rates obtained inside with the re-set thresholds (day / week / month; description) | | | 23.9% / 15.5% / 9.3% | | | |
| X + a neighbour also over the weekly threshold | week | | 24.0% (21.8% to 26.3%) | 24.0% | 0.075 | 14.4% (13.5% to 15.4%), 318 |
| X + a neighbour also over the weekly threshold | month | | 18.6% (16.8% to 20.3%) | 17.3% | 0.026 | 18.6% (17.2% to 20.0%), 177 |
| X, highest-precision setting of discovery (score >= 4.00, corroborated; discovery precision 31.6% on 1315 events) | | | 5.7% (4.9% to 6.5%) of all collisions | | | 31.2% (27.9% to 34.1%), 40.4 (1252 events) |
| X2, frozen thresholds | day | 4413 (45.2% / 41.9%) | 41.4% (39.3% to 43.2%) | 42.1% | 0.999 (0.839 to 1.167) | 3.6% (3.4% to 3.9%), 2116 |
| X2, frozen thresholds | week | 4413 (45.2% / 41.9%) | 31.6% (29.0% to 34.0%) | 31.3% | 0.178 (0.144 to 0.213) | 8.6% (8.1% to 9.1%), 557 |
| X2, frozen thresholds | month | 4413 (45.2% / 41.9%) | 22.3% (20.2% to 24.1%) | 19.6% | 0.044 (0.037 to 0.053) | 16.8% (15.6% to 18.0%), 179 |
| X2, thresholds re-set inside on discovery | day | 4413 (45.2% / 41.9%) | 42.9% (39.8% to 45.6%) | 41.8% | 0.831 (0.688 to 0.980) | 4.2% (3.9% to 4.4%), 1848 |
| X2, thresholds re-set inside on discovery | week | 4413 (45.2% / 41.9%) | 27.9% (25.5% to 30.1%) | 27.7% | 0.118 (0.097 to 0.140) | 10.5% (9.9% to 11.2%), 398 |
| X2, thresholds re-set inside on discovery | month | 4413 (45.2% / 41.9%) | 19.3% (17.4% to 21.0%) | 17.0% | 0.028 (0.023 to 0.032) | 19.1% (17.6% to 20.5%), 134 |
| outside X2, frozen thresholds (any alarm) | day | 5361 (54.8% / 58.1%) | 22.9% (21.3% to 24.4%) | 24.3% | 0.158 | 4.2%, 307 |
| outside X2, frozen thresholds (any alarm) | week | 5361 (54.8% / 58.1%) | 14.9% (13.6% to 16.1%) | 16.5% | 0.031 | 10.0%, 75 |
| outside X2, frozen thresholds (any alarm) | month | 5361 (54.8% / 58.1%) | 8.7% (7.5% to 9.8%) | 10.8% | 0.009 | 15.1%, 27 |
| X2 + a neighbour also over the weekly threshold | week | | 27.8% (25.4% to 30.2%) | 26.9% | 0.120 | 14.2% (13.3% to 15.1%), 281 |
| X2 + a neighbour also over the weekly threshold | month | | 21.9% (19.9% to 23.7%) | 19.3% | 0.040 | 18.8% (17.4% to 20.2%), 155 |
| X2, highest-precision setting of discovery (score >= 4.00, corroborated; discovery precision 32.3% on 1108 events) | | | 5.2% (4.3% to 6.0%) of all collisions | | | 32.2% (28.7% to 35.4%), 34.5 (1068 events) |
| Z do not trust (any alarm) | day | 1755 (18.0% / 23.0%) | 14.1% (12.0% to 16.1%) | 13.2% | 0.090 | 4.7%, 173 |
| Z do not trust (any alarm) | week | 1755 (18.0% / 23.0%) | 7.8% (6.3% to 9.3%) | 7.8% | 0.016 | 11.5%, 39 |
| Z do not trust (any alarm) | month | 1755 (18.0% / 23.0%) | 3.8% (2.8% to 4.7%) | 3.8% | 0.005 | 16.0%, 14 |
| X3 (any alarm) | day | 1212 (12.4%) | 47.1% (43.7% to 50.3%) | 47.6% | | rest of the collisions: 29.2% (27.3% to 31.1%) |
| X3 (any alarm) | week | 1212 (12.4%) | 43.8% (39.3% to 47.8%) | 43.6% | | rest of the collisions: 19.5% (17.8% to 21.3%) |
| X3 (any alarm) | month | 1212 (12.4%) | 34.7% (30.7% to 38.2%) | 33.7% | | rest of the collisions: 12.1% (10.7% to 13.4%) |

### Fixes, base 2024, confirmation (weekly level)

"Frozen curve at the same rate" = what the unchanged detector finds when its single threshold is moved to give the same false-alarm rate (read from its confirmation curve). A fix is worth having only if it finds more than that.

| fix (defined on discovery) | found (interval) | change, pts (interval) | false alarms per station-day (change) | frozen curve at the same rate | fix minus curve, pts | event precision, events per day | severe found |
|---|---|---|---|---|---|---|---|
| frozen detector, weekly level | 22.5% (20.7% to 24.3%) | +0.0 (+0.0 to +0.0) | 0.112 (+0%) | 22.4% | +0.1 | 8.8%, 629 | 34.3% |
| drop the worst 5% stations | 19.8% (18.2% to 21.4%) | -2.7 (-3.2 to -2.3) | 0.081 (-27%) | 20.4% | -0.6 | 9.5%, 501 | 31.3% |
| worst 5% stations at the monthly threshold | 21.4% (19.5% to 23.2%) | -1.1 (-1.5 to -0.9) | 0.089 (-21%) | 21.0% | +0.4 | 9.8%, 524 | 33.4% |
| gate: no alarm in a recurring bottleneck hour | 15.6% (14.6% to 16.5%) | -7.0 (-8.1 to -5.8) | 0.067 (-40%) | 19.2% | -3.6 | 9.3%, 410 | 24.7% |
| gate: no alarm when already congested before | 14.9% (13.8% to 15.9%) | -7.7 (-9.1 to -6.2) | 0.063 (-44%) | 18.8% | -4.0 | 9.5%, 385 | 24.5% |
| gate: no alarm when congested before in a bottleneck hour | 17.6% (16.5% to 18.6%) | -5.0 (-6.0 to -4.0) | 0.078 (-31%) | 20.1% | -2.5 | 9.3%, 464 | 28.3% |
| show only alarms inside the traffic domain X2 (frozen weekly threshold) | 20.1% (18.0% to 22.2%) | -2.4 (-2.9 to -2.0) | 0.098 (-12%) | 21.6% | -1.5 | 8.6%, 557 | 29.7% |
| only inside X2, at its own weekly threshold | 17.8% (15.9% to 19.7%) | -4.7 (-5.3 to -4.2) | 0.065 (-42%) | 19.1% | -1.3 | 10.5%, 398 | 27.8% |
| two tiers: X2 at its own weekly threshold, elsewhere the monthly threshold | 19.1% (17.2% to 20.9%) | -3.4 (-3.8 to -3.0) | 0.069 (-38%) | 19.4% | -0.3 | 10.8%, 423 | 30.6% |
| require a neighbour over the threshold within 15 min | 19.5% (17.7% to 21.2%) | -3.0 (-3.5 to -2.6) | 0.075 (-33%) | 19.9% | -0.4 | 14.4%, 318 | 31.6% |
| neighbour rule and drop the worst 5% stations | 17.4% (15.8% to 18.9%) | -5.2 (-5.8 to -4.6) | 0.056 (-49%) | 18.3% | -0.9 | 14.5%, 280 | 29.0% |
| thresholds per district (1 per station-week in each, set on discovery) | 21.9% (19.9% to 23.8%) | -0.6 (-1.1 to -0.0) | 0.119 (+6%) | 22.8% | -0.8 | 8.7%, 618 | 33.9% |

### Score as a severity rank, base 2024, confirmation: collisions in range by the highest score in their window

| score band | collisions | ambulance en route | median logged duration, min | open 60 min or more | minutes slow 30-120 min after, per station | minutes slow at the nearest station in the next 90 |
|---|---|---|---|---|---|---|
| under the weekly threshold | 7388 | 15.6% | 28 | 21.6% | 6 | 7 |
| weekly to monthly | 439 | 16.9% | 30 | 21.2% | 22 | 28 |
| monthly to monthly + 1 | 799 | 23.4% | 34 | 24.3% | 22 | 28 |
| above monthly + 1 | 1148 | 32.5% | 42 | 31.6% | 29 | 29 |

### Event precision against the score, base 2024, confirmation

| score threshold | everywhere: events per day | precision | found | inside X2: events per day | precision | found (of all collisions) |
|---|---|---|---|---|---|---|
| 1.63 | 625.3 | 8.8% (8.4% to 9.4%) | 22.5% | 554.0 | 8.6% (8.1% to 9.1%) | 20.1% |
| 1.78 | 505.6 | 10.0% (9.4% to 10.5%) | 20.7% | 445.9 | 9.8% (9.3% to 10.3%) | 18.5% |
| 1.93 | 405.7 | 11.3% (10.6% to 12.0%) | 19.1% | 356.2 | 11.2% (10.4% to 11.9%) | 17.1% |
| 2.08 | 330.5 | 12.7% (11.9% to 13.6%) | 17.7% | 288.7 | 12.7% (11.9% to 13.5%) | 15.9% |
| 2.23 | 268.6 | 14.5% (13.5% to 15.3%) | 16.6% | 233.8 | 14.5% (13.5% to 15.4%) | 15.0% |
| 2.38 | 223.6 | 16.2% (15.1% to 17.2%) | 15.7% | 194.3 | 16.2% (15.1% to 17.3%) | 14.1% |
| 2.53 | 188.2 | 17.5% (16.3% to 18.7%) | 14.5% | 163.6 | 17.6% (16.3% to 18.9%) | 13.0% |
| 2.70 | 154.0 | 19.0% (17.7% to 20.3%) | 13.0% | 134.0 | 19.1% (17.6% to 20.5%) | 11.7% |
| 2.90 | 124.0 | 21.2% (19.7% to 22.7%) | 11.7% | 107.2 | 21.3% (19.5% to 23.1%) | 10.5% |
| 3.10 | 101.0 | 23.5% (21.7% to 25.3%) | 10.6% | 87.5 | 23.8% (21.6% to 25.8%) | 9.6% |
| 3.30 | 82.2 | 25.2% (23.2% to 27.2%) | 9.3% | 71.2 | 25.6% (23.0% to 27.8%) | 8.5% |
| 3.50 | 67.4 | 26.6% (24.5% to 28.6%) | 8.0% | 58.2 | 27.1% (24.8% to 29.4%) | 7.3% |
| 3.70 | 55.4 | 28.2% (26.0% to 30.4%) | 7.1% | 47.5 | 29.2% (26.7% to 31.4%) | 6.5% |
| 3.90 | 45.1 | 30.6% (27.8% to 33.2%) | 6.2% | 38.6 | 31.6% (28.7% to 34.2%) | 5.7% |

