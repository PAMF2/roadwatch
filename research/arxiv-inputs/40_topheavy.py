"""Candidate L: top-heavy training loss. Same rows and inputs as the base booster (groups A B C E F), LightGBM.
  LGB_LL   log loss, 200 trees (reference for the loss comparison: same learner)
  LGB_TPa  100 trees log loss, then 100 trees "soft top-push": L = sum over positives softplus(tau - s_p),
           tau = lam * log mean over negatives exp(s_n / lam)  (KL-regularised DRO over the negatives as in
           arXiv 2203.00176, with a linear inner surrogate so that the term factorises); lam = 1.0
           (the constant start score log-odds is given to all three; scores of the model lack it: a shift only)
  LGB_TPb  the same with lam = 0.5
Thresholds, measures and paired differences as in 20_fit.py. Never reads December.   python 40_topheavy.py"""
import json, os, sys, time
for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMBA_NUM_THREADS"):
    os.environ.setdefault(k, "2")
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "pkgs"))
sys.path.insert(0, "../2026-crash-reports")
sys.path.insert(0, HERE)
import importlib
import numpy as np
import lightgbm as lgb
from c26 import WORK, LEAD, stations, span_idx
from ev26 import Ev
fit20 = importlib.import_module("20_fit")
from lean import retry

DISTS = fit20.DISTS
PARAMS = dict(learning_rate=0.1, num_leaves=31, min_data_in_leaf=200, lambda_l2=1.0, max_bin=255, num_threads=2,
              verbose=-1, seed=0, deterministic=True, force_row_wise=True)


def top_push(lam):
    def obj(s, data):
        y = data.get_label()
        pos = y > 0.5
        sn = s[~pos] / lam
        m = sn.max()
        e = np.exp(sn - m)
        w = e / e.sum()                                   # weights of the negatives: concentrated on the top
        tau = lam * (m + np.log(e.mean()))
        sig = 1.0 / (1.0 + np.exp(-(tau - s[pos])))       # d softplus(tau - s_p) / d tau
        g = np.empty_like(s)
        g[pos] = -sig
        g[~pos] = sig.sum() * w
        h = np.abs(g) + 1e-6                              # majorising curvature: steps bounded by 1 per leaf
        return g, h
    return obj


def sigmoid_obj(s, data):
    y = data.get_label()
    p = 1.0 / (1.0 + np.exp(-s))
    return p - y, np.maximum(p * (1 - p), 1e-6)


def score_val(bst, kc):
    i0, i1 = span_idx("val")
    Sc = np.full((LEAD + i1 - i0, len(stations())), np.nan, np.float32)
    for d in DISTS:
        r = np.load(os.path.join(WORK, f"valrows_d{d:02d}.npz"))
        ti, si, nf = r["ti"], r["si"], int(r["n_inputs"])
        with open(os.path.join(WORK, f"valX_d{d:02d}.f16"), "rb") as f:
            for a in range(0, len(ti), 40_000):
                x = np.fromfile(f, dtype=np.float16, count=40_000 * nf).reshape(-1, nf)[:, kc].astype(np.float32)
                Sc[ti[a:a + 40_000] - (i0 - LEAD), si[a:a + 40_000]] = bst.predict(x, raw_score=True)
    return Sc


if __name__ == "__main__":
    ev = Ev("val", DISTS)
    X, y, kc = fit20.load_train(np.zeros(len(fit20.XN), bool))
    ds = lgb.Dataset(X, label=y.astype(np.float32), free_raw_data=True)
    retry(lambda: ds.construct())
    xp = X.filename
    del X
    base0 = float(np.log(y.mean() / (1 - y.mean())))
    # all three start from the same constant score and use the custom-objective path (no built-in objective), so
    # LGB_LL and LGB_TP* share the first 100 trees exactly
    ds.set_init_score(np.full(len(y), base0))
    t0 = time.time()
    def switching(second):
        """Log loss for the first 100 trees, then `second` (one call per tree)."""
        n = [0]

        def obj(sc, data):
            n[0] += 1
            return sigmoid_obj(sc, data) if n[0] <= 100 else second(sc, data)
        return obj

    models = {}
    for nm, second in (("LGB_LL", sigmoid_obj), ("LGB_TPa", top_push(1.0)), ("LGB_TPb", top_push(0.5))):
        models[nm] = retry(lambda: lgb.train({**PARAMS, "objective": switching(second)}, ds, num_boost_round=200))
    print("fits", round(time.time() - t0), "s", flush=True)
    det_ref = None
    for nm, bst in models.items():
        Sc = score_val(bst, kc)
        np.save(os.path.join(HERE, f"scv_{nm}.npy"), Sc)
        res, det = fit20.evaluate(ev, Sc)
        np.savez(os.path.join(HERE, f"det_{nm}.npz"), **det)
        entry = {"utc": time.strftime("%Y-%m-%d %H:%M", time.gmtime()), "inputs": int(kc.sum()), "rows": int(len(y)),
                 "positives": int(y.sum()), "trees": bst.num_trees(), "levels": res}
        if os.path.exists(os.path.join(HERE, "det_BASE.npz")):
            entry["minus_BASE"] = fit20.paired(ev, det, dict(np.load(os.path.join(HERE, "det_BASE.npz"))))
        if nm == "LGB_LL":
            det_ref = det
        else:
            entry["minus_LGB_LL"] = fit20.paired(ev, det, det_ref)
        fit20.save(nm, entry)
        print(nm, {lv: (round(100 * v["share"], 1), round(v["fa_rate"], 3)) for lv, v in res.items()},
              {k: {lv: (round(100 * v["diff"], 1), [round(100 * c, 1) for c in v["ci"]]) for lv, v in entry[k].items()} for k in entry if k.startswith("minus")}, flush=True)
    try:
        os.remove(xp)
    except OSError:
        pass
