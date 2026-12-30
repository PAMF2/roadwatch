"""The base's detectors re-scored on validation with the same Ev call as mine (district 04 collisions).
  python 25_base.py R1 GB17 ALL ...     R1, R2, CA, GB17, PF17 from work/sc_<name>.dat; others from work/scv_<name>.npy"""
import os
import sys

import numpy as np

import nx
from nx import BWORK, NT, LEAD, span_idx, evaluate_val

v0, v1 = span_idx("val")
N = len(nx.stations())
for name in sys.argv[1:]:
    p = os.path.join(BWORK, f"sc_{name}.dat")
    if name in ("R1", "R2", "CA", "GB17", "PF17", "NEW") and os.path.exists(p):
        Sc = nx.RowFile(p, np.float32, (N,), NT)[v0 - LEAD:v1]
    else:
        Sc = np.load(os.path.join(BWORK, f"scv_{name}.npy"))
    evaluate_val(f"base_{name}{nx.SUF}", Sc, note=f"base detector {name}, its saved validation scores", dists=nx.DISTS,
                 save_scores=False)
