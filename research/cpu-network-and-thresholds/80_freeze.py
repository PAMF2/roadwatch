"""Freeze the one model with its threshold method (plan.md sections 4 and 11). November only.
  NX_DISTS=4,7,12 python 80_freeze.py --net bal --nettag 04 --w 0.5 --mode RM7
--w     weight of the network in the stack with the base's booster (0 = booster score alone, 1 = network alone)
--mode  fixed | RM7 | RM3 | SN7   (how thresholds are set; see rm.py)
Writes frozen.json: model, (r, k) or (th, k) per level, the threshold grid, and the comparators with their own settings."""
import argparse
import hashlib
import os
import time

import numpy as np

import nx
import final
import rm
from nx import BWORK, WORK, ROOT, LEAD, LEVELS, DAY, Data, get_ev, write_json, read_json

ap = argparse.ArgumentParser()
ap.add_argument("--net", required=True)
ap.add_argument("--nettag", default="04")
ap.add_argument("--w", type=float, required=True)
ap.add_argument("--mode", required=True)
a = ap.parse_args()
if os.path.exists(os.path.join(ROOT, "test_opened.json")):
    raise SystemExit("the test has been opened; nothing can be frozen now")
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
dists = nx.DISTS
D = Data(dists)
D.fill(0, 30)
bf = read_json(os.path.join(nx.BASE, "frozen.json"))
gb_file = bf["new"]["model_file"]
ser = final.series(D, a.net, a.nettag, gb_file, 30)
pos = ser["pos"]
v = slice((21 - final.DAY0) * DAY - LEAD, None)
norm = {k: [float(np.nanmean(ser[k][v])), float(np.nanstd(ser[k][v]))] for k in ("net", "gb")}
ser["final"] = final.stack(ser["net"], ser["gb"], a.w, norm)
from ev26 import Ev, op_summary
ev = get_ev("val", dists)


def fixed(x, th=None):
    Sc = final.full(ev, x[v], pos)
    ch = Ev.choose(ev.curve(Sc)) if th is None else th
    out = {}
    for lv in LEVELS:
        o = op_summary(ev, ev.evaluate(Sc, ch[lv]["th"], ch[lv]["k"], detail=True))
        out[lv] = {"th": ch[lv]["th"], "k": int(ch[lv]["k"]), "val_share": o["share"], "val_ci": o["ci"], "val_fa_rate": o["fa_rate"]}
    return {"method": "fixed", "levels": out}


def rolling(x, mode):
    H, sn = int(mode[2:]), mode.startswith("SN")
    S = rm.station_norm(x.copy(), final.DAY0, H) if sn else x
    RT = rm.Rates(S, final.DAY0)
    best = rm.choose_r(ev, S, RT, final.DAY0, H, pos, LEAD)
    out = {}
    for lv in LEVELS:
        r, th = rm.apply_r(ev, S, RT, final.DAY0, H, pos, LEAD, best[lv]["r"], best[lv]["k"], detail=True)
        o = op_summary(ev, r)
        out[lv] = {"r": best[lv]["r"], "k": best[lv]["k"], "val_share": o["share"], "val_ci": o["ci"], "val_fa_rate": o["fa_rate"],
                   "val_th_by_day": th}
    return {"method": mode, "grid": RT.grid, "levels": out}


setting = (lambda x: fixed(x)) if a.mode == "fixed" else (lambda x: rolling(x, a.mode))
netf = f"work/net_{a.net}_{a.nettag}.pt"
F = {"frozen_utc": time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime()), "districts": list(dists),
     "validation_collisions_in_range": ev.nC, "series_day0": final.DAY0,
     "model": {"net": a.net, "net_tag": a.nettag, "net_file": netf, "net_sha256": sha(os.path.join(ROOT, netf)),
               "gb_file": gb_file, "gb_sha256": sha(os.path.join(BWORK, gb_file)),
               "gb_scores": "the base's own saved scores work/sc_NEW.dat from 22 Nov on; re-scored here with its model "
                            "for 14-21 Nov (history of the rolling thresholds only)", "w": a.w, "norm": norm}}
F["final"] = setting(ser["final"])
print("final", F["final"]["method"], {lv: (round(100 * F["final"]["levels"][lv]["val_share"], 1),
                                          round(F["final"]["levels"][lv]["val_fa_rate"], 3)) for lv in LEVELS}, flush=True)
C = {"gb_base_thresholds": fixed(ser["gb"], {lv: {"th": bf["new"]["levels"][lv]["th"], "k": bf["new"]["levels"][lv]["k"]} for lv in LEVELS})}
C["gb_same_method"] = setting(ser["gb"])
C["net_same_method"] = setting(ser["net"])
C["final_fixed"] = fixed(ser["final"])
C["r1_fixed"] = fixed(ser["r1"])
F["comparators"] = C
for k, e in C.items():
    print(k, e["method"], {lv: (round(100 * e["levels"][lv]["val_share"], 1), round(e["levels"][lv]["val_fa_rate"], 3)) for lv in LEVELS},
          flush=True)
F["base_code_sha256"] = open(os.path.join(ROOT, "base_code", "SHA256.txt"), encoding="utf-8").read().split("\n")[:3]
F["stations_snapshot_sha256"] = sha(os.path.join(WORK, f"stations_snapshot_{D.tag}.csv"))
# the live entry: the network alone with fixed validation thresholds (no week of live history exists yet for RM)
nf = fixed(ser["net"])
F["live"] = {"net_file": netf, "levels": {lv: {"th": nf["levels"][lv]["th"], "k": nf["levels"][lv]["k"]} for lv in LEVELS},
             "val": nf["levels"]}
np.savez_compressed(os.path.join(WORK, "frozen_val_series.npz"), **ser)
write_json(os.path.join(ROOT, "frozen.json"), F)
print("frozen.json written", F["frozen_utc"])
