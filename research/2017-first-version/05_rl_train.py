"""RL stage, train span only: cross-fitted GB scores, then fitted Q-iteration for each false-alarm cost c.
Resumable: every finished piece is a file in work/."""
import os
import sys

from common import Store, WORK
from rl import C_GRID, crossfit_scores, fit_policy

st = Store()
crossfit_scores(st)
logf = open(os.path.join(WORK, "rl_train.log"), "a", encoding="utf-8", newline="\n")


def log(s):
    print(s, flush=True)
    logf.write(s + "\n")
    logf.flush()


for c in ([float(x) for x in sys.argv[1:]] or C_GRID):
    fit_policy(st, c, log)
