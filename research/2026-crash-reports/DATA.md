# Prepared data of `2026-crash-reports` (read-only for other agents)

Everything is in `../2026-crash-reports/work/`. Load with `c26.py` and `ev26.py` (put this folder on
`sys.path`; set `PYTHONDONTWRITEBYTECODE=1`). Definitions: `plan.md`. Districts are added as the download
completes; `work/have.npy` says which days are filled. Layout is stable; new things are added as new files.

## Time base
- Step 0 = 2026-11-01 00:00 Pacific wall clock (a Sunday), 5-minute steps, `NT = 58 * 288` (1 Nov .. 28 Dec).
- A value stamped at step i is known at alarm time `a = 5 * (i + 1)` minutes after `T0`.
- Spans (`c26.SPANS`, in days from 1 Nov, end exclusive): train (0, 21), val (21, 30), test (30, 44) = 1-14 Dec
  **sealed: do not compute any score or number on it except your one declared run**, late (44, 58).
- day of week = `((i // 288) + 6) % 7` with Monday = 0.

## Stations: `work/stations.csv` (10,081 mainline stations, row index = column index of every array)
`id, district, fwy, dir, abs_pm (miles), lat, lon, lanes, length, meas_train (share of train steps measuring),
good (1 = measuring at least half of the train span), dn1 dn2 dn3 up1 up2 up3` (row index of the next good
stations down/upstream on the same route and direction, -1 = none; travel assumed to larger postmile for N, E),
`v1_dn1 ...` (neighbours among all mainline stations, first version's convention). Rows are sorted by district,
so a district is a contiguous column block. `meas_train`, `good` and the neighbours are recomputed when a
district is added (values of districts already complete do not change).

## Arrays `[NT, 10081]`, raw binary files, float16 unless said; NaN = no data for that day yet
Read rows with **`c26.rd(name, lo, hi, dtype)`** (one plain file read, returns `[hi-lo, N]`). Do not use
`np.memmap` on this machine: page-fault reads were about 100 times slower than plain reads today.
| file | content | unit |
|---|---|---|
| `speed.dat` | station average speed | mph |
| `flow.dat` | total flow | vehicles per 5 min |
| `occ.dat` | average occupancy | 0-1 |
| `obs.dat` (uint8, `c26.rd("obs", lo, hi, np.uint8)`) | % observed | 0-100; **measuring = obs >= 50**; lower = values imputed by PeMS (present, but they do not react) |
| `lvmin.dat`, `lvmax.dat` | lowest / highest lane speed over observed lanes (NaN unless 2+ lanes observed) | mph |
| `lomin.dat`, `lomax.dat` | lowest / highest lane occupancy over observed lanes | 0-1 |
| `lfrel.dat` | lowest lane flow / mean lane flow over observed lanes | ratio |
| `u_speed.dat`, `u_occ.dat`, `u_flow.dat`, `u_spread.dat` | rolling usual profile (plan section 3: same weekday, 3 earlier weeks, slot +-2 steps, measuring values only; train days use the 3 other weeks of 1-28 Nov); spread = IQR/1.349 of speed, floor 1 | as above |
| `buffer.dat` (bool, `c26.rd("buffer", lo, hi, bool)`) | True = some crash (any road) within 3 km and 90 min of the alarm time: "unclear" for negatives and not counted as false alarm | |

Raw per-day files with all 8 lanes (speed, flow, occupancy, observed bits): `work/day/dDD_YYYY_MM_DD.npz`
(keys `ids, speed, flow, occ, obs, lane_speed, lane_flow, lane_occ [288, n, 8], lane_obs` bit k = lane k observed).

## Crashes and matches
- `work/crashes.csv`: `tmin` (minutes after T0, local recorded time), `lat, lon, route` (0 = no station route read),
  `dir` ("" = unknown), `fwy_flag`. Row index = crash index. Read with `keep_default_na=False`.
- `work/pairs.npz`: `ci` (crash index), `si` (station column), `dist` (m): every crash-station pair within 800 m,
  same route, same direction when known. No measuring filter yet; `ev26.Ev` applies it.
- Positive steps of a pair: `lo, hi = c26.alarm_window(tmin)` (steps whose alarm time is in `tc-5 .. tc+30` min).

## Measures and thresholds: `ev26.Ev`
```python
from c26 import LEAD, TARGETS            # LEAD = 24 steps of lead-in
from ev26 import Ev, op_summary
ev = Ev("val")                           # districts complete for the span; ev.nC collisions in range
# Sc: float32 [LEAD + ev.nT, 10081], rows = steps ev.i0-LEAD .. ev.i1-1, NaN = not scored (never alarms).
cv = ev.curve(Sc)                        # threshold grid x k in {1, 2}: share detected, fa_rate
frozen = Ev.choose(cv)                   # best share with fa_rate <= 1/day, 1/week, 1/month
r = ev.evaluate(Sc, th, k, detail=True)  # det per collision, delay, no-skill baselines, alarm counts
o = op_summary(ev, r)                    # share, bootstrap intervals by day and by station, fa rate
```
An alarm = first flagged step of a run (30 min quiet ends a run); detected = alarm on a near measuring station
inside the window; false alarm = alarm where `buffer` is False; rate per clear measuring station-day.
Score only measuring steps. Baseline scores (float32 `[NT, N]`): `work/sc_R1.dat`, `sc_R2.dat`, `sc_CA.dat`,
`sc_GB17.dat`, `sc_PF17.dat`, later `sc_NEW.dat` (load with `m17.load_scores(name, ev.i0, ev.i1, LEAD)`);
they are filled for train and validation days only until the sealed test is opened.
Validation numbers of every detector: `validation.md` (written when they exist).

## Added later (layout above unchanged)
- All nine districts are filled for 1 Nov-14 Dec (`work/have.npy`), with profiles.
- Round one is frozen and tested (districts 4, 7, 12): `frozen.json`, `results.md`, `validation.md`;
  scores `work/sc_NEW.dat` (model with lanes) and `work/sc_NEWLIVE.dat` (without lanes; test days only),
  comparators `work/sc_R1.dat` ... for validation and test days of districts 4, 7, 12.
- Round two (plan.md, "Round two"): nine districts, thresholds from 22-25 and 30 Nov
  (`Ev("val", dists, skip_days=(25, 26, 27, 28))`), numbers in `validation2.md`, scores `work/scv_r2_<variant>.npy`.
  **1-14 Dec on districts 3, 5, 6, 8, 10, 11 is the unseen test of round two: do not score it** before
  `test_opened2.json` exists.
- `work/station_stats.npz` (`x [N, 10]`, `names`): per-station constants from the train span (input group G).
- `fastpred.Fast(gb).decision_function(X)`: same trees as scikit-learn, about 9 times faster here.
