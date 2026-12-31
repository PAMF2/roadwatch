"""Variant 'nc' of the verifier: no clock, weekday, district, rural, lanes, station distances, usual values or
free speed (plan addition 3). All negatives; heads a, b, ad. Numbers on November.

  python 06d_nocontext.py    -> work/ver_{a,b,ad}_nc.txt, work/vs_val_*_nc.npy, work/vs_train_oof_a_nc.npy, work/nocontext.json"""
import os
import time

import numpy as np

from pc import WORK, write_json
import pv

t0 = time.time()
ctr, Xtr = pv.load("train")
cva, Xva = pv.load("val")
y = {"a": ctr.c["la"], "b": ctr.c["lb"], "ad": ctr.c["la"] | ctr.c["ld"]}
R = {"inputs": int(len(pv.NC)), "dropped": [n for j, n in enumerate(pv.NAMES[:pv.N_SENSOR]) if j not in set(pv.NC.tolist())]}
ref = {h: pv.load_curve("val", f"ver_{h}") for h in ("a", "b", "ad")}
s1 = pv.load_curve("val", "stage1")
for h in ("a", "b", "ad"):
    bst = pv.fit(Xtr, y[h], None, pv.NC)
    sc = pv.predict(bst, Xva, pv.NC)
    e = pv.evaluate(cva, sc, f"ver_{h}_nc")
    bst.save_model(os.path.join(WORK, f"ver_{h}_nc.txt"))
    np.save(os.path.join(WORK, f"vs_val_{h}_nc.npy"), sc)
    k = {"a": "la", "b": "lb", "ad": "lad"}[h]
    R[h] = {"fixed": e["fixed"], "fixed_own": pv.at_recall(e["st"], cva.den["col_cov"], k).tolist(),
            "vs_stage1": pv.compare(cva, s1["st"], e["st"], k), "vs_with_context": pv.compare(cva, ref[h]["st"], e["st"], k)}
    print(h, "own-rule precision at fixed found", np.round(R[h]["fixed_own"], 3), "minus first stage at 5%",
          round(R[h]["vs_stage1"]["diff"][2], 3), [round(R[h]["vs_stage1"]["lo"][2], 3), round(R[h]["vs_stage1"]["hi"][2], 3)],
          "minus with-context", round(R[h]["vs_with_context"]["diff"][2], 3), round(time.time() - t0), "s", flush=True)
np.save(os.path.join(WORK, "vs_train_oof_a_nc.npy"), pv.oof(Xtr, y["a"], ctr.c["g"], None, pv.NC))
write_json(os.path.join(WORK, "nocontext.json"), R)
