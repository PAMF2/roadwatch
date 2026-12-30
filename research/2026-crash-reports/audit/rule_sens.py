"""How much does the headline lean on the threshold rule that was changed after round one (holiday days left out)?
Thresholds of the same frozen model set on ALL nine validation days 22-30 Nov (the round-one rule), nine districts,
then applied to the six districts on 1-14 Dec. Threshold = lowest score level whose validation rate is <= the target
(the frozen file's rule is 'most collisions found under the target'; on these curves that is the same point or next to it)."""
import json
import numpy as np, pandas as pd
from aud import *
from crashes import pairs
S9 = stations_from_xml()
C = pd.read_pickle(W + "/my_crashes.pkl"); tc_all = C.tmin.values.astype(float)

def onsets(Sc, th):
    Fl = Sc >= th
    c = np.cumsum(Fl, 0, dtype=np.int32); prev = np.zeros_like(c); prev[1:] = c[:-1]; prev[7:] -= c[:-7]
    return (Fl & (prev == 0))[24:]

class Span:
    def __init__(self, d0, d1, cols, skip=()):
        self.i0, self.i1 = d0 * 288, d1 * 288
        self.cols = cols; St = S9.iloc[cols].reset_index(drop=True)
        self.meas = rd("obs", self.i0, self.i1, np.uint8, cols=cols) >= 50
        self.clear = self.meas & ~rd("buffer", self.i0, self.i1, bool, cols=cols)
        for d in skip: self.clear[(d - d0) * 288:(d - d0 + 1) * 288] = False
        self.clear_days = self.clear.sum() / 288
        ci, si, _ = pairs(C, St)
        k = (tc_all[ci] >= self.i0 * 5) & (tc_all[ci] < self.i1 * 5) & ~np.isin(tc_all[ci] // 1440, list(skip))
        ci, si = ci[k], si[k]
        lo = np.ceil((tc_all[ci] - 5) / 5.0).astype(int) - 1; hi = np.floor((tc_all[ci] + 30) / 5.0).astype(int) - 1
        Wn = lo[:, None] + np.arange(8)[None]; ok = (Wn <= hi[:, None]) & (Wn >= self.i0) & (Wn < self.i1)
        Wn = np.where(ok, Wn - self.i0, 0)
        nm = (self.meas[Wn, si[:, None]] & ok).sum(1) >= 4
        self.ci, self.si, self.Wn, self.ok = ci[nm], si[nm], Wn[nm], ok[nm]
        self.cids = np.unique(self.ci)
    def rate(self, on):
        return (on & self.clear).sum() / self.clear_days
    def share(self, on):
        hit = (on[self.Wn, self.si[:, None]] & self.ok).any(1)
        det = np.zeros(len(C), bool); det[self.ci[hit]] = True
        return det[self.cids].mean()

F = json.load(open(RES + "/frozen2.json"))["new"]["levels"]
allc = np.arange(len(S9))
Sv = np.load(RES + "/work/scv_r2_noD.npy")
res = {}
for name, skip in (("holiday days left out (frozen rule)", (25, 26, 27, 28)), ("all nine days 22-30 Nov (round-one rule)", ())):
    V = Span(21, 30, allc, skip)
    res[name] = {}
    for t, target in (("day", 1.0), ("week", 1 / 7), ("month", 1 / 30.4)):
        lo, hi = F[t]["th"] - 1.5, F[t]["th"] + 1.5          # rate falls as the threshold rises
        for _ in range(16):
            mid = (lo + hi) / 2
            if V.rate(onsets(Sv, mid)) <= target: hi = mid
            else: lo = mid
        on = onsets(Sv, hi)
        res[name][t] = {"th": hi, "val_rate": float(V.rate(on)), "val_share": float(V.share(on)), "n_val": int(len(V.cids))}
        print(name, t, res[name][t], "frozen th", round(F[t]["th"], 4), flush=True)
    del V
del Sv
six = np.nonzero(S9.district.isin(SIX).values)[0]
T = Span(30, 44, six)
St = rd("sc_NEW2", 30 * 288 - 24, 44 * 288, np.float32, cols=six)
for name in res:
    for t in res[name]:
        on = onsets(St, res[name][t]["th"])
        res[name][t].update(test_share=float(T.share(on)), test_rate=float(T.rate(on)))
        print("TEST six districts |", name, t, "share", round(res[name][t]["test_share"], 4), "rate", round(res[name][t]["test_rate"], 4))
wtext(W + "/rule_sens.json", json.dumps(res, indent=1))
