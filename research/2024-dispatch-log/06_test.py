"""Open the sealed month (December 2024) ONCE with everything frozen. Writes results.json.

  python 06_test.py score      December scores of every detector (needs frozen.json; prints no number)
  python 06_test.py open       measures, once (needs frozen.json and frozen_precision.json; refuses a second time)
  python 06_test.py measure    measures again from the stored scores (same frozen settings; no new choice)
"""
import hashlib
import json
import os
import subprocess
import sys
import time

import numpy as np

from common import ROOT, WORK, TARGETS, alarm_keys, write_json
import importlib

from evalx import Cands, context, grid_for, load_score, measure, paired, rates, share, summary, sweep

V5 = importlib.import_module("05_validate")
CLASSIC = ("R1", "R2", "CA")
FZ_ALL = {}


def alarms_for(name, e, span, cache={}):
    if name == "CA":
        return V5.ca_alarms(span, *e["t"])
    if name not in cache:
        cache.clear()
        cache[name] = Cands(name, span, min(x["th"] for x in FZ_ALL[name].values()))
    return cache[name].alarms(e["th"], e["k"])


def run(span="test", fz_path=None, out_name="results.json", names=None, curves=True):
    fz = json.load(open(fz_path or os.path.join(ROOT, "frozen.json"), encoding="utf-8"))
    FZ_ALL.clear()
    FZ_ALL.update(fz["detectors"])
    c = context(span, build=True)
    ev = c.ev
    col = c.inr & c.col
    vis = np.load(os.path.join(WORK, f"visible_speed_{span}.npy"))
    subsets = {"col": col, "l2": c.inr, "l2_not_col": c.inr & ~c.col, "visible": col & vis,
               "rush": col & (ev.rush.values == 1), "other_hours": col & (ev.rush.values == 0),
               "day": col & (ev.sun.values == 1), "night": col & (ev.sun.values == 0)}
    res = {"span": span, "model": fz["model"],
           "n": {"collisions_logged": int(c.col.sum()),
                 "collisions_with_near_sensor": int((c.col & (ev.n_near.values > 0)).sum()),
                 "collisions_in_range": int(col.sum()), "l2_in_range": int(c.inr.sum()),
                 "sensor_days": float(c.rep_day.sum()), "clear_sensor_days": float(c.clear_day.sum()),
                 "sensors_reporting": int((c.rep_s > 0).sum()), "days": int(c.T // 288)},
           "ceiling": json.load(open(os.path.join(WORK, f"ceiling_{span}.json"))), "detectors": {}, "curves": {}}
    keep = {}
    names = names or list(fz["detectors"])
    for name in names:
        res["detectors"][name] = {}
        for lv in TARGETS:
            e = fz["detectors"][name].get(lv)
            if not e:
                continue
            r = measure(alarms_for(name, e, span), c)
            keep[(name, lv)] = r
            o = {"setting": e, "rates": rates(r, c)}
            for k, sel in subsets.items():
                o[k] = summary(r, c, sel, with_boot=k in ("col", "l2", "visible"))
            res["detectors"][name][lv] = o
            print(name, lv, "share %.3f (narrow %.3f) a2 %.3f fa %.3f strict %.3f" % (
                o["col"]["share"], o["col"]["share0"], o["col"]["a2"], o["rates"]["fa_rate"],
                o["rates"]["strict_rate"]), flush=True)
    for name in names:
        if name in CLASSIC:
            continue
        for lv in TARGETS:
            if (name, lv) not in keep:
                continue
            for cl in CLASSIC + tuple(n for n in names if n not in CLASSIC and n != name):
                if (cl, lv) in keep:
                    d = share(keep[(name, lv)]["det"], col) - share(keep[(cl, lv)]["det"], col)
                    res["detectors"][name][lv][f"minus_{cl}"] = [d] + paired(keep[(name, lv)], keep[(cl, lv)], c, col)
    if curves:
        for name in names:
            if name == "CA":
                cv = np.load(os.path.join(WORK, "curve_CA_val.npy"))
                # the settings on the validation frontier, measured on this span
                order = np.argsort(cv[:, 3])
                best, pts = -1, []
                for j in order:
                    if cv[j, 5] > best:
                        best = cv[j, 5]
                        r = measure(V5.ca_alarms(span, *cv[j, :3]), c)
                        pts.append([0.0, r["fa_rate"], r["strict_rate"], share(r["det"], col), share(r["det0"], col),
                                    r["a2h"][col].sum() / max(r["a2n"][col].sum(), 1), r["a1"][col].mean()])
                res["curves"][name] = pts
            else:
                k = fz["detectors"][name].get("week", {}).get("k", 1)
                res["curves"][name] = sweep(name, span, c, grid_for(load_score(name, span), 36), k, col).tolist()
            print("curve", name, flush=True)
    write_json(os.path.join(ROOT, out_name), res)


if __name__ == "__main__":
    opened = os.path.join(ROOT, "test_opened.json")
    if len(sys.argv) > 1 and sys.argv[1] == "measure":
        run()
    elif sys.argv[1] == "score":
        subprocess.check_call([sys.executable, os.path.join(ROOT, "04_score.py"), "test", "all"])
        write_json(os.path.join(ROOT, "test_scored.json"), {"scored_at": time.strftime("%Y-%m-%d %H:%M:%S")})
    elif sys.argv[1] == "open":
        if os.path.exists(opened):
            raise SystemExit("the sealed month was already opened; use 'measure' to recompute from stored scores")
        fz = open(os.path.join(ROOT, "frozen.json"), "rb").read()
        fp = open(os.path.join(ROOT, "frozen_precision.json"), "rb").read()
        write_json(opened, {"opened_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                            "frozen_sha256": hashlib.sha256(fz).hexdigest(),
                            "frozen_precision_sha256": hashlib.sha256(fp).hexdigest()})
        subprocess.check_call([sys.executable, os.path.join(ROOT, "ceiling.py"), "test"])
        run()
        subprocess.check_call([sys.executable, os.path.join(ROOT, "05b_precision.py"), "test"])
