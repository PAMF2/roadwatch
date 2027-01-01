"""Fit on FIT, choose on CHOOSE, freeze (plan section 5). No row of TEST is read into a model or a number here.

  python 06_fit.py            both sets, h = 10 first (grid), then h = 5 and 20 with the chosen settings

Writes models/<SET>_h<h>_<L|P|S>_<reg|clf>.pkl, work/choose_<SET>.json (the grid on CHOOSE), work/frozen.json."""
import os
import pickle
import time

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.metrics import average_precision_score

import meas
import tr

GRID = [(lv, ml) for lv in (15, 31) for ml in (50, 200)]
ITERS = (100, 200, 400, 800)
LR = 0.05
PRECISIONS = (0.9, 0.8)
MIN_FLAGGED = 20


def load(name, h, spans):
    T = pd.read_parquet(f"{tr.WORK}/tab_{name}_h{h}.parquet")
    return T[T.span.isin(spans)].reset_index(drop=True)


def target(T, h):
    return np.log1p(np.maximum(T[f"F{h}"].values.astype(np.float64), 0.0))


def make(kind, leaves, min_leaf, iters, cats):
    cls = HistGradientBoostingRegressor if kind == "reg" else HistGradientBoostingClassifier
    return cls(learning_rate=LR, max_iter=iters, max_leaf_nodes=leaves, min_samples_leaf=min_leaf, early_stopping=False,
               categorical_features=cats, random_state=0)


def score(model, X, kind):
    return model.predict(X) if kind == "reg" else model.predict_proba(X)[:, 1]


def top5(y, s):
    o = meas.order_of(s)
    k = int(np.floor(0.05 * len(y)))
    return float(y[o[:k]].sum() / y.sum())


def threshold(s, major, prec):
    """Lowest score with precision >= prec among the incidents at or above it, at least MIN_FLAGGED of them."""
    o = np.argsort(-s, kind="stable")
    p = np.cumsum(major[o]) / np.arange(1, len(o) + 1)
    ok = np.nonzero((p >= prec) & (np.arange(1, len(o) + 1) >= MIN_FLAGGED))[0]
    if len(ok) == 0:
        return None
    k = ok[-1]
    return {"threshold": float(s[o[k]]), "flagged_on_choose": int(k + 1), "precision_on_choose": float(p[k]),
            "recall_on_choose": float(major[o[:k + 1]].sum() / major.sum())}


def grid(name, feats, cats_all):
    """h = 10: every grid cell, staged on CHOOSE. Returns the chosen settings per input set and target."""
    h = 10
    T = load(name, h, ("FIT", "CHOOSE"))
    fit, cho = (T.span == "FIT").values, (T.span == "CHOOSE").values
    yF, yC = target(T[fit], h), T.F10.values[cho].astype(np.float64)
    mF, mC = T.major.values[fit], T.major.values[cho]
    rows, chosen = [], {}
    for X in ("L", "P", "S"):
        cols = feats[X]
        cats = [c for c in cats_all if c in cols]
        XF, XC = T.loc[fit, cols], T.loc[cho, cols]
        for kind in ("reg", "clf"):
            best = None
            for leaves, ml in GRID:
                t0 = time.time()
                m = make(kind, leaves, ml, max(ITERS), cats).fit(XF, yF if kind == "reg" else mF)
                st = m.staged_predict(XC) if kind == "reg" else m.staged_predict_proba(XC)
                for it, s in enumerate(st, 1):
                    if it not in ITERS:
                        continue
                    s = s if kind == "reg" else s[:, 1]
                    v = top5(yC, s) if kind == "reg" else float(average_precision_score(mC, s))
                    rows.append({"inputs": X, "target": kind, "leaves": leaves, "min_leaf": ml, "trees": it, "value": v})
                    key = (round(v, 4), -it, -leaves, ml)
                    if best is None or key > best[0]:
                        best = (key, {"leaves": leaves, "min_leaf": ml, "trees": it, "value_on_choose": v})
                print(name, X, kind, leaves, ml, round(time.time() - t0), "s", flush=True)
            chosen[f"{X}_{kind}"] = best[1]
    qs = {m: top5(yC, T.loc[cho, f"Q{m}"].values) for m in (1, 2, 3, 6)}
    chosen["Q_m"] = int(max(qs, key=lambda m: (round(qs[m], 4), -m)))
    tr.write_json(f"{tr.WORK}/choose_{name}.json", {"grid": rows, "persistence_top5_on_choose": qs, "chosen": chosen})
    return chosen


def final(name, h, feats, cats_all, chosen):
    """Models of one decision time, fitted on FIT with the chosen settings; thresholds from CHOOSE."""
    T = load(name, h, ("FIT", "CHOOSE"))
    fit, cho = (T.span == "FIT").values, (T.span == "CHOOSE").values
    yC = T[f"F{h}"].values[cho].astype(np.float64)
    out = {"n_fit": int(fit.sum()), "n_choose": int(cho.sum()), "major_share_fit": float(T.major.values[fit].mean()),
           "major_share_choose": float(T.major.values[cho].mean()), "thresholds": {}, "choose": {}}
    W, nb = meas.weights(T.day.values[cho])
    sc = {}
    for X in ("L", "P", "S"):
        cols = feats[X]
        cats = [c for c in cats_all if c in cols]
        for kind in ("reg", "clf"):
            c = chosen[f"{X}_{kind}"]
            m = make(kind, c["leaves"], c["min_leaf"], c["trees"], cats).fit(T.loc[fit, cols], target(T[fit], h) if kind == "reg" else T.major.values[fit])
            with open(f"{tr.MODELS}/{name}_h{h}_{X}_{kind}.pkl", "wb") as f:
                pickle.dump({"model": m, "columns": cols, "categorical": cats}, f)
            s = score(m, T.loc[cho, cols], kind)
            if kind == "reg":
                sc[X] = s
            else:
                out["thresholds"][X] = {str(p): threshold(s, T.major.values[cho], p) for p in PRECISIONS}
                out["choose"][f"{X}_average_precision"] = float(average_precision_score(T.major.values[cho], s))
    sc["Q"] = T.loc[cho, f"Q{chosen['Q_m']}"].values
    sc["hindsight"] = yC
    for k, s in sc.items():
        top, need = meas.curve_stats(yC, meas.order_of(s), W, nb)
        out["choose"][k] = {"top": {f"{int(100 * f)}%": meas.triple(top[:, i]) for i, f in enumerate(meas.FRACS)},
                            "per_day_for": {f"{int(100 * c)}%": meas.triple(need[:, i]) for i, c in enumerate(meas.COVER)}}
    return out


def main():
    fp = f"{tr.WORK}/frozen.json"
    assert not os.path.exists(fp), "frozen.json exists: the choice is made; delete nothing, rerun nothing"
    frozen = {"learning_rate": LR, "grid": {"leaves_min_leaf": GRID, "trees": ITERS}, "sets": {}}
    for name in ("COL", "ALL"):
        F = tr.read_json(f"{tr.WORK}/features_{name}.json")
        feats, cats = F["inputs"], F["categorical"]
        chosen = grid(name, feats, cats)
        frozen["sets"][name] = {"chosen": chosen, "major_cut_vehicle_hours": F["major_cut_vehicle_hours"], "h": {}}
        for h in (10, 5, 20):
            frozen["sets"][name]["h"][str(h)] = final(name, h, feats, cats, chosen)
            print(name, "h", h, "fitted", flush=True)
    frozen["frozen_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    tr.write_json(fp, frozen)
    print("frozen", frozen["frozen_at"])


if __name__ == "__main__":
    main()
