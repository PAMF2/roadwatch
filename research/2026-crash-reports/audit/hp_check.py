"""The 'confirmed' tier on the six districts, 1-14 Dec, recounted with my own code (frozen setting p50)."""
import json
import numpy as np, pandas as pd
from aud import *
from crashes import pairs
S9 = stations_from_xml(); RS = pd.read_csv(RES + "/work/stations.csv")
cols = np.nonzero(S9.district.isin(SIX).values)[0]; St = S9.iloc[cols].reset_index(drop=True)
loc = np.full(len(S9), -1); loc[cols] = np.arange(len(cols))
up = np.where(RS.up1.values[cols] >= 0, loc[np.maximum(RS.up1.values[cols], 0)], -1)      # neighbours: research table
dn = np.where(RS.dn1.values[cols] >= 0, loc[np.maximum(RS.dn1.values[cols], 0)], -1)
hp = json.load(open(RES + "/frozen2.json"))["high_precision"]["levels"]["p50"]["with_rules"]
obs = np.concatenate([np.load(f"{W}/myobs_d{d:02d}.npy") for d in SIX], 1); obs[obs == 255] = 0
m = obs >= 50
V = np.where(m, rd("speed", I0, I1, np.float16, cols=cols).astype(np.float32), np.nan)
O = np.where(m, rd("occ", I0, I1, np.float16, cols=cols).astype(np.float32), np.nan)
U = rd("u_speed", I0, I1, np.float16, cols=cols).astype(np.float32)
Sc = rd("sc_NEW2", I0 - 24, I1, np.float32, cols=cols)
Fl = Sc >= hp["th"]
c = np.cumsum(Fl, 0, dtype=np.int32); prev = np.zeros_like(c); prev[1:] = c[:-1]; prev[7:] -= c[:-7]
on = (Fl & (prev == 0))[24:]
t, s = np.nonzero(on)
def at(A, tt, ss):
    return np.where(ss >= 0, A[tt, np.maximum(ss, 0)], np.nan)
with np.errstate(invalid="ignore"):
    ok = (V[t, s] / U[t, s] <= hp["rule"]["v"]) & ((O[t, s] - at(O, t, dn[s]) >= hp["rule"]["s"]) | (at(O, t, up[s]) - O[t, s] >= hp["rule"]["s"]))
t, s = t[ok], s[ok]
# events: same route and direction, at most 2 miles and 15 minutes apart, chained
par = np.arange(len(t))
def find(i):
    while par[i] != i:
        par[i] = par[par[i]]; i = par[i]
    return i
fw, dr, pm = St.fwy.values[s], St["dir"].values[s], St.abs_pm.values[s]
for i in range(len(t)):
    for j in range(i + 1, len(t)):
        if fw[i] == fw[j] and dr[i] == dr[j] and abs(t[i] - t[j]) <= 3 and abs(pm[i] - pm[j]) <= 2.0:
            par[find(j)] = find(i)
ev = np.array([find(i) for i in range(len(t))])
C = pd.read_pickle(W + "/my_crashes.pkl")
ci, si, dd = pairs(C, St)
a = 5.0 * (t + I0 + 1)
strict = np.array([np.any((a[i] - C.tmin.values[ci[si == s[i]]] >= -5) & (a[i] - C.tmin.values[ci[si == s[i]]] <= 30)) for i in range(len(t))])
Cb = C[C.in_ca].reset_index(drop=True)
wide = np.zeros(len(t), bool)
for i in range(len(t)):
    d = hav_m(St.lat.values[s[i]], St.lon.values[s[i]], Cb.lat.values, Cb.lon_fix.values)
    tc = Cb.tmin.values[d <= 3000]
    wide[i] = np.any((a[i] - tc >= -30) & (a[i] - tc <= 60))
u = np.unique(ev)
ts = sum(strict[ev == e].any() for e in u); tw = sum(wide[ev == e].any() for e in u)
print(f"confirmed alarms {len(t)}, events {len(u)} ({len(u) / 14:.1f} per day), strict true {ts} = {100 * ts / len(u):.0f}%, wide true {tw} = {100 * tw / len(u):.0f}%")
R = json.load(open(RES + "/results2.json"))["hp"]["levels"]["p50"]["with_rules"]
print("research file:", {k: R[k] for k in ("alarms", "events", "true", "true_wide", "precision", "precision_wide")})
wtext(W + "/hp_check.json", json.dumps({"alarms": int(len(t)), "events": int(len(u)), "strict_true": int(ts), "wide_true": int(tw)}))
