# Handover: the research loop's result in roadwatch

Written 2026-12-31. Reasons and the full comparison: `compat.md`. The measurement plan, written before any
candidate was scored on December: `plan.md`. Nothing was pushed anywhere; the running service was not touched.

## In one paragraph

The research booster (XTraffic 2024, 203 days, larger) can score the live 2026 feed with its inputs reproduced
exactly, and is now a selectable model (`--model xt203`). On 2026 data it is **not** better than the product's
own model, and its licence (CC BY-NC training data) rules it out as a default, so it is opt-in and for research
use only. The loop's lesson (more days, larger model) was then applied to the product's own model type: fitted
on 30 November days instead of 21 and three times larger, it finds more collisions at the old model's
false-alarm rates on the 2026 hold-out (mean of the three levels +1.08 points, interval +0.53 to +1.72, nine
districts). Under the rule fixed in advance **it is the new default**. The old default is kept (`--model r2`).

## What the parent has to do

1. **Restart the service** with the same command as before (`python -u run.py --backfill
   ../../local/pems_live/data`). At the start it will log "model changed from
   model_r2_noD_030405060708101112 to model_r3_noD_big_030405060708101112": the old alarms move to
   `data/alarms_model_r2_noD_030405060708101112.jsonl`, the last day is scored again (about 20 seconds, seen on a
   copy of the data), and the budget tracker's score history moves to `data/drift/<old model>/`.
   To stay on the old model instead: add `--model r2`. Nothing else is needed for the default.
2. **Only if the research booster is wanted**: `xgboost` is not installed in the Python that runs the product
   (that Python belongs to another tool, so nothing was installed into it). A copy sits in
   `../model-integration/pylib` (xgboost 3.2.0, installed with `pip install --no-deps --target`). Either
   `pip install xgboost==3.2.0` into the product's Python, or start with
   `PYTHONPATH=../model-integration/pylib python run.py --model xt203 ...`.
3. **Before publishing**: the booster file `model/xt203_e51_days203_big.json` is in `.gitignore` on purpose
   (licence). Everything else in `model/` may be published as before.

## How to switch models

| command | model | notes |
|---|---|---|
| `python run.py` | `model_r3_noD_big_030405060708101112` (new default) | 30 days, 600 trees, 63 leaves |
| `python run.py --model r2` | `model_r2_noD_030405060708101112` (default until today) | unchanged file and manifest (`manifest_r2.json` is a byte copy of the old `manifest.json`) |
| `python run.py --model round1` | `model_noD_040712` | unchanged |
| `python run.py --model xt203` | research booster | needs `xgboost` and the booster file; non-commercial use only |

`--model NAME` reads `model/manifest_NAME.json`; the environment variable `ROADWATCH_MANIFEST=NAME` does the
same for the parts started alone (`python -m roadwatch.detect` and so on). A model change sets the alarms and
the tracker history of the old model aside and scores the last day again.

## What changed (files)

In `../..`:

| file | change |
|---|---|
| `roadwatch/features_xt.py` | new: the booster's 127 inputs, neighbour rule, 6-week usual value, block scoring (copies of the research code) |
| `roadwatch/model.py` | manifest chosen by name; loads an XGBoost JSON booster when the manifest says `"inputs": "xt127"`; clear message when the file or `xgboost` is missing |
| `roadwatch/common.py` | `manifest_file()` (default or `manifest_<NAME>.json`) |
| `roadwatch/detect.py` | scoring handed to `features_xt` for the booster; its usual values added to the day's profile; tracker history set aside on a model change |
| `roadwatch/drift.py` | archive scoring also builds the booster's usual values |
| `roadwatch/evaluate.py`, `notify.py`, `server.py` | read the chosen manifest instead of a fixed file name |
| `run.py` | `--model NAME` |
| `requirements.txt` | `xgboost==3.2.0` (comment: only for `--model xt203`) |
| `.gitignore` | the booster file |
| `model/manifest.json` | **new default** (`model_r3...`), with its hold-out records, the comparison with the previous default and sha256 |
| `model/model_r3_noD_big_030405060708101112.pkl` | new default model (sha256 33b43d7e...2155) |
| `model/manifest_r2.json` | the previous `manifest.json`, byte for byte |
| `model/manifest_xt203.json`, `model/xt203_e51_days203_big.json`, `model/stations_xt.csv` | the opt-in research bundle (sha256 of each file in the manifest; the booster's equals the research file's) |
| `tests/test_xt.py` | new: 9 tests (inputs equal the research inputs, neighbour rule, usual value, model selection, licence fields, tracker history on model change; 2 scoring tests and 1 research-folder test skip when their needs are absent) |
| `tests/test_equality.py`, `tests/helpers.py` | the saved equality case now runs for the default model and for `r2` |
| `tests/fixtures/xt/case.npz`, `live_expected.npz`, `tests/fixtures/equality/expected_r3.npz` | saved cases |
| `README.md` | model section, results tables, limits, tracker, choosing a model, tests, licences |

Not changed: `roadwatch/features.py`, `profile.py`, the web page, the camera, explanation and fusion code,
`manifest_round1.json`, both older model files, `stations.csv`.

In `../model-integration`: `plan.md`, `compat.md`, this file; `check_feats.py` (inputs against the research
code); `score_xt.py`, `refit.py`, `measure.py`, `newdefault.py`, `make_bundle.py` and their outputs
`measure.md`, `measure.json`, `newdefault.json`, `refit.log`, `score_xt.log`, `sc_*.npy` (scores),
`model_REFIT.pkl`, `model_REFIT_DAYS.pkl`, `model_BIG21.pkl`; `pylib/` (xgboost).

## The measurement

Hold-out: 1 to 14 December 2026, crash reports (CCRS) as truth, evaluation code of `../2026-crash-reports/ev26.py`
unchanged. "Found" = an alarm on a measuring station within 800 m on the same route from 5 minutes before to
30 minutes after the reported time; false alarms per measuring station per day. Each candidate is held to the
false-alarm rates the old default obtained at its thresholds (nine districts: 1.038 / 0.189 / 0.045; six:
0.721 / 0.126 / 0.030). Differences in points of collisions found, candidate minus old default; 95% intervals
by resampling the 14 days. Source: `measure.md`, `measure.json`.

| candidate | set | daily | weekly | monthly | mean of the three |
|---|---|---|---|---|---|
| old default (reference) | nine districts, 1,980 collisions | 36.0% found | 29.3% | 19.6% | |
| | six districts, 839 collisions | 33.6% | 26.3% | 17.5% | |
| **refit: 30 days, larger (new default)** | nine | 36.8%, +0.9 (-1.1 to +2.8) | 30.2%, +0.9 (+0.1 to +1.6) | 21.1%, +1.5 (+0.5 to +2.6) | **+1.08 (+0.53 to +1.72)** |
| | six | 35.6%, +2.0 (+0.4 to +3.7) | 28.4%, +2.0 (+1.0 to +3.4) | 19.9%, +2.4 (+1.4 to +3.7) | **+2.15 (+1.31 to +3.04)** |
| 30 days, old size | nine | -0.7 (-2.1 to +0.8) | +0.6 (-0.3 to +1.5) | +0.1 (-0.8 to +0.9) | 0.00 (-0.69 to +0.72) |
| 21 days, larger | nine | -0.8 (-2.7 to +1.1) | -0.5 (-1.4 to +0.4) | +1.4 (+0.2 to +2.6) | +0.07 (-0.92 to +0.97) |
| research booster, 203 days (xt203) | nine | 31.6%, -4.4 (-6.0 to -2.7) | 29.1%, -0.2 (-1.3 to +0.9) | 19.2%, -0.4 (-2.3 to +1.4) | -1.65 (-2.58 to -0.72) |
| | six | 29.6%, -4.1 (-6.0 to -2.1) | 28.4%, +2.0 (-0.2 to +4.2) | 18.1%, +0.6 (-1.9 to +3.0) | -0.48 (-2.22 to +1.14) |
| research booster, 40 days | nine | -7.6 (-9.9 to -5.2) | -1.8 (-3.2 to -0.3) | -2.1 (-4.4 to 0.0) | -3.84 (-4.84 to -2.77) |

The new default at the thresholds it ships with (placed without crash labels: same share of flagged steps on
those days as the old default; `newdefault.json`; intervals here are the wider of resampling days and stations):

| set | daily | weekly | monthly |
|---|---|---|---|
| six districts | 35.9% (32.5 to 39.4) at 0.726 false alarms per station per day | 28.5% (25.1 to 31.8) at 0.118 | 19.4% (16.5 to 22.5) at 0.029 |
| nine districts | 36.7% (34.4 to 39.0) at 1.053 | 30.2% (28.0 to 32.4) at 0.180 | 20.8% (18.8 to 22.7) at 0.043 |

Strictest tier ("confirmed": score at least 4.02 plus the old model's two rules): 24 of 57 events with a
recorded collision within 800 m on six districts (42%, interval 28 to 56%), 61 of 153 on nine (40%, 32 to
48%); the old default's tier: 14 of 51 (27%) and 39 of 134 (29%). No precision above this was measured or is
claimed for any tier.

Research booster with its 2024 thresholds as they are (`freeze.json`), nine districts: 35.6 / 27.6 / 17.3% found
at 0.622 / 0.149 / 0.038 false alarms per station per day (allowed 1.000 / 0.143 / 0.033). With the budget
tracker: 0.732 / 0.158 / 0.040. The tracker is left off in every manifest.

For the record, the study's own sealed month (February 2024, 10,161 collisions, dispatch log, another matching
window; `../autoresearch-loop/product/sealed.json`): larger booster 33.4 / 23.4 / 14.5% against 31.4 / 21.7 /
13.3% for the 40-day booster (mean +1.63, interval +1.16 to +2.15); the stack with the corridor network -0.52
(-0.87 to -0.18).

## Checks run

- `python -m pytest tests -q` in `../..`: **35 passed, 4 skipped** on the product's Python as it is
  (before this work: 27 passed, 1 skipped, none failing). Skipped: `test_against_research_scorer` (needs three
  research folders, as before), `AgainstResearchCode` (needs `ROADWATCH_XT_RESEARCH`), and the two booster
  scoring tests (need `xgboost`). With `PYTHONPATH=../model-integration/pylib`: **37 passed, 2 skipped**;
  with `ROADWATCH_XT_RESEARCH=../2024-dispatch-log` as well: 38 passed, 1 skipped.
- `python run.py --once --no-collect` on a copy of the product's data folder (`ROADWATCH_DATA`, so the running
  service's files were not touched): default model, one cycle, no error, 4,639 alarms for 30 December (the old
  default wrote 4,265 for the same day); `--model xt203` (with the `pylib` path): one cycle, no error, 3,113
  alarms; without `xgboost` it stops with "needs the xgboost package"; `--model r2`: one cycle, no error.
- The measurement set-up reproduces the old default's published test (33.6 / 26.3 / 17.5% at 0.721 / 0.126 /
  0.030; confirmed tier 14 of 51), and the scoring path used for the refits reproduces the stored scores of
  the old default exactly (difference 0.0 on 77,577 scores).

## What was not done, and why

- **The corridor network and the stack**: not integrated. It failed on the study's sealed month.
- **The camera and the verifier**: out of scope.
- **No install into the product's Python** (it is another tool's environment) and nothing sent to GitHub.
- **The full equality run against the research scorer** (`tests/research_equality.py` on all live files) was
  not repeated. It belongs to the old default, whose code path is unchanged; for the new default the research
  scorer was run with the new model file on the saved two-hour case only (5,564 scores equal to 1e-6).
- **The new default has no labelled period that nothing had touched.** Its thresholds were placed on the
  hold-out days' scores (no labels), and those 14 days had been used before to test the old default. A clean
  re-test needs crash reports for days after 14 December; the local crash file is too incomplete there.
- **The budget tracker was not replayed for the new default or tuned for the booster.** It stays off.
- **One fit, one seed.** The refit was not repeated with other seeds, and no larger or longer variant was tried
  after seeing December; the three refits in the table are all that were scored.
- **The research booster's usual values in the measurement rest on 4 to 6 earlier weeks** (the local archive
  starts on 1 November), and values filled in by PeMS are treated as missing, unlike in its training data.
  Both may cost it something on 2026 data; neither was varied.
- **The page's fixed sentences were not edited.** With `--model xt203` it still says the confirmed tier is "a
  high score plus confirmation rules"; for the booster that tier is a score threshold only (the manifest note
  says so).
- **`docs/fusion.md` and `docs/equality.json`** describe 30 December with the old default and were left as they are.
