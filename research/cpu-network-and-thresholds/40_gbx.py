"""T3c and T5a on the base's booster recipe (its cached inputs of district 04, its settings; plan.md).
  python 40_gbx.py ref fc pu_en pu_drop
ref      the recipe refitted here (control of the three others; should match the base's own ALL variant)
fc       + 6 forecast-error columns of the self-supervised network
pu_en    Elkan-Noto weights, label frequency 0.8, out-of-fold probabilities (folds = weeks of the train span)
pu_drop  the top 1% out-of-fold negatives left out
Weak labels on the booster (T1 without a network; cheap):
onsetA   positive steps before the first strong drop of their station (bag -30..+30 min) are left out; bags with no
         drop keep the plain label        onsetB   the same, and bags with no drop are left out
mil1     multiple-instance by witness: of each collision's positive steps only the one with the highest out-of-fold
         score stays positive, the others are left out (neither positive nor negative)     mil3   the same, top 3"""
import os
import pickle
import sys
import time

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier

import nx
from nx import BWORK, WORK, LEAD, DAY, Data, span_idx, evaluate_val, fc_store, train_data

dists = (4,)
D = Data(dists)
N = D.N
own_of = np.full(N, -1, np.int64)
own_of[D.own] = np.arange(len(D.own))
z = np.load(os.path.join(BWORK, "train_d04.npz"))
X, y, ti, si = z["X"], z["y"].astype(np.int8), z["ti"], z["si"]
print("train cache rows", len(y), "positive", int(y.sum()), "inputs", X.shape[1], flush=True)
vr = np.load(os.path.join(BWORK, "valrows_d04.npz"))
vti, vsi = vr["ti"], vr["si"]
VX = nx.RowFile(os.path.join(BWORK, "valX_d04.f16"), np.float16, (int(vr["n_inputs"]),), len(vti))
v0, v1 = span_idx("val")


def hgb():
    return HistGradientBoostingClassifier(learning_rate=0.08, max_iter=300, max_leaf_nodes=31, min_samples_leaf=200,
                                          l2_regularization=1.0, early_stopping=False, random_state=0)


def extra_cols(t, s):
    E = fc_store(D)
    return np.asarray(E[t, own_of[s]], dtype=np.float32)


def score_val(gb, with_fc=False):
    Sc = np.full((LEAD + v1 - v0, N), np.nan, np.float32)
    for a in range(0, len(vti), 300_000):
        x = np.asarray(VX[a:a + 300_000], dtype=np.float32)
        if with_fc:
            x = np.concatenate([x, extra_cols(vti[a:a + 300_000], vsi[a:a + 300_000])], 1)
        Sc[vti[a:a + 300_000] - (v0 - LEAD), vsi[a:a + 300_000]] = gb.decision_function(x)
    return Sc


def oof():
    p = os.path.join(WORK, "gb_oof.npy")
    if os.path.exists(p):
        return np.load(p)
    fold = np.minimum(ti // (7 * DAY), 2)
    out = np.zeros(len(y), np.float32)
    for k in range(3):
        m = fold == k
        out[m] = hgb().fit(X[~m], y[~m]).predict_proba(X[m])[:, 1]
    np.save(p, out)
    return out


def bag_of_rows():
    """For every cached train row: index of its bag (collision) and its onset flag, -1 / True if it is in no bag."""
    td = train_data(D)
    n = len(D.own)
    key = td["t"].astype(np.int64) * n + td["so"]
    o = np.argsort(key, kind="stable")
    rk = ti * n + own_of[si]
    j = np.clip(np.searchsorted(key[o], rk), 0, len(key) - 1)
    hit = (key[o][j] == rk) & (y == 1)
    bag = np.where(hit, td["bag"][o][j], -1)
    onpos = np.where(hit, td["onpos"][o][j], True)
    has = np.where(hit, td["bag_has_drop"][np.maximum(bag, 0)], False)
    return bag, onpos, has


for name in sys.argv[1:]:
    t0 = time.time()
    if name == "ref":
        gb = hgb().fit(X, y)
    elif name == "fc":
        gb = hgb().fit(np.concatenate([X, extra_cols(ti, si)], 1), y)
    elif name == "pu_en":
        p = np.clip(oof(), 1e-6, 1 - 1e-6)
        # each sampled negative stands for 25 steps; weight of its positive copy = (1 - c) / c * odds, capped at 5
        w = np.minimum(0.25 * p / (1 - p), 5.0)
        add = (y == 0) & (w > 0.01)
        Xa, ya = np.concatenate([X, X[add]]), np.r_[y, np.ones(int(add.sum()), np.int8)]
        wa = np.r_[np.ones(len(y)), w[add]]
        print("pu_en: negatives given a positive copy", int(add.sum()), "sum of their weights", round(float(w[add].sum()), 1),
              "labelled positives", int(y.sum()), flush=True)
        gb = hgb().fit(Xa, ya, sample_weight=wa)
    elif name == "pu_drop":
        p = oof()
        cut = np.quantile(p[y == 0], 0.99)
        keep = (y == 1) | (p < cut)
        print("pu_drop: negatives left out", int((~keep).sum()), flush=True)
        gb = hgb().fit(X[keep], y[keep])
    elif name in ("onsetA", "onsetB"):
        bag, onpos, has = bag_of_rows()
        keep = ~((y == 1) & (bag >= 0) & has & ~onpos)
        if name == "onsetB":
            keep &= ~((y == 1) & (bag >= 0) & ~has)
        print(name, "positive rows", int(y.sum()), "in a bag", int(((y == 1) & (bag >= 0)).sum()), "kept positive",
              int((keep & (y == 1)).sum()), flush=True)
        gb = hgb().fit(X[keep], y[keep])
    elif name in ("mil1", "mil3"):
        bag, _, _ = bag_of_rows()
        p = oof()
        k = int(name[3:])
        pos = np.nonzero((y == 1) & (bag >= 0))[0]
        order = pos[np.lexsort((-p[pos], bag[pos]))]
        first = np.r_[True, bag[order][1:] != bag[order][:-1]]
        rank = np.arange(len(order)) - np.maximum.accumulate(np.where(first, np.arange(len(order)), 0))
        keep = np.ones(len(y), bool)
        keep[order[rank >= k]] = False
        print(name, "positive rows", int(y.sum()), "in a bag", len(pos), "kept positive", int((keep & (y == 1)).sum()), flush=True)
        gb = hgb().fit(X[keep], y[keep])
    else:
        raise SystemExit(name)
    pickle.dump(gb, open(os.path.join(WORK, f"gb_{name}.pkl"), "wb"))
    t1 = time.time()
    Sc = score_val(gb, name == "fc")
    print(name, "fit s", round(t1 - t0), "score s", round(time.time() - t1), "rows per s", round(len(vti) / (time.time() - t1)),
          flush=True)
    evaluate_val("gb_" + name, Sc, note=f"base booster recipe, {name}", dists=dists)
