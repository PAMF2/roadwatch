# Research: one folder per study

Each folder holds the plan (written before the numbers, with dated additions), the results file, the figure, the
frozen settings and the scripts. Read the results file of a study before its code. The summary is in the root
`README.md`; the tables are in `RESULTS.md`.

## What is not here

- **No data.** No sensor files, no crash reports, no highway patrol log, no XTraffic file, no camera still.
- No caches, no saved scores, no alarm lists, no model dumps of the studies (the two models the product uses are in
  `model/` at the root). The models trained on XTraffic (CC BY-NC 4.0) are not included.
- Left out on purpose: `false_events.md` and section 3 of `check.md` of the 2024 study (they print rows of the dispatch log), the case list, key,
  judgments and demo page of the camera check (they name log entries and camera pictures), the downloaded paper
  texts of the two surveys, and the figure of the GPU round (it plots the void `queue10` tier).

So no result can be repeated from this repository alone: download the data first.

## What was changed against the working folders

- Paths of the machine the work ran on were replaced. A sibling study is now `../<folder>`; inputs that are not
  published are expected under `local/` at the repository root (ignored by git). Folder names in the texts were
  replaced the same way. Nothing else in the scripts was edited, and they were **not run again after this change**.
- `2026-crash-reports/results2.md`, `results2_notes.md` and two headings in `09_report.py` carry the wording fixes
  asked by the audit (`2026-crash-reports/audit/audit.md`, section 4). The numbers are the original ones. The plan
  and the other scripts still say "unseen"; the audit explains why that word says too much.
- The JSON files and the log of the GPU round have the void `queue10` tier removed.

## Inputs under `local/`

| folder | what | from |
|---|---|---|
| `local/pems_arch/data/` | PeMS daily station files, 5-minute (`d<NN>_text_station_5min_YYYY_MM_DD.txt.gz`), Nov-Dec 2026 | `https://pems.dot.ca.gov/feeds/clhouse/` |
| `local/pems_arch/crashes_2026.csv` | crash reports 2026 (CCRS) | dataset `ccrs` on `https://data.ca.gov` |
| `local/pems_live/` | live 5-minute files in `data/`, and `vds_config.xml.gz` | `https://pems.dot.ca.gov/feeds/` (or `python -m roadwatch.collect`, which writes the same files to `data/live/`) |
| `local/cams/` | highway patrol incident feed and camera lists, collected live | QuickMap and CWWP2 (see root `README.md`) |

The 2017 and 2024 studies download their own data into `data/` inside their folder.

## Repeat

Use `python` 3.11, `PYTHONIOENCODING=utf-8`. Extra packages beyond `requirements.txt`: `scipy`, `numba`, `pyarrow`,
`matplotlib`; `lightgbm` (2024 study, arXiv inputs); `torch` (networks); `xgboost` (GPU round).
A sealed-test script refuses to run twice while its `test_opened*.json` is present. To repeat from zero, delete
that file and the frozen files first; a repeat is then a new run, not the sealed result.

| folder | sealed period | commands | downloads |
|---|---|---|---|
| `2017-first-version` | June 2017 | `bash run_all.sh` | 3 public files, about 300 MB, fetched by `00_fetch.py` with hash checks |
| `2026-crash-reports` | 1-14 Dec 2026 | "Commands" at the end of `results.md` (round one) and `results2.md` (round two); `03_transfer.py` for `transfer.md` | the `local/` inputs above |
| `2026-crash-reports/audit` | none (it checks round two) | script list in `audit.md`, section 6; needs the study's `work/` folder | same |
| `2024-dispatch-log` | Dec 2024 | `bash run_all.sh` | 14.4 GB of XTraffic from Kaggle, no login |
| `2024-dispatch-log/gpu-round` | July 2024 (`xt_gpu.py`), May 2024 (`xt_gpu3.py`, not run) | open `xt_gpu.ipynb` on a GPU session and run all | it downloads XTraffic itself |
| `program-search` | 1-14 Dec 2026, district 4 | "8. Commands" in `results.md` | arrays built by `2026-crash-reports` |
| `cpu-network-and-thresholds` | 1-14 Dec 2026 | "Commands" in `results.md` | arrays built by `2026-crash-reports` |
| `arxiv-inputs` | none (validation only) | `python 10_feats.py && python 20_fit.py && python 30_drift.py && python 50_report.py` | arrays built by `2026-crash-reports` |
| `camera-blind-check` | none (one morning) | cannot be repeated: the stills of that morning are not kept here and the judge was a vision model in a chat session. `plan.md` and `handover.md` describe the protocol |  |
| `techniques-survey` | none | notes only; the three small check scripts read `local/pems_arch/crashes_2026.csv` |  |

Observed: the runs that produced the published files. Not observed: any run from this repository layout.
