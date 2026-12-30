"""T6: the base's booster re-scored with the same Ev call, and its mean with the corridor network (plan.md).
  python 60_stack.py <base variant> <network name> [more network names]"""
import os
import sys

import numpy as np

import nx
from nx import BWORK, WORK, evaluate_val, paired, read_json, write_json

dists = nx.DISTS
SUF = nx.SUF
bv = sys.argv[1]
G = np.load(os.path.join(BWORK, f"scv_{bv}.npy")).astype(np.float32)
if not os.path.exists(os.path.join(WORK, f"valdet_base_{bv}{SUF}.npz")):
    evaluate_val(f"base_{bv}{SUF}", G, note=f"base booster variant {bv}, its saved validation scores", dists=dists,
                 save_scores=False)
norm = lambda a: (float(np.nanmean(a)), float(np.nanstd(a)))
mg, sg = norm(G)
for nn_ in sys.argv[2:]:
    Sn = np.load(os.path.join(WORK, f"scv_net_{nn_}{SUF}.npy"))
    mn, sn = norm(Sn)
    for w in (0.25, 0.5, 0.75):
        name = f"stack_{bv}_{nn_}_w{int(100 * w)}{SUF}"
        evaluate_val(name, w * (Sn - mn) / sn + (1 - w) * (G - mg) / sg,
                     note=f"{w} x network {nn_} + {1 - w} x base booster {bv}, standardised on validation",
                     dists=dists, save_scores=False)
        J = read_json(nx.VJ)
        J[name]["norm"] = {"net": [mn, sn], "gb": [mg, sg], "w": w}
        m, ci = paired(name, f"base_{bv}{SUF}", dists=dists)
        J[name]["week_minus_base"] = [m, ci]
        write_json(nx.VJ, J)
        print("   paired week difference to the base booster:", round(100 * m, 1), [round(100 * c, 1) for c in ci], flush=True)
