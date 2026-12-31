# Handover: second-stage verifier for the freeway incident alerts (for `../..`)

From `../precision-verifier`. Read `results.md` first: it says what precision was reached on the sealed month (August 2024) and for what share of incidents. This file says how to run it.

## What to copy

- `verify.py`: `verify(event_features, head='a', variant=None) -> score`, `thresholds(head)`, `decide(score, head, target)`.
- `frozen.json`: candidate cut, input names, thresholds of every head and variant, hashes of the boosters.
- `model/verifier_<variant>_<head>.txt`: LightGBM boosters (6 files).
- `05_features.py`: `features_block(...)`, the one definition of the inputs (used for training and for the sealed test); `pc.py` for `corridor()`.

## Pipeline

1. First stage: DetectorXT's booster `GB` gives a score per station and 5-minute step. A step with score >= 1.0 is a **candidate step** (about 1% of measured steps).
2. Build the inputs of each candidate step with `features_block` and call `verify`. Fire when the score is at or above the threshold of the wanted level (table below).
3. Alarm = a fired step with no fired step at that station in the 30 minutes before. Event = alarms on the same route and direction within 2 miles and 15 minutes, merged; it carries the station of its first alarm and the **head** (the most downstream station of the unbroken run of slow stations that starts at the event's station; `features_block` returns it). Show the head, or the stretch from the station to the head, as the place of the cause: the incident is usually downstream of where the alarm starts.
4. Main variant: `ctx` (all sensor inputs). The other variant is frozen too (second line in `results.md`).

## Operating levels (thresholds frozen on November 2024; what they gave on August 2024, never seen before)

| head | target on November | reached on November | threshold | August: events per day (8 districts) | (a) any incident | (b) collision | (a) or (d) | chance of the head's own rule | collisions found (coverable) |
|---|---|---|---|---|---|---|---|---|---|
| `a` | 90% under (a) | no (highest kept) | 1.910 | 4.6 | 90.3% [84.4-95.6] | 79.2% [72.7-85.4] | 93.1% [88.3-97.1] | 23.8% | 1.90% |
| `a` | 80% under (a) | yes | 1.368 | 18.3 | 79.5% [75.8-82.7] | 65.1% [61.2-68.9] | 87.3% [83.7-90.4] | 20.9% | 5.62% |
| `a` | 70% under (a) | yes | 0.831 | 48.9 | 73.1% [70.6-75.3] | 51.2% [48.9-53.4] | 82.0% [79.6-84.1] | 20.4% | 11.03% |
| `a` | 50% under (a) | yes | -0.175 | 188.8 | 52.6% [50.9-54.1] | 31.1% [29.8-32.4] | 67.7% [66.4-68.9] | 19.1% | 21.42% |
| `b` | 90% under (b) | no (highest kept) | 1.534 | 2.7 | 88.1% [81.0-93.8] | 84.5% [77.4-90.5] | 91.7% [85.9-96.7] | 13.7% | 1.10% |
| `b` | 80% under (b) | yes | 1.303 | 5.2 | 88.3% [83.7-92.4] | 79.6% [73.2-85.3] | 93.2% [89.5-96.3] | 11.0% | 1.99% |
| `b` | 70% under (b) | yes | 0.934 | 12.6 | 85.4% [82.3-88.5] | 74.4% [70.7-78.4] | 90.0% [87.2-92.8] | 11.1% | 4.55% |
| `b` | 50% under (b) | yes | -0.191 | 67.4 | 68.2% [66.1-70.2] | 49.8% [47.6-51.5] | 78.2% [76.1-80.2] | 8.9% | 13.97% |
| `ad` | 90% under (a or d) | yes | 2.548 | 11.4 | 62.3% [57.7-66.4] | 49.9% [47.0-53.2] | 91.5% [87.8-94.7] | 44.9% | 2.47% |
| `ad` | 80% under (a or d) | yes | 1.751 | 51.7 | 60.7% [58.3-62.8] | 43.6% [41.3-45.8] | 85.3% [83.2-87.2] | 42.7% | 9.56% |
| `ad` | 70% under (a or d) | yes | 1.003 | 153.9 | 50.5% [49.0-52.1] | 31.9% [30.2-33.5] | 74.4% [72.8-76.1] | 41.7% | 18.17% |
| `ad` | 50% under (a or d) | yes | -0.266 | 992.5 | 30.3% [29.6-31.0] | 15.7% [15.3-16.2] | 52.1% [51.4-52.8] | 42.2% | 40.36% |

(a) = any incident in the dispatch log on the same route within 3 km, logged 30 min before to 60 min after the event; (b) = a collision, same window; (d) = an incident up to 10 km downstream of the head, 120 min before to 60 after. Chance = the same events against the log of other weeks.

## Inputs (names and order: `frozen.json` -> `all_inputs`; a variant uses the subset in `variants.<v>.inputs`)

All inputs use only values known at the step (stamp + 5 minutes) and earlier days. Missing = NaN (the boosters accept it). Estimated values (PeMS '% observed' = 0, or a copy of the week before) must be set to missing first, as in training.

- `gb0..gb5`, `gb_max12`, `gb_mean12`: first-stage score at the station now, 5..25 minutes ago, maximum and mean of the last hour. `run_len`, `cand_n24`: candidate steps in a row now, and in the last 2 hours. `gb_p-3..gb_p+3`: score now at the 3 stations upstream (-) and downstream (+). `gbmax3_up1/dn1`: maximum of the last 15 minutes at the first neighbours. `ncand_*`: candidate steps in the corridor (6 stations each way): now, last 30 minutes, 30-120 minutes ago, up- and downstream apart.
- `v*`, `o*`, `q*`: speed (mph), occupancy (0-1), flow (vehicles per 5 minutes) at the station at lags 0, 1, 2, 3, 6, 11 steps. `pv0`, `po0`, `pq0`: usual values (median of the same step in the 6 earlier weeks, 3-step mean). `dv0`, `do0`, `qr0`: difference or ratio to usual. `ff`: free speed (85th percentile of the last 7 days), `v_ff`, `pv_ff`.
- Corridor, position -6 (upstream) to +6 (downstream), neighbours = next measuring stations of the same route and direction within 3 miles per hop (`corridor()`): `dv_p*` speed minus usual now, `dv3_p*` 15 minutes ago, `do_p*`, `do3_p*` the same for occupancy, `qr_p*` flow over usual, `v_p*` speed, `dist_p*` signed miles.
- Queue summary (slow = speed under 0.75 x usual or under 40 mph): `own_slow`, `n_dn_slow`, `n_up_slow`, `head_mi`, `tail_mi`, `qlen_mi`, the same 15 minutes ago (`*3`), growth in miles per hour, `n_slow*` slow stations now / 15 / 30 minutes ago, `qr_past_head`, `do_step_head`, `dv_step_head`, `dv_past_head` (the station past the head), `slow_since*` steps the station and its neighbours have been slow, `fall5_max*` largest 5-minute speed fall in the last 30 minutes, `rise_o_max`.
- Recurrence, from the 14 earlier days at this clock (+-1 step): `rec_valid` days with a value, `rec_asslow` share as slow as now (+5 mph), `rec_slow75` share under 0.75 x free speed, `rec_fall` share with a fall of 8 mph in 10 minutes, `rec_min_minus_v`.
- Sensor health: `meas_day`, `meas_hr` share of measured steps in the last day and hour (also first neighbours), `rep_v/q/o` repeated values in the last hour, `q_zero`, `leff_ratio` (speed x occupancy / flow against usual), `nb_dis` (deviation from the neighbours' deviation), `lone`, `n_cor_meas`.
- Context (variant `ctx` only): `tod` step of day, `dow`, `weekend`, `district`, `rural`, `lanes`. There is no per-lane series in the training data, so no lane-spread input exists.

## What the live run needs per candidate step

- 2 hours of speed, occupancy, flow, usual values and first-stage scores for the station and 6 stations each way;
- the speed at this clock on each of the 14 earlier days, and the last 7 days of speed of the station (free speed, share measured);
- the station table with route, direction, absolute postmile, district, lanes (road width / lane width), rural flag.
`features_block` takes whole blocks (all stations, one day); for live use call it with the last 24 + 1 steps as the block.

## Cautions

- The thresholds were set on November 2024 and checked on August 2024 with DetectorXT's 2024 booster. With the live booster, station set and year, the score scale and the rates will differ: re-set the thresholds on live candidates, and keep the label-free false-alarm budget tracker of `../arxiv-inputs/handover.md` on the event rate.
- Where the dispatch log is dense, a match is often chance (see the chance column). Do not read 80% as 'four in five alerts are incidents the detector found'; read it as 'four in five alerts have a logged incident nearby in time'.
- The input `minutes since the last incident logged nearby` makes precision (a) trivially high (an incident logged in the last 30 minutes satisfies (a) by definition). It is not in these boosters. If the product joins alerts with the live CHP feed, show that as 'already reported', not as a detection.
- Licence of the training data (XTraffic, CC BY-NC 4.0): research use, not commercial.
- Self-check after copying: `python verify.py` (must print a largest difference of 0 from the stored November scores).
