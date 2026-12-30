"""Stage B (plan.md sections 10, 11): base booster, corridor network and their stack on validation of NX_DISTS,
with fixed thresholds and with period-following thresholds.
  NX_DISTS=4,7,12 python 65_stageB.py <net name> <net tag> <mode> [w ...]
net tag = district set the network was fitted on (04 or 040712); mode = RM7, RM3 or SN7; w = weights of the network.
Safe to run again: a candidate already in work/val.json is skipped."""
import os
import sys

import numpy as np

import nx
import final
import rm
from nx import WORK, LEAD, DAY, Data, evaluate_val, paired, read_json, write_json, get_ev

net_name, net_tag, mode = sys.argv[1:4]
ws = [float(x) for x in sys.argv[4:]] or [0.5]
H, sn = int(mode[2:]), mode.startswith("SN")
dists = nx.DISTS
D = Data(dists)
D.fill(0, 30)
bf = read_json(os.path.join(nx.BASE, "frozen.json"))
ser = final.series(D, net_name, net_tag, bf["new"]["model_file"], 30)
pos = ser["pos"]
ev = get_ev("val", dists)
v = slice((21 - final.DAY0) * DAY - LEAD, None)
norm = {k: [float(np.nanmean(ser[k][v])), float(np.nanstd(ser[k][v]))] for k in ("net", "gb")}
write_json(os.path.join(WORK, f"norm_{net_name}_{net_tag}_on{D.tag}.json"), norm)
cands = {"gb": lambda: ser["gb"], f"net_{net_name}{net_tag}": lambda: ser["net"]}
for w in ws:
    cands[f"stack_{net_name}{net_tag}_w{int(100 * w)}"] = lambda w=w: final.stack(ser["net"], ser["gb"], w, norm)
S = nx.SUF
for name, mk in cands.items():
    J = read_json(nx.VJ)
    x = None
    if f"B_{name}{S}" not in J:
        x = mk()
        evaluate_val(f"B_{name}{S}", final.full(ev, x[v], pos), note="stage B, fixed thresholds", dists=dists, save_scores=False)
    if f"B_{name}~{mode}{S}" not in J:
        x = mk() if x is None else x
        rm.evaluate_val_rm(f"B_{name}~{mode}{S}", x, final.DAY0, H, dists, pos, sn=sn, note=f"stage B, thresholds {mode}")
    del x
    for suffix in ("", "~" + mode):
        if name != "gb":
            m, ci = paired(f"B_{name}{suffix}{S}", f"B_gb{suffix}{S}", dists=dists)
            print(f"   week, {name}{suffix} minus booster{suffix}: {100 * m:+.1f} ({100 * ci[0]:+.1f} to {100 * ci[1]:+.1f})", flush=True)
