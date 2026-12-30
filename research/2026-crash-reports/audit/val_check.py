"""Leak check (c): do the frozen thresholds follow from the validation days alone?
My own measures on 22-25 and 30 Nov (nine districts) at the frozen thresholds, from the saved validation scores."""
import json
import numpy as np, pandas as pd
import aud
from aud import *
from crashes import pairs
V0, V1, SKIP = 21, 30, (25, 26, 27, 28)
i0, i1 = V0 * 288, V1 * 288
S9 = stations_from_xml()
cols = np.arange(len(S9)); St = S9
obs = rd("obs", i0, i1, np.uint8)                       # their array (equal to the raw files wherever I checked)
meas = obs >= 50; del obs
C = pd.read_pickle(W + "/my_crashes.pkl"); tc_all = C.tmin.values.astype(float)
ci, si, dd = pairs(C, St)
dayc = tc_all[ci] // 1440
k = (tc_all[ci] >= i0 * 5) & (tc_all[ci] < i1 * 5) & ~np.isin(dayc, SKIP)
ci, si = ci[k], si[k]
def win(tc, pre=5, post=30):
    lo = np.ceil((tc - pre) / 5.0).astype(int) - 1; hi = np.floor((tc + post) / 5.0).astype(int) - 1
    Wn = lo[:, None] + np.arange(8)[None]; ok = (Wn <= hi[:, None]) & (Wn >= i0) & (Wn < i1)
    return np.where(ok, Wn - i0, 0), ok
Wn, ok = win(tc_all[ci]); nm = (meas[Wn, si[:, None]] & ok).sum(1)
ci, si, Wn, ok = ci[nm >= 4], si[nm >= 4], Wn[nm >= 4], ok[nm >= 4]
cids = np.unique(ci)
Bf = rd("buffer", i0, i1, bool)                          # their buffer (identical to mine on the test span)
clear = meas & ~Bf; del Bf
for d in SKIP: clear[(d - V0) * 288:(d - V0 + 1) * 288] = False
clear_days = clear.sum() / 288
Sc = np.load(RES + "/work/scv_r2_noD.npy")
F = json.load(open(RES + "/frozen2.json"))["new"]["levels"]
print("validation collisions in range (mine):", len(cids), "; frozen2.json says 717")
for t, lv in F.items():
    Fl = Sc >= lv["th"]
    c = np.cumsum(Fl, 0, dtype=np.int32); prev = np.zeros_like(c); prev[1:] = c[:-1]; prev[7:] -= c[:-7]
    on = (Fl & (prev == 0))[24:]; del c, prev, Fl
    hit = (on[Wn, si[:, None]] & ok).any(1)
    det = np.zeros(len(C), bool); det[ci[hit]] = True
    print(t, "threshold", round(lv["th"], 4), "my validation share", round(det[cids].mean(), 4), "rate", round((on & clear).sum() / clear_days, 4),
          "| frozen file: share", round(lv["val_share"], 4), "rate", round(lv["val_fa_rate"], 4))
cv = pd.read_csv(RES + "/work/valcurve_r2_noD.csv")
for t, target in (("day", 1.0), ("week", 1 / 7), ("month", 1 / 30.4)):
    okc = cv[cv.fa_rate <= target].sort_values(["share", "fa_rate"], ascending=[False, True]).iloc[0]
    print("validation curve (written 20:37 UTC):", t, "best threshold under the target", round(okc.th, 4), "k", okc.k, "= frozen:", abs(okc.th - F[t]["th"]) < 1e-9)
