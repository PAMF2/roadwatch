#!/bin/bash
# usage: bash job_r2.sh <worker> <name> <05_fit args...>   round-two job: waits until the nine districts are cached
cd ../2026-crash-reports
w=$1; name=$2; shift 2
n=$(date +%H%M%S)
args="'--r2'"; for a in "$@"; do args="$args, '$a'"; done
cat > work/jobs/${w}_${n}_${name}.py.tmp <<EOF
import sys, os, time, importlib
import c26, ev26, f26, m17, fastpred
for m in (c26, ev26, f26, fastpred, m17):
    importlib.reload(m)
need = [os.path.join(c26.WORK, f'valX_d{d:02d}.f16') for d in c26.DISTRICTS] + [os.path.join(c26.WORK, f'train_d{d:02d}.npz') for d in c26.DISTRICTS]
while not all(os.path.exists(p) for p in need) or os.path.exists(os.path.join(c26.WORK, 'jobs', 'A_161400_cache2.py')):
    time.sleep(5)
sys.argv = ['05_fit.py', $args]
exec(compile(open('05_fit.py', encoding='utf-8').read(), '05_fit.py', 'exec'))
EOF
mv work/jobs/${w}_${n}_${name}.py.tmp work/jobs/${w}_${n}_${name}.py
echo queued ${w}_${n}_${name}
