#!/bin/bash
# usage: bash retry.sh <log name> <script and args...>  : runs the script, up to 6 tries (the shared machine runs out of memory at times)
cd ../2026-crash-reports
export PYTHONIOENCODING=utf-8 PYTHONDONTWRITEBYTECODE=1
: ${OMP_NUM_THREADS:=2}; : ${NUMBA_NUM_THREADS:=2}; export OMP_NUM_THREADS NUMBA_NUM_THREADS
log=$1; shift
for i in 1 2 3 4 5 6; do
  python "$@" >> work/$log.log 2>&1 && { echo "exit 0" >> work/$log.log; exit 0; }
  echo "try $i failed" >> work/$log.log; sleep 20
done
echo "exit 1" >> work/$log.log
