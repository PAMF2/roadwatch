"""Fit the base booster recipe (the base's `noD`: groups A B C E F) with and without the new input groups, score
22-30 Nov, set thresholds on validation with the base's Ev, paired difference to the base refit.
Never reads December.      python 20_fit.py BASE Q H S R ALLX        (results appended to runs.json)
A variant name is a string of group letters of arx.py; BASE = none; ALLX = QHSR; "name=prefix1,prefix2" selects
inputs by name prefix (e.g. R2=R_lr)."""
import json, os, sys, time
for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMBA_NUM_THREADS"):
    os.environ.setdefault(k, "2")
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, "../2026-crash-reports")
import numpy as np
from c26 import WORK, LEAD, TARGETS, stations, span_idx
from ev26 import Ev
from fastpred import Fast, check

DISTS = [4, 7, 12]
BASE_GROUPS = "ABCEF"
SEED = 0
RUNS = os.path.join(HERE, "runs.json")
XN = json.load(open(os.path.join(HERE, "feat_names.json")))


def pick(variant):
    if variant == "BASE":
        return np.zeros(len(XN), bool)
    if "=" in variant:
        pre = variant.split("=")[1].split(",")
        return np.array([any(n.startswith(p) for p in pre) for n in XN])
    letters = "QHSR" if variant == "ALLX" else variant
    return np.array([n[0] in letters for n in XN])


def load_train(sel):
    """Train matrix as a file-backed float64 array (scikit-learn wants float64; the machine has no commit to spare)."""
    from lean import scratch
    parts, n = [], 0
    for d in DISTS:
        z = np.load(os.path.join(WORK, f"train_d{d:02d}.npz"))
        y = z["y"]
        parts.append((d, y != 2, y))
        n += int((y != 2).sum())
        names = [str(v) for v in z["names"]]
    kc = np.array([v[0] in BASE_GROUPS for v in names])
    X = scratch("X", (n, int(kc.sum()) + int(sel.sum())), np.float64, None)
    yy = np.empty(n, np.int8)
    a = 0
    for d, keep, y in parts:
        z = np.load(os.path.join(WORK, f"train_d{d:02d}.npz"))
        Xd = z["X"]
        m = int(keep.sum())
        X[a:a + m, :int(kc.sum())] = Xd[keep][:, kc]
        del Xd
        if sel.any():
            X[a:a + m, int(kc.sum()):] = np.load(os.path.join(HERE, f"feat_train_d{d:02d}.npy"))[keep][:, sel]
        yy[a:a + m] = y[keep]
        a += m
    return X, yy, kc


def score_val(gb, kc, sel):
    fast = Fast(gb)
    i0, i1 = span_idx("val")
    Sc = np.full((LEAD + i1 - i0, len(stations())), np.nan, np.float32)
    for d in DISTS:
        r = np.load(os.path.join(WORK, f"valrows_d{d:02d}.npz"))
        ti, si, nf = r["ti"], r["si"], int(r["n_inputs"])
        xf = np.load(os.path.join(HERE, f"feat_val_d{d:02d}.npy"), mmap_mode="r") if sel.any() else None
        with open(os.path.join(WORK, f"valX_d{d:02d}.f16"), "rb") as f:
            for a in range(0, len(ti), 40_000):
                x = np.fromfile(f, dtype=np.float16, count=40_000 * nf).reshape(-1, nf)[:, kc].astype(np.float32)
                if xf is not None:
                    x = np.concatenate([x, np.asarray(xf[a:a + 40_000])[:, sel].astype(np.float32)], 1)
                if a == 0 and d == DISTS[0]:
                    assert check(gb, x) < 1e-6
                Sc[ti[a:a + 40_000] - (i0 - LEAD), si[a:a + 40_000]] = fast.decision_function(x)
    return Sc


def evaluate(ev, Sc):
    """Thresholds by the base's rule; per level: operating point and the per-collision detection vector."""
    cv = ev.curve(Sc)
    ch = Ev.choose(cv)
    out, det = {}, {}
    for lv, c in ch.items():
        if c is None:
            continue
        k = c["k"]
        r = ev.evaluate(Sc, c["th"], k, detail=True)
        m, _, _, ci = ev.boot(r["det"].astype(float))
        out[lv] = {"th": c["th"], "k": k, "share": r["share"], "ci": [float(ci[0]), float(ci[1])], "fa_rate": r["fa_rate"],
                   "alarms": r["alarms"], "detecting_alarms": r["detecting_alarms"],
                   "median_delay": r["median_delay"]}
        det[lv] = r["det"]
    return out, det


def paired(ev, det, det_base):
    out = {}
    for lv in det:
        if lv in det_base:
            m, cd, cs, cw = ev.boot(det[lv].astype(float) - det_base[lv].astype(float))
            out[lv] = {"diff": float(m), "ci": [float(cw[0]), float(cw[1])]}
    return out


def save(name, entry):
    J = json.load(open(RUNS)) if os.path.exists(RUNS) else {}
    J[name] = entry
    with open(RUNS, "w", encoding="utf-8", newline="\n") as f:
        json.dump(J, f, indent=1)


if __name__ == "__main__":
    from sklearn.ensemble import HistGradientBoostingClassifier
    ev = Ev("val", DISTS)
    print("collisions in range", ev.nC, flush=True)
    for variant in sys.argv[1:]:
        name = variant.split("=")[0]
        sel = pick(variant)
        t0 = time.time()
        from lean import retry
        X, y, kc = retry(lambda: load_train(sel))
        gb = HistGradientBoostingClassifier(learning_rate=0.1, max_iter=200, max_leaf_nodes=31, min_samples_leaf=200,
                                            l2_regularization=1.0, early_stopping=False, random_state=SEED)
        from lean import retry
        retry(lambda: gb.fit(X, y))
        t1 = time.time()
        n_rows, n_in = X.shape
        xp = X.filename
        del X
        try:
            os.remove(xp)
        except OSError:
            pass
        Sc = retry(lambda: score_val(gb, kc, sel))
        np.save(os.path.join(HERE, f"scv_{name}.npy"), Sc)
        t2 = time.time()
        res, det = retry(lambda: evaluate(ev, Sc))
        np.savez(os.path.join(HERE, f"det_{name}.npz"), **det)
        entry = {"utc": time.strftime("%Y-%m-%d %H:%M", time.gmtime()), "inputs": int(n_in), "added": [n for n, s in zip(XN, sel) if s],
                 "rows": int(n_rows), "positives": int(y.sum()), "fit_s": round(t1 - t0), "score_s": round(t2 - t1), "levels": res}
        if name != "BASE" and os.path.exists(os.path.join(HERE, "det_BASE.npz")):
            entry["minus_BASE"] = paired(ev, det, dict(np.load(os.path.join(HERE, "det_BASE.npz"))))
        save(name, entry)
        print(name, {lv: (round(100 * v["share"], 1), round(v["fa_rate"], 3), v["k"]) for lv, v in res.items()},
              {lv: (round(100 * v["diff"], 1), [round(100 * c, 1) for c in v["ci"]]) for lv, v in entry.get("minus_BASE", {}).items()},
              "fit", round(t1 - t0), "s", flush=True)
