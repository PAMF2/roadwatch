"""Check: the base's Ev of 19:30 UTC (keeps only the district's columns) gives the same validation numbers as its
Ev of 19:00 UTC (all columns), on one score array.
  python 22_check_ev.py net_bal      (compares with the entry written by the full-array run, kept as *_fullev)"""
import os
import sys

import numpy as np

import nx
from nx import WORK, VJ, read_json, write_json, evaluate_val

name = sys.argv[1]
J = read_json(VJ)
full = J[name]
J[name + "_fullev"] = full
write_json(VJ, J)
e = evaluate_val(name, np.load(os.path.join(WORK, f"scv_{name}.npy")), note=full["note"], save_scores=False)
same = all(abs(e["levels"][lv][k] - full["levels"][lv][k]) < 1e-12 for lv in nx.LEVELS for k in ("th", "share", "fa_rate"))
print("identical to the full-array run:", same)
nx.write_text(os.path.join(WORK, "check_ev.txt"), f"{name}: cut Ev identical to full Ev: {same}\n")
