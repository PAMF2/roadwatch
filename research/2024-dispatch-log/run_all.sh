#!/usr/bin/env bash
# Everything, in order. Windows + bash; python (not python3). About 14.4 GB of downloads, 4 threads.
# Folder: ../2024-dispatch-log. The sealed step (06_test.py) refuses to run twice.
set -e
cd "$(dirname "$0")"
export PYTHONIOENCODING=utf-8
B=https://www.kaggle.com/api/v1/datasets/download/gpxlcj/xtraffic
mkdir -p data work
for f in incidents_y2024.csv sensor_meta_feature.csv node_order.npy; do
  [ -f data/$f ] || curl -sS -L -o data/$f "$B/$f"
done
for m in 09 10 11 12; do   # at most 3 downloads at a time if run in parallel
  [ -f data/2024_p$m.npy ] || curl -sS -L -o data/2024_p$m.npy "$B/year_2024%2Fyear_2024%2F2024_p$m.npy"
done
# LightGBM into the folder (nothing is written on drive C):
#   TMP=$PWD/tmp TEMP=$PWD/tmp python -m pip install --no-cache-dir --no-deps --target pylib lightgbm
python 00_sources.py                 # sources.md: URL, bytes, sha256
python 01_prepare.py tables          # sensors.csv, incidents.csv
for m in 9 10 11 12; do python 01_prepare.py month $m; done
python 02_check.py                   # check.md (first run before 'clean' shows the copied weeks)
python 01_prepare.py clean           # estimated steps -> missing; neighbours among measuring sensors
python 01_prepare.py profile         # usual values from earlier weeks
python 02_check.py                   # check.md, final
python 03_train.py sample            # train rows (22 Sep - 31 Oct)
python 03_train.py fit               # GB and GBnf
python 04_score.py val all           # November scores, all detectors
python ceiling.py val
python 05_validate.py curves         # threshold curves on November
python 05_validate.py table          # validation.md, frozen_candidate.json
python 05_validate.py freeze         # frozen.json  (nothing changes after this)
python 06_test.py                    # opens December ONCE -> results.json
python 07_report.py                  # work/results_auto.md, figure.png (results.md = that table + the written notes)
# live (repeatable):
python score_live.py                 # alarms.jsonl
python eval_live.py                  # live_results.md
# loop: while true; do python score_live.py; python eval_live.py; sleep 240; done
# recent techniques, after the freeze (plan.md addition 2; November only, then a declared second use of December):
#   python 08_next.py sample; python 08_next.py fit GBpl,GBon,GBonB,GBmil,GBnor,GBcor
#   XT_CAND=<cut> python 04_score.py val all GBpl,GBon,... norules ; XT_EXTRA=... python 05_validate.py curves/table
#   python 09_cnn.py windows; python 09_cnn.py train; python 09_cnn.py score val
#   python 10_next_test.py           # second use of December for the variants named in december_second_use.json
