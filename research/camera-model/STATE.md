# State of the camera training (written 2026-12-31 00:50 UTC, low-consumption mode asked by the owner)

## Done
- `plan.md` (dated before the test span existed; changes listed at its end).
- Features of every training-span still (DINOv2 ViT-S/14 and ResNet18, frozen) in `cache/feat_*.npz`.
- Fitted and frozen before the end of the test span (`frozen.json`, 00:07 UTC): `model/stageA_A.pt` (stage A, cut 15:15
  Pacific), `model/stageA_B.pt` (early copy, cut 14:00), `model/stageB.pkl` (confirmer). Cross-validation on the
  training span only: `model/cvA_A.json`, `model/cvA_B.json`, `model/cvB.json`.
- `infer.py`, `handover.md`, `results_notes.md` (limits, what would help), test and report scripts, dry-run checked
  on the training span (`*_dry.*` files are that check, not results).
- GPU package: `colab/train.ipynb` (generated from `colab/train_src.py`), checked top to bottom on CPU with a tiny
  subset, including a rerun that resumes from its caches. The interim `colab/dataset.zip` of 22:40 UTC is replaced
  by the final one when the chain below reaches step D.

## Running: ONE chain, one process at a time, 1 thread, Windows idle priority, under 1 GB (`final.log`)
A. `a3_extract.py`: embeds the stills of the test span as they arrive; stops by itself a few minutes after the
   freeze (17:45 Pacific = 01:45 UTC).
C. at 02:00 UTC `a2_lists.py`, `b1_build.py`: final lists and sequences.
D. `colab/make_zip.py`: the FINAL `colab/dataset.zip` (about 1.3 GB, 15 to 25 minutes).
E. the tests, once: `a6_test.py` (stage A), `c2_reverse.py`, `b3_test.py` (stage B), `c1_alarms.py` (stage C),
   `r1_report.py` -> `results.md`, `figure.png`, `examples.html`, `cameras.csv`. Last line of `final.log`: ALLDONE.

## If the chain is stopped before ALLDONE
Each step is resumable and can be run alone, in this order, from this folder with
`PYTHONIOENCODING=utf-8 PYTHONDONTWRITEBYTECODE=1 CAM_IDLE=1 CAM_THREADS=1 OMP_NUM_THREADS=1`:
`python a3_extract.py` (after 01:46 UTC it drains and exits), `python a2_lists.py`, `python b1_build.py`,
`python colab/make_zip.py`, `python a6_test.py`, `python c2_reverse.py`, `python b3_test.py`, `python c1_alarms.py`,
`python r1_report.py`. The test scripts refuse to run if the model files differ from `frozen.json`.
To stop the extractor cleanly: create the empty file `cache/STOP` (delete it before the next start).

## After the frozen models were written (no effect on any number)
The test scripts were changed at 00:48 UTC to load only the stills they score and to score in pieces (memory under
1 GB), and every script can run at idle priority with one thread. `frozen.json` holds the hashes of the earlier
versions of `lib.py`, `common.py`, `a6_test.py`, `b3_test.py`, `c1_alarms.py`; the model hashes are unchanged and
are what the test scripts check.

## Not done on this machine
V-JEPA 2, end-to-end fine-tuning: only in the notebook (GPU). When `outputs.zip` comes back, `pred_stills.parquet`
and `pred_sequences.parquet` hold every method's scores (columns named in `metrics.json`, `method_columns`);
stage C can be rerun on them with a small change of `c1_alarms.py` (read the sequence score from that file).

## Update 2026-12-31 02:20 UTC: the chain finished (ALLDONE 02:12 UTC)
Everything under "Running" is done: `results.md`, `figure.png`, `examples.html` (private, 14 cases), `cameras.csv`,
`results/` (test json and per-still, per-sequence, per-event predictions), final `colab/dataset.zip` (1.15 GB,
38,165 stills, 3,835 sequences). The collection stopped at about 16:50 Pacific, so the test span is shorter than
planned and has no night (see `results.md`). Nothing of this folder is running.
