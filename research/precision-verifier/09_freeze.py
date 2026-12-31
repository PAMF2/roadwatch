"""Step 6: freeze the pipelines and their thresholds on November (plan.md 3.6, additions 1 and 3).

  python 09_freeze.py      -> frozen.json, frozen.md, model/ (the boosters), work/final_score_val.npy
Two variants of the verifier are frozen: the main one (06e_choose.py) and the other as a second line.
Targets under (a) use head a, under (b) head b, under (a or d) head ad. For each target: the lowest threshold
whose November precision is >= target with at least 60 events; else 'not reached' and the highest-precision
setting with at least 60 events."""
import hashlib
import json
import os
import shutil

import numpy as np

from pc import ROOT, WORK, CUT, write_json, write_text
from pe import Ctx, MIN_EVENTS, TARGETS, md_targets
import pv

assert not os.path.exists(os.path.join(ROOT, "test_opened.json")), "the sealed month is already open"
final = json.load(open(os.path.join(WORK, "final.json")))
pol = json.load(open(os.path.join(WORK, "policy.json")))
main = json.load(open(os.path.join(WORK, "main.json")))["main"]
assert final["variant"] == main
assert not pol["policy_kept"], "policy kept: freeze it by hand"
rule = "plain" if pol["k_kept"] == 1 else f"k{pol['k_kept']}"
ctx = Ctx("val")
KIND = {"a": "la", "b": "lb", "ad": "lad"}
os.makedirs(os.path.join(ROOT, "model"), exist_ok=True)
F = {"frozen_on": "November 2024 (validation)", "candidate_cut": CUT, "rule": rule, "min_events": MIN_EVENTS, "main": main,
     "all_inputs": pv.NAMES[:pv.N_SENSOR], "variants": {}}
L = ["# Frozen on November 2024\n",
     f"Pipeline: first-stage score >= {CUT} (candidate step) -> verifier head -> fire when the verifier score >= threshold"
     + ("" if rule == "plain" else f" for {rule[1:]} steps in a row") + " -> alarm (no fire at the sensor in the 30 min before) "
     f"-> events (same route and direction, 2 miles, 15 min). Main variant: **{main}** "
     f"({'all sensor inputs' if main == 'ctx' else 'no context inputs'}); synthetic rows in its head a: "
     f"{'yes' if final['synthetic'] else 'no'}. Stopping policy: not kept.\n"]
for vn in (main, "nc" if main == "ctx" else "ctx"):
    var = pv.variant(vn)
    sfx = var["suffix"]
    V = {"inputs": [pv.NAMES[j] for j in var["cols"]], "heads": {}, "thresholds": {}}
    for h, kind in KIND.items():
        model = final["a"] if (vn == main and h == "a") else f"ver_{h}{sfx}"
        sfile = final["val_a"] if (vn == main and h == "a") else f"vs_val_{h}{sfx}.npy"
        dst = os.path.join(ROOT, "model", f"verifier_{vn}_{h}.txt")
        shutil.copyfile(os.path.join(WORK, model + ".txt"), dst)
        V["heads"][h] = {"file": f"model/verifier_{vn}_{h}.txt", "sha256": hashlib.sha256(open(dst, "rb").read()).hexdigest(),
                         "label": kind, "synthetic_rows_in_training": bool(final["synthetic"] and vn == main and h == "a")}
        sc = np.load(os.path.join(WORK, sfile))
        np.save(os.path.join(WORK, f"frozen_val_{vn}_{h}.npy"), sc)
        if vn == main and h == "a":
            np.save(os.path.join(WORK, "final_score_val.npy"), sc)
        e = pv.rule_curve(ctx, sc, rule, name=f"final_{vn}_{h}")
        tab, res = md_targets(ctx, e["cur"], e["ths"], kinds=(kind,))
        V["thresholds"][h] = {str(int(100 * t)): {"th": res[f"{kind}_{int(100 * t)}"]["th"],
                                                  "reached_on_november": res[f"{kind}_{int(100 * t)}"]["reached"],
                                                  "november": res[f"{kind}_{int(100 * t)}"]} for t in TARGETS if f"{kind}_{int(100 * t)}" in res}
        L += [f"## Variant {vn}{' (main)' if vn == main else ' (second line)'}, head ({'a or d' if h == 'ad' else h})\n", tab, ""]
    F["variants"][vn] = V
s1 = json.load(open(os.path.join(WORK, "stage1_val.json")))
F["stage1_thresholds"] = {k: {"th": v["th"], "reached_on_november": v["reached"]} for k, v in s1["targets"].items()}
write_json(os.path.join(ROOT, "frozen.json"), F)
write_text(os.path.join(ROOT, "frozen.md"), "\n".join(L))
print("\n".join(L))
