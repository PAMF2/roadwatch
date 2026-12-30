#!/bin/bash
# retry.sh <log> <command...>: reruns a resumable script when it dies (this machine runs out of memory at times)
log=$1; shift
for i in 1 2 3 4 5 6 7 8; do
  "$@" >> "$log" 2>&1 && exit 0
  echo "--- attempt $i failed $(date -u +%H:%M:%S); retry in 20 s" >> "$log"
  sleep 20
done
exit 1
