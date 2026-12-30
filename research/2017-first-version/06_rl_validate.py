"""RL stage, May only: choose (c, margin) for the policy and (threshold, k, n) for the comparators -> frozen_rl.json."""
import json
import os

import numpy as np
import pandas as pd

from common import Store, Evaluator, WORK, ROOT, LEAD, TARGETS, write_json, write_text, threshold_grid
from report import detector_scores, full_report, figure
from rl import C_GRID, M_MULT, PERS, policy_advantage, policy_alarms

st = Store()
ev = Evaluator(st, "val")
S = detector_scores(st, "GB", "val")
grid = threshold_grid(S[LEAD:])


def best(df, keys):
    out = {}
    for t, rate in TARGETS.items():
        ok = df[df.fa_rate <= rate].sort_values(["detected", "fa_rate"], ascending=[False, True])
        r = ok.iloc[0]
        out[t] = {**{k: (int(r[k]) if k in ("k", "n") else float(r[k])) for k in keys},
                  "val_share": float(r.share), "val_fa_rate": float(r.fa_rate)}
    return out


cp = os.path.join(WORK, "valcurve_GBpers.csv")
if not os.path.exists(cp):
    rows = []
    for k, n in PERS:
        for th in grid:
            r = ev.evaluate(S, th, (k, n))
            rows.append({"k": k, "n": n, "th": th, "fa_rate": r["fa_rate"], "detected": r["detected"],
                         "share": r["share"]})
    pd.DataFrame(rows).to_csv(cp, index=False, lineterminator="\n", float_format="%.17g")
pers = pd.read_csv(cp, float_precision="round_trip")

cp = os.path.join(WORK, "valcurve_POLICY.csv")
if not os.path.exists(cp):
    rows = []
    for c in C_GRID:
        D = policy_advantage(st, "val", c)
        for mm in M_MULT:
            r = ev.evaluate(policy_alarms(D, mm * c), 0.5, 1)
            rows.append({"c": c, "m_mult": mm, "m": mm * c, "fa_rate": r["fa_rate"], "detected": r["detected"],
                         "share": r["share"], "alarms": r["alarms"]})
            print(rows[-1], flush=True)
    pd.DataFrame(rows).to_csv(cp, index=False, lineterminator="\n", float_format="%.17g")
pol = pd.read_csv(cp, float_precision="round_trip")

frz = {"chosen_on": "validation span, 1-31 May 2017", "grid": [float(x) for x in grid],
       "GBthr": best(pers[(pers.k == 1) & (pers.n == 1)], ["th", "k", "n"]),
       "GBpers": best(pers, ["th", "k", "n"]),
       "POLICY": best(pol, ["c", "m_mult", "m"])}
write_json(os.path.join(ROOT, "frozen_rl.json"), frz)
for d in ("GBthr", "GBpers", "POLICY"):
    print(d, json.dumps(frz[d]))

frozen = json.load(open(os.path.join(ROOT, "frozen.json"), encoding="utf-8"))
md, J, curves = full_report(st, "val", frozen, "validation", frz)
write_text(os.path.join(ROOT, "validation.md"),
           "Dress rehearsal on May. Every threshold and setting was chosen on this same month, so these numbers are "
           "optimistic; they are not the result.\n\n" + md)
write_json(os.path.join(WORK, "validation.json"), J)
figure(curves, J, frozen, os.path.join(ROOT, "figure_val.png"),
       "May 2017 (validation, optimistic): collisions detected vs false alarms")
