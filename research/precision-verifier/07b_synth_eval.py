"""Step 4, the test: verifier fitted on real + synthetic candidate steps against real only, on REAL November.

  python 07b_synth_eval.py     -> work/synth.json, synth.md, work/final.json (which verifier goes on)
Variants: synthetic positives only (plan), and positives + the exact negatives the generator also gives
(steps of the same queues farther than 3 km from the point or later than 30 minutes; plan addition 1)."""
import json
import os
import time

import numpy as np
from sklearn.metrics import average_precision_score

from pc import ROOT, WORK, DAY, WEEK, write_json, write_text
from pe import RECALL_PTS
import pv

I5 = RECALL_PTS.index(0.05)


def ap_subsets(cva, Xva, s0, s1):
    """Step-level average precision (label a) on night and light-traffic candidate steps of November:
    real only, with synthetic, paired day-bootstrap of the difference."""
    y = cva.c["la"]
    tod = np.asarray(Xva[:, pv.NAMES.index("tod")])
    pq = np.asarray(Xva[:, pv.NAMES.index("pq0")])
    rural = np.asarray(Xva[:, pv.NAMES.index("rural")])
    sub = {"night (22-06 h)": (tod < 72) | (tod >= 264), "light traffic (usual flow under 100 veh / 5 min)": pq < 100,
           "rural": rural > 0, "all candidate steps": np.ones(len(y), bool)}
    out = {}
    rng = np.random.default_rng(3)
    for name, m in sub.items():
        idx = np.nonzero(m)[0]
        d = cva.day[idx]
        a0, a1 = average_precision_score(y[idx], s0[idx]), average_precision_score(y[idx], s1[idx])
        by = [idx[d == k] for k in range(cva.nd)]
        diff = []
        for _ in range(100 if len(idx) > 200000 else 300):
            r = np.concatenate([by[k] for k in rng.integers(0, cva.nd, cva.nd)])
            if y[r].sum() == 0:
                continue
            diff.append(average_precision_score(y[r], s1[r]) - average_precision_score(y[r], s0[r]))
        out[name] = {"rows": int(len(idx)), "positive_share": float(y[idx].mean()), "ap_real": float(a0), "ap_with_syn": float(a1),
                     "diff": float(a1 - a0), "ci": [float(v) for v in np.percentile(diff, [2.5, 97.5])]}
    return out


def main():
    t0 = time.time()
    ctr, Xtr = pv.load("train")
    cva, Xva = pv.load("val")
    Xs = np.load(os.path.join(WORK, "X_syn.npy"))
    zs = np.load(os.path.join(WORK, "cand_syn.npz"))
    lab = np.load(os.path.join(WORK, "syn_labels.npz"))
    gen = json.load(open(os.path.join(WORK, "syn_gen.json")))
    lj = json.load(open(os.path.join(WORK, "syn_label.json")))
    real = {v: json.load(open(os.path.join(WORK, f"syn_realism_v{v}.json"))) for v in (1, 2)
            if os.path.exists(os.path.join(WORK, f"syn_realism_v{v}.json"))}
    g = ctr.c["g"]
    ya = ctr.c["la"]
    idx_a = np.load(os.path.join(WORK, "idx_a.npy"))
    var = pv.variant()
    sfx, cols = var["suffix"], var["cols"]
    base = pv.load_curve("val", "ver_a" + sfx)
    s_base = np.load(os.path.join(WORK, f"vs_val_a{sfx}.npy"))
    ysyn = lab["y"]
    jul = pv.july("a")
    variants = {"synthetic positives": (ysyn, 1.0), "synthetic positives, weight 0.3": (ysyn, 0.3),
                "synthetic positives + exact negatives": (lab["use"], 1.0)}
    R = {"generator": gen, "labels": lj, "realism": real, "variants": {}}
    rows = [("verifier, real only", {"fixed": {k: pv.at_recall(base["st"], cva.den["col_cov"], k).tolist() for k in ("la", "lb")}}, None)]
    best = None
    for name, (m, wgt) in variants.items():
        ex = [(Xs[m], ysyn[m], np.full(int(m.sum()), wgt, np.float32), zs["g"][m])] + ([jul] if jul else [])
        bst = pv.fit(Xtr, ya, idx_a, cols, extra=ex)
        sc = pv.predict(bst, Xva, cols)
        e = pv.evaluate(cva, sc)
        vs = pv.versus(cva, base, e)
        R["variants"][name] = {"rows_added": int(m.sum()), "positives_added": int(ysyn[m].sum()), "fixed": e["fixed"], "vs_real_only": vs}
        rows.append((f"real + {name} ({int(m.sum()):,} rows)", e, vs))
        print(name, np.round(e["fixed"]["la"], 3), "diff at 5%", round(vs["la"]["diff"][I5], 4),
              [round(vs["la"]["lo"][I5], 4), round(vs["la"]["hi"][I5], 4)], round(time.time() - t0), "s", flush=True)
        if best is None or vs["la"]["diff"][I5] > best[0]:
            best = (vs["la"]["diff"][I5], name, m, wgt, bst, sc, e, vs)
    d, name, m, wgt, bst, sc, e, vs = best
    helps = vs["la"]["lo"][I5] > 0
    R["best_variant"], R["helps"] = name, bool(helps)
    R["subsets"] = ap_subsets(cva, Xva, s_base, sc)
    final = {"variant": var["name"], "a": "ver_a" + sfx, "val_a": f"vs_val_a{sfx}.npy", "oof_a": f"vs_train_oof_a{sfx}.npy",
             "synthetic": False}
    if helps:
        bst.save_model(os.path.join(WORK, "ver_a_syn.txt"))
        np.save(os.path.join(WORK, "vs_val_a_syn.npy"), sc)
        ex = [(Xs[m], ysyn[m], np.full(int(m.sum()), wgt, np.float32), zs["g"][m])] + ([jul] if jul else [])
        np.save(os.path.join(WORK, "vs_train_oof_a_syn.npy"), pv.oof(Xtr, ya, g, idx_a, cols, extra=ex))
        final.update(a="ver_a_syn", val_a="vs_val_a_syn.npy", oof_a="vs_train_oof_a_syn.npy", synthetic=True, syn_variant=name)
    pv.evaluate(cva, best[5], "ver_a_syn")                       # best synthetic variant, for the figure
    write_json(os.path.join(WORK, "final.json"), final)
    write_json(os.path.join(WORK, "synth.json"), R)
    L = ["# Step 4: synthetic incidents (generated on 22 September - 31 October, tested on REAL November)\n",
         f"Sites drawn: {gen['sites']:,} (uniform over stations and clock; night share {100 * gen['night_share']:.0f}%, rural "
         f"{100 * gen['rural_share']:.0f}%); with a queue at all (demand above the reduced capacity): {gen['visible']:,}; "
         f"with at least one candidate step after the first stage: {lj['sites_with_candidate']:,}; with a positive step: "
         f"{lj['sites_with_positive']:,}. Synthetic candidate steps: {lj['candidate_steps']:,}, positive (within 3 km of the "
         f"point, at most 30 min after onset) {lj['positive']:,}, exact negatives (queue tail or later) {lj['tail_or_late']:,}. "
         f"Rejected draws: {gen['incident_near']:,} with a logged incident near, {gen['candidates']:,} with candidate steps "
         f"in the window, {gen['data']:,} without data.\n",
         "## Realism: can a classifier tell synthetic positive steps from real strict-positive steps?\n"]
    for v, r in real.items():
        L.append(f"- generator version {v}: out-of-fold AUC **{r['auc']:.3f}** ({r['synthetic_rows']:,} synthetic against "
                 f"{r['real_rows']:,} real rows; inputs without clock, place and usual level). Inputs that tell them apart "
                 "most (median real / synthetic): " + ", ".join(f"`{k}` {a:.2f} / {b:.2f}" for k, (a, b) in list(r["median_real_vs_synthetic"].items())[:8]) + ".")
    L += ["", "## Does it help on real November?\n", pv.md_fixed(rows), "",
          "Reference of the last two columns: the verifier fitted on real steps only.\n",
          f"Best variant: {name}; precision (a) at 5% found {100 * d:+.2f} points [{100 * vs['la']['lo'][I5]:+.2f}, "
          f"{100 * vs['la']['hi'][I5]:+.2f}]. **{'Kept' if helps else 'Not kept: the interval does not exclude 0'}**.\n",
          "## Rare kinds: step-level average precision by (a), real only against the best variant\n",
          "| candidate steps of November | rows | share positive | real only | with synthetic | difference [interval] |", "|---|---|---|---|---|---|"]
    for k, o in R["subsets"].items():
        L.append(f"| {k} | {o['rows']:,} | {100 * o['positive_share']:.1f}% | {o['ap_real']:.3f} | {o['ap_with_syn']:.3f} | "
                 f"{o['diff']:+.4f} [{o['ci'][0]:+.4f}, {o['ci'][1]:+.4f}] |")
    write_text(os.path.join(ROOT, "synth.md"), "\n".join(L) + "\n")
    print("\n".join(L[-8:]))


if __name__ == "__main__":
    main()
