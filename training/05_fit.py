"""Stage 3b. Fit a variant of the new model on the train caches, score 22-30 Nov, set thresholds on validation,
append the numbers to validation.json. Never reads December.

  python 05_fit.py --baselines        classic rules and 2017 models on validation
  python 05_fit.py ALL noD ...        variants (see VARIANTS)"""
import hashlib
import os
import pickle
import sys
import time

import numpy as np

from c26 import ROOT, WORK, DISTRICTS, LEAD, TARGETS, stations, span_idx, write_json, read_json
from ev26 import Ev, complete_districts

VARIANTS = {
    # groups: letters of plan.md section 7; post: last positive minute after the recorded time; w: weight of positives
    "ALL": dict(groups="ABCDEF"),
    "ALLG": dict(groups="ABCDEFG"),       # with station character
    "noDG": dict(groups="ABCEFG"),        # station character, no lanes (can run live)
    "noDG_post15": dict(groups="ABCEFG", post=15),
    "noDG_w3": dict(groups="ABCEFG", w=3.0),
    "noDG_hard": dict(groups="ABCEFG", hard=True),
    "noDG_onset": dict(groups="ABCEFG", onset=True),
    "noDG_big": dict(groups="ABCEFG", iters=500, leaves=63),
    "noCDG": dict(groups="ABEFG"),
    "noDEFG": dict(groups="ABCG"),
    "ACG": dict(groups="ACG"),
    "noD": dict(groups="ABCEF"),          # without lanes
    "noD_post15": dict(groups="ABCEF", post=15),
    "noD_hard": dict(groups="ABCEF", hard=True),
    "noD_w3": dict(groups="ABCEF", w=3.0),
    "noD_onset": dict(groups="ABCEF", onset=True),
    "noC": dict(groups="ABDEF"),          # without the usual profile
    "noB": dict(groups="ACDEF"),          # without own occupancy and flow
    "noF": dict(groups="ABCDE"),          # without 2nd and 3rd neighbours
    "noEF": dict(groups="ABCD"),          # without any neighbour
    "A": dict(groups="A"),                # own speed only
    "AC": dict(groups="AC"),              # own speed and profile
    "ALL_post15": dict(groups="ABCDEF", post=15),
    "ALL_post20": dict(groups="ABCDEF", post=20),
    "ALL_w3": dict(groups="ABCDEF", w=3.0),
    "ALL_onset": dict(groups="ABCDEF", onset=True),
    "ALL_big": dict(groups="ABCDEF", iters=600, leaves=63),
    "ALL_hard": dict(groups="ABCDEF", hard=True),
}
MAX_NEG = 600_000
R2 = "--r2" in sys.argv                    # round two (plan.md): thresholds from the non-holiday validation days
SKIP = (25, 26, 27, 28) if R2 else ()      # 26-29 Nov
PRE = "r2_" if R2 else ""
VJ = os.path.join(ROOT, "validation2.json" if R2 else "validation.json")
SEED = 0


def ready_districts():
    prof = np.load(os.path.join(WORK, "profile_done.npy"))
    return [d for d in complete_districts("nov") if prof[DISTRICTS.index(d), :30].all()
            and os.path.exists(os.path.join(WORK, f"valX_d{d:02d}.f16"))
            and os.path.exists(os.path.join(WORK, f"train_d{d:02d}.npz"))]


def load_train(dists, spec):
    Xs, ys, ws = [], [], []
    names = None
    for d in dists:
        z = np.load(os.path.join(WORK, f"train_d{d:02d}.npz"))
        names = [str(n) for n in z["names"]]
        y, rel = z["y"], z["rel"]
        keep = np.ones(len(y), bool)
        if spec.get("post", 30) < 30:
            keep &= ~((y == 1) & (rel > spec["post"]))
        if spec.get("onset"):
            # onset repair: among the positive steps of a station and crash, keep those from the largest 10-minute
            # fall of speed on (steps before it are dropped); crashes with no fall of 3 mph keep every step
            dv2 = z["X"][:, names.index("A_dv2")]
            ti, si = z["ti"], z["si"]
            pos = np.nonzero(y == 1)[0]
            order = pos[np.lexsort((ti[pos], si[pos]))]
            brk = np.r_[True, (si[order][1:] != si[order][:-1]) | (ti[order][1:] - ti[order][:-1] > 1), True]
            st = np.nonzero(brk)[0]
            for a, b in zip(st[:-1], st[1:]):
                seg = order[a:b]
                f = np.nan_to_num(dv2[seg], nan=0.0)
                if f.min() <= -3.0:
                    keep[seg[:int(f.argmin())]] = False
        if "G" in spec["groups"]:
            names = names + [str(n) for n in np.load(os.path.join(WORK, "station_stats.npz"))["names"]]
        keep_c = np.array([n[0] in spec["groups"] for n in names])
        del z
        # memory: keep at most MAX_NEG negatives in all (the same random rows for every variant)
        Xs.append((d, keep, keep_c)); ys.append(y[keep])
    n_neg = sum(int((y == 0).sum()) for y in ys)
    frac = min(1.0, MAX_NEG / max(n_neg, 1))
    sel = []
    for (d, keep, keep_c), y in zip(Xs, ys):
        r = np.random.default_rng(7000 + d).random(len(y))
        sel.append((y == 1) | (r < frac))
    n = sum(int(s.sum()) for s in sel)
    X = np.empty((n, int(keep_c.sum())), np.float64)          # float64 once: scikit-learn would copy to it anyway
    yy = np.empty(n, np.int8)
    a = 0
    for (d, keep, keep_c), y, s in zip(Xs, ys, sel):
        z = np.load(os.path.join(WORK, f"train_d{d:02d}.npz"))
        rows = np.nonzero(keep)[0][s]
        Xd = z["X"]
        nb = Xd.shape[1]                                    # cached inputs; group G (if used) comes after them
        cb = np.nonzero(keep_c[:nb])[0]
        m = len(rows)
        for c0 in range(0, m, 100_000):                     # in pieces: low peak memory
            X[a + c0:a + min(c0 + 100_000, m), :len(cb)] = Xd[rows[c0:c0 + 100_000]][:, cb]
        if "G" in spec["groups"]:
            G = np.load(os.path.join(WORK, "station_stats.npz"))["x"]
            X[a:a + m, len(cb):] = G[z["si"][rows]][:, keep_c[nb:]]
        yy[a:a + m] = y[s]
        a += m
        del Xd, z
    return X, yy, [n for n in names if n[0] in spec["groups"]], names


def score_val(gb, dists, keep_c, N, with_G=False):
    from fastpred import Fast, check
    from f26 import add_G
    fast = Fast(gb)
    i0, i1 = span_idx("val")
    Sc = np.full((LEAD + i1 - i0, N), np.nan, np.float32)
    for d in dists:
        r = np.load(os.path.join(WORK, f"valrows_d{d:02d}.npz"))
        ti, si, nf = r["ti"], r["si"], int(r["n_inputs"])
        with open(os.path.join(WORK, f"valX_d{d:02d}.f16"), "rb") as f:
            for a in range(0, len(ti), 100_000):
                x = np.fromfile(f, dtype=np.float16, count=100_000 * nf).reshape(-1, nf)
                if with_G:
                    x = add_G(x, [], si[a:a + 100_000])[0]
                x = x[:, keep_c].astype(np.float32)
                if a == 0 and d == dists[0]:
                    assert check(gb, x) < 1e-9
                Sc[ti[a:a + 100_000] - (i0 - LEAD), si[a:a + 100_000]] = fast.decision_function(x)
    return Sc


def rise(Sc, beta):
    """Score plus beta times its rise over the mean of the 6 steps before (missing steps left out)."""
    import warnings
    warnings.simplefilter("ignore", RuntimeWarning)
    v = np.isfinite(Sc)
    c = np.cumsum(np.where(v, Sc, 0.0), axis=0, dtype=np.float64)
    n = np.cumsum(v, axis=0, dtype=np.int32)
    ps, pn = np.zeros_like(c), np.zeros_like(n)
    ps[1:], pn[1:] = c[:-1], n[:-1]
    ps[7:] -= c[:-7]
    pn[7:] -= n[:-7]
    prev = np.where(pn > 0, ps / np.maximum(pn, 1), np.nan)
    return (Sc + beta * np.where(np.isfinite(prev), Sc - prev, 0.0)).astype(np.float32)


def record(name, entry):
    J = read_json(VJ) if os.path.exists(VJ) else {}
    J[name] = entry
    write_json(VJ, J)
    import json
    with open(os.path.join(WORK, "validation_log.jsonl"), "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps({"name": name, "utc": time.strftime("%Y-%m-%d %H:%M", time.gmtime()), **entry},
                           default=lambda o: o.tolist() if hasattr(o, "tolist") else float(o)) + "\n")


def evaluate(name, Sc, ev, extra, ks=(1, 2)):
    cv = ev.curve(Sc, ks=ks, n=100 if R2 else 140)
    cv.to_csv(os.path.join(WORK, f"valcurve_{PRE}{name}.csv"), index=False, lineterminator="\n")
    ch = Ev.choose(cv)
    entry = {"districts": ev.dists, "collisions_in_range": ev.nC, "levels": ch, **extra}
    record(name, entry)
    print(name, {t: (round(v["val_share"], 4), round(v["val_fa_rate"], 4), v["k"]) for t, v in ch.items() if v}, flush=True)
    return ch


def fit_variant(name, dists, ev):
    from sklearn.ensemble import HistGradientBoostingClassifier
    spec = VARIANTS[name]
    t0 = time.time()
    tag = f"{PRE}{name}_{''.join(f'{d:02d}' for d in dists)}"
    mp = os.path.join(WORK, f"model_{tag}.pkl")
    if os.path.exists(mp):                       # fitted before (a run that died later for lack of memory): reuse
        M = pickle.load(open(mp, "rb"))
        gb, used, names = M["model"], M["inputs"], M["all_inputs"]
        keep_c = np.array([n in set(used) for n in names])
        Sc = score_val(gb, dists, keep_c, len(stations()), "G" in spec["groups"])
        np.save(os.path.join(WORK, f"scv_{PRE}{name}.npy"), Sc)
        return evaluate(name, Sc, ev, {"rows": M.get("rows"), "positives": M.get("positives"), "inputs": len(used),
                                       "model_file": os.path.basename(mp), "spec": spec,
                                       "model_sha256": hashlib.sha256(open(mp, "rb").read()).hexdigest()})
    X, y, used, names = load_train(dists, spec)
    keep_c = np.array([n in set(used) for n in names])
    w = np.where(y == 1, spec.get("w", 1.0), 1.0)
    gb = HistGradientBoostingClassifier(learning_rate=0.1, max_iter=spec.get("iters", 200),
                                        max_leaf_nodes=spec.get("leaves", 31), min_samples_leaf=200,
                                        l2_regularization=1.0, early_stopping=False, random_state=SEED)
    gb.fit(X, y, sample_weight=w)
    if spec.get("hard"):
        # hard negatives: second fit with the top-scored 10% of the negative sample weighted 5 times
        z = gb.decision_function(X)
        cut = np.quantile(z[y == 0], 0.9)
        w2 = np.where((y == 0) & (z >= cut), 5.0, 1.0)
        gb = HistGradientBoostingClassifier(learning_rate=0.1, max_iter=200, max_leaf_nodes=31, min_samples_leaf=200,
                                            l2_regularization=1.0, early_stopping=False, random_state=SEED)
        gb.fit(X, y, sample_weight=w2)
    pickle.dump({"model": gb, "inputs": used, "all_inputs": names, "districts": dists, "spec": spec,
                 "rows": int(len(y)), "positives": int(y.sum())}, open(mp + ".tmp", "wb"))
    os.replace(mp + ".tmp", mp)
    del X
    t1 = time.time()
    Sc = score_val(gb, dists, keep_c, len(stations()), "G" in spec["groups"])
    np.save(os.path.join(WORK, f"scv_{PRE}{name}.npy"), Sc)
    extra = {"rows": int(len(y)), "positives": int(y.sum()), "inputs": len(used), "fit_s": round(t1 - t0),
             "score_s": round(time.time() - t1), "model_file": os.path.basename(mp),
             "model_sha256": hashlib.sha256(open(mp, "rb").read()).hexdigest(), "spec": spec}
    return evaluate(name, Sc, ev, extra)


if __name__ == "__main__":
    dists = ready_districts()
    for x in sys.argv[1:]:
        if x.startswith("--dists="):              # pin the district set (screening rounds must stay comparable)
            dists = [d for d in dists if d in [int(v) for v in x[8:].split(",")]]
    print("districts:", dists, flush=True)
    ev = Ev("val", dists, skip_days=SKIP)
    print("validation collisions in range:", ev.nC, "near:", ev.n_near, "skipped days:", SKIP, flush=True)
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--baselines" in sys.argv:
        from m17 import score_days, load_scores
        score_days(["R1", "R2", "CA", "GB17", "PF17"], 20, 30, dists)      # validation days and the lead-in day
        for n in ("R1", "R2", "CA", "GB17", "PF17"):
            evaluate(n, load_scores(n, ev.i0, ev.i1, LEAD, ev.cidx), ev, {})
    for name in args:
        if name.startswith("pers:"):                       # persistence rules on a fitted variant
            base = name[5:]
            Sc = np.load(os.path.join(WORK, f"scv_{PRE}{base}.npy"))
            evaluate(base + "_pers", Sc, ev, {"note": "k of n persistence"}, ks=(1, 2, 3, (2, 3), (2, 4), (3, 4)))
        elif name == "SEQ":                                # small sequence model on the same cached inputs
            import seq26
            spec = dict(groups="ABCEF")
            X, y, used, names = load_train(dists, spec)
            net, cc = seq26.fit(X.astype(np.float32), y, used)
            del X
            import torch
            torch.save(net.state_dict(), os.path.join(WORK, f"model_{PRE}SEQ.pt"))
            keep_c = np.array([n in set(used) for n in names])

            class _P:                                      # same interface as the booster for score_val
                def decision_function(self, x):
                    return seq26.predict(net, cc, x)
            i0, i1 = span_idx("val")
            Sc = np.full((LEAD + i1 - i0, len(stations())), np.nan, np.float32)
            for d in dists:
                r = np.load(os.path.join(WORK, f"valrows_d{d:02d}.npz"))
                ti, si, nf = r["ti"], r["si"], int(r["n_inputs"])
                with open(os.path.join(WORK, f"valX_d{d:02d}.f16"), "rb") as f:
                    for a in range(0, len(ti), 100_000):
                        x = np.fromfile(f, dtype=np.float16, count=100_000 * nf).reshape(-1, nf)[:, keep_c].astype(np.float32)
                        Sc[ti[a:a + 100_000] - (i0 - LEAD), si[a:a + 100_000]] = _P().decision_function(x)
            np.save(os.path.join(WORK, f"scv_{PRE}SEQ.npy"), Sc)
            evaluate("SEQ", Sc, ev, {"rows": int(len(y)), "positives": int(y.sum()), "note": "1-D convolution, 12 steps"})
        elif name.startswith("avg:"):                      # booster score + w x sequence-model score (both logits)
            _, base, w = name.split(":")
            Sc = np.load(os.path.join(WORK, f"scv_{PRE}{base}.npy")) + float(w) * np.load(os.path.join(WORK, f"scv_{PRE}SEQ.npy"))
            evaluate(f"{base}_plus{w}SEQ", Sc, ev, {"note": "booster + w x sequence model", "base": base})
        elif name.startswith("rise:"):                     # score + beta x (score - mean of the 6 steps before)
            _, base, beta = name.split(":")
            Sc = np.load(os.path.join(WORK, f"scv_{PRE}{base}.npy"))
            evaluate(f"{base}_rise{beta}", rise(Sc, float(beta)), ev, {"note": "score transform", "base": base, "beta": float(beta)})
        else:
            fit_variant(name, dists, ev)
    import importlib
    importlib.import_module("06_valmd").main("validation2" if R2 else "validation")
