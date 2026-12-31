"""How much of the verifier's gain is chance? Precision, chance precision (log moved by whole weeks) and the
strict rule (c) at fixed found shares, for any stored score on a span.

  python 06c_chance.py val      -> work/chance_val.json, chance_val.md
  python 06c_chance.py aug      (only after the sealed month is open)"""
import json
import os
import sys

import numpy as np

from pc import ROOT, WORK, write_json, write_text
from pe import Ctx, RECALL_PTS, at_recall, grid, stack

span = sys.argv[1]
if span == "aug":
    assert os.path.exists(os.path.join(ROOT, "test_opened.json"))
ctx = Ctx(span)
den = ctx.den["col_cov"]
KEYS = ("n", "la", "lb", "lc", "ld", "lad", "cha", "chb", "chad", "found_col", "found_l2", "found_any")
scores = {"first stage": ctx.c["score"].astype(np.float32)}
J = "_j" if os.path.exists(os.path.join(WORK, "july.json")) else ""     # heads refitted with July, if adopted
for v, vn in (("", "ctx"), ("_nc", "nc")):
    for h in ("a", "b", "ad"):
        p = os.path.join(WORK, f"vs_val_{h}{v}{J}.npy" if span == "val" else f"vs_aug_{vn}_{h}.npy")
        if os.path.exists(p):
            scores[f"verifier head ({h}{v})"] = np.load(p)
R = {}
L = [f"# Precision against chance at fixed found shares ({span})\n",
     "Chance = the same events against the log moved by -3..+3 weeks. Skill = (precision - chance) / (1 - chance).\n",
     "| score | found | events / day | (a) | chance (a) | skill (a) | (b) | chance (b) | skill (b) | (c) strict | (a) or (d) | chance | skill |",
     "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
for name, sc in scores.items():
    ths = grid(sc, 30, None, 60)
    st = stack(ctx.curve(sc, ths), KEYS)
    f = {k: at_recall(st, den, k) for k in KEYS if k not in ("n", "found_col", "found_l2", "found_any")}
    rec = st["found_col"].sum(1) / den.sum()
    o = np.argsort(rec)
    epd = np.interp(RECALL_PTS, rec[o], st["n"].sum(1)[o] / ctx.nd)
    R[name] = {k: v.tolist() for k, v in f.items()}
    R[name]["events_per_day"] = epd.tolist()
    for i, p in enumerate(RECALL_PTS):
        sk = [(f[a][i] - f[c][i]) / (1 - f[c][i]) for a, c in (("la", "cha"), ("lb", "chb"), ("lad", "chad"))]
        R[name].setdefault("skill", []).append(sk)
        L.append(f"| {name} | {100 * p:.0f}% | {epd[i]:.1f} | {100 * f['la'][i]:.1f}% | {100 * f['cha'][i]:.1f}% | {100 * sk[0]:.1f}% | "
                 f"{100 * f['lb'][i]:.1f}% | {100 * f['chb'][i]:.1f}% | {100 * sk[1]:.1f}% | {100 * f['lc'][i]:.1f}% | "
                 f"{100 * f['lad'][i]:.1f}% | {100 * f['chad'][i]:.1f}% | {100 * sk[2]:.1f}% |")
write_json(os.path.join(WORK, f"chance_{span}.json"), R)
write_text(os.path.join(ROOT, f"chance_{span}.md"), "\n".join(L) + "\n")
print("\n".join(L))
