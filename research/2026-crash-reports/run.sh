#!/bin/bash
# usage: bash run.sh <log name> <script and args...>   (runs in this folder, output to work/<log name>.log)
cd ../2026-crash-reports
export PYTHONIOENCODING=utf-8 PYTHONDONTWRITEBYTECODE=1
log=$1; shift
python "$@" > work/$log.log 2>&1
echo "exit $?" >> work/$log.log
