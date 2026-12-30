#!/bin/bash
# usage: [PHASE=search] bash run.sh c_010 c_011 c_012 ...
# Names are dealt to 3 worker processes (1 thread each = 3 threads in total); a worker runs its names in turn.
cd ../program-search
export PYTHONIOENCODING=utf-8 PYTHONDONTWRITEBYTECODE=1 EVOLVE_THREADS=1
phase=${PHASE:-search}
w=("" "" "")
i=0
for c in "$@"; do w[$((i % 3))]+=" cands/$c.py"; i=$((i + 1)); done
for k in 0 1 2; do
  if [ -n "${w[$k]}" ]; then python evaluate.py ${w[$k]} --phase $phase & fi
done
wait
