# Data checks (October 2024, train span)

## 1. Clock: weekday mean over all mainline sensors by hour of the file's clock

| hour | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 | 16 | 17 | 18 | 19 | 20 | 21 | 22 | 23 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| speed mph | 66.5 | 66.2 | 66.1 | 66.3 | 66.7 | 66.8 | 61.9 | 59.0 | 57.7 | 59.3 | 60.4 | 60.7 | 60.7 | 60.5 | 59.2 | 57.3 | 56.4 | 56.6 | 59.7 | 62.7 | 65.0 | 66.4 | 66.4 | 66.3 |
| flow veh/5min | 66 | 51 | 49 | 64 | 113 | 192 | 253 | 301 | 297 | 276 | 269 | 273 | 283 | 293 | 308 | 315 | 314 | 309 | 279 | 237 | 199 | 170 | 135 | 99 |
| occupancy | 0.019 | 0.016 | 0.016 | 0.020 | 0.032 | 0.053 | 0.075 | 0.097 | 0.099 | 0.084 | 0.078 | 0.078 | 0.081 | 0.085 | 0.095 | 0.106 | 0.112 | 0.110 | 0.087 | 0.065 | 0.051 | 0.043 | 0.035 | 0.027 |

Missing cells (speed 0): 0.2053. Sensors with no value all month: 1545 of 8601. Sensors whose speed never changes: 10.
Speed percentiles 1/50/99: [22.0, 65.1, 73.2]; occupancy: [0.0008, 0.0493, 0.3076]; flow: [2.0, 173.0, 639.0].
Unit check: occupancy x 5280 / (hourly flow / speed) = effective vehicle length divided by lanes, median 7.6 ft (a car plus detector is about 20 ft and mainline has 2-6 lanes, so 3-10 ft is expected: plausible only if speed is mph, flow is per 5 minutes and occupancy is a fraction).

## 2. Collisions logged in October against the series

13149 collisions 8-31 Oct, 10414 with a mainline sensor within 800 m on the same route and direction, 23048 collision-sensor pairs.

Mean of (speed now - speed one week earlier), mph, by step relative to the step that contains the logged minute (step 0). If the clock of the series were shifted by an hour, or the columns wrong, the fall would not start at step 0.

| step (x 5 min) | -12 | -11 | -10 | -9 | -8 | -7 | -6 | -5 | -4 | -3 | -2 | -1 | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| all near sensors (n=23048) | -0.89 | -0.90 | -0.93 | -1.01 | -1.12 | -1.27 | -1.44 | -1.63 | -1.78 | -1.99 | -2.17 | -2.49 | -2.96 | -3.20 | -3.33 | -3.45 | -3.41 | -3.24 | -3.01 | -2.81 | -2.63 | -2.40 | -2.27 | -2.17 | -1.94 |
| sensor upstream of the collision (n=10966) | -0.83 | -0.81 | -0.85 | -0.97 | -1.04 | -1.18 | -1.33 | -1.54 | -1.62 | -1.79 | -2.04 | -2.37 | -3.16 | -3.88 | -4.29 | -4.59 | -4.69 | -4.47 | -4.22 | -3.87 | -3.55 | -3.25 | -2.98 | -2.87 | -2.55 |
| sensor downstream of the collision (n=12082) | -0.95 | -0.99 | -1.01 | -1.06 | -1.20 | -1.35 | -1.54 | -1.71 | -1.92 | -2.16 | -2.29 | -2.60 | -2.79 | -2.59 | -2.46 | -2.42 | -2.25 | -2.14 | -1.93 | -1.86 | -1.80 | -1.64 | -1.64 | -1.54 | -1.39 |

| occupancy, upstream | 0.0025 | 0.0024 | 0.0024 | 0.0034 | 0.0034 | 0.0042 | 0.0047 | 0.0056 | 0.0059 | 0.0067 | 0.0084 | 0.0085 | 0.0123 | 0.0175 | 0.0189 | 0.0202 | 0.0203 | 0.0174 | 0.0150 | 0.0130 | 0.0119 | 0.0113 | 0.0103 | 0.0104 | 0.0082 |
| occupancy, downstream | 0.0031 | 0.0032 | 0.0032 | 0.0036 | 0.0047 | 0.0056 | 0.0064 | 0.0067 | 0.0080 | 0.0080 | 0.0085 | 0.0091 | 0.0077 | 0.0044 | 0.0047 | 0.0048 | 0.0045 | 0.0043 | 0.0028 | 0.0030 | 0.0034 | 0.0036 | 0.0043 | 0.0037 | 0.0027 |
| flow, upstream | -3.5 | -2.7 | -3.5 | -1.7 | -1.7 | -2.6 | -1.7 | -2.7 | -2.7 | -3.7 | -3.2 | -6.0 | -17.9 | -24.0 | -25.2 | -26.0 | -24.7 | -21.0 | -17.6 | -15.1 | -12.1 | -10.2 | -7.8 | -8.1 | -7.3 |
| flow, downstream | -3.7 | -2.6 | -2.0 | -3.6 | -3.0 | -2.5 | -3.0 | -3.9 | -5.5 | -6.1 | -5.9 | -9.6 | -19.0 | -23.5 | -24.3 | -26.1 | -22.5 | -20.4 | -16.0 | -14.4 | -11.3 | -10.4 | -7.6 | -6.6 | -5.3 |

## 3. Six long collisions (log open 2 hours or more), nearest upstream sensor

Not published: this section printed six rows of the dispatch log with the raw speeds of their sensors (XTraffic, CC BY-NC 4.0). `02_check.py` writes it again from the data.

## 4. Values estimated by PeMS

Sections 1-3 above were computed after estimated steps were set to missing. Estimated steps (speed equal to the week before at this step and the step before) in October: 0.203 of sensor-steps; sensors estimated more than 90% of the month: 0.183; under 5%: 0.766. In the first run of this check, before cleaning, 98% of such steps also had flow and occupancy equal to the week before.

