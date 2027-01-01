# State of `impact-triage` (kept current; last update 31 Dec 2026, about 20:45 machine clock)

**All steps are done.** Read `results.md` (summary first), `handover.md`, `plan.md` (its last section lists every
change made after it was written), `figure.png`. Nothing runs in the background.

Environment: `export PYTHONIOENCODING=utf-8 PYTHONDONTWRITEBYTECODE=1`, `python`.
Every script imports `tr.py` (below-normal priority, 4 threads; peak memory about 1 GB in `04_table.py ALL`).
Read-only inputs: `../../local/pooled/work24` and `work26`, `../2024-dispatch-log/data/incidents_y2024.csv`,
`../../data` and `../../model/stations.csv` (copied into `work/y26/snap` at 20:22). No network.
Every step skips what exists. One heavy step at a time.

| step | state | files | redo (time) |
|---|---|---|---|
| plan | written 19:34:41, before any number; copy as first written in `work/plan_as_first_written.md` | `plan.md` | |
| incidents 2024 | done | `01_events.py` -> `work/events_COL.csv`, `events_ALL.csv`, `events_COLP.csv` (placebo), `funnel_log.json` | 15 s |
| delay per station-step | done | `02_dens.py` -> `work/q.dat`, `e.dat` (1.4 GB each), `hist_fit.npz`, `dens_done.npy` | 4 min, resumable per day |
| extraction | done | `03_extract.py COL`, `COLP`, `ALL` -> `work/x_<SET>_<MM>.npz` (`core.py`) | 4 / 4 / 6 min, resumable per month |
| tables | done | `04_table.py COL`, `ALL`, then `COLP` -> `work/out_<SET>.parquet`, `tab_<SET>_h<5,10,20>.parquet`, `features_<SET>.json`, `hist_inc_<SET>.parquet` (`feat.py`) | 1 / 3 / 1 min |
| step 1 | done on FIT, CHOOSE (19:57); TEST added by the test run | `05_step1.py` -> `work/step1_FIT_CHOOSE.md/.json`, `step1_TEST.md/.json` | 1 min |
| fit, freeze | done, frozen 20:16:44 | `06_fit.py` -> `models/*.pkl`, `work/choose_<SET>.json`, `work/frozen.json` | 17 min; **refuses to run while `frozen.json` exists** |
| test | done, opened once 20:19:34 | `07_test.py` -> `work/test_opened.json`, `work/test.json`, `step1_TEST.*` | 2 min; **refuses to run again**; `TRIAGE_DRY=1 python 07_test.py` runs the same code on CHOOSE into `work/dry.json` |
| figure | done | `10_figure.py` (from `work/test.json`) -> `figure.png` | 2 s |
| 2026 | done (29 hours of product state; not a test in any strong sense) | `08_y2026.py snap`, `run` -> `work/y26/snap/`, `tab26.parquet`, `test26.json` | 1 min; `snap` copies the product's files again (more hours each time it is rerun) |
| description on CHOOSE | done | `11_describe.py` -> `work/describe_choose.md/.json` | 15 s |
| results | assembled | `09_results.py` joins `work/summary.md`, `work/notmeasured.md` (hand-written) and tables from the json files into `results.md` | 5 s |
| handover | written | `handover.md` | |

Not done, and why: January-21 March 2024 (no usual profile); district 11 in 2024 (no data); a real 2026 test (the
product's log starts 29 Dec 2026 and overlaps 29 hours of its own sensor state; see `handover.md` 3 E for what to
store); collision entries without a direction in the road text in 2026 (left out).

To extend the 2026 check when the product has run longer: `python 08_y2026.py snap; python 08_y2026.py run;
python 09_results.py`. Nothing is fitted or chosen there; the frozen 2024 models are applied as they are.
