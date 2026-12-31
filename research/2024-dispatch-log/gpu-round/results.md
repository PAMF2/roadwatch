# GPU round on the dispatch log: November 2024 (validation) and July 2024 (sealed)

Run on 2026-12-30 on a rented GPU session with `xt_gpu.py` (the notebook `xt_gpu.ipynb` is the same code).
Rules of the round: `../plan.md`, additions 5 and 6. Frozen 2026-12-30 21:53:42 UTC (`freeze.json`), July opened once
at 22:05:09 UTC (`results_sealed.json`). The whole run took 33 minutes.

This file was put together from the printed log (`colab_log_2026-12-30.txt`) when the repository was built. The
study's own account of this run was written later and is in `../gpu_notes.md` (made by `../13_gpu_results.py`;
same numbers). Nobody has audited the run. The three headline rows were compared by hand with
`results_sealed.json`.

**The `queue10` tier of this run is void** (a pairing bug in the code, found by reading it). Its lines are removed
from the log and its entries from the JSON files here. `xt_gpu2.py` would repair that tier only; it has no
published result. `xt_gpu3.py` (a changed network, sealed month May 2024) was run after this file was written:
its result, and why its daily number must not be quoted alone, is in `may-2024/results.md`.

Data: XTraffic 2024 (CC BY-NC 4.0, research use only; not redistributed). 8,601 mainline sensors, 8 districts.
Train 22 Sep-31 Oct, thresholds on November. Found = an alarm from 15 minutes before to 30 minutes after the logged
minute at a sensor within 800 m.

## November 2024 (thresholds chosen on these days: optimistic)

9,562 collisions in range of 16,030 logged.

```
NOVEMBER, all three (thresholds chosen here)
  model level  found %  interval  narrow 0..30 %  no skill a2 %  a1 %  false/sensor/day  strict/sensor/day  alarms matched %  delay median
booster   day     32.7 30.9-34.2            25.8           14.8  10.6             0.703              0.995               2.4           6.0
booster  week     23.9 22.1-25.7            20.9            4.6   3.3             0.140              0.248               6.1           8.0
booster month     14.8 13.6-15.9            13.5            1.2   0.9             0.030              0.064              12.5          10.0
network   day     31.7 30.1-33.4            25.7           12.1   9.7             0.868              1.092               2.0           7.0
network  week     20.9 19.7-22.2            18.5            2.6   2.1             0.120              0.188               6.5          11.0
network month     14.2 13.2-15.2            13.2            1.0   0.8             0.032              0.061              11.6          16.0
  stack   day     33.5 31.7-35.0            26.8           13.5   9.5             0.598              0.871               2.7           6.0
  stack  week     25.1 23.2-26.9            21.9            4.3   3.2             0.141              0.250               6.4           8.0
  stack month     15.7 14.6-16.7            14.2            1.1   0.9             0.030              0.065              13.0          10.0
```

The network was trained in three rounds with hard-negative mining; rounds 2 and 3 were worse on November at the
weekly level (8.9% and 20.3% against 20.9%), so round 1 was kept. Stack weights tried on November: 0.25 / 0.5 /
0.75 network gave 25.1 / 23.6 / 22.9% at the weekly level; 0.25 was frozen.

## July 2024, sealed

8,863 collisions in range of 14,459 logged.

```
SEALED MONTH, three levels (thresholds from November)
  model level  found %  interval  narrow 0..30 %  no skill a2 %  a1 %  false/sensor/day  strict/sensor/day  alarms matched %  delay median
booster   day     33.1 31.5-34.6            26.3           15.2  10.7             0.669              0.942               2.2           5.0
booster  week     24.6 22.8-26.2            21.8            4.4   3.3             0.133              0.233               6.1           8.0
booster month     15.6 14.3-16.6            14.3            1.2   1.0             0.032              0.067              11.6          10.0
network   day     33.7 32.2-35.0            27.6           13.5  10.9             0.956              1.183               1.8           7.0
network  week     23.2 21.8-24.3            20.6            3.5   2.7             0.150              0.232               5.3          10.0
network month     15.6 14.6-16.5            14.4            1.2   1.0             0.044              0.079               9.3          15.0
  stack   day     34.8 32.9-36.5            27.8           14.1  10.0             0.600              0.866               2.5           6.0
  stack  week     26.4 24.6-28.1            23.3            4.6   3.4             0.145              0.254               6.1           8.0
  stack month     16.8 15.5-17.9            15.4            1.3   1.0             0.034              0.073              11.6          10.0
```

```
network / stack minus booster, points (interval by day): {'network': {'day': [0.6, -0.6, 1.8], 'week': [-1.4, -2.2, -0.5], 'month': [0.0, -0.5, 0.7]}, 'stack': {'day': [1.7, 0.9, 2.5], 'week': [1.8, 1.3, 2.4], 'month': [1.2, 0.8, 1.6]}}
```

Read plainly:

- The corridor network alone is not better than the booster: -1.4 points at the weekly level (interval -2.2 to
  -0.5), level at the other two, with more false alarms at the daily and monthly levels (0.956 and 0.044 against
  0.669 and 0.032).
- The stack is a little better than the booster at every level: +1.7 / +1.8 / +1.2 points, intervals above zero,
  at about the same false-alarm rates (0.600 / 0.145 / 0.034 against 0.669 / 0.133 / 0.032).
- The thresholds held from November to July.

## Precision tiers on July (settings frozen on November)

"reached Nov = False": the target was not reached on November; the most precise setting seen was kept.
`any` = any logged incident, `collision` = a collision, within 3 km on the same route from 30 minutes before to 60
after the event; `strict` = the narrower collision match defined in `xt_gpu.py`.

```
SEALED MONTH, high-precision tiers (settings from November)
  model         tier  reached Nov  Nov prec %  events  per day  precision % interval  chance %  collisions found %  incidents found %  delay median
booster       any_90        False        81.9     171      5.5         79.5    74-85      14.9                1.28               0.54          16.0
booster       any_80         True        81.2     247      8.0         73.7    67-80      15.4                1.65               0.72          14.0
booster       any_70         True        70.0     908     29.3         68.6    66-71      18.3                5.35               2.54          13.0
booster       any_50         True        50.8    4805    155.0         51.0    49-53      16.8               13.76               8.47           8.0
booster collision_90        False        74.4     171      5.5         69.6    63-76       7.0                1.28               0.44          17.0
booster collision_80        False        74.4     171      5.5         69.6    63-76       7.0                1.28               0.44          17.0
booster collision_70         True        71.4     282      9.1         66.3    61-71       7.5                2.04               0.71          17.0
booster collision_50         True        52.8    1327     42.8         48.8    46-52       8.0                6.76               2.34          14.0
booster    strict_90        False        40.6     171      5.5         36.3    30-43       0.9                0.58               0.20          18.0
booster    strict_80        False        40.6     171      5.5         36.3    30-43       0.9                0.58               0.20          18.0
booster    strict_70        False        40.6     171      5.5         36.3    30-43       0.9                0.58               0.20          18.0
booster    strict_50        False        40.6     171      5.5         36.3    30-43       0.9                0.58               0.20          18.0
network       any_90        False        71.1     166      5.4         69.3    62-77      16.0                1.05               0.49          14.0
network       any_80        False        71.1     166      5.4         69.3    62-77      16.0                1.05               0.49          14.0
network       any_70         True        71.1     166      5.4         69.3    62-77      16.0                1.05               0.49          14.0
network       any_50         True        50.2    3432    110.7         47.5    45-50      15.5               10.80               5.95          12.0
network collision_90        False        58.5     166      5.4         59.0    51-67       6.8                1.05               0.36          16.0
network collision_80        False        58.5     166      5.4         59.0    51-67       6.8                1.05               0.36          16.0
network collision_70        False        58.5     166      5.4         59.0    51-67       6.8                1.05               0.36          16.0
network collision_50         True        51.5    1039     33.5         46.3    43-50       7.8                5.05               1.75          18.0
network    strict_90        False        25.2     166      5.4         23.5    18-29       1.0                0.37               0.13          16.0
network    strict_80        False        25.2     166      5.4         23.5    18-29       1.0                0.37               0.13          16.0
network    strict_70        False        25.2     166      5.4         23.5    18-29       1.0                0.37               0.13          16.0
network    strict_50        False        25.2     166      5.4         23.5    18-29       1.0                0.37               0.13          16.0
  stack       any_90        False        84.2     148      4.8         83.8    78-90      16.3                1.28               0.54          19.0
  stack       any_80         True        80.4     210      6.8         76.7    70-83      16.3                1.57               0.67          16.0
  stack       any_70         True        70.3    1071     34.5         66.8    64-70      17.6                6.06               2.86          13.0
  stack       any_50         True        51.0    5263    169.8         50.6    49-53      16.5               15.01               9.27           9.0
  stack collision_90        False        74.1     148      4.8         75.0    66-83       7.0                1.28               0.44          20.0
  stack collision_80        False        74.1     148      4.8         75.0    66-83       7.0                1.28               0.44          20.0
  stack collision_70         True        70.8     210      6.8         66.2    59-73       7.0                1.57               0.54          16.0
  stack collision_50         True        52.8    1559     50.3         48.0    45-51       7.8                7.63               2.65          14.0
  stack    strict_90        False        38.0     126      4.1         34.9    28-44       0.5                0.42               0.15          16.0
  stack    strict_80        False        38.0     126      4.1         34.9    28-44       0.5                0.42               0.15          16.0
  stack    strict_70        False        38.0     126      4.1         34.9    28-44       0.5                0.42               0.15          16.0
  stack    strict_50        False        38.0     126      4.1         34.9    28-44       0.5                0.42               0.15          16.0
```

- 90% was not reached by any model, on November or on July.
- Best: the stack at 83.8% any incident (interval 78 to 90) on 148 events, 4.8 per day, 1.28% of the logged
  collisions; chance 16.3%.

## Limits

- One sealed month. Summer, and earlier than the train span (the time order is reversed).
- The booster here is XGBoost on the same inputs as the December study's LightGBM model; it is a new fit, so its
  row is not the December model.
- Same label limits as `../results.md`: the logged minute is the minute of the call; estimates filled in by PeMS
  are removed only where they can be seen.
