"""The sealed month, August 2024: opened ONCE with frozen.json.

  python 10_test.py open     -> test_opened.json, work/test_aug.json, false_verifier_aug.md
Needs (written before, nothing read from them): work/score_aug.f16, work/cand_aug.npz, work/X_aug.npy."""
import hashlib
import importlib
import json
import os
import sys
import time

import numpy as np

from pc import ROOT, WORK, write_json
from pe import Ctx, RECALL_PTS, TARGETS
import pv

assert sys.argv[1:] in (["open"], ["dry"])                  # dry = the same code on November, to check it runs
DRY = sys.argv[1] == "dry"
SPAN = "val" if DRY else "aug"
fz = os.path.join(ROOT, "frozen.json")
op = os.path.join(ROOT, "test_opened.json")
assert os.path.exists(fz), "freeze first"
assert not os.path.exists(op), "the sealed month was already opened"
F = json.load(open(fz))
if not DRY:
    write_json(op, {"opened_at": time.strftime("%Y-%m-%d %H:%M:%S"), "frozen_sha256": hashlib.sha256(open(fz, "rb").read()).hexdigest()})
import lightgbm as lgb

ctx, X = pv.load(SPAN)
rule = F["rule"]
R = {"span": "August 2024", "candidate_steps": int(ctx.n), "days": int(ctx.nd),
     "logged": {k: float(v.sum()) for k, v in ctx.den.items()}, "stage1": {}}
R["all_candidates"] = ctx.summary(ctx.measure(ctx.events(np.arange(ctx.n))), boot=False)
s1 = ctx.c["score"].astype(np.float32)
e1 = pv.rule_curve(ctx, s1, "plain", name=None if DRY else "stage1")
den = ctx.den["col_cov"]
R["stage1"]["fixed"] = {k: pv.at_recall(e1["st"], den, k).tolist() for k in ("la", "lb", "lc", "ld", "lad")}
R["stage1"]["targets"] = {}
for k, v in F["stage1_thresholds"].items():
    o = ctx.summary(ctx.measure(ctx.events(np.nonzero(s1 >= v["th"])[0])))
    o.update(th=v["th"], reached_on_november=v["reached_on_november"])
    R["stage1"]["targets"][k] = o
R["main"] = F["main"]
R["variants"] = {}
for vn, V in F["variants"].items():
    cols = pv.variant(vn)["cols"]
    R["variants"][vn] = {}
    for h, info in V["heads"].items():
        bst = lgb.Booster(model_file=os.path.join(ROOT, info["file"]))
        sc = pv.predict(bst, X, cols)
        if DRY:
            assert np.abs(sc - np.load(os.path.join(WORK, f"frozen_val_{vn}_{h}.npy"))).max() < 1e-4
        else:
            np.save(os.path.join(WORK, f"vs_aug_{vn}_{h}.npy"), sc)
            if vn == F["main"]:
                np.save(os.path.join(WORK, f"vs_aug_{h}.npy"), sc)
        e = pv.rule_curve(ctx, sc, rule, name=None if DRY else f"final_{vn}_{h}")
        H = {"fixed": {k: pv.at_recall(e["st"], den, k).tolist() for k in ("la", "lb", "lc", "ld", "lad")},
             "vs_stage1": {k: pv.compare(ctx, e1["st"], e["st"], k) for k in ("la", "lb", "lad")}, "targets": {}}
        for t, v in V["thresholds"][h].items():
            o = ctx.summary(ctx.measure(ctx.events(pv.fire_rows(ctx, sc, v["th"], rule))))
            o.update(th=v["th"], reached_on_november=v["reached_on_november"])
            H["targets"][t] = o
        R["variants"][vn][h] = H
R["heads"] = R["variants"][F["main"]]
write_json(os.path.join(WORK, "test_dry.json" if DRY else "test_aug.json"), R)
if DRY:
    print("dry run on November complete")
    sys.exit(0)
importlib.import_module("04_false").main("verifier", span="aug")
for h, H in R["heads"].items():
    for t, o in H["targets"].items():
        print(h, t, "events/day", round(o["events_per_day"], 1), "prec a", round(o["prec_a"], 3), "b", round(o["prec_b"], 3),
              "a or d", round(o["prec_a_or_d"], 3), "found col", round(o["found_col_cov"], 4))
