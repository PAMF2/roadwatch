"""Recent techniques against the frozen boosting model (plan.md, addition 2). Train span only for fitting,
November only for every comparison; December is used a second time, declared, by `python 08_next.py december`.

  python 08_next.py sample             train rows: wide bags (-15..+30 min) + negatives, corridor features
  python 08_next.py fit GBon,GBmil,... fit the listed variants (see VARIANTS)
  python 08_next.py december A,B       second, declared use of December for the variants chosen on November
"""
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "pylib"))
from common import (ROOT, WORK, SPANS, COR_HIST, WEEK, block, clock, corridor_names, feature_names, features, mm,
                    paint, sensors, write_json)
from evalx import context

NEG_RATE = 0.011
PARAMS = dict(objective="binary", learning_rate=0.08, num_leaves=63, min_data_in_leaf=200, lambda_l2=1.0,
              feature_fraction=0.8, max_bin=255, num_threads=4, verbose=-1, seed=1)
ROUNDS = 300
NAMES = feature_names(True) + corridor_names()
NBASE = len(feature_names(True))
VARIANTS = {
    "GBpl": "plain label, base inputs, refit on this sample (control: must match GB)",
    "GBon": "onset relabel A: positive = the first strong drop in -15..+30 min and the two steps after; pairs "
            "without a drop keep the plain label",
    "GBonB": "onset relabel B: the same, pairs without a drop left out",
    "GBmil": "multiple-instance, max-instance: per collision bag (all near sensors, -15..+30) the two rows with the "
             "highest out-of-fold score are positive, the rest of the bag is left out",
    "GBnor": "multiple-instance, noisy-or loss per bag: -log(1 - prod(1 - p)); negatives plain logistic",
    "GBcor": "corridor window: plain label, inputs = 7 stations (3 up, 3 down) by 90 minutes",
    "GBcormil": "corridor inputs with the max-instance labels",
    "GBcornor": "corridor inputs with the noisy-or loss",
}


def sample():
    g0, g1 = SPANS["train"]
    c = context("train", build=True)
    T, N = c.T, c.N
    s = sensors()
    nb = {k: s[k].values for k in ("up1", "dn1", "up2", "dn2")}
    pos = np.load(os.path.join(WORK, "ctx_train_pos.npy"), mmap_mode="r")
    pc = c.col[c.pe]
    bag = np.zeros((T, N), bool)
    paint(bag, c.ps[pc], c.lo[pc], c.hi[pc])
    arrs = [mm(k) for k in ("V", "O", "Q", "PV", "PO", "PQ")]
    B = 48
    keeps, n = [], 0
    for a in range(0, T, B):
        b = min(a + B, T)
        rng = np.random.default_rng([5, a])
        rep, busy = np.asarray(c.rep[a:b]), np.asarray(c.busy[a:b])
        keep = rep & (bag[a:b] | np.asarray(pos[a:b]) | (~busy & (rng.random(rep.shape) < NEG_RATE)))
        keeps.append(np.nonzero(keep))
        n += len(keeps[-1][0])
    X = np.lib.format.open_memmap(os.path.join(WORK, "X_next.npy"), "w+", np.float32, (n, len(NAMES)))
    tt, ss = np.empty(n, np.int64), np.empty(n, np.int64)
    i = 0
    t0 = time.time()
    for k, a in enumerate(range(0, T, B)):
        ti, si = keeps[k]
        if not len(ti):
            continue
        b = min(a + B, T)
        V, O, Q, PV, PO, PQ = block(g0 + a, g0 + b, arrs, COR_HIST)
        tod, dow = clock(np.arange(g0 + a, g0 + b))
        X[i:i + len(ti)] = features(V, O, Q, (PV, PO, PQ), nb, s.dist_up.values, s.dist_dn.values, tod, dow, (ti, si),
                                    hist=COR_HIST, corridor=True)
        tt[i:i + len(ti)], ss[i:i + len(ti)] = ti + a, si
        i += len(ti)
    X.flush()
    np.savez(os.path.join(WORK, "meta_next.npz"), t=tt, s=ss, pos=np.asarray(pos)[tt, ss], bag=bag[tt, ss])
    print("rows", n, "plain positive", int(np.asarray(pos)[tt, ss].sum()), "in a bag", int(bag[tt, ss].sum()),
          "seconds", round(time.time() - t0))


def bags(meta, c):
    """Row index of every (pair, step) of the collision bags: PR (pairs, 10), -1 where no row; event of each pair."""
    T = c.T
    key = meta["s"] * T + meta["t"]
    order = np.argsort(key)
    ks = key[order]
    pc = np.nonzero(c.col[c.pe])[0]
    lo, hi, ps = c.lo[pc], c.hi[pc], c.ps[pc]
    w = int((hi - lo).max()) + 1
    steps = lo[:, None] + np.arange(w)[None]
    ok = (steps <= hi[:, None]) & (steps >= 0) & (steps < T)
    q = ps[:, None] * T + steps
    j = np.searchsorted(ks, q)
    j = np.minimum(j, len(ks) - 1)
    found = ok & (ks[j] == q)
    PR = np.where(found, order[j], -1)
    return PR, c.pe[pc], steps


def labels(variant, X, meta, c, lgb):
    """y (0/1) and the rows used, for a label variant. Negatives = rows in no bag (clear, sampled)."""
    pos, bag = meta["pos"], meta["bag"]
    neg = ~bag & ~pos
    n = len(pos)
    if variant in ("pl", "cor"):
        return pos.astype(np.float32), pos | neg, None
    PR, pe, steps = bags(meta, c)
    if variant in ("on", "onB"):
        iv = {k: NAMES.index(k) for k in ("v0", "v1", "v2", "v_dev0", "v_dev1")}
        v0, v1, v2 = (np.asarray(X[:, iv[k]]) for k in ("v0", "v1", "v2"))
        u0, u1 = v0 - np.asarray(X[:, iv["v_dev0"]]), v1 - np.asarray(X[:, iv["v_dev1"]])
        with np.errstate(invalid="ignore"):
            drop = (v2 - v0 >= 8.0) | ((v0 <= 0.8 * u0) & (v1 > 0.8 * u1))
        D = np.where(PR >= 0, drop[np.maximum(PR, 0)], False)
        has = D.any(1)
        first = np.argmax(D, 1)
        w = np.arange(PR.shape[1])[None]
        onp = has[:, None] & (w >= first[:, None]) & (w <= first[:, None] + 2) & (PR >= 0)
        y = np.zeros(n, bool)
        y[PR[onp]] = True
        if variant == "on":                         # pairs without a drop keep the plain label
            keep_plain = ~has[:, None] & (PR >= 0)
            rows = PR[keep_plain]
            y[rows[pos[rows]]] = True
        info = {"pairs": int(len(has)), "pairs_with_drop": int(has.sum()), "positive_rows": int(y.sum())}
        return y.astype(np.float32), y | neg, info
    if variant in ("mil", "cormil"):
        # out-of-fold scores of the plain model, folds = alternate weeks
        fold = (meta["t"] // WEEK) % 2
        use = pos | neg
        z = np.zeros(n, np.float32)
        ncol = NBASE if variant == "mil" else len(NAMES)
        for f in (0, 1):
            tr = use & (fold != f)
            d = lgb.Dataset(np.ascontiguousarray(X[tr][:, :ncol]), label=pos[tr].astype(np.float32))
            m = lgb.train(PARAMS, d, 150)
            te = np.nonzero(fold == f)[0]
            z[te] = m.predict(np.ascontiguousarray(X[te][:, :ncol]), raw_score=True)
        nE = int(pe.max()) + 1
        flat_r = PR.ravel()
        flat_e = np.repeat(pe, PR.shape[1])
        ok = flat_r >= 0
        fr, fe = flat_r[ok], flat_e[ok]
        o = np.lexsort((-z[fr], fe))
        fr, fe = fr[o], fe[o]
        start = np.r_[True, fe[1:] != fe[:-1]]
        rank = np.arange(len(fe)) - np.maximum.accumulate(np.where(start, np.arange(len(fe)), 0))
        y = np.zeros(n, bool)
        y[fr[rank < 2]] = True
        return y.astype(np.float32), y | neg, {"bags": int(len(np.unique(fe))), "positive_rows": int(y.sum())}
    raise ValueError(variant)


def fit_nor(X, meta, c, lgb, ncol):
    """Noisy-or bags in the boosting loss. A row in several bags is given to the first one."""
    PR, pe, _ = bags(meta, c)
    n = len(meta["pos"])
    bid = np.full(n, -1, np.int64)
    flat_r, flat_e = PR.ravel(), np.repeat(pe, PR.shape[1])
    ok = flat_r >= 0
    bid[flat_r[ok][::-1]] = flat_e[ok][::-1]
    neg = ~meta["bag"] & ~meta["pos"]
    use = np.nonzero((bid >= 0) | neg)[0]
    b = bid[use]
    u, binv = np.unique(b[b >= 0], return_inverse=True)
    isb = b >= 0
    nB = len(u)

    def obj(z, d):
        p = 1.0 / (1.0 + np.exp(-z))
        g, h = p.copy(), p * (1 - p)                      # negatives: plain logistic with label 0
        pb = np.clip(p[isb], 1e-7, 1 - 1e-7)
        logq = np.bincount(binv, np.log1p(-pb), minlength=nB)
        P = np.clip(1.0 - np.exp(logq), 1e-6, 1.0)        # probability that the bag fires
        r = ((1.0 - P) / P)[binv]
        ga = pb * r                                       # in [0, 1 - p]
        g[isb] = -ga
        # exact second derivative p r (2p - 1 + p r) can be negative; floor it with the logistic form
        h[isb] = np.maximum(np.maximum(ga * (2 * pb - 1 + ga), ga * (1 - ga)), 1e-6)
        return g, h

    base = float(np.log(max(nB, 1) / max(neg.sum(), 1)))
    d = lgb.Dataset(np.ascontiguousarray(X[use][:, :ncol]), label=isb.astype(np.float32),
                    init_score=np.full(len(use), base, np.float32), feature_name=NAMES[:ncol])
    params = dict(PARAMS, objective=obj)
    m = lgb.train(params, d, ROUNDS)
    return m, {"bags": int(nB), "rows_in_bags": int(isb.sum()), "init_score": base}


def fit(variants):
    import lightgbm as lgb
    X = np.load(os.path.join(WORK, "X_next.npy"), mmap_mode="r")
    meta = dict(np.load(os.path.join(WORK, "meta_next.npz")))
    c = context("train")
    info = {}
    for name in variants:
        t0 = time.time()
        v = name[2:]
        ncol = len(NAMES) if v.startswith("cor") else NBASE
        if v.endswith("nor"):
            m, inf = fit_nor(X, meta, c, lgb, ncol)
        else:
            y, use, inf = labels(v, X, meta, c, lgb)
            d = lgb.Dataset(np.ascontiguousarray(X[use][:, :ncol]), label=y[use], feature_name=NAMES[:ncol])
            m = lgb.train(PARAMS, d, ROUNDS)
            inf = dict(inf or {}, rows=int(use.sum()), positive=int(y[use].sum()))
        m.save_model(os.path.join(WORK, f"model_{name}.txt"))
        imp = sorted(zip(m.feature_importance("gain"), NAMES[:ncol]), reverse=True)[:15]
        info[name] = dict(inf, what=VARIANTS[name], features=ncol, seconds=round(time.time() - t0),
                          top_gain=[k for _, k in imp])
        print(name, info[name], flush=True)
        write_json(os.path.join(WORK, f"next_info_{name}.json"), info[name])


def cut():
    """GB score above which a step is a candidate for the second-stage variants: top 10% of November steps."""
    from evalx import load_score
    x = np.asarray(load_score("GB", "val")[::6]).ravel()
    x = x[np.isfinite(x)].astype(np.float32)
    c = float(np.quantile(x, 0.90))
    write_json(os.path.join(WORK, "cnn_cut.json"), {"gb_cut": c, "top_share": 0.10})
    print(c)


if __name__ == "__main__":
    if sys.argv[1] == "sample":
        sample()
    elif sys.argv[1] == "cut":
        cut()
    elif sys.argv[1] == "fit":
        fit(sys.argv[2].split(","))
