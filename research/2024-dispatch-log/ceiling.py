"""Ceiling (plan.md section 6.6): share of in-range collisions with a visible change at a near sensor in the
wide window, against the same places and clock on other weeks.

  python ceiling.py val | test      (test refuses before frozen.json exists) -> work/ceiling_<span>.json
"""
import os
import sys

import numpy as np

from common import ROOT, WORK, SPANS, WEEK, mm, write_json
from evalx import NB, ci, context


def main(span):
    if span == "test" and not os.path.exists(os.path.join(ROOT, "frozen.json")):
        raise SystemExit("sealed")
    c = context(span, build=True)
    g0, g1 = SPANS[span]
    T = c.T
    sl = slice(g0, g1)
    V, PV = np.asarray(mm("V")[sl], np.float32), np.asarray(mm("PV")[sl], np.float32)
    with np.errstate(invalid="ignore"):
        slow = V <= 0.8 * PV
    del V, PV
    O, PO = np.asarray(mm("O")[sl], np.float32), np.asarray(mm("PO")[sl], np.float32)
    with np.errstate(invalid="ignore"):
        anyc = slow | (O >= 1.5 * PO + 0.02)
    del O, PO
    Q, PQ = np.asarray(mm("Q")[sl], np.float32), np.asarray(mm("PQ")[sl], np.float32)
    with np.errstate(invalid="ignore"):
        anyc |= (Q <= 0.7 * PQ) & (PQ >= 20)
    del Q, PQ
    nE = len(c.ev)
    out = {}
    sel = c.inr & c.col
    for name, M in (("speed", slow), ("any", anyc)):
        cs = np.vstack([np.zeros((1, c.N), np.int32), np.cumsum(M, 0, dtype=np.int32)])

        def vis(shift):
            lo, hi = c.lo + shift, c.hi + shift
            inside = (lo >= 1) & (hi < T)
            lo_, hi_ = np.clip(lo, 1, T - 1), np.clip(hi, 1, T - 1)
            h = (cs[hi_ + 1, c.ps] - cs[lo_, c.ps] > 0) & inside
            before = M[lo_ - 1, c.ps]
            started = h & ~before
            ev_in = np.bincount(c.pe, inside, minlength=nE) > 0
            return (np.bincount(c.pe, h, minlength=nE) > 0, np.bincount(c.pe, started, minlength=nE) > 0, ev_in)

        v0, s0, _ = vis(0)
        oth_v, oth_s, oth_n = np.zeros(nE), np.zeros(nE), np.zeros(nE)
        for k in (-3, -2, -1, 1, 2, 3):
            v, s_, n = vis(k * WEEK)
            oth_v += v
            oth_s += s_
            oth_n += n
        rng = np.random.default_rng(5)
        days = c.ev.day.values[sel]
        u, inv = np.unique(days, return_inverse=True)
        per = np.stack([np.bincount(inv, a[sel].astype(float), minlength=len(u)) for a in
                        (v0, s0, oth_v, oth_s, oth_n, np.ones(nE))], 1)
        b = per[rng.integers(0, len(u), (NB, len(u)))].sum(1)
        out[name] = {"n": int(sel.sum()), "visible": float(v0[sel].mean()), "visible_ci": ci(b[:, 0] / b[:, 5]),
                     "started": float(s0[sel].mean()), "started_ci": ci(b[:, 1] / b[:, 5]),
                     "other_weeks_visible": float(oth_v[sel].sum() / oth_n[sel].sum()),
                     "other_weeks_started": float(oth_s[sel].sum() / oth_n[sel].sum()),
                     "diff_ci": ci(b[:, 0] / b[:, 5] - b[:, 2] / b[:, 4])}
        np.save(os.path.join(WORK, f"visible_{name}_{span}.npy"), v0)
        del cs
    write_json(os.path.join(WORK, f"ceiling_{span}.json"), out)
    print(span, out)


if __name__ == "__main__":
    main(sys.argv[1])
