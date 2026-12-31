"""Option (b): the product's own model type refitted with more November days and / or more capacity (plan.md).

  python refit.py cache            inputs of 22-30 Nov (positives + 4% of the negatives), nine districts
  python refit.py fit NAME         NAME in REFIT, REFIT_DAYS, BIG21 -> model_NAME.pkl (same layout as the product's)
  python refit.py score            days 29..43 (29 = lead-in only), every fitted model -> sc_NAME.npy

Reads ../2026-crash-reports (arrays, labels, the 1-21 Nov input caches); writes only here. Never reads a December
label."""
import os
import pickle
import sys
import time

for _k in ("OMP_NUM_THREADS", "NUMBA_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_k, "3")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, "../2026-crash-reports")
import numpy as np

from c26 import WORK, DISTRICTS, DAY, stations
from f26 import load_block, ext_of, build, labels, HIST

NEG_FRAC, MAX_NEG, SEED = 0.04, 600_000, 0
SPECS = {"REFIT": dict(days=30, iters=600, lr=0.05, leaves=63),
         "REFIT_DAYS": dict(days=30, iters=200, lr=0.1, leaves=31),
         "BIG21": dict(days=21, iters=600, lr=0.05, leaves=63)}
S = stations()
N = len(S)


def cache():
    i0, i1 = 21 * DAY, 30 * DAY
    for dist in DISTRICTS:
        p = os.path.join(HERE, f"train_ext_d{dist:02d}.npz")
        if os.path.exists(p):
            continue
        t0 = time.time()
        own = np.nonzero(S.district.values == dist)[0]
        ext = ext_of(own, S)
        cols = np.zeros(N, bool)
        cols[own] = True
        Y = labels(i0, i1, cols)
        rng = np.random.default_rng(2000 + dist)
        Xs, ys = [], []
        for w0 in range(i0, i1, 3 * DAY):
            w1 = min(w0 + 3 * DAY, i1)
            B, loc = load_block(w0 - HIST, w1, ext, S)
            sc = B.scorable[HIST:][:, loc[own]]
            y = Y[w0 - i0:w1 - i0][:, own]
            pick = sc & ((y == 1) | ((y == 0) & (rng.random(y.shape) < NEG_FRAC)))
            tt, jj = np.nonzero(pick)
            X, names = build(B, tt + HIST, loc[own][jj])
            Xs.append(X); ys.append(y[tt, jj])
            del B
        np.savez(p + ".tmp.npz", X=np.concatenate(Xs), y=np.concatenate(ys), names=np.array(names))
        os.replace(p + ".tmp.npz", p)
        print("cache district", dist, "rows", sum(len(a) for a in ys), "positive", int(sum(a.sum() for a in ys)),
              round(time.time() - t0), "s", flush=True)


def load_train(days):
    """The rows the product model was fitted on (05_fit.load_train with groups ABCEF: every positive step and
    the same random 600,000 negatives of 1-21 Nov), plus, for 30 days, the rows of 22-30 Nov with the same
    share of their negatives."""
    parts = [(os.path.join(WORK, f"train_d{d:02d}.npz"), 7000 + d) for d in DISTRICTS]
    ys = [np.load(p)["y"] for p, _ in parts]
    frac = min(1.0, MAX_NEG / max(sum(int((y == 0).sum()) for y in ys), 1))
    if days == 30:
        parts += [(os.path.join(HERE, f"train_ext_d{d:02d}.npz"), 8000 + d) for d in DISTRICTS]
        ys += [np.load(p)["y"] for p, _ in parts[len(DISTRICTS):]]
    sel = [(y == 1) | (np.random.default_rng(seed).random(len(y)) < frac) for y, (_, seed) in zip(ys, parts)]
    names = [str(n) for n in np.load(parts[0][0])["names"]]
    keep_c = np.array([n[0] in "ABCEF" for n in names])
    cb = np.nonzero(keep_c)[0]
    n = sum(int(s.sum()) for s in sel)
    X = np.empty((n, len(cb)), np.float64)
    yy = np.empty(n, np.int8)
    a = 0
    for (p, _), y, s in zip(parts, ys, sel):
        Xd = np.load(p)["X"]
        rows = np.nonzero(s)[0]
        for c0 in range(0, len(rows), 100_000):
            X[a + c0:a + min(c0 + 100_000, len(rows))] = Xd[rows[c0:c0 + 100_000]][:, cb]
        yy[a:a + len(rows)] = y[s]
        a += len(rows)
        del Xd
    return X, yy, [n for n in names if n[0] in "ABCEF"], names


def fit(name):
    from sklearn.ensemble import HistGradientBoostingClassifier
    spec = SPECS[name]
    t0 = time.time()
    X, y, used, names = load_train(spec["days"])
    print(name, "rows", len(y), "positive", int(y.sum()), "inputs", len(used), flush=True)
    gb = HistGradientBoostingClassifier(learning_rate=spec["lr"], max_iter=spec["iters"], max_leaf_nodes=spec["leaves"],
                                        min_samples_leaf=200, l2_regularization=1.0, early_stopping=False,
                                        random_state=SEED)
    gb.fit(X, y)
    mp = os.path.join(HERE, f"model_{name}.pkl")
    with open(mp + ".tmp", "wb") as f:
        pickle.dump({"model": gb, "inputs": used, "all_inputs": names, "districts": list(DISTRICTS), "spec": spec,
                     "rows": int(len(y)), "positives": int(y.sum())}, f)
    os.replace(mp + ".tmp", mp)
    print(name, "fitted", round(time.time() - t0), "s", flush=True)


def score():
    from fastpred import Fast
    D0, D1 = 29, 44
    models = {}
    for name in SPECS:
        mp = os.path.join(HERE, f"model_{name}.pkl")
        if os.path.exists(mp) and not os.path.exists(os.path.join(HERE, f"sc_{name}.npy")):
            M = pickle.load(open(mp, "rb"))
            used = set(M["inputs"])
            models[name] = (Fast(M["model"]), np.array([n in used for n in M["all_inputs"]]),
                            np.full(((D1 - D0) * DAY, N), np.nan, np.float32))
    if not models:
        return
    print("scoring", list(models), flush=True)
    for dist in DISTRICTS:
        t0 = time.time()
        own = np.nonzero(S.district.values == dist)[0]
        ext = ext_of(own, S)
        for d in range(D0, D1):
            B, loc = load_block(d * DAY - HIST, (d + 1) * DAY, ext, S)
            tt, jj = np.nonzero(B.scorable[HIST:][:, loc[own]])
            if len(tt):
                X, nm = build(B, tt + HIST, loc[own][jj])
                for fast, keep_c, out in models.values():
                    out[(d - D0) * DAY + tt, own[jj]] = fast.decision_function(X[:, keep_c])
            del B
        print("scored district", dist, round(time.time() - t0), "s", flush=True)
    for name, (_, _, out) in models.items():
        np.save(os.path.join(HERE, f"sc_{name}.npy"), out)


if __name__ == "__main__":
    if sys.argv[1] == "cache":
        cache()
    elif sys.argv[1] == "fit":
        for n in sys.argv[2:]:
            fit(n)
    elif sys.argv[1] == "score":
        score()
