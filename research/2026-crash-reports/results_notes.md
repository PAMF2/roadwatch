## How to read this

- **The new model is better than the 2017 model and than the classic rules, at every level, on days it never
  saw**: about +6 / +10 / +5.5 points over the 2017 profile model at equal thresholds-setting, intervals above 0.
- **It is still not a collision alarm.** At one false alarm per station per week it finds about 29% of recorded
  collisions, and 95% of its alarms match no recorded collision. 62% of collisions show any visible sign in
  speed, occupancy or flow at the nearest station within 30 minutes, but the same places show such a sign on 35%
  of other weeks; a sign that *starts* in the window: 35% against 17%. Occupancy and flow raise the ceiling over
  speed alone (48%), yet most recorded collisions still leave no clear mark at 5-minute resolution.
- **The thresholds did not hold**: set on 22-30 Nov (with the Thanksgiving break), they gave 1.4 to 2.2 times the
  allowed false-alarm rate in December for every detector, the new model included (1.37 / 0.238 / 0.049 against
  1.000 / 0.143 / 0.033). This is why the rule's S3 fails at the weekly level. Comparisons between detectors
  are still fair (same days, same way of setting thresholds, similar rates obtained), but the shares in the
  table belong to the rates obtained, not to the round targets.

## What validation supported, and what was not tested (round one)

Validation 22-30 Nov, districts 4, 7, 12, 522 collisions in range (`validation.md`):

| detector | 1 per day | 1 per week | 1 per month |
|---|---|---|---|
| new, all inputs (frozen as the model) | 34.1% | 25.9% | 16.5% |
| new, without lanes (frozen as the live variant) | 36.0% | 24.5% | 15.9% |
| 2017 profile model, thresholds re-set | 32.6% | 17.4% | 10.0% |
| 2017 profile-free model, thresholds re-set | 33.7% | 18.6% | 10.0% |
| R1 / R2 / California | 28.9 / 23.2 / 24.9% | 14.8 / 11.1 / 9.8% | 6.3 / 7.1 / 5.7% |

- **Kept**: occupancy and flow, the usual profile and deviations from it, three neighbours each way with
  distances, the California quantities as inputs (all inside the frozen model; their separate contributions were
  not measured in round one).
- **Did not help**: differences between lanes (+1.4 points at the weekly level on validation, within noise; on
  the sealed test -0.1 points, interval -1.6 to +1.3). The California algorithm as a detector on its own is no
  better than the plain rules.
- **Not tested in round one** (the owner asked for the sealed result first): label windows, class weights, hard
  negatives, onset repair, persistence k of n, score transforms, station-character inputs, the model without the
  profile (its run failed for lack of memory), the sequence model. See round two (`plan.md`, `results2.md` if it
  exists).

## Limits

- **Districts 4, 7, 12 only** (Bay Area, Los Angeles, Orange County). The other six were downloaded but their
  inputs were not built when the freeze was ordered.
- **Only 46% of the collisions near a mainline station are "in range"** (1,142 of 2,478): for the rest no station
  within 800 m was measuring (% observed under 50); the detector says nothing about them.
- **Incomplete crash file**: November holds about 82% of a usual month and 1-16 December about 75% (owner's
  figures), so some "false alarms" are real crashes not yet reported, besides stalls, debris and road works that
  are never in the file. False-alarm rates are upper bounds; "alarms that detect a recorded collision" is a
  lower bound.
- **Crash times are officer-reported** (they pile up on multiples of 5 minutes); the window starts 5 minutes
  before the recorded time; delays are as measured.
- "No skill, other weeks" on a 14-day test can only move a collision by 7 days.
- The live variant has no scores for the two hours before 1 Dec 00:00, so a few of its first alarms of 1 Dec may
  be counted that a running detector would not raise (6 steps of 4,032).
- The neighbour table was rebuilt when other districts were added: a few border stations got a neighbour on the
  test days that they did not have in training.
- The 2017 profile model was given a three-week rolling profile here, not its four-month 2017 profile.
- Train profile days use traffic (not crashes) of 22-28 Nov.

## Observed, and assumed

Observed: file layout (52 fields; % observed = share of lanes flagged observed; total flow = sum of lane flows);
about 45% of the mainline station-steps of District 4 are imputed (% observed under 50); 1 Nov has 288 steps (no repeated hour in the
file); route read for 54% of crashes with coordinates and a direction for 91% of those; the 2017 thresholds of
the profile model still give about the allowed false-alarm rate nine years later.
Assumed, not checked: time stamps are local wall clock and mark the start of the interval; travel goes to larger
postmile for N and E; the California reference values (0.08, 0.5, 0.16); missing crash reports are missing at
random with respect to detection.

## Differences from the plan

1. Round one was frozen early on the owner's order: only `ALL` and `noD` were compared, on three districts.
2. The transfer check finished after the sealed test was opened (its numbers are November only).
3. Curves in the figure use 60 thresholds and one step (k = 1).
4. `fastpred.py` replaces scikit-learn's predict (same trees; largest difference on a sample: 0.0).
5. Memory-mapped reads were replaced by plain reads (`c26.rd`) after they proved about 100 times slower.

## Commands

```
cd ../2026-crash-reports
python 00_parse.py                 # archive files -> work/day/*.npz
python 01_build.py && python 02_profile.py && python 02b_station_stats.py
python 03_transfer.py 4 7 12       # transfer.md
python 04_cache.py                 # model inputs for train and validation
python 05_fit.py --baselines --dists=4,7,12 && python 05_fit.py --dists=4,7,12 ALL noD   # validation.md
python 07_freeze.py ALL noD        # frozen.json
python 08_test.py                  # opens the sealed test once; results.json, results.md, figure.png
python 09_report.py                # rebuilds results.md and figure.png from results.json
while true; do python score_live.py --update; sleep 240; done    # live alarms -> alarms.jsonl
```
