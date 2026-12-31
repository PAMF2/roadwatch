"""Step 1, the bar: DetectorXT's frozen first-stage score on November, plain threshold (k = 1, no confirmation).
Events and precision by plan.md section 2. Thresholds from 1.0 (the candidate cut) up.

  python 03_stage1.py        -> work/stage1_val.json, stage1.md"""
import os

import numpy as np

from pc import ROOT, WORK, write_json, write_text
from pe import Ctx, at_recall, curve_rows, grid, md_curve, md_targets, stack, RECALL_PTS, fmt_pct

ctx = Ctx("val")
sc = ctx.c["score"].astype(np.float32)
ths = grid(sc, 30, None, 60)
cur = ctx.curve(sc, ths)
rows = curve_rows(ctx, cur, ths)
tab, res = md_targets(ctx, cur, ths, kinds=("la", "lb", "lad"))
st = stack(cur)
fix = {k: at_recall(st, ctx.den["col_cov"], k).tolist() for k in ("la", "lb", "lc", "ld", "lad")}
base = ctx.summary(ctx.measure(ctx.events(np.arange(ctx.n))), boot=False)
write_json(os.path.join(WORK, "stage1_val.json"), {"ths": ths.tolist(), "rows": rows, "targets": res, "fixed": fix,
                                                  "all_candidates": base})
np.savez(os.path.join(WORK, "stage1_val_curve.npz"), ths=ths, **st)
L = ["# Step 1: where the first stage alone stands (November 2024, validation)\n",
     f"Candidate steps (score >= 1.0): {ctx.n:,}. Logged in the month: {int(ctx.den['col_all'].sum()):,} collisions "
     f"({int(ctx.den['col_cov'].sum()):,} coverable), {int(ctx.den['l2_all'].sum()):,} traffic-affecting "
     f"({int(ctx.den['l2_cov'].sum()):,} coverable), {int(ctx.den['any_all'].sum()):,} incidents of any type "
     f"({int(ctx.den['any_cov'].sum()):,} coverable). Events of ALL candidate steps: {base['events_per_day']:.0f} per day, "
     f"precision (a) {fmt_pct(base['prec_a'])}, (b) {fmt_pct(base['prec_b'])}, (c) {fmt_pct(base['prec_c'])}, "
     f"(d) {fmt_pct(base['prec_d'])}; they find {fmt_pct(base['found_col_cov'])} of the coverable collisions "
     "(the ceiling of anything built on these candidates).\n",
     "## Targets on the first-stage score alone\n", tab, "",
     "## Precision at fixed found shares of coverable collisions\n",
     "| found share | " + " | ".join(f"{100 * p:.0f}%" for p in RECALL_PTS) + " |", "|---|" + "---|" * len(RECALL_PTS)]
for k, nm in (("la", "(a) any incident"), ("lb", "(b) collision"), ("lc", "(c) strict"), ("ld", "(d) queue"), ("lad", "(a) or (d)")):
    L.append(f"| {nm} | " + " | ".join(fmt_pct(v) for v in fix[k]) + " |")
L += ["", "## The whole curve\n", md_curve(rows, 2), ""]
write_text(os.path.join(ROOT, "stage1.md"), "\n".join(L))
print("\n".join(L[:14]))
