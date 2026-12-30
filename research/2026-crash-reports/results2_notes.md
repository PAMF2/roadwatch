> Hand-written notes that `09_report.py` pastes into `results2.md`. Wording corrected after the audit (`audit/audit.md`, section 4); the completeness figures (20-25% missing, 75-80%) are the owner's, assumed.


## High-precision level: the plain answer

- **90%, 80% and 70% precision were not reached**: on the five validation days no setting, with or without
  confirmation rules, had that precision with at least 15 events, so nothing was frozen for them.
- **50% was reached on validation only with rules** (very high score, speed at most 0.6 of usual, and the
  occupancy signature against a neighbour): 16 true of 32 events. **It did not hold on the six test districts:
  27% strict precision (interval 16% to 42%), 45% by the wide count (28% to 63%), 51 events in 14 days (3.6 a
  day over six districts), 1.8% of collisions found.**
- Score alone, on the six test districts: precision rises with the threshold but slowly: about 28% strict / 46%
  wide at 14 events a day (6.8% of collisions found), about 40% / 50% at 3-5 events a day (2-3% found), near
  58% / 68% only at about 1.4 events a day (1.4% found, a handful of events).
- **What the label allows**: with a crash file 75-80% complete, a perfect collision detector would show about
  75-80% strict precision; 90% cannot be shown with this label. The measured 27-58% is far below that ceiling,
  so the shortfall is not explained by the missing reports alone: most high-score events are slowdowns with no
  recorded collision within 800 m and 30 minutes.
- A "confirmed" tier at 90% precision is therefore **not available**. The frozen key `high_precision` holds one
  setting (`p50`); the live tier it gives should be shown as "strong signal, about 1 in 4 to 1 in 2 matches a
  recorded crash", not as "confirmed".

## Round two: what was chosen and why

Fit on 1-21 Nov, nine districts; validation 22-25 and 30 Nov (Thanksgiving break left out), 717 collisions in
range (`validation2.md`). Share detected at the validation thresholds for 1 false alarm per station per day /
week / month:

| candidate | day | week | month |
|---|---|---|---|
| booster without lanes (`noD`) **chosen: largest at the weekly level** | 34.4% | 25.5% | 17.0% |
| the same with persistence k of n | validation chose one step: no change | | |
| score + 1 x its rise over 30 min | 39.1% | 24.4% | 16.3% |
| sequence model (1-D convolution, 60 min) | 33.6% | 22.7% | 13.8% |
| booster + sequence model | 32.8% | 24.8% | 17.6% |
| 2017 profile model / profile-free model, thresholds set the same way | 31.7 / 32.6% | 17.0 / 19.3% | 8.5 / 10.5% |
| R1 / R2 / California | 27.3 / 22.6 / 24.1% | 12.7 / 10.9 / 9.9% | 5.4 / 5.2 / 5.3% |

- **Dropped on validation**: persistence rules (no gain), the "rise" score (better at the daily level only),
  the sequence model (below the booster at every level; averaging it with the booster gives no gain at the
  weekly level). Lanes were dropped after the round-one test and because the live feed has none, not on validation.
- **Not run** (the shared machine was at 100% CPU with about 1 GB of free memory; fits failed for lack of memory
  and the run budget ended): station-character inputs (group G), the label windows, weights, hard negatives,
  onset repair, the second-stage model on neighbours' scores. Entries of `validation2.json` written after the
  choice (if any) were not used.
- The chosen model is the round-one live design fitted on nine districts, so no separate reference row exists.

## Limits specific to round two

- The test set is other districts on the same fourteen days, not later days. It does not test new places:
  the six districts' November was in the fit and in the thresholds. The threshold rule (non-holiday days)
  and the choice of no lanes came after seeing round one.
- The high-precision settings were picked on five validation days from tens of events; their validation
  precision is optimistic by construction. Read the test column.
- An "event" that matches no recorded collision may be a real crash not yet in the file (about 20-25% are
  missing), a stall, debris or road works. Strict precision is therefore a lower bound on "something really
  happened", and about 75-80% is the most it could reach for a perfect collision detector.
- Late December (15-28 Dec) is downloaded but only partly parsed (the parser stopped for lack of memory). To
  finish: `python 00_parse.py && python 01_build.py && python 02_profile.py` (improves the live profiles only).

## Commands (round two)

```
python 04_cache.py && python 02b_station_stats.py
python 05_fit.py --r2 --baselines && python 05_fit.py --r2 noD SEQ pers:noD rise:noD:1 avg:noD:1   # validation2.md
python 07_freeze.py --r2 noD && python 15_hp.py        # frozen2.json, hp_validation.md, key copied into frozen.json
python 08_test.py --r2                                 # opens the six unseen districts once; results2.md, figure2.png
python score_live.py --loop                            # live alarms, with the "confirmed_pXX" tiers
```
