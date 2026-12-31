"""First-stage scores where DetectorXT has none usable.

  python 02_stage1_scores.py fold               two boosters (odd / even weeks) on DetectorXT's own training rows
  python 02_stage1_scores.py score train p n    cross-fit scores of the train span (part p of n) -> score_train_raw.f16
  python 02_stage1_scores.py map                put them on the scale of the frozen booster -> score_train.f16
  python 02_stage1_scores.py score aug p n      frozen booster on August (the sealed month; nothing is printed
                                                from the scores) -> score_aug.f16
xtc.py is a verbatim copy of DetectorXT's common.py (its feature code)."""
import os
import sys
import time

import numpy as np

from pc import WORK, XTW, DAY, WEEK, N, SPANS, World, score_mm, sensors, write_json
import xtc

NEG_RATE = 0.011
PARAMS = dict(objective="binary", learning_rate=0.08, num_leaves=63, min_data_in_leaf=200, lambda_l2=1.0,
              feature_fraction=0.8, max_bin=255, num_threads=4, verbose=-1, seed=1)
ROUNDS = 300
THREADS = int(os.environ.get("P_THREADS", "2"))


def fold():
    """Replays the sampling of DetectorXT's 03_train.py to recover the step of each training row."""
    import lightgbm as lgb
    _, g0, g1 = SPANS["train"]
    rep = np.load(XTW + "/ctx_train_rep.npy", mmap_mode="r")
    busy = np.load(XTW + "/ctx_train_busy.npy", mmap_mode="r")
    pos = np.load(XTW + "/ctx_train_pos.npy", mmap_mode="r")
    rng = np.random.default_rng(3)
    gs, ys = [], []
    for a in range(0, g1 - g0, 48):
        b = min(a + 48, g1 - g0)
        r, bz, p = np.asarray(rep[a:b]), np.asarray(busy[a:b]), np.asarray(pos[a:b])
        keep = r & (p | (~bz & (rng.random(r.shape) < NEG_RATE)))
        ti, si = np.nonzero(keep)
        gs.append(g0 + a + ti)
        ys.append(p[ti, si])
    g, y = np.concatenate(gs), np.concatenate(ys)
    y0 = np.load(XTW + "/y_train.npy")
    assert len(y) == len(y0) and (y == y0).all(), "replay does not match DetectorXT's rows"
    X = np.load(XTW + "/X_train.npy", mmap_mode="r")
    names = xtc.feature_names(True)
    assert X.shape == (len(y), len(names))
    f = (g // WEEK) % 2
    info = {}
    for k in (0, 1):
        m = f == k
        t0 = time.time()
        d = lgb.Dataset(np.ascontiguousarray(X[m]), label=y[m].astype(np.float32), feature_name=names)
        bst = lgb.train(PARAMS, d, ROUNDS)
        bst.save_model(os.path.join(WORK, f"model_cf{k}.txt"))
        info[k] = {"rows": int(m.sum()), "positive": int(y[m].sum()), "seconds": round(time.time() - t0)}
        print("fold", k, info[k], flush=True)
    write_json(os.path.join(WORK, "fold_info.json"), info)


def score(span, part, parts):
    import lightgbm as lgb
    wn, g0, g1 = SPANS[span]
    w = World(wn)
    T = g1 - g0
    s = sensors()
    nb = {k: s[k].values for k in ("up1", "dn1", "up2", "dn2")}
    if span == "train":
        gb = [lgb.Booster(model_file=os.path.join(WORK, f"model_cf{k}.txt")) for k in (0, 1)]
        path = os.path.join(WORK, "score_train_raw.f16")
    else:
        assert span in ("aug", "jul")
        gb = [lgb.Booster(model_file=XTW + "/model_GB.txt")] * 2
        path = os.path.join(WORK, f"score_{span}.f16")
    out = np.memmap(path, np.float16, "r+", shape=(T, N))
    B = 36
    a0, a1 = T * part // parts, T * (part + 1) // parts
    a0 -= a0 % B
    a1 = T if part == parts - 1 else a1 - a1 % B
    prog = os.path.join(WORK, f"prog_{span}_{part}_{parts}.txt")
    start = max(a0, int(open(prog).read().strip() or a0)) if os.path.exists(prog) else a0
    dow0 = w.epoch.dayofweek
    t0 = time.time()
    for a in range(start, a1, B):
        b = min(a + B, a1)
        V, O, Q, PV, PO, PQ = (w.blk(k, g0 + a - xtc.HIST + 1, g0 + b) for k in ("V", "O", "Q", "PV", "PO", "PQ"))
        g = np.arange(g0 + a, g0 + b)
        tod, dow = g % DAY, (dow0 + g // DAY) % 7
        ti, si = np.nonzero(np.isfinite(V[xtc.HIST - 1:]))
        z = np.full((b - a, N), np.nan, np.float32)
        model = gb[1 - ((g0 + a) // WEEK) % 2]                 # the booster that did not see this week
        if len(ti):                                            # one dense feature pass per block
            X = xtc.features(V, O, Q, (PV, PO, PQ), nb, s.dist_up.values, s.dist_dn.values, tod, dow, (ti, si))
            z[ti, si] = model.predict(X, raw_score=True, num_threads=THREADS)
            del X
        out[a:b] = z
        out.flush()
        with open(prog, "w") as fh:
            fh.write(str(b))
        if (a - a0) % (B * 40) == 0:
            print(span, part, "step", a, "of", a1, round(time.time() - t0), "s", flush=True)
    print("done", span, part, round(time.time() - t0), "s", flush=True)


def create(span):
    _, g0, g1 = SPANS[span]
    path = os.path.join(WORK, "score_train_raw.f16" if span == "train" else f"score_{span}.f16")
    if not os.path.exists(path):
        A = np.memmap(path, np.float16, "w+", shape=(g1 - g0, N))
        A[:] = np.nan
        A.flush()


def apply_map(x, qa, qb):
    y = np.interp(x, qa, qb).astype(np.float32)
    y = np.where(x > qa[-1], x - qa[-1] + qb[-1], y)           # beyond the last quantile: shift only
    y = np.where(x < qa[0], x - qa[0] + qb[0], y)
    y[~np.isfinite(x)] = np.nan
    return y.astype(np.float32)


def qmap():
    """Monotone map of the cross-fit scores to the scale of the frozen booster: equal upper-tail shares on the
    train span (cross-fit) and on November (frozen). No label is used."""
    A = np.memmap(os.path.join(WORK, "score_train_raw.f16"), np.float16, "r", shape=(SPANS["train"][2] - SPANS["train"][1], N))
    B = score_mm("val")
    xa = np.asarray(A[::5], np.float32).ravel()
    xa = xa[np.isfinite(xa)]
    xb = np.asarray(B[::5], np.float32).ravel()
    xb = xb[np.isfinite(xb)]
    tail = np.r_[np.linspace(0.5, 0.06, 12), np.geomspace(0.05, 2e-6, 60)]
    qa, qb = np.quantile(xa, 1 - tail), np.quantile(xb, 1 - tail)
    qa, keep = np.unique(qa, return_index=True)
    qb = np.maximum.accumulate(qb[keep])
    np.savez(os.path.join(WORK, "qmap.npz"), qa=qa, qb=qb)
    out = np.memmap(os.path.join(WORK, "score_train.f16"), np.float16, "w+", shape=A.shape)
    for a in range(0, A.shape[0], DAY):
        out[a:a + DAY] = apply_map(np.asarray(A[a:a + DAY], np.float32), qa, qb)
    out.flush()
    sel = [0, 11, 20, 30, 40, 50, 60, 71]
    sel = [i for i in sel if i < len(qa)]
    info = {"scored_share_train": float(len(xa) / A[::5].size), "scored_share_val": float(len(xb) / B[::5].size),
            "tail_share": tail[keep][sel].tolist(), "crossfit_score": qa[sel].tolist(), "frozen_scale": qb[sel].tolist()}
    write_json(os.path.join(WORK, "qmap.json"), info)
    print(info)


if __name__ == "__main__":
    k = sys.argv[1]
    if k == "fold":
        fold()
    elif k == "map":
        qmap()
    elif k == "create":
        create(sys.argv[2])
    else:
        score(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]))
