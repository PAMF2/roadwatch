# GPU round, third file: a changed corridor network, sealed month May 2024

Run on 2026-12-30 on a rented GPU session with `../xt_gpu3.py` (the notebook `../xt_gpu3.ipynb` is the same code).
The candidate and its sealed month were declared in the first cell of that file before the run. Frozen on November
2024 at 23:19:21 UTC (`freeze.json`), May 2024 opened once at 23:35:24 UTC (`results_sealed.json`); 62 minutes.

**This file was put together from the stored JSON files when the repository was updated on 2026-12-31.** The
printed log of the run was not kept, the study wrote no report of its own for May, and nobody has audited the
run. `table.py` prints every table below from the JSON files; the tables are its output, unedited. In the JSON
the sealed month sits under a key called `july` (a name left over from the first file); the month is May.

Data: XTraffic 2024 (CC BY-NC 4.0, research use only; not redistributed). 8,601 mainline sensors, 8 districts.
May 2024: 15,471 collisions logged, 9,875 in range. Found = an alarm from 15 minutes before to 30 minutes after
the logged minute at a sensor within 800 m. False alarm = an alarm with no logged incident within 3 km and 90
minutes; the allowed rates are 1.000 / 0.143 / 0.033 per sensor per day.

What changed against the first network (`../results.md`): about six training months instead of two, a corridor
of 13 stations x 120 minutes instead of 9 x 90, another loss, three seeds averaged, a milder mining of hard
negatives. The booster is the frozen booster of the first file. Stack = 0.65 booster + 0.35 network (weight
chosen on November).

## Three levels

| model | level | found % (interval by day) | false alarms per sensor per day | November: found %, false alarms | no skill % | minus booster, points (interval) |
|---|---|---|---|---|---|---|
| booster | day | 35.5 (33.8-37.0) | 0.722 | 32.7, 0.703 | 15.9 |  |
| booster | week | 26.2 (24.7-27.7) | 0.147 | 23.9, 0.140 | 4.8 |  |
| booster | month | 16.9 (15.5-18.1) | 0.032 | 14.8, 0.030 | 1.3 |  |
| network | day | 44.9 (42.8-46.7) | 0.959 | 42.2, 0.949 | 19.2 | +9.3 (+7.9 to +10.8) |
| network | week | 27.1 (25.8-28.5) | 0.146 | 24.0, 0.139 | 3.6 | +1.0 (-0.0 to +2.0) |
| network | month | 17.8 (16.6-19.3) | 0.032 | 15.4, 0.031 | 1.1 | +1.0 (+0.1 to +1.9) |
| stack | day | 42.9 (41.0-44.5) | 1.003 | 39.7, 0.966 | 21.0 | +7.4 (+6.2 to +8.4) |
| stack | week | 27.4 (26.1-28.8) | 0.141 | 24.6, 0.132 | 4.0 | +1.2 (+0.5 to +2.0) |
| stack | month | 18.3 (17.2-19.5) | 0.033 | 16.1, 0.031 | 1.2 | +1.5 (+0.9 to +2.1) |

## Read this before quoting the daily row

- **The daily row is not a like-for-like comparison.** The network found 44.9% against the booster's 35.5%, but
  it raised 0.959 false alarms per sensor per day against 0.722. Its November threshold already sat at 0.949
  against 0.703, so this was fixed before May was opened: the rule that picks the daily threshold let the network
  spend more of the daily allowance. The printed difference of +9.3 points is therefore partly bought with a
  third more false alarms.
- **At the weekly and monthly levels the rates are equal** (0.146 against 0.147, 0.032 against 0.032) and the
  network alone is ahead by 1.0 point at each (intervals -0.0 to +2.0 and +0.1 to +1.9); the stack by 1.2 and
  1.5 points (+0.5 to +2.0, +0.9 to +2.1).
- **No equal-rate number with an interval was computed for the daily level of this run.** The only thing stored
  is each model's curve of 24 points. Read off those curves at the booster's own rates (last block of
  `table.py`; a straight line between two stored points, no interval, not checked by anyone):

```
  day level, 0.722 per sensor per day: booster 35.0%, network 41.0%, stack 41.3%
  week level, 0.147 per sensor per day: booster 26.0%, network 27.2%, stack 27.4%
  month level, 0.032 per sensor per day: booster 16.8%, network 17.7%, stack 18.1%

```

- **The comparison that was made under an equal-rate rule is in `../../../autoresearch-loop/results.md`**: the same
  network design trained for 200 seconds on 203 days, scored on 1-15 November 2024 at the 40-day
  booster's own false-alarm rates, found 39.3 / 25.8 / 15.3% against 34.8 / 25.0 / 15.3% (+4.5 / +0.7 / 0.0
  points; +1.77 on the mean of the three). So the gain sits at the daily level.
- **The stack built on that network then failed on a sealed month** (February 2024, same file): 0.52 points
  below the 40-day booster on the mean of the three levels (interval -0.87 to -0.18), with 0.90 false alarms per
  sensor per day against 0.51. That stack is not the one scored here (shorter training, one seed, weight 0.5),
  but it is the only sealed test of this network family whose result was compared at the mean of the three
  levels, and it is the reason no corridor network is in the product.

## Precision tiers on May (settings frozen on November)

"reached on November: no" = the target was not reached there; the most precise setting seen was kept.
`any` = any logged incident, `collision` = a collision, within 3 km on the same route from 30 minutes before to
60 after the event.

| model | tier | reached on November (precision there) | May events (per day) | May precision % (interval) | chance % | logged collisions matched % |
|---|---|---|---|---|---|---|
| booster | any_90 | no (81.9) | 190 (6.1) | 80.0 (75.1-85.1) | 16.4 | 1.60 |
| booster | any_80 | yes (81.2) | 258 (8.3) | 78.3 (74.5-81.9) | 17.3 | 2.00 |
| booster | collision_90 | no (74.4) | 190 (6.1) | 73.2 (67.7-78.5) | 8.8 | 1.60 |
| network | any_90 | no (80.8) | 207 (6.7) | 76.8 (70.3-83.1) | 19.6 | 1.69 |
| network | any_80 | yes (80.8) | 207 (6.7) | 76.8 (70.3-83.1) | 19.6 | 1.69 |
| network | collision_90 | no (69.9) | 207 (6.7) | 67.1 (60.9-73.7) | 10.9 | 1.69 |
| stack | any_90 | no (83.7) | 239 (7.7) | 82.4 (77.7-87.2) | 18.8 | 1.98 |
| stack | any_80 | yes (83.7) | 239 (7.7) | 82.4 (77.7-87.2) | 18.8 | 1.98 |
| stack | collision_90 | no (73.6) | 128 (4.1) | 78.9 (73.7-84.0) | 10.1 | 1.13 |

90% was not reached on November by any model and was not measured on May by any model: the most precise tier is
the stack's 82.4% (interval 77.7 to 87.2) at 7.7 events per day, matching 1.98% of the logged collisions.

## Other files

`validation.json` (November tables and the grids the tiers were chosen from), `figure.png` (drawn by the run).
Not here: the network weights, the booster, the saved scores, the event list (it holds rows of the dispatch log).
