"""July 2024 added to the verifier's training rows (plan addition 2: the learning-curve rule was met).
The frozen first stage never saw July, so its scores there are out of sample. Numbers on November.

  python 06f_july.py fit     all heads of both variants refitted on train + July -> work/ver_*_j.txt, vs_val_*_j.npy, july.json
  python 06f_july.py oof     out-of-fold scores of the train span for the main variant (for the stopping rule)"""
import json
import os
import sys
import time

import numpy as np

from pc import WORK, write_json
import pv

t0 = time.time()
ctr, Xtr = pv.load("train")
zj = np.load(os.path.join(WORK, "cand_jul.npz"))
Xj = np.load(os.path.join(WORK, "X_jul.npy"), mmap_mode="r")
y = {"a": ctr.c["la"], "b": ctr.c["lb"], "ad": ctr.c["la"] | ctr.c["ld"]}
yj = {"a": zj["la"], "b": zj["lb"], "ad": zj["la"] | zj["ld"]}
wj = np.ones(len(zj["g"]), np.float32)
KIND = {"a": "la", "b": "lb", "ad": "lad"}
if sys.argv[1] == "fit":
    cva, Xva = pv.load("val")
    lc = json.load(open(os.path.join(WORK, "learning_curve.json")))
    halves = [v["minus_all"]["diff"][2] for k, v in lc.items() if "minus_all" in v]
    R = {"rule": {"half_span_minus_40_days_at_5pct": halves, "mean": float(np.mean(halves)), "met": bool(np.mean(halves) <= -0.01)},
         "rows_july": int(len(wj)), "share_a": float(yj["a"].mean()), "share_b": float(yj["b"].mean()), "heads": {}}
    assert R["rule"]["met"]
    s1 = pv.load_curve("val", "stage1")
    for vn, sfx, cols in (("ctx", "", np.arange(pv.N_SENSOR)), ("nc", "_nc", pv.NC)):
        for h, kind in KIND.items():
            bst = pv.fit(Xtr, y[h], None, cols, extra=(Xj, yj[h], wj))
            sc = pv.predict(bst, Xva, cols)
            e = pv.evaluate(cva, sc, f"ver_{h}{sfx}_j")
            bst.save_model(os.path.join(WORK, f"ver_{h}{sfx}_j.txt"))
            np.save(os.path.join(WORK, f"vs_val_{h}{sfx}_j.npy"), sc)
            old = pv.load_curve("val", f"ver_{h}{sfx}")
            R["heads"][f"{vn}_{h}"] = {"fixed": e["fixed"], "fixed_own": pv.at_recall(e["st"], cva.den["col_cov"], kind).tolist(),
                                       "vs_without_july": pv.compare(cva, old["st"], e["st"], kind),
                                       "vs_stage1": pv.compare(cva, s1["st"], e["st"], kind)}
            r = R["heads"][f"{vn}_{h}"]
            print(vn, h, "own-rule precision", np.round(r["fixed_own"], 3), "minus without July at 5%", round(r["vs_without_july"]["diff"][2], 3),
                  [round(r["vs_without_july"]["lo"][2], 3), round(r["vs_without_july"]["hi"][2], 3)], "minus first stage",
                  round(r["vs_stage1"]["diff"][2], 3), [round(r["vs_stage1"]["lo"][2], 3), round(r["vs_stage1"]["hi"][2], 3)],
                  round(time.time() - t0), "s", flush=True)
    write_json(os.path.join(WORK, "july.json"), R)
else:
    var = pv.variant()
    np.save(os.path.join(WORK, f"vs_train_oof_a{var['suffix']}.npy"),
            pv.oof(Xtr, y["a"], ctr.c["g"], None, var["cols"], extra=[(Xj, yj["a"], wj)]))
    print("oof written", var["suffix"], round(time.time() - t0), "s")
