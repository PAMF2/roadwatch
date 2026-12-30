# Tables written by analyze.py (2026-12-30 13:27 Pacific; log read up to 2026-12-30 13:26)

## A all

Events 187: collision 27, other incident 19, nothing 141. Camera calls: {'congestion': 32, 'normal': 149, 'cannot': 5, 'incident': 1}. Cannot tell: 5 of 187 = 3% (95% interval 1 to 6%).

| rule | alarms kept | precision, collision | precision, any incident | collisions kept | incidents kept |
|---|---|---|---|---|---|
| alarm alone | 187 | 27 of 187 = 14% (95% interval 10 to 20%) | 46 of 187 = 25% (95% interval 19 to 31%) | all | all |
| alarm AND camera: incident visible | 1 | 1 of 1 = 100% (95% interval 21 to 100%) | 1 of 1 = 100% (95% interval 21 to 100%) | 1 of 27 = 4% (95% interval 1 to 18%) | 1 of 46 = 2% (95% interval 0 to 11%) |
| alarm AND camera: incident visible or congestion | 33 | 6 of 33 = 18% (95% interval 9 to 34%) | 10 of 33 = 30% (95% interval 17 to 47%) | 6 of 27 = 22% (95% interval 11 to 41%) | 10 of 46 = 22% (95% interval 12 to 36%) |
| alarm AND camera: EXPLORATORY (not in plan): incident, or congestion that is new against the reference | 20 | 4 of 20 = 20% (95% interval 8 to 42%) | 5 of 20 = 25% (95% interval 11 to 47%) | 4 of 27 = 15% (95% interval 6 to 32%) | 5 of 46 = 11% (95% interval 5 to 23%) |

Calls by label: {"collision": {"normal": 20, "congestion": 5, "cannot": 1, "incident": 1}, "other incident": {"normal": 15, "congestion": 4}, "nothing": {"congestion": 23, "normal": 114, "cannot": 4}}

## A settled (alarm at least 60 min before the log's last reading)

Events 162: collision 24, other incident 13, nothing 125. Camera calls: {'congestion': 27, 'normal': 130, 'cannot': 5}. Cannot tell: 5 of 162 = 3% (95% interval 1 to 7%).

| rule | alarms kept | precision, collision | precision, any incident | collisions kept | incidents kept |
|---|---|---|---|---|---|
| alarm alone | 162 | 24 of 162 = 15% (95% interval 10 to 21%) | 37 of 162 = 23% (95% interval 17 to 30%) | all | all |
| alarm AND camera: incident visible | 0 | none kept | none kept | 0 of 24 = 0% (95% interval 0 to 14%) | 0 of 37 = 0% (95% interval 0 to 9%) |
| alarm AND camera: incident visible or congestion | 27 | 4 of 27 = 15% (95% interval 6 to 32%) | 7 of 27 = 26% (95% interval 13 to 45%) | 4 of 24 = 17% (95% interval 7 to 36%) | 7 of 37 = 19% (95% interval 10 to 34%) |
| alarm AND camera: EXPLORATORY (not in plan): incident, or congestion that is new against the reference | 18 | 3 of 18 = 17% (95% interval 6 to 39%) | 4 of 18 = 22% (95% interval 9 to 45%) | 3 of 24 = 12% (95% interval 4 to 31%) | 4 of 37 = 11% (95% interval 4 to 25%) |

Calls by label: {"collision": {"normal": 19, "cannot": 1, "congestion": 4}, "other incident": {"normal": 10, "congestion": 3}, "nothing": {"congestion": 20, "normal": 101, "cannot": 4}}

## A month or stricter

Events 22: collision 8, other incident 1, nothing 13. Camera calls: {'normal': 14, 'congestion': 8}. Cannot tell: 0 of 22 = 0% (95% interval 0 to 15%).

| rule | alarms kept | precision, collision | precision, any incident | collisions kept | incidents kept |
|---|---|---|---|---|---|
| alarm alone | 22 | 8 of 22 = 36% (95% interval 20 to 57%) | 9 of 22 = 41% (95% interval 23 to 61%) | all | all |
| alarm AND camera: incident visible | 0 | none kept | none kept | 0 of 8 = 0% (95% interval 0 to 32%) | 0 of 9 = 0% (95% interval 0 to 30%) |
| alarm AND camera: incident visible or congestion | 8 | 3 of 8 = 38% (95% interval 14 to 69%) | 4 of 8 = 50% (95% interval 22 to 78%) | 3 of 8 = 38% (95% interval 14 to 69%) | 4 of 9 = 44% (95% interval 19 to 73%) |
| alarm AND camera: EXPLORATORY (not in plan): incident, or congestion that is new against the reference | 7 | 2 of 7 = 29% (95% interval 8 to 64%) | 3 of 7 = 43% (95% interval 16 to 75%) | 2 of 8 = 25% (95% interval 7 to 59%) | 3 of 9 = 33% (95% interval 12 to 65%) |

Calls by label: {"collision": {"normal": 5, "congestion": 3}, "other incident": {"congestion": 1}, "nothing": {"normal": 9, "congestion": 4}}

## A product alarms only

Events 145: collision 23, other incident 17, nothing 105. Camera calls: {'congestion': 20, 'normal': 119, 'cannot': 5, 'incident': 1}. Cannot tell: 5 of 145 = 3% (95% interval 2 to 8%).

| rule | alarms kept | precision, collision | precision, any incident | collisions kept | incidents kept |
|---|---|---|---|---|---|
| alarm alone | 145 | 23 of 145 = 16% (95% interval 11 to 23%) | 40 of 145 = 28% (95% interval 21 to 35%) | all | all |
| alarm AND camera: incident visible | 1 | 1 of 1 = 100% (95% interval 21 to 100%) | 1 of 1 = 100% (95% interval 21 to 100%) | 1 of 23 = 4% (95% interval 1 to 21%) | 1 of 40 = 2% (95% interval 0 to 13%) |
| alarm AND camera: incident visible or congestion | 21 | 5 of 21 = 24% (95% interval 11 to 45%) | 8 of 21 = 38% (95% interval 21 to 59%) | 5 of 23 = 22% (95% interval 10 to 42%) | 8 of 40 = 20% (95% interval 10 to 35%) |
| alarm AND camera: EXPLORATORY (not in plan): incident, or congestion that is new against the reference | 13 | 3 of 13 = 23% (95% interval 8 to 50%) | 4 of 13 = 31% (95% interval 13 to 58%) | 3 of 23 = 13% (95% interval 4 to 32%) | 4 of 40 = 10% (95% interval 4 to 23%) |

Calls by label: {"collision": {"normal": 17, "congestion": 4, "cannot": 1, "incident": 1}, "other incident": {"normal": 14, "congestion": 3}, "nothing": {"congestion": 13, "normal": 88, "cannot": 4}}

## A all, label without the route test

Events 187: collision 39, other incident 28, nothing 120. Camera calls: {'congestion': 32, 'normal': 149, 'cannot': 5, 'incident': 1}. Cannot tell: 5 of 187 = 3% (95% interval 1 to 6%).

| rule | alarms kept | precision, collision | precision, any incident | collisions kept | incidents kept |
|---|---|---|---|---|---|
| alarm alone | 187 | 39 of 187 = 21% (95% interval 16 to 27%) | 67 of 187 = 36% (95% interval 29 to 43%) | all | all |
| alarm AND camera: incident visible | 1 | 1 of 1 = 100% (95% interval 21 to 100%) | 1 of 1 = 100% (95% interval 21 to 100%) | 1 of 39 = 3% (95% interval 0 to 13%) | 1 of 67 = 2% (95% interval 0 to 8%) |
| alarm AND camera: incident visible or congestion | 33 | 7 of 33 = 21% (95% interval 11 to 38%) | 14 of 33 = 42% (95% interval 27 to 59%) | 7 of 39 = 18% (95% interval 9 to 33%) | 14 of 67 = 21% (95% interval 13 to 32%) |
| alarm AND camera: EXPLORATORY (not in plan): incident, or congestion that is new against the reference | 20 | 5 of 20 = 25% (95% interval 11 to 47%) | 9 of 20 = 45% (95% interval 26 to 66%) | 5 of 39 = 13% (95% interval 6 to 27%) | 9 of 67 = 13% (95% interval 7 to 24%) |

Calls by label: {"collision": {"normal": 31, "congestion": 6, "cannot": 1, "incident": 1}, "other incident": {"normal": 21, "congestion": 7}, "nothing": {"congestion": 19, "normal": 97, "cannot": 4}}

## By strictest level (small cells)

- confirmed: 4 events (1 collision, 1 other); incident-or-congestion keeps 3, precision collision 1 of 3 = 33% (95% interval 6 to 79%), any 2 of 3 = 67% (95% interval 21 to 94%)
- month: 18 events (7 collision, 0 other); incident-or-congestion keeps 5, precision collision 2 of 5 = 40% (95% interval 12 to 77%), any 2 of 5 = 40% (95% interval 12 to 77%)
- week: 30 events (7 collision, 3 other); incident-or-congestion keeps 4, precision collision 2 of 4 = 50% (95% interval 15 to 85%), any 2 of 4 = 50% (95% interval 15 to 85%)
- day: 135 events (12 collision, 15 other); incident-or-congestion keeps 21, precision collision 1 of 21 = 5% (95% interval 1 to 23%), any 4 of 21 = 19% (95% interval 8 to 40%)

## Group B (not chosen by a sensor alarm)

- day data2_collision: n 20, calls {'normal': 15, 'congestion': 4, 'incident': 1}; incident 1 of 20 = 5% (95% interval 1 to 24%); incident or congestion 5 of 20 = 25% (95% interval 11 to 47%); cannot tell 0 of 20 = 0% (95% interval 0 to 16%)
- day data2_calm_twin: n 20, calls {'normal': 18, 'congestion': 2}; incident 0 of 20 = 0% (95% interval 0 to 16%); incident or congestion 2 of 20 = 10% (95% interval 3 to 30%); cannot tell 0 of 20 = 0% (95% interval 0 to 16%)
- night data2_collision: n 20, calls {'incident': 2, 'cannot': 7, 'normal': 10, 'congestion': 1}; incident 2 of 20 = 10% (95% interval 3 to 30%); incident or congestion 3 of 20 = 15% (95% interval 5 to 36%); cannot tell 7 of 20 = 35% (95% interval 18 to 57%)
- night data2_calm_twin: n 20, calls {'normal': 10, 'cannot': 7, 'congestion': 3}; incident 0 of 20 = 0% (95% interval 0 to 16%); incident or congestion 3 of 20 = 15% (95% interval 5 to 36%); cannot tell 7 of 20 = 35% (95% interval 18 to 57%)

## Repeated cases

30 pairs ({'alarm': 19, 'data2_collision': 7, 'data2_calm_twin': 4}). Same final call: 30 of 30 = 100% (95% interval 89 to 100%). Kappa 1.0. Same answer on all eight questions: 30. Differing: []

Cameras in group A: {'distinct': 110, 'events on a camera judged cannot tell': 5, 'distinct cameras judged cannot tell': 2}
Distance camera to labelled incident, km: [0.06, 0.24, 0.24, 0.48, 0.49, 0.53, 0.7, 0.71, 0.74, 0.79, 0.88, 0.92, 0.92, 1.01, 1.09, 1.09, 1.1, 1.12, 1.2, 1.2, 1.23, 1.28, 1.59, 1.68, 1.68, 1.68, 1.71, 1.89, 1.91, 1.97, 2.0, 2.03, 2.05, 2.05, 2.06, 2.19, 2.25, 2.26, 2.36, 2.52, 2.66, 2.84, 2.88, 3.4, 3.5, 3.62]
