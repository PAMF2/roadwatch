# Can the research booster score the product's 2026 feed? What was found, and what was decided

Written 2026-12-31. Every number below comes from a file named beside it. Files in this folder unless a path is given.

## Short answer

- **Yes, the booster can score the live 2026 feed, with its inputs reproduced exactly.** The product's existing
  feature code (`roadwatch/features.py`, `profile.py`) cannot produce them (different quantities), so a second
  feature module was added (`roadwatch/features_xt.py`), a line-by-line copy of the research code. On 20,000
  real 2026 rows all 127 inputs are equal to those of `common.features(..., profile=True)`, value for value
  (`check_feats.py`, output: "inputs equal on 20,000 rows x 127").
- **It is not better than the product's own 2026 model on 2026 data** (1-14 December 2026, crash reports as
  truth, equal false-alarm rates): 4.4 points fewer collisions found at the daily level (interval -6.0 to -2.7),
  no clear difference at the weekly (-0.2, -1.3 to +0.9) and monthly level (-0.4, -2.3 to +1.4)
  (`measure.md`, nine districts, 1,980 collisions).
- **Its licence rules it out as a default in any case** (below). It is shipped as an opt-in: `--model xt203`.
- **The loop's lesson, applied to the product's own model, did hold on 2026 data**: the same model type on 30
  days instead of 21 and three times larger finds more collisions at the old model's false-alarm rates, mean of
  the three levels +1.08 points (interval +0.53 to +1.72; nine districts), +2.15 (+1.31 to +3.04) on the six
  districts of the product's own test. By the rule written before the measurement (`plan.md`) it is the new
  default.

## 1. The 127 inputs against what the product computes

Research inputs: `../2024-dispatch-log/common.py`, `features(..., profile=True)`, names in `feature_names`.

| what | research booster (XTraffic 2024) | product model (2026), `features.py` + `profile.py` | same? |
|---|---|---|---|
| raw quantities | speed (mph), occupancy (0-1), flow (vehicles per 5 minutes), station totals | the same three fields of the PeMS 5-minute files | yes: same source (PeMS), same units |
| own history | 12 steps (60 min) of speed and occupancy, 6 of flow | 18 steps of speed, 12 of occupancy and flow, 3-hour free-flow speed | different lists; the product keeps 44 steps of history, more than the 12 needed |
| neighbours | first and second station up- and downstream; a neighbour further than 3 miles (6 for the second) counts as absent; chosen among stations that measure at least half of the training span | first, second, third each way; 5 miles per hop; chosen among stations that measured at least half of 1-21 Nov 2026 | different rule, same idea. The booster's rule was applied to the 2026 station table: `model/stations_xt.csv` (columns `x_up1 .. x_dn2`). The copy of `chain` equals the research function on all 10,081 stations (`check_feats.py`) |
| usual value | same weekday, same 5-minute step, median of the 6 weeks before where at least 3 have a value, then a 3-step mean; speed, occupancy, flow | same weekday of the 3 most recent archive days, step +-2, median; speed, occupancy, flow and spread of speed | different rule. `features_xt.usual_from_weeks` and `build_usual` build the booster's own rule from the same archive |
| clock | step of the day (0-287), weekday (Monday = 0), weekend flag | sine and cosine of the clock, weekday, weekend | different encoding, both from the time stamp |
| lanes | none | number of lanes | not needed by the booster |
| station identity, coordinates | none | none | the 2024 sensor set does not enter the model |

So the product's old feature list is not the booster's, but everything the booster needs is in the product's
data: the same three raw fields, a station table with route, direction and postmile, and the archive for the
usual values. Nothing new has to be collected.

**Does the 2024 sensor set matter?** Not for running: the booster has no station identity, no coordinates, no
per-station statistics; the only station-level inputs are the two distances to the first neighbours (miles).
It matters for how well it carries over, which is what section 3 measures. XTraffic covers districts 3, 4, 5,
6, 7, 8, 10, 12 (8,601 mainline sensors, `../2024-dispatch-log/work/sensors.csv`); district 11 (San Diego) was not
in its training data and is scored anyway.

**What cannot be made identical to the 2024 training data** (stated, not hidden):

- *Which values count as measured.* XTraffic has no "% observed" field; the study dropped speed 0 and values
  that repeat the week before exactly, so other values filled in by PeMS stayed in its training data. On the
  live feed the product's rule is used: a value counts when % observed is at least 50 and speed is above 0
  (`features_xt.measured`). The booster therefore sees more missing values in 2026 than in training.
- *Which steps are scored.* The same station-steps as the product model: measuring now and on at least 9 of
  the 12 steps before (the study scored every step with a speed).
- *Weeks for the usual value.* The local archive starts on 1 November 2026, so in the measurement the usual
  value of 1-14 December rests on 4 to 6 earlier weeks; 79 to 98% of the scored steps of a day had one
  (`score_xt.log`). Live, 6 weeks are downloaded (54 daily files for one day instead of 27).
- *Number precision.* The study stored values as 16-bit floats; the live feed gives more digits. The usual
  values are rounded the same way as in the study; the raw values are not.

## 2. What was built in the product

- `roadwatch/features_xt.py`: the 127 inputs, the neighbour rule, the 6-week usual value, scoring of a block.
- `roadwatch/model.py`: a manifest with `"inputs": "xt127"` loads an XGBoost booster from JSON (no pickle);
  models are chosen by name (`python run.py --model NAME` reads `model/manifest_NAME.json`).
- `model/manifest_xt203.json`, `model/xt203_e51_days203_big.json` (sha256 95a6d707...a6b4, equal to
  `../autoresearch-loop/product/final_e51_days203_big_0.json`), `model/stations_xt.csv`.
- `tests/test_xt.py`: the product's inputs equal the research inputs on 5,784 saved rows of 9 December 2026
  (and the booster's scores on them to 1e-5); two hours of saved live files score like the research code path
  (5,564 scores); the neighbour rule; the usual-value rule; model selection; licence fields.
- Thresholds: `freeze.json` as they are (set on 1-15 November 2024): daily 0.616, weekly 1.714, monthly 2.214
  on two consecutive steps; strictest level 5.836.

## 3. The 2026 measurement

`plan.md` was written before any candidate was scored on December. Hold-out: 1-14 December 2026, crash reports
(CCRS), code of `../2026-crash-reports/ev26.py` unchanged. No model compared here was fitted on these days or had
a threshold set with their crash labels. Check of the set-up: the product model at its thresholds reproduces
its published test (33.6 / 26.3 / 17.5% at 0.721 / 0.126 / 0.030 on six districts; `measure.md`).

Differences in points of collisions found against the product model of 30 December (called CUR; file
`model_r2_noD_030405060708101112.pkl`), each candidate held to CUR's own false-alarm rates; 95% intervals by
resampling the 14 days. From `measure.md` / `measure.json`:

| candidate | set | daily | weekly | monthly | mean of the three |
|---|---|---|---|---|---|
| research booster, 203 days (XT) | nine districts, 1,980 collisions | -4.4 (-6.0 to -2.7) | -0.2 (-1.3 to +0.9) | -0.4 (-2.3 to +1.4) | -1.65 (-2.58 to -0.72) |
| | six districts, 839 | -4.1 (-6.0 to -2.1) | +2.0 (-0.2 to +4.2) | +0.6 (-1.9 to +3.0) | -0.48 (-2.22 to +1.14) |
| research booster, 40 days (XT40) | nine | -7.6 (-9.9 to -5.2) | -1.8 (-3.2 to -0.3) | -2.1 (-4.4 to +0.0) | -3.84 (-4.84 to -2.77) |
| product model type, 30 days, larger (REFIT) | nine | +0.9 (-1.1 to +2.8) | +0.9 (+0.1 to +1.6) | +1.5 (+0.5 to +2.6) | **+1.08 (+0.53 to +1.72)** |
| | six | +2.0 (+0.4 to +3.7) | +2.0 (+1.0 to +3.4) | +2.4 (+1.4 to +3.7) | **+2.15 (+1.31 to +3.04)** |
| 30 days, old size (REFIT_DAYS) | nine | -0.7 (-2.1 to +0.8) | +0.6 (-0.3 to +1.5) | +0.1 (-0.8 to +0.9) | -0.00 (-0.69 to +0.72) |
| 21 days, larger (BIG21) | nine | -0.8 (-2.7 to +1.1) | -0.5 (-1.4 to +0.4) | +1.4 (+0.2 to +2.6) | +0.07 (-0.92 to +0.97) |

What this says:

- **The loop's lesson carries over twice.** Between the two research boosters the larger one on 203 days is
  ahead of the 40-day one on 2026 data too: +2.2 points on the mean (+1.6 to +2.9). And in the product's own
  pipeline, more days together with more size gives +1.08; more days alone (0.00) or more size alone (+0.07)
  does not show a gain here.
- **A model trained on 2024 data from another source is behind a model trained on 2026 data of the feed
  itself**, mostly at the daily level. Against the new default directly: -2.7 points on the mean (-3.5 to
  -1.9), nine districts.
- **The booster's 2024 thresholds held up well in 2026**: 0.622 / 0.149 / 0.038 false alarms per station per day
  on nine districts against the allowed 1.000 / 0.143 / 0.033. The budget tracker did not bring them nearer
  (0.732 / 0.158 / 0.040), so it is off in the booster's manifest as well.
- **At its strictest threshold the booster is the more precise of the two**, on few alarms: 35 of 61 alarms in
  14 days had a recorded collision within 800 m (57%, interval 45 to 69%); the old product model at a threshold
  with as many alarms: 28 of 61 (46%, 34 to 58%). The intervals overlap; this is a hint, not a result.

## 4. Decision

1. **Default: the refit** (`model_r3_noD_big_030405060708101112.pkl`): `plan.md` named it the primary candidate
   and required the mean difference on nine districts to have an interval above zero and no level entirely
   below zero. Both hold (+1.08, +0.53 to +1.72; lowest level interval -1.1 to +2.8). Its thresholds were
   placed without crash labels: each flags the same share of scored station-steps on 1-14 December as the old
   model's threshold (`newdefault.py`, `newdefault.json`). At these thresholds, six districts: 35.9 / 28.5 /
   19.4% found at 0.726 / 0.118 / 0.029 false alarms per station per day, against 33.6 / 26.3 / 17.5% at 0.721 /
   0.126 / 0.030 for the old model.
2. **Opt-in: the research booster** (`--model xt203`). Not better on 2026 data, and not allowed as a default by
   its licence.
3. **Kept: the old default** (`--model r2`) and the first model (`--model round1`), unchanged files.
4. **Not integrated: the stack with the corridor network.** It failed on the study's sealed month
   (`../autoresearch-loop/product/sealed.json`: mean -0.52 points against the 40-day booster, interval -0.87 to
   -0.18, while the larger booster gained +1.63, +1.16 to +2.15).

Limits of the decision, in plain words:

- One hold-out of 14 days, one fit, one random seed. The gain is about one point on nine districts and about
  two on six; it is small.
- The same 14 days were the old model's unseen test, so several models had been scored on them before. The
  refit's settings were fixed before it was scored there, and three refits were scored in all (one named as the
  candidate in advance, two as descriptions).
- The new thresholds were placed on the scores of the hold-out days (no labels). On nine districts they give
  1.053 / 0.180 / 0.043 false alarms per station per day against the allowed 1.000 / 0.143 / 0.033: over the
  allowance at the weekly and monthly level, as the old model was (1.038 / 0.189 / 0.045).
- The refit was fitted on days that include Thanksgiving week, and is nine days closer in time to the hold-out
  than the old model. "More days" and "more recent days" cannot be told apart here.
- The crash file is incomplete (about 75 to 82% of a usual month), as for every 2026 number of the product.

## 5. Licence

- The repository's `LICENSE` is the Apache License 2.0. It lets anyone use the content commercially.
- The booster was fitted on XTraffic (Kaggle `gpxlcj/xtraffic`), published under CC BY-NC 4.0: credit required,
  non-commercial use only. Whether a licence on data binds a model fitted on it is not settled law. The careful
  reading is taken here: the booster file is treated as non-commercial material.
- Consequences applied:
  1. It is **never the default**. A default model is what a person gets by running the Apache-licensed
     product as documented; that must not silently carry a non-commercial restriction. A test fails if the
     default manifest ever names it (`tests/test_xt.py`).
  2. The manifest carries a `licence` block (training data, `commercial_use: false`, permitted use) and the
     README states it in the model section and in the licence table.
  3. The booster file is listed in `.gitignore`: it stays on this machine and is not published with the
     Apache-licensed repository unless the owner decides to (then with the notice the README already carries).
     The manifest, the feature code and the tests (which are our own work) are in the repository; the tests
     that need the file skip without it.
- The refit and the older product models were fitted on Caltrans PeMS data and CCRS crash reports only; no
  XTraffic data entered them. The refit borrowed an idea from the study (more days, larger model), not data or
  weights.
- This is a reading of published terms, not legal advice.
