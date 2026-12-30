#!/bin/bash
# usage: bash job.sh <worker A|B> <name> <script> [args...]   queues a job for a worker
cd ../2026-crash-reports
w=$1; name=$2; script=$3; shift 3
n=$(date +%H%M%S)
args=""; for a in "$@"; do args="$args, '$a'"; done
cat > work/jobs/${w}_${n}_${name}.py.tmp <<EOF
import sys, importlib
import c26, ev26, f26, m17, fastpred
for m in (c26, ev26, f26, fastpred, m17):
    importlib.reload(m)
sys.argv = ['$script'$args]
exec(compile(open('$script', encoding='utf-8').read(), '$script', 'exec'))
EOF
mv work/jobs/${w}_${n}_${name}.py.tmp work/jobs/${w}_${n}_${name}.py
echo queued ${w}_${n}_${name}
