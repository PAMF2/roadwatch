"""Step 3: the second-stage verifier on candidate steps, with hard-negative mining in rounds (plan.md 3.3).

  python 06_verifier.py        -> work/verifier.json, verifier.md, models work/ver_*.txt, scores work/vs_*.npy
Label of a candidate step = rule (a) at the step (head a) or rule (b) (head b). Fitted on the train span only;
every number printed here is on November. P_DEBUG=1: tiny smoke run on fake inputs, nothing kept."""
import os
import sys
import time

import numpy as np

from pc import ROOT, WORK, write_json, write_text
from pe import RECALL_PTS, md_targets
import pv

DEBUG = os.environ.get("P_DEBUG") == "1"
MAX_ROUNDS = 5
I5 = RECALL_PTS.index(0.05)


def main():
    t0 = time.time()
    ctr, Xtr = pv.load("val" if DEBUG else "train")
    cva, Xva = pv.load("val")
    if DEBUG:
        keep = np.nonzero(ctr.day < 4)[0]
        Xtr = np.asarray(Xtr[keep])
        ctr.c = {k: v[keep] for k, v in ctr.c.items()}
        pv.ROUNDS = 20
    g = ctr.c["g"]
    y = {"a": ctr.c["la"], "b": ctr.c["lb"], "ad": ctr.c["la"] | ctr.c["ld"]}
    rng = np.random.default_rng(7)
    R = {"rows_train": int(len(g)), "pos_a": int(y["a"].sum()), "pos_b": int(y["b"].sum()), "rounds": []}
    s1 = pv.evaluate(cva, cva.c["score"].astype(np.float32), "stage1")
    rows_md = [("first stage (DetectorXT score)", s1, None)]

    def run(name, idx, head="a", ncol=pv.N_SENSOR, save=None):
        bst = pv.fit(Xtr, y[head], idx, ncol)
        sc = pv.predict(bst, Xva, ncol)
        e = pv.evaluate(cva, sc, save)
        vs = pv.versus(cva, s1, e)
        print(name, "rows", len(idx), "(a) at fixed found", np.round(e["fixed"]["la"], 3), "(b)", np.round(e["fixed"]["lb"], 3),
              "vs first stage at 5%:", round(vs["la"]["diff"][I5], 3), [round(vs["la"]["lo"][I5], 3), round(vs["la"]["hi"][I5], 3)],
              round(time.time() - t0), "s", flush=True)
        return bst, sc, e, vs

    # ---- mining, head (a)
    pos, neg = np.nonzero(y["a"])[0], np.nonzero(~y["a"])[0]
    step = len(neg) // 10
    cur = np.r_[pos, rng.choice(neg, step, replace=False)]
    best = None
    evs = []
    for r in range(MAX_ROUNDS + 1):
        bst, sc, e, vs = run(f"round {r}", cur, save=f"mine{r}")
        evs.append(e)
        p5 = e["fixed"]["la"][I5]
        R["rounds"].append({"round": r, "rows": int(len(cur)), "negatives": int(len(cur) - len(pos)), "fixed": e["fixed"],
                            "vs_stage1": vs, "vs_round0": pv.versus(cva, evs[0], e) if r else None})
        rows_md.append((f"verifier, mining round {r} ({len(cur) - len(pos):,} negatives)", e, vs))
        if best is not None and p5 <= best[0]:
            R["stopped_after_round"] = r
            break
        best = (p5, r, cur.copy(), bst, sc, e)
        if r == MAX_ROUNDS:
            break
        o = pv.oof(Xtr, y["a"], g, cur)
        inset = np.zeros(len(g), bool)
        inset[cur] = True
        cand = neg[~inset[neg]]
        hard = cand[np.argsort(-o[cand], kind="stable")[:step]]
        R["rounds"][-1]["added_hard_min_score"] = float(o[hard].min()) if len(hard) else None
        cur = np.r_[cur, hard]
    _, r_best, idx_best, bst_m, sc_m, e_m = best
    # ---- controls: the same number of negatives drawn at random; all negatives at once
    n_neg = len(idx_best) - len(pos)
    idx_rand = np.r_[pos, rng.choice(neg, n_neg, replace=False)]
    _, _, e_r, vs_r = run("random negatives, same number", idx_rand)
    rows_md.append((f"control: {n_neg:,} negatives at random", e_r, vs_r))
    idx_all = np.arange(len(g))
    bst_all, sc_all, e_all, vs_all = run("all negatives", idx_all, save="allneg")
    rows_md.append((f"control: all {len(neg):,} negatives at once", e_all, vs_all))
    R["best_round"] = r_best
    R["mined_vs_all"] = pv.versus(cva, e_all, e_m)
    R["mined_vs_random"] = pv.versus(cva, e_r, e_m)
    R["mined_vs_round0"] = pv.versus(cva, evs[0], e_m)
    R["all"] = {"fixed": e_all["fixed"], "vs_stage1": vs_all}
    R["random"] = {"fixed": e_r["fixed"], "vs_stage1": vs_r}
    d = R["mined_vs_all"]["la"]
    mined_wins = d["lo"][I5] > 0
    R["recipe"] = "mined" if mined_wins else "all"
    idx_a = idx_best if mined_wins else idx_all
    bst_a, sc_a, e_a = (bst_m, sc_m, e_m) if mined_wins else (bst_all, sc_all, e_all)
    np.save(os.path.join(WORK, "idx_a.npy"), idx_a)
    # ---- head (b): the same recipe (all negatives unless mining won under (a))
    if mined_wins:
        posb, negb = np.nonzero(y["b"])[0], np.nonzero(~y["b"])[0]
        stepb = len(negb) // 10
        curb = np.r_[posb, rng.choice(negb, stepb, replace=False)]
        for r in range(r_best):
            o = pv.oof(Xtr, y["b"], g, curb, )
            ins = np.zeros(len(g), bool)
            ins[curb] = True
            cand = negb[~ins[negb]]
            curb = np.r_[curb, cand[np.argsort(-o[cand], kind="stable")[:stepb]]]
        idx_b = curb
    else:
        idx_b = idx_all
    np.save(os.path.join(WORK, "idx_b.npy"), idx_b)
    bst_b, sc_b, e_b, vs_b = run("head (b)", idx_b, "b", save="ver_b")
    rows_md.append(("verifier, head (b) (collision label), chosen recipe", e_b, vs_b))
    pv.evaluate(cva, sc_a, "ver_a")
    # ---- head (a or d): all negatives (plan addition 1)
    bst_ad, sc_ad, e_ad, vs_ad = run("head (a or d)", idx_all, "ad", save="ver_ad")
    rows_md.append(("verifier, head (a or d)", e_ad, vs_ad))
    R["head_ad"] = {"fixed": e_ad["fixed"], "fixed_lad": pv.at_recall(e_ad["st"], cva.den["col_cov"], "lad").tolist(),
                    "stage1_fixed_lad": pv.at_recall(s1["st"], cva.den["col_cov"], "lad").tolist(),
                    "vs_stage1_lad": pv.compare(cva, s1["st"], e_ad["st"], "lad")}
    # ---- variant with the log inputs
    bst_al, sc_al, e_al, vs_al = run("head (a) + log inputs", idx_a, "a", len(pv.NAMES), save="ver_a_log")
    bst_bl, sc_bl, e_bl, vs_bl = run("head (b) + log inputs", idx_b, "b", len(pv.NAMES), save="ver_b_log")
    rows_md.append(("variant: head (a) + log inputs (confirmation, not detection)", e_al, vs_al))
    rows_md.append(("variant: head (b) + log inputs", e_bl, vs_bl))
    R["head_b"] = {"fixed": e_b["fixed"], "vs_stage1": vs_b}
    R["log_a"] = {"fixed": e_al["fixed"], "vs_stage1": vs_al, "vs_sensor_only": pv.versus(cva, e_a, e_al)}
    R["log_b"] = {"fixed": e_bl["fixed"], "vs_stage1": vs_bl}
    R["verifier_vs_stage1"] = pv.versus(cva, s1, e_a)
    imp = sorted(zip(bst_a.feature_importance("gain"), pv.NAMES), reverse=True)[:25]
    R["top_gain_a"] = [[n, float(v)] for v, n in imp]
    if DEBUG:
        print("debug run complete", round(time.time() - t0), "s")
        return
    for nm, b in (("ver_a", bst_a), ("ver_b", bst_b), ("ver_ad", bst_ad), ("ver_a_log", bst_al), ("ver_b_log", bst_bl)):
        b.save_model(os.path.join(WORK, nm + ".txt"))
    for nm, s in (("a", sc_a), ("b", sc_b), ("ad", sc_ad), ("a_log", sc_al), ("b_log", sc_bl)):
        np.save(os.path.join(WORK, f"vs_val_{nm}.npy"), s)
    # out-of-fold scores of the train span (for the stopping rule and the realism check)
    np.save(os.path.join(WORK, "vs_train_oof_a.npy"), pv.oof(Xtr, y["a"], g, idx_a))
    np.save(os.path.join(WORK, "vs_train_oof_b.npy"), pv.oof(Xtr, y["b"], g, idx_b))
    R["seconds"] = round(time.time() - t0)
    write_json(os.path.join(WORK, "verifier.json"), R)
    ta, _ = md_targets(cva, e_a["cur"], e_a["ths"], kinds=("la",))
    tb, _ = md_targets(cva, e_b["cur"], e_b["ths"], kinds=("lb",))
    tl, _ = md_targets(cva, e_al["cur"], e_al["ths"], kinds=("la",))
    tad, _ = md_targets(cva, e_ad["cur"], e_ad["ths"], kinds=("lad",))
    ts1, _ = md_targets(cva, s1["cur"], s1["ths"], kinds=("lad",))
    h = R["head_ad"]
    L = ["# Step 3: verifier and hard-negative mining (fitted on 22 September - 31 October, numbers on November)\n",
         f"Candidate steps of the train span: {len(g):,}; positive by (a) {int(y['a'].sum()):,}, by (b) {int(y['b'].sum()):,}. "
         f"Verifier inputs: {pv.N_SENSOR} (no log input). Mining: round 0 = all positives + a random tenth of the negatives; "
         "each round adds the highest-scored (out of fold) negatives not yet in, as many again. "
         "Reference of the last two columns: the first stage.\n",
         pv.md_fixed(rows_md), "",
         f"Mining stopped: best round {r_best}. Best mined round minus round 0, precision (a) at 5% found: "
         f"{100 * R['mined_vs_round0']['la']['diff'][I5]:+.1f} points [{100 * R['mined_vs_round0']['la']['lo'][I5]:+.1f}, "
         f"{100 * R['mined_vs_round0']['la']['hi'][I5]:+.1f}]; minus the same number of random negatives: "
         f"{100 * R['mined_vs_random']['la']['diff'][I5]:+.1f} [{100 * R['mined_vs_random']['la']['lo'][I5]:+.1f}, "
         f"{100 * R['mined_vs_random']['la']['hi'][I5]:+.1f}]; minus all negatives at once: "
         f"{100 * d['diff'][I5]:+.1f} [{100 * d['lo'][I5]:+.1f}, {100 * d['hi'][I5]:+.1f}]. "
         f"Recipe kept: **{'mined set' if mined_wins else 'all negatives at once (mining does not beat it)'}**.\n",
         "## Targets on November, verifier head (a), sensor inputs only\n", ta, "",
         "## Targets on November, verifier head (b)\n", tb, "",
         "## Targets on November under '(a) or (d)', verifier head (a or d)\n", tad, "",
         "The first stage alone under '(a) or (d)':\n", ts1, "",
         "Precision '(a) or (d)' at 1 / 2 / 5 / 10% of coverable collisions found: head (a or d) "
         + " / ".join(f"{100 * v:.1f}%" for v in h["fixed_lad"]) + "; first stage "
         + " / ".join(f"{100 * v:.1f}%" for v in h["stage1_fixed_lad"])
         + f"; difference at 5%: {100 * h['vs_stage1_lad']['diff'][I5]:+.1f} points "
         f"[{100 * h['vs_stage1_lad']['lo'][I5]:+.1f}, {100 * h['vs_stage1_lad']['hi'][I5]:+.1f}].\n",
         "## Variant with log inputs, head (a) (apart: it may fire on what the log already holds)\n", tl, "",
         "## Inputs with the largest gain (head a)\n", ", ".join(f"`{n}`" for _, n in imp), ""]
    write_text(os.path.join(ROOT, "verifier.md"), "\n".join(L))
    print("\n".join(L[:6]))


if __name__ == "__main__":
    main()
