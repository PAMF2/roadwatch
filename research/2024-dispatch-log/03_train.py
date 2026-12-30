"""Fit the gradient-boosting models on the train span (plan.md section 4).

  python 03_train.py sample      draw the training rows (all positives, a random sample of clear negatives)
  python 03_train.py fit         fit GB (with usual-value features) and GB-nf (without)
"""
import os
import pickle
import sys
import time

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "pylib"))
from common import WORK, SPANS, block, clock, feature_names, features, mm, sensors, write_json
from evalx import context

NEG_RATE = 0.011          # share of clear negative steps kept
POS_CAP = 250000
PARAMS = dict(objective="binary", learning_rate=0.08, num_leaves=63, min_data_in_leaf=200, lambda_l2=1.0,
              feature_fraction=0.8, max_bin=255, num_threads=4, verbose=-1, seed=1)
ROUNDS = 300


def sample(tag="train", label_file=None):
    g0, g1 = SPANS["train"]
    c = context("train", build=True)
    s = sensors()
    nb = {k: s[k].values for k in ("up1", "dn1", "up2", "dn2")}
    pos = np.load(label_file or os.path.join(WORK, "ctx_train_pos.npy"), mmap_mode="r")
    arrs = [mm(k) for k in ("V", "O", "Q", "PV", "PO", "PQ")]
    rng = np.random.default_rng(3)
    Xs, ys = [], []
    t0 = time.time()
    B = 48
    for a in range(0, g1 - g0, B):
        b = min(a + B, g1 - g0)
        rep, busy, p = np.asarray(c.rep[a:b]), np.asarray(c.busy[a:b]), np.asarray(pos[a:b])
        keep = rep & (p | (~busy & (rng.random(rep.shape) < NEG_RATE)))
        ti, si = np.nonzero(keep)
        if not len(ti):
            continue
        V, O, Q, PV, PO, PQ = block(g0 + a, g0 + b, arrs)
        tod, dow = clock(np.arange(g0 + a, g0 + b))
        Xs.append(features(V, O, Q, (PV, PO, PQ), nb, s.dist_up.values, s.dist_dn.values, tod, dow, (ti, si)))
        ys.append(p[ti, si])
    X, y = np.vstack(Xs), np.concatenate(ys)
    if y.sum() > POS_CAP:
        drop = rng.permutation(np.nonzero(y)[0])[POS_CAP:]
        m = np.ones(len(y), bool)
        m[drop] = False
        X, y = X[m], y[m]
    np.save(os.path.join(WORK, f"X_{tag}.npy"), X)
    np.save(os.path.join(WORK, f"y_{tag}.npy"), y)
    print("rows", len(y), "positive", int(y.sum()), "features", X.shape[1], "seconds", round(time.time() - t0))


def fit(tag="train", out=("GB", "GBnf")):
    import lightgbm as lgb
    X = np.load(os.path.join(WORK, f"X_{tag}.npy"), mmap_mode="r")
    y = np.load(os.path.join(WORK, f"y_{tag}.npy"))
    names = feature_names(True)
    n_nf = len(feature_names(False))
    assert X.shape[1] == len(names)
    info = {}
    for name, ncol in zip(out, (len(names), n_nf)):
        t0 = time.time()
        d = lgb.Dataset(np.ascontiguousarray(X[:, :ncol]), label=y.astype(np.float32), feature_name=names[:ncol],
                        free_raw_data=True)
        m = lgb.train(PARAMS, d, ROUNDS)
        m.save_model(os.path.join(WORK, f"model_{name}.txt"))
        imp = sorted(zip(m.feature_importance("gain"), names[:ncol]), reverse=True)[:25]
        info[name] = {"rows": int(len(y)), "positive": int(y.sum()), "features": ncol, "rounds": ROUNDS,
                      "params": PARAMS, "seconds": round(time.time() - t0),
                      "top_gain": [[n, float(g)] for g, n in imp]}
        print(name, "fitted in", info[name]["seconds"], "s; top:", [n for _, n in imp[:10]])
    write_json(os.path.join(WORK, f"train_info_{out[0]}.json"), info)


if __name__ == "__main__":
    if sys.argv[1] == "sample":
        sample()
    else:
        fit()
