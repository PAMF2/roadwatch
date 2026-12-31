"""Scores of the research boosters (XT = 203 days large, XT40 = 40-day bar) on the 2026 arrays of
../2026-crash-reports, days 21..43 (22 Nov .. 14 Dec), with the product's roadwatch/features_xt.py.
Writes sc_XT.npy / sc_XT40.npy as float32 memmaps [23 * 288, 10081] (row 0 = day 21, step 0).

  python score_xt.py [first_day last_day_exclusive]
"""
import os
import sys
import time

os.environ.setdefault("OMP_NUM_THREADS", "3")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(HERE, "pylib"))
sys.path.insert(0, "../..")
sys.path.insert(0, "../2026-crash-reports")
import numpy as np
import xgboost as xgb

import c26
from roadwatch import features_xt as fx

D0, D1 = 21, 44
DAY = 288
S = c26.stations()
N = len(S)
PROD = "../autoresearch-loop/product"
MODELS = {"XT": "final_e51_days203_big_0.json", "XT40": "final_e01_bar_0.json"}


def neighbours():
    nb = fx.chain(S.fwy.values, S["dir"].values, S.abs_pm.values, S.good.values == 1)
    pm = S.abs_pm.values
    du = np.where(nb["up1"] >= 0, np.abs(pm[np.maximum(nb["up1"], 0)] - pm), np.nan)
    dd = np.where(nb["dn1"] >= 0, np.abs(pm[np.maximum(nb["dn1"], 0)] - pm), np.nan)
    return nb, du, dd


def raw(lo, hi):
    """measured speed, occ, flow (float32, NaN = not measuring) and obs for global steps lo..hi-1 (lo may be < 0)."""
    a = max(lo, 0)
    obs = np.zeros((hi - lo, N), np.uint8)
    obs[a - lo:] = c26.rd("obs", a, hi, np.uint8, N)
    out = []
    for k in ("speed", "occ", "flow"):
        x = np.full((hi - lo, N), np.nan, np.float32)
        x[a - lo:] = c26.rd(k, a, hi, np.float16, N)
        out.append(x)
    return fx.measured(*out, obs), obs


_prof = {}


def usual(day):
    """(PV, PO, PQ) [288, N] of a day by the research rule, from the earlier weeks inside the arrays."""
    if day not in _prof:
        weeks = []
        for k in range(1, fx.PROF_WEEKS + 1):
            a = (day - 7 * k) * DAY
            if a < 0:
                break
            (v, o, q), _ = raw(a - 1, a + DAY + 1)
            weeks.append((v, o, q))
        if len(weeks) < fx.PROF_MIN:
            _prof[day] = tuple(np.full((DAY, N), np.nan, np.float32) for _ in range(3))
        else:
            _prof[day] = tuple(fx.usual_from_weeks([w[i] for w in weeks]) for i in range(3))
        for d in [d for d in _prof if d < day - 1]:
            del _prof[d]
    return _prof[day]


def day_inputs(day):
    """V, O, Q, P for steps day*288-44 .. (day+1)*288-1 and the scorable mask [288, N]."""
    H = 44
    (V, O, Q), obs = raw(day * DAY - H, (day + 1) * DAY)
    up, uc = usual(day - 1), usual(day)
    P = [np.concatenate([up[i][DAY - H:], uc[i]], 0) for i in range(3)]
    return V, O, Q, P, fx.scorable(obs)[H:], H


def main():
    d0, d1 = (int(sys.argv[1]), int(sys.argv[2])) if len(sys.argv) > 2 else (D0, D1)
    nb, du, dd = neighbours()
    boosters = {}
    for m, f in MODELS.items():
        b = xgb.Booster()
        b.load_model(os.path.join(PROD, f))
        b.set_param({"nthread": 3})
        boosters[m] = b
    out = {}
    for m in MODELS:
        p = os.path.join(HERE, f"sc_{m}.npy")
        if os.path.exists(p):
            out[m] = np.lib.format.open_memmap(p, "r+")
        else:
            out[m] = np.lib.format.open_memmap(p, "w+", np.float32, ((D1 - D0) * DAY, N))
            out[m][:] = np.nan
    done_p = os.path.join(HERE, "sc_XT_done.npy")
    done = np.load(done_p) if os.path.exists(done_p) else np.zeros(D1 - D0, bool)
    for day in range(d0, d1):
        if done[day - D0]:
            continue
        t0 = time.time()
        V, O, Q, P, ok, H = day_inputs(day)
        z = {m: np.full((DAY, N), np.nan, np.float32) for m in MODELS}
        n = 0
        for a in range(0, DAY, fx.CHUNK_STEPS):
            b = min(a + fx.CHUNK_STEPS, DAY)
            tt, jj = np.nonzero(ok[a:b])
            if not len(tt):
                continue
            lo, hi = H + a - (fx.HIST - 1), H + b
            g = np.arange(day * DAY + a, day * DAY + b)
            X = fx.build(V[lo:hi], O[lo:hi], Q[lo:hi], [p[lo:hi] for p in P], nb, du, dd,
                         g % DAY, ((g // DAY) + 6) % 7, (tt, jj))         # day 0 = 1 Nov 2026, a Sunday
            for m, bst in boosters.items():
                z[m][a + tt, jj] = bst.inplace_predict(X, predict_type="margin")
            n += len(tt)
        for m in MODELS:
            out[m][(day - D0) * DAY:(day - D0 + 1) * DAY] = z[m]
            out[m].flush()
        done[day - D0] = True
        np.save(done_p, done)
        print("day", day, "rows", n, "with usual value", round(float(np.isfinite(P[0][H:][ok]).mean()), 3),
              round(time.time() - t0), "s", flush=True)


if __name__ == "__main__":
    main()
