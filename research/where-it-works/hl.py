"""Shared helpers: loading the extracted tables of both bases and the day bootstrap."""
import json
import os

import numpy as np
import pandas as pd
from scipy import stats

ROOT = "."
W = os.path.join(ROOT, "w")
SPAN = {"disc": "val", "conf": "test"}
NDAYS = {("A", "disc"): 9, ("A", "conf"): 14, ("B", "disc"): 30, ("B", "conf"): 31}
DAY0_A = {"disc": 21, "conf": 30}
# weekday (Mon = 0) of day 0 of each period
WD0 = {("A", "disc"): 6, ("A", "conf"): 1, ("B", "disc"): 4, ("B", "conf"): 6}
HOLI = {("A", "disc"): [4, 5], ("A", "conf"): [], ("B", "disc"): [10, 27, 28], ("B", "conf"): [23, 24, 25, 30]}
NB = 2000
STATES = ["sparse", "free", "dense flowing", "congested"]


def wj(path, obj):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else float(o))


def wt(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def coll(base, per):
    d = pd.read_csv(os.path.join(W, f"{base}_{SPAN[per]}_coll.csv"), low_memory=False)
    if base == "A":
        d["dayi"] = d.day - DAY0_A[per]
        d["trel"] = d.tc - DAY0_A[per] * 1440.0
    else:
        d = d[(d["col"] == 1) & (d.inr == 1)].reset_index(drop=True)
        d["dayi"] = d.day
        d = d.rename(columns={"sun": "daylight", "n_live": "n_sta"})
        for lev in ("day", "week", "month"):
            d["base_" + lev] = d["a2h_" + lev] / d["a2n_" + lev].where(d["a2n_" + lev] > 0)
    return d


def alarms(base, per, lev="week"):
    z = dict(np.load(os.path.join(W, f"{base}_{SPAN[per]}_alarms_{lev}.npz")))
    if base == "A":
        z["dayi"] = z["t"] // 288 - DAY0_A[per]
        z["trel"] = z["t"] - DAY0_A[per] * 288
        z["strict"] = z["detecting"]
    else:
        z["dayi"] = z["t"] // 288
        z["trel"] = z["t"]
    return z


def expo(base, per):
    return dict(np.load(os.path.join(W, f"{base}_{SPAN[per]}_expo.npz")))


def daily(dayi, D, *cols):
    """[D, k] sums by day of the given per-row arrays."""
    return np.stack([np.bincount(dayi, np.asarray(c, float), minlength=D)[:D] for c in cols], 1)


def boot(dl, f, seed=1, strata=None):
    """dl [D, k] per-day sums; f maps [m, k] sums to [m] estimates. Returns est, lo, hi, boots."""
    D = dl.shape[0]
    rng = np.random.default_rng(seed)
    if strata is None:
        idx = rng.integers(0, D, (NB, D))
    else:
        parts = []
        for g in np.unique(strata):
            m = np.nonzero(strata == g)[0]
            parts.append(m[rng.integers(0, len(m), (NB, len(m)))])
        idx = np.concatenate(parts, 1)
    with np.errstate(invalid="ignore", divide="ignore"):
        b = f(dl[idx].sum(1))
        est = float(f(dl.sum(0)[None])[0])
    b = b[np.isfinite(b)]
    if len(b) < 50:
        return est, np.nan, np.nan, b
    lo, hi = np.percentile(b, [2.5, 97.5])
    return est, float(lo), float(hi), b


def pval(est, b, df, null=0.0, log=False):
    if len(b) < 50 or not np.isfinite(est):
        return np.nan
    if log:
        b, est, null = np.log(b[b > 0]), np.log(est) if est > 0 else np.nan, np.log(null) if null else 0.0
    se = np.std(b, ddof=1)
    if not np.isfinite(est) or se <= 0:
        return np.nan
    return float(2 * stats.t.sf(abs(est - null) / se, df))


def share_row(name, dayi, D, y, sel, extra=None):
    sel = np.asarray(sel, bool)
    dl = daily(dayi[sel], D, np.asarray(y, float)[sel], np.ones(sel.sum()))
    est, lo, hi, _ = boot(dl, lambda s: s[:, 0] / s[:, 1])
    r = {"group": name, "n": int(sel.sum()), "share": est, "lo": lo, "hi": hi}
    if extra:
        r.update(extra)
    return r


def diff2(dayi, D, y, s1, s2, label, null=0.0):
    """Difference of shares between two groups of rows."""
    s1, s2 = np.asarray(s1, bool), np.asarray(s2, bool)
    y = np.asarray(y, float)
    dl = np.concatenate([daily(dayi[s1], D, y[s1], np.ones(s1.sum())), daily(dayi[s2], D, y[s2], np.ones(s2.sum()))], 1)
    est, lo, hi, b = boot(dl, lambda s: s[:, 0] / s[:, 1] - s[:, 2] / s[:, 3])
    return {"label": label, "est": est, "lo": lo, "hi": hi, "p": pval(est, b, D - 1, null), "unit": "pts",
            "n1": int(s1.sum()), "n2": int(s2.sum())}


def ratio(dl, label, D, strata=None):
    """dl [D, 4] = count1, exposure1, count0, exposure0."""
    est, lo, hi, b = boot(dl, lambda s: (s[:, 0] / s[:, 1]) / (s[:, 2] / s[:, 3]), strata=strata)
    t = dl.sum(0)
    return {"label": label, "est": est, "lo": lo, "hi": hi, "p": pval(est, b, D - 1, 1.0, log=True), "unit": "ratio",
            "rate1": float(t[0] / t[1]) if t[1] else np.nan, "rate0": float(t[2] / t[3]) if t[3] else np.nan,
            "n1": float(t[0]), "n0": float(t[2])}


def holm(ps):
    ps = np.asarray(ps, float)
    ok = np.isfinite(ps)
    out = np.full(len(ps), np.nan)
    idx = np.nonzero(ok)[0]
    order = idx[np.argsort(ps[idx])]
    m, run = len(order), 0.0
    for j, i in enumerate(order):
        run = max(run, (m - j) * ps[i])
        out[i] = min(run, 1.0)
    return out


def wet_lookup(base, per):
    """Function (lat, lon, relative step) -> wet (bool); and the [hours, cells] wet table with cell keys."""
    z = np.load(os.path.join(W, f"rain_{base}.npz"))
    R = z["rain"] >= 0.1
    wet = R.copy()
    wet[:, 1:] |= R[:, :-1]
    wet[:, 2:] |= R[:, :-2]
    off = {("A", "disc"): 0, ("A", "conf"): 9 * 24, ("B", "disc"): 0, ("B", "conf"): 30 * 24}[(base, per)]
    key = {(int(a), int(b)): i for i, (a, b) in enumerate(z["cell"])}

    def cell_of(lat, lon):
        return np.array([key.get((int(np.floor(a * 2)), int(np.floor(b * 2))), -1) if np.isfinite(a) and np.isfinite(b) else -1
                         for a, b in zip(lat, lon)])

    def f(cells, step):
        h = np.clip(np.asarray(step) // 12 + off, 0, wet.shape[1] - 1)
        return np.where(cells >= 0, wet[np.maximum(cells, 0), h], False)
    return cell_of, f, wet, off
