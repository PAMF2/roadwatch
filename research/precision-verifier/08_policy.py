"""Step 5: when to fire on a developing candidate (plan.md 3.5).

  python 08_policy.py      -> work/policy.json, policy.md
Episode = a run of candidate steps at one sensor (gaps of at most 30 minutes), cut every 12 steps from its
start; one fire at most per episode. Rules compared on the SAME episodes of November:
  k-in-a-row: fire at the first step where the verifier score has been >= threshold for k steps in a row;
  policy: fitted Q iteration backwards over the position in the episode. Reward of firing at a step = +1 if
          rule (a) holds at that step, -c if not, minus 0.01 per minute since the episode began; never firing = 0.
          Q_fire from a classifier of (a) on the state; Q_wait by regression on the value of the next step.
          State: verifier score now, maximum, mean and last change so far, position, queue summary.
The policy is fitted on the train span with out-of-fold verifier scores; c is swept on November."""
import json
import os
import time

import numpy as np

from pc import ROOT, WORK, QUIET, THREADS, write_json, write_text
from pe import RECALL_PTS, at_recall, compare, stack
import pv

EP = 12
COST_MIN = 0.01
DEBUG = os.environ.get("P_DEBUG") == "1"                      # smoke run: two values of c, outputs named *_debug
CS = np.array([2.0, 9.0]) if DEBUG else np.geomspace(0.3, 8.0, 16)
TAG = "_debug" if DEBUG else ""
SHAPE = ["run_len", "own_slow", "n_dn_slow", "n_up_slow", "head_mi", "tail_mi", "qlen_mi", "grow_up_mph", "grow_dn_mph",
         "n_slow", "slow_since", "ncand_cor6", "ncand_cor24", "v0", "dv0", "o0", "gb0", "fall5_max"]
I5 = RECALL_PTS.index(0.05)


def episodes(s, g):
    """Order of the rows by (sensor, step), episode id, position in the episode, steps since its start."""
    o = np.lexsort((g, s))
    ss, gg = s[o], g[o]
    new_run = np.r_[True, (ss[1:] != ss[:-1]) | (gg[1:] - gg[:-1] > QUIET)]
    run_start = np.maximum.accumulate(np.where(new_run, np.arange(len(o)), 0))
    since_run = gg - gg[run_start]
    chunk = since_run // EP
    new_ep = new_run | np.r_[False, chunk[1:] != chunk[:-1]]
    ep = np.cumsum(new_ep) - 1
    ep_start = np.maximum.accumulate(np.where(new_ep, np.arange(len(o)), 0))
    pos = np.arange(len(o)) - ep_start
    since = gg - gg[ep_start]
    return o, ep, pos, since


def state(z, ep, pos, since, Xs):
    """z: verifier scores in episode order. Running maximum, mean and last change inside the episode."""
    n = len(z)
    start = np.arange(n) - pos
    cs = np.cumsum(z, dtype=np.float64)
    mean = (cs - np.where(start > 0, cs[np.maximum(start - 1, 0)], 0.0)) / (pos + 1)
    mx = z.copy()
    for k in range(1, EP):                                      # running maximum over at most EP rows
        m = pos >= k
        mx[m] = np.maximum(mx[m], z[np.nonzero(m)[0] - k])
    prev = np.where(pos > 0, z[np.maximum(np.arange(n) - 1, 0)], np.nan)
    return np.c_[z, mx, mean, z - prev, pos, since, Xs].astype(np.float32)


def kin_row(z, ep, pos, g_sorted, th, k):
    """Rows (episode order) fired by 'score >= th for k steps in a row': first such row of each episode."""
    ok = z >= th
    run = ok.copy()
    for j in range(1, k):
        idx = np.arange(len(z)) - j
        prev_ok = (pos >= j) & ok[np.maximum(idx, 0)] & (g_sorted - g_sorted[np.maximum(idx, 0)] == j)
        run &= prev_ok
    hit = np.nonzero(run)[0]
    if not len(hit):
        return hit
    first = np.r_[True, ep[hit][1:] != ep[hit][:-1]]
    return hit[first]


def prep(span, score_file):
    ctx, X = pv.load(span)
    z0 = np.load(os.path.join(WORK, score_file))
    o, ep, pos, since = episodes(ctx.c["s"], ctx.c["g"])
    cols = [pv.NAMES.index(n) for n in SHAPE]
    Xs = np.asarray(X[:, cols])[o]
    St = state(z0[o].astype(np.float32), ep, pos, since, Xs)
    return ctx, o, ep, pos, since, St, ctx.c["la"][o], ctx.c["g"][o]


def main():
    import lightgbm as lgb
    t0 = time.time()
    final = json.load(open(os.path.join(WORK, "final_debug.json" if DEBUG else "final.json")))
    ctr, o_tr, ep_tr, pos_tr, since_tr, S_tr, y_tr, g_tr = prep("train", final["oof_a"])
    cva, o_va, ep_va, pos_va, since_va, S_va, y_va, g_va = prep("val", final["val_a"])
    z_va = S_va[:, 0]
    den = cva.den["col_cov"]
    R = {"episodes_train": int(ep_tr.max() + 1), "episodes_val": int(ep_va.max() + 1), "rules": {}}
    # ---- simple rules
    ths = pv.grid(z_va, 30, None, 50)
    curves = {}
    for k in (1, 2, 3):
        cur = [cva.measure(cva.events(np.sort(o_va[kin_row(z_va, ep_va, pos_va, g_va, th, k)]))) for th in ths]
        curves[f"k{k}"] = stack(cur)
        np.savez(os.path.join(WORK, f"curve_val_rule_k{k}{TAG}.npz"), ths=ths, **curves[f"k{k}"])
        R["rules"][f"k{k}"] = {kk: at_recall(curves[f"k{k}"], den, kk).tolist() for kk in ("la", "lb")}
        print("k", k, np.round(R["rules"][f"k{k}"]["la"], 3), round(time.time() - t0), "s", flush=True)
    plain = pv.load_curve("val", final["a"])["st"]
    R["rules"]["plain threshold (no episodes)"] = {kk: at_recall(plain, den, kk).tolist() for kk in ("la", "lb")}
    # ---- policy: P(a | state) once, then backward induction per c
    prm = dict(objective="binary", learning_rate=0.08, num_leaves=31, min_data_in_leaf=200, verbose=-1,
               num_threads=THREADS, seed=1)
    clf = lgb.train(prm, lgb.Dataset(S_tr, y_tr.astype(np.float32)), 150)
    p_va = clf.predict(S_va, num_threads=THREADS)
    p_tr = np.zeros(len(y_tr))                                    # out of fold on the train span (odd / even weeks)
    fold = (g_tr // 2016) % 2
    for f in (0, 1):
        m = fold != f
        p_tr[~m] = lgb.train(prm, lgb.Dataset(S_tr[m], y_tr[m].astype(np.float32)), 150).predict(S_tr[~m], num_threads=THREADS)
    rprm = dict(objective="regression", learning_rate=0.1, num_leaves=15, min_data_in_leaf=300, verbose=-1,
                num_threads=THREADS, seed=1)
    nxt_tr = np.r_[ep_tr[1:] == ep_tr[:-1], False]                # the row has a later row in its episode
    cur_pol, pol_info = [], []
    for c in CS[::-1]:
        qf_tr = p_tr * (1 + c) - c - COST_MIN * 5 * since_tr
        qf_va = p_va * (1 + c) - c - COST_MIN * 5 * since_va
        v_tr = np.maximum(qf_tr, 0.0)                             # value at the last position: fire or never
        qw_va = np.zeros(len(p_va))
        for pos in range(EP - 2, -1, -1):
            rows = np.nonzero(pos_tr == pos)[0]
            if nxt_tr[rows].sum() < 2000:
                continue
            target = np.where(nxt_tr[rows], v_tr[np.minimum(rows + 1, len(v_tr) - 1)], 0.0)   # no later step: 0
            reg = lgb.train(rprm, lgb.Dataset(S_tr[rows], target), 60)
            qw = reg.predict(S_tr[rows], num_threads=THREADS)
            v_tr[rows] = np.maximum(np.maximum(qf_tr[rows], qw), 0.0)
            mv = pos_va == pos
            qw_va[mv] = reg.predict(S_va[mv], num_threads=THREADS)
        fire = (qf_va > 0) & (qf_va >= qw_va)
        hit = np.nonzero(fire)[0]
        if len(hit):
            hit = hit[np.r_[True, ep_va[hit][1:] != ep_va[hit][:-1]]]
        r = cva.measure(cva.events(np.sort(o_va[hit])))
        cur_pol.append(r)
        pol_info.append({"c": float(c), "events": float(r["n"].sum()), "prec_a": float(r["la"].sum() / max(r["n"].sum(), 1)),
                         "found_col": float(r["found_col"].sum() / den.sum()), "mean_wait_min": float(5 * since_va[hit].mean()) if len(hit) else None})
        print("c", round(float(c), 2), pol_info[-1], round(time.time() - t0), "s", flush=True)
    st_pol = stack(cur_pol)
    np.savez(os.path.join(WORK, f"curve_val_policy{TAG}.npz"), ths=CS[::-1], **st_pol)
    R["policy"] = {"points": pol_info, "fixed": {kk: at_recall(st_pol, den, kk).tolist() for kk in ("la", "lb")}}
    # ---- comparisons at the pre-named point
    best_k = max((1, 2, 3), key=lambda k: -1 if not np.isfinite(R["rules"][f"k{k}"]["la"][I5]) else R["rules"][f"k{k}"]["la"][I5])
    R["best_k"] = best_k
    R["policy_vs_best_k"] = {kk: compare(cva, curves[f"k{best_k}"], st_pol, kk) for kk in ("la", "lb")}
    R["k_vs_k1"] = {f"k{k}": compare(cva, curves["k1"], curves[f"k{k}"], "la") for k in (2, 3)}
    R["k1_vs_plain"] = compare(cva, plain, curves["k1"], "la")
    d = R["policy_vs_best_k"]["la"]
    R["policy_kept"] = bool(np.isfinite(d["lo"][I5]) and d["lo"][I5] > 0)
    kd = R["k_vs_k1"].get(f"k{best_k}") if best_k > 1 else None
    R["k_kept"] = best_k if (kd is not None and kd["lo"][I5] > 0) else 1
    write_json(os.path.join(WORK, f"policy{TAG}.json"), R)

    def pc(v):
        return "-" if v is None or not np.isfinite(v) else f"{100 * v:.1f}%"

    L = ["# Step 5: firing rule on a developing candidate (fitted on the train span, numbers on November)\n",
         f"Episodes: {R['episodes_train']:,} on the train span, {R['episodes_val']:,} in November. Delay cost 0.01 per minute.\n",
         "| rule | " + " | ".join(f"(a) at {100 * p:.0f}% found" for p in RECALL_PTS) + " | " + " | ".join(f"(b) at {100 * p:.0f}%" for p in RECALL_PTS) + " |",
         "|---|" + "---|" * (2 * len(RECALL_PTS))]
    for nm, f in list(R["rules"].items()) + [("policy (fitted Q, c swept)", R["policy"]["fixed"])]:
        L.append(f"| {nm if not nm.startswith('k') else 'score >= threshold for ' + nm[1:] + ' step(s) in a row'} | "
                 + " | ".join(pc(v) for v in f["la"]) + " | " + " | ".join(pc(v) for v in f["lb"]) + " |")

    def dd(x):
        return f"{100 * x['diff'][I5]:+.1f} points [{100 * x['lo'][I5]:+.1f}, {100 * x['hi'][I5]:+.1f}]"

    L += ["", f"Policy minus the best simple rule (k = {best_k}), precision (a) at 5% found: {dd(d)}; under (b): "
          f"{dd(R['policy_vs_best_k']['lb'])}. **Policy {'kept' if R['policy_kept'] else 'not kept'}**.",
          "k = 2 minus k = 1: " + dd(R["k_vs_k1"]["k2"]) + "; k = 3 minus k = 1: " + dd(R["k_vs_k1"]["k3"]) +
          f"; k = 1 on episodes minus the plain threshold: {dd(R['k1_vs_plain'])}. Rule kept: k = {R['k_kept']}.",
          "", "## Policy points\n", "| c | events in November | precision (a) | collisions found (coverable) | mean wait, min |", "|---|---|---|---|---|"]
    for p in pol_info:
        L.append(f"| {p['c']:.2f} | {p['events']:.0f} | {pc(p['prec_a'])} | {pc(p['found_col'])} | "
                 f"{'-' if p['mean_wait_min'] is None else round(p['mean_wait_min'], 1)} |")
    write_text(os.path.join(WORK if DEBUG else ROOT, f"policy{TAG}.md"), "\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
