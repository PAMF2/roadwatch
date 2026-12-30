#!/usr/bin/env bash
# One command to repeat everything:  bash run_all.sh
# Every step keeps its finished pieces in work/ and skips them on a second run (safe to restart after a kill).
# June is opened once: when test_opened.json exists, 04_test.py only rebuilds the report from the saved June
# scores (and refuses if frozen.json or frozen_rl.json changed). To repeat from zero, first run:
#   rm -rf work frozen.json frozen_rl.json test_opened.json
# (about 1 hour on 3 threads. A repeat from zero was NOT run; the repeat that reuses the saved models and scores
# was run and reproduced frozen.json, frozen_rl.json, results.json and figure.png exactly.)
set -e
cd "$(dirname "$0")"
export PYTHONIOENCODING=utf-8 OMP_NUM_THREADS=3
python 00_fetch.py          # 3 public files, sha256 checked
python 01_prepare.py        # speed grid, usual profile (Jan-Apr), collisions without any text
python 02_train.py          # GB, GB-own, CNN on Jan-Apr
python 03_validate.py       # May: thresholds -> frozen.json
python 05_rl_train.py       # RL stage: cross-fitted scores, fitted Q-iteration per cost c (Jan-Apr)
python 06_rl_validate.py    # May: policy and persistence settings -> frozen_rl.json, validation.md
if [ -f test_opened.json ]; then python 04_test.py --rebuild-from-saved-scores; else python 04_test.py; fi
python 07_results_md.py     # results.md = results_head.md + the tables
python 10_pf_2017.py        # profile-free model for the live run: fit, May thresholds -> frozen_live.json,
                            # June again (second use) -> results_pf.md
# Live (not part of the repeat; needs the collector folders):
#   python live.py --update && python live_eval.py
