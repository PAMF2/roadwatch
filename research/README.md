# Research: one folder per study

Each folder holds the plan (written before the numbers, with dated additions), the results file, the figure, the
frozen settings and the scripts. Read the results file of a study before its code. The summary is in the root
`README.md`; the tables are in `RESULTS.md`.

## What is not here

- **No data.** No sensor files, no crash reports, no highway patrol log, no XTraffic file, no camera still.
- No caches, no saved scores, no alarm lists, no model dumps of the studies (the three models the product uses are
  in `model/` at the root). Nothing fitted on XTraffic (CC BY-NC 4.0) is included: not the boosters of the
  autoresearch loop (one of them is the product's opt-in `--model xt203`), not the verifier's boosters, not the
  corridor networks. The camera model's weights are not included either (they were fitted on private stills).
- Left out on purpose: `false_events.md` and section 3 of `check.md` of the 2024 study (they print rows of the dispatch log), the case list, key,
  judgments and demo page of the camera check (they name log entries and camera pictures), the downloaded paper
  texts of the two surveys, and the figure of the GPU round (it plots the void `queue10` tier).
- Left out of the studies added on 2026-12-31: `precision-verifier`: `false_stage1.md`, `false_verifier.md`,
  `false_verifier_aug.md` and their JSON (they print rows of the dispatch log), `work/stage1_val.json` and
  `work/test_aug.json` (large; `results.md` is written from them); `camera-model`: every still, the feature cache,
  `dataset.zip`, `examples.html` (it shows camera pictures), `cameras.csv` and the per-still and per-event
  prediction tables (they are tied to single cameras and log entries); `where-it-works`: the working tables in
  `w/` (they hold crash-report and dispatch-log rows); `autoresearch-loop`: the raw 30-second files, the smoke-run
  logs, and `ar_runner_b3.py` (byte for byte `ar_runner.py`); `model-integration`: the refitted model files that
  were not chosen, the saved scores, and the local copy of `xgboost`; `2024-dispatch-log/gpu-round`: the output of
  `xt_gpu2.py` (no report was written for it) and the event lists of both rounds.
- Left out of `impact-triage` (added on 2026-12-31, after the folders above): `models/` (36 boosters fitted on
  XTraffic), `work/` (the incident tables, which hold rows of the dispatch log; the delay arrays; the frozen
  settings `frozen.json` and the test numbers `test.json`, from which `results.md` is written; the copy of the
  plan as first written) and the run logs. `results.md`, `STATE.md` and `handover.md` name files of those two
  folders: they are not here. The freeze and opening times are in `results.md`.
- Left out of `sensors-first` (added on 2027-01-01): `work/` (the per-alarm tables, the measure and split files
  `meas_*.json`, `split_*.json`, `grid_nov.json`, `live.json`, from which `results.md` is written, and the printed
  series of the 30 cases read one by one, which name sensors and entries of the dispatch log). For the same
  reason the date, time, route and sensor of each of the 30 cases are not in `results.md` nor in the list typed
  into `04_report.py`; what is left of a case is the type of the later entry, its minutes and distance, and a
  reading in words. `results.md` and `STATE.md` name files of `work/`: they are not here. `frozen_first.json`
  (the levels and the setting chosen on November, with its November counts) is here.
- **Derived numbers of the 2024 dataset are here, and they carry its licence.** XTraffic is CC BY-NC 4.0 (credit,
  non-commercial use only). No file of it is here, but every table of the 2024 studies is computed from it, and
  some files hold counts per sensor: in `where-it-works`, the `B_` entries of `frozen_disc.json` (false-alarm
  counts and ranks of single sensors, under the numbers the study's scripts give them), `domain_B.json`,
  `domain_B_disc.json`, `domain_B_conf.json`, `domain_B_conf_read.json` and the base-2024 parts of
  `tables_disc.json`, `tables_conf.json` and `verdicts.json`. Treat these files, and the result files of
  `2024-dispatch-log`, `autoresearch-loop`, `precision-verifier`, `impact-triage` and `sensors-first`
  (`results.md`, `handover.md`, `figure.png`, `frozen_first.json`), as derived statistics of a CC BY-NC dataset:
  the Apache licence of this repository covers the code and the text, not a commercial use of those numbers.
  The same holds for the numbers of `impact-triage` that the product quotes under its list of logged collisions
  (`roadwatch/fuse.py`, `RANKING_NOTE`) and in `docs/PRODUCT.md`: the product's delay measurement is code under
  the Apache licence and holds no XTraffic value, the quoted percentages are statistics of the 2024 dataset.
  And for the numbers of `sensors-first` that the product quotes for its "unexplained, strong" tier
  (`roadwatch/explain.py`, `FOLLOW_NOTE`; the definitions in `web/index.html`; `docs/PRODUCT.md`;
  `docs/fusion.md`): the two counts and the chance reference are code under the Apache licence and hold no
  XTraffic value, the quoted percentages are statistics of the 2024 dataset.
- **Links that leave the repository.** `autoresearch-loop/colab_cell_batch3.txt`, `colab_cell_batch4.txt` and
  `colab_cell_final.txt` are the cells that were run on the GPU session. Each downloads a runner file from a
  public gist of the repository owner. The gists were made from the runner files of this folder and hold the same
  code; they were not compared again when this was written, so read the files here, not the gists. The cell of
  batch 3 names `ar_runner_b3.py`: that file is `ar_runner.py` here (byte for byte).

So no result can be repeated from this repository alone: download the data first.

## What was changed against the working folders

- Paths of the machine the work ran on were replaced. A sibling study is now `../<folder>`; inputs that are not
  published are expected under `local/` at the repository root (ignored by git). Folder names in the texts were
  replaced the same way. Nothing else in the scripts was edited, and they were **not run again after this change**.
- `2026-crash-reports/results2.md`, `results2_notes.md` and two headings in `09_report.py` carry the wording fixes
  asked by the audit (`2026-crash-reports/audit/audit.md`, section 4). The numbers are the original ones. The plan
  and the other scripts still say "unseen"; the audit explains why that word says too much.
- The JSON files and the log of the GPU round have the void `queue10` tier removed.
- The folders added on 2026-12-31 got the same path replacement and one more: the contact string that two
  download scripts send was changed to the one the product sends. `gpu-round/xt_gpu3.*` were replaced by the
  version that ran. `gpu-round/may-2024/results.md` and `table.py` were written for this repository, from the
  stored JSON of the run: the run left no report and no log.
- Two folder notes are written for the product's maintainer, not for a reader of this repository:
  `model-integration/handover.md` and `camera-model/STATE.md` describe steps on the machine the work ran on.
- `impact-triage` got the same path replacement (its 2024 and 2026 arrays are expected under `local/pooled/`,
  the 2024 log in `../2024-dispatch-log/data/`, the product at `../..`; a sibling study it names, on secondary
  collisions, is not published and is now named in words). Nothing else was edited. Its `handover.md` and
  `STATE.md` are as written for the product's maintainer before the product was changed: `handover.md` says
  "nothing was changed" and proposes what `roadwatch/triage.py` and `roadwatch/fuse.py` now do in part (its
  section 3 A and E; not B, the queue reach, and not C, the model). The product differs from the design in
  points that `docs/PRODUCT.md` and `RESULTS.md`, section 17, list.
- `sensors-first` got the same path replacement (the scores, series and log it reads are the `work/` arrays
  built by `../2024-dispatch-log`; the product is at `../..`, its stored files in `../../data`; a sibling study
  on secondary collisions and the folder of further 2024 months are named in words or as `local/pooled`). The
  two path lines of `lib.py` and `03_live.py` were rewritten for that and the 30 cases lost their place and time
  (see above); `results.md` was written again by `04_report.py` after that change, from the same `work/` files,
  and three phrases were reworded (one named the request behind the study, one called the minutes to the entry
  a "lead", one said of the 27% that the station was in the queue "of something" where it means the incident
  logged farther down the road). Nothing else was edited, and the other scripts were not run again. `03_live.py` and `04_report.py`
  read the product's `events.json` as it was on 31 December 2026: its key `minutes_of_lead_median` is now
  `minutes_to_entry_median`. Its `handover.md` and `STATE.md` are as written for the product's maintainer
  before the product was changed: `handover.md` says "nothing in `roadwatch` was changed" and proposes what
  `roadwatch/explain.py` and the page now do in part (its section 2, points 2 and 3: the wording, the count
  at the place, the chance reference; the reference on other days reads the log by its logged minute). Not
  done: point 1 (a flag from `first_seen`; the product still counts an entry logged up to 10 minutes after the
  alarm as known), point 4 (route and direction filled in later), point 5 (the browser and webhook alerts for
  this tier stay, with a label that promises no unreported event), and everything in its section 3 (what must
  be stored for a 2026 test). The product's tier also differs from the study's "silent": see `docs/PRODUCT.md`.

## Inputs under `local/`

| folder | what | from |
|---|---|---|
| `local/pems_arch/data/` | PeMS daily station files, 5-minute (`d<NN>_text_station_5min_YYYY_MM_DD.txt.gz`), Nov-Dec 2026 | `https://pems.dot.ca.gov/feeds/clhouse/` |
| `local/pems_arch/crashes_2026.csv` | crash reports 2026 (CCRS) | dataset `ccrs` on `https://data.ca.gov` |
| `local/pems_live/` | live 5-minute files in `data/`, and `vds_config.xml.gz` | `https://pems.dot.ca.gov/feeds/` (or `python -m roadwatch.collect`, which writes the same files to `data/live/`) |
| `local/cams/` | highway patrol incident feed and camera lists, collected live | QuickMap and CWWP2 (see root `README.md`) |
| `local/pooled/work24/`, `local/pooled/work26/` | arrays [5-minute steps, sensors] as raw 16-bit floats: `speed.dat`, `flow.dat`, `occ.dat`, the usual values `u_speed.dat`, `u_flow.dat`, `u_occ.dat`, the measuring flag `obs.dat` (8-bit), and `stations.csv`; 2024: XTraffic, 8,601 sensors, from 31 Dec 2023; 2026: PeMS archive, 10,081 sensors, 1 Nov-28 Dec (used by `impact-triage`) | built by a study that is not published here, from XTraffic 2024 (`2024-dispatch-log/sources.md`) and the PeMS archive; the layout is read by `impact-triage/tr.py` (`rd`, `T0`, `NST`) |

The 2017 and 2024 studies download their own data into `data/` inside their folder.

## Repeat

Use `python` 3.11, `PYTHONIOENCODING=utf-8`. Extra packages beyond `requirements.txt`: `scipy`, `numba`, `pyarrow`,
`matplotlib`; `lightgbm` (2024 study, arXiv inputs, verifier); `torch` (networks, camera model); `xgboost` (GPU
round, autoresearch loop, model integration); `transformers` and `torchvision` (camera model).
A sealed-test script refuses to run twice while its `test_opened*.json` is present. To repeat from zero, delete
that file and the frozen files first; a repeat is then a new run, not the sealed result.

| folder | sealed period | commands | downloads |
|---|---|---|---|
| `2017-first-version` | June 2017 | `bash run_all.sh` | 3 public files, about 300 MB, fetched by `00_fetch.py` with hash checks |
| `2026-crash-reports` | 1-14 Dec 2026 | "Commands" at the end of `results.md` (round one) and `results2.md` (round two); `03_transfer.py` for `transfer.md` | the `local/` inputs above |
| `2026-crash-reports/audit` | none (it checks round two) | script list in `audit.md`, section 6; needs the study's `work/` folder | same |
| `2024-dispatch-log` | Dec 2024 | `bash run_all.sh` | 14.4 GB of XTraffic from Kaggle, no login |
| `2024-dispatch-log/gpu-round` | July 2024 (`xt_gpu.py`), May 2024 (`xt_gpu3.py`, result in `may-2024/`) | open `xt_gpu.ipynb`, then `xt_gpu3.ipynb`, on a GPU session and run all | it downloads XTraffic itself |
| `autoresearch-loop` | Feb 2024 | on a GPU session, the runner files with the environment variable `AR_BATCH`: `ar_runner.py` (batches 1 to 3, as `results.md` says; `ar_runner_b2.py` is kept as found), `ar_runner_b4.py` (batch 4), `ar_runner_b5.py` with `AR_BATCH=99` and `AR_WINNER` for the sealed month (the cells used are in `colab_cell_*.txt`); put each printed output into `inbox/`, then `python make_results.py`. The 30-second check: `ls30_fetch.py`, then `ls30_ceiling.py` | XTraffic (the runner downloads it); raw 30-second files listed in `raw_sources.txt`, about 1 GB |
| `precision-verifier` | Aug 2024 | "Order of a rerun" at the end of `results.md` | three more months of XTraffic (`sources.md`), and the arrays built by `2024-dispatch-log` |
| `where-it-works` | none (confirmation on 1-14 Dec 2026 and Dec 2024, both opened before) | "Commands" at the end of `results.md` | arrays built by `2026-crash-reports` and `2024-dispatch-log`; rain from Open-Meteo (`sources.md`) |
| `impact-triage` | Nov-Dec 2024 | the table of steps in `STATE.md`, in its order (`01_events.py` to `11_describe.py`; `06_fit.py` and `07_test.py` refuse to run twice); it cannot be repeated from here as it stands: the arrays it reads are not built by a published script | `local/pooled/` above; the 2024 log downloaded by `2024-dispatch-log` |
| `camera-model` | none (later hours of 30 Dec 2026) | cannot be repeated: the stills are private and not kept here. `plan.md`, `results.md` and the scripts describe what was done; `handover.md`, "Retraining", gives the order |  |
| `model-integration` | none (hold-out 1-14 Dec 2026, opened before) | `python refit.py cache && python refit.py fit REFIT REFIT_DAYS BIG21 && python refit.py score && python score_xt.py && python measure.py && python newdefault.py measure` | arrays built by `2026-crash-reports`; the two booster files of `autoresearch-loop` for the `XT` rows |
| `program-search` | 1-14 Dec 2026, district 4 | "8. Commands" in `results.md` | arrays built by `2026-crash-reports` |
| `cpu-network-and-thresholds` | 1-14 Dec 2026 | "Commands" in `results.md` | arrays built by `2026-crash-reports` |
| `arxiv-inputs` | none (validation only) | `python 10_feats.py && python 20_fit.py && python 30_drift.py && python 50_report.py` | arrays built by `2026-crash-reports` |
| `camera-blind-check` | none (one morning) | cannot be repeated: the stills of that morning are not kept here and the judge was a vision model in a chat session. `plan.md` and `handover.md` describe the protocol |  |
| `techniques-survey` | none | notes only; the three small check scripts read `local/pems_arch/crashes_2026.csv` |  |
| `sensors-first` | none sealed (every choice on Nov 2024, reported on Dec 2024, which study 5 had opened for other measures) | `python 01_measure.py nov && python 01_measure.py dec && python 02_split.py nov && python 02_split.py dec && python 03_live.py && python 04_report.py` (`01_measure.py dec` refuses to run without `frozen_first.json`; to choose the November setting again, delete that file first: a repeat is then a new run) | the `work/` arrays and scores built by `2024-dispatch-log` (`bash run_all.sh` there); `03_live.py` reads the product's own `data/` |

`sign-times` (added on 2027-01-01) is not in the table: it holds a plan and nothing to run. Its test has not
been run; the plan says which rows of the product's `data/` it will read and when.

Observed: the runs that produced the published files. Not observed: any run from this repository layout.
