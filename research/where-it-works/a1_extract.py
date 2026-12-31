"""Base A (2026): per-collision and per-alarm tables and helper matrices for one span (val = discovery,
test = confirmation). Usage: python a1_extract.py val|test"""
import os
import sys

for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMBA_NUM_THREADS"):
    os.environ[_k] = "2"
sys.dont_write_bytecode = True
sys.path.insert(0, "../2026-crash-reports")
import numpy as np
import pandas as pd
from scipy.spatial import cKDTree
import c26
from c26 import WORK, DAY, LEAD, OBS_MIN, T0, rd, xyz, read_json
from ev26 import Ev

span = sys.argv[1]
OUT = "./w"
os.makedirs(OUT, exist_ok=True)
P = lambda n: os.path.join(OUT, f"A_{span}_{n}")
ev = Ev(span, list(c26.DISTRICTS))
S, c, i0, i1, nT = ev.S, ev.cidx, ev.i0, ev.i1, ev.nT
n = len(c)
loc = np.full(ev.N, -1, np.int64)
loc[c] = np.arange(n)
print(span, "collisions in range", ev.nC, "stations", n, flush=True)
g0 = i0 - 8


def field(name, lo, hi, dtype=np.float16):
    out = np.empty((hi - lo, n), np.float32 if dtype == np.float16 else dtype)
    for a in range(lo, hi, DAY):
        b = min(a + DAY, hi)
        out[a - lo:b - lo] = rd(name, a, b, dtype)[:, c]
    return out


obs8 = field("obs", g0, i1, np.uint8)
m8 = obs8 >= OBS_MIN
np.save(P("obs.npy"), obs8[8:])
del obs8


def roll6(X):
    """acc[r] = sum of X[r..r+5] (NaN as 0) and count, for r = 0..nT."""
    acc = np.zeros((nT + 1, n), np.float32)
    cnt = np.zeros((nT + 1, n), np.uint8)
    for k in range(6):
        x = X[k:k + nT + 1]
        ok = np.isfinite(x)
        acc += np.where(ok, x, 0)
        cnt += ok
    return acc, cnt


# collisions: rows for look-ups
ic = np.floor(ev.tc / 5.0).astype(np.int64)
rc = np.clip(ic + 1 - i0, 0, nT)
sc_ = loc[ev.nearest]
col = {"ci": ev.cids, "tc": ev.tc, "day": ev.g_day, "nearest": ev.nearest, "rush": ev.rush.astype(int),
       "daylight": ev.daylight.astype(int), "district": ev.district}
order = np.lexsort((ev.pd, ev.pc))
first = np.r_[True, ev.pc[order][1:] != ev.pc[order][:-1]]
dist = np.empty(ev.nC)
dist[ev.pc[order][first]] = ev.pd[order][first]
col["dist"] = dist
col["n_sta"] = np.bincount(ev.pc, minlength=ev.nC)

V = field("speed", g0, i1)
V[~m8] = np.nan
U = field("u_speed", g0, i1)
with np.errstate(invalid="ignore"):
    slow = V <= 0.8 * U                                           # rows = steps g0..i1-1
np.save(P("slow.npy"), slow)
free = np.nanpercentile(U[8:], 90, axis=0)
with np.errstate(invalid="ignore"):
    bott = U[8:] <= 0.8 * free[None]
np.save(P("bott.npy"), bott)
col["u_speed"] = U[np.clip(ic - g0, 0, nT + 7), sc_]
col["free_speed"] = free[sc_]
del U
acc, cnt = roll6(V)
del V
with np.errstate(invalid="ignore", divide="ignore"):
    v6 = acc / cnt
del acc
O = field("occ", g0, i1)
O[~m8] = np.nan
acc, _ = roll6(O)
del O
with np.errstate(invalid="ignore", divide="ignore"):
    o6 = acc / cnt
del acc
state = np.full((nT + 1, n), 4, np.uint8)                          # 0 sparse 1 free 2 dense 3 congested 4 unknown
ok = cnt >= 3
with np.errstate(invalid="ignore"):
    state[ok & (v6 >= 50) & (o6 < 0.03)] = 0
    state[ok & (v6 >= 50) & (o6 >= 0.03) & (o6 < 0.07)] = 1
    state[ok & (v6 >= 50) & (o6 >= 0.07)] = 2
    state[ok & (v6 < 50)] = 3
np.save(P("state.npy"), state)
col["v6"], col["o6"], col["state"] = v6[rc, sc_], o6[rc, sc_], state[rc, sc_]
np.save(P("o6.npy"), o6.astype(np.float16))
del v6, o6, cnt
Q = field("flow", g0, i1)
Q[~m8] = np.nan
acc, cnt = roll6(Q)
with np.errstate(invalid="ignore", divide="ignore"):
    col["q6"] = (acc / cnt)[rc, sc_]
del Q, acc, cnt
col["lanes"] = S.lanes.values[ev.nearest]
col["bott"] = bott[np.clip(ic - i0, 0, nT - 1), sc_].astype(int)
# speed sign of the collision at its nearest station: slow in the window / already slow before / slow steps after
lo, hi = c26.alarm_window(ev.tc)
W = lo[:, None] + np.arange(8)[None]
okw = (W <= hi[:, None]) & (W >= g0) & (W < i1)
col["vis_speed"] = (slow[np.clip(W - g0, 0, nT + 7), sc_[:, None]] & okw).any(1).astype(int)
Wb = ic[:, None] - 1 - np.arange(3)[None]
col["slow_before"] = slow[np.clip(Wb - g0, 0, nT + 7), sc_[:, None]].any(1).astype(int)
Wa = ic[:, None] + np.arange(18)[None]
col["slow_after90"] = (slow[np.clip(Wa - g0, 0, nT + 7), sc_[:, None]] & (Wa < i1)).sum(1)

# exposure: clear steps by day and class
clear = ev.clear
dd = np.arange(nT) // DAY
st_e = state[:nT]
ob = np.load(P("obs.npy"))
part = ob < 100
expo = {"clear_day": clear.reshape(ev.days, -1).sum(1) / DAY,
        "clear_state": np.stack([(clear & (st_e == k)).reshape(ev.days, -1).sum(1) for k in range(5)], 1) / DAY,
        "clear_bott": (clear & bott).reshape(ev.days, -1).sum(1) / DAY,
        "clear_part": (clear & part).reshape(ev.days, -1).sum(1) / DAY,
        "clear_sta": clear.sum(0) / DAY, "meas_sta": ev.meas.sum(0) / DAY,
        "clear_dist_day": np.stack([clear[:, ev.sdist == d].reshape(ev.days, -1).sum(1) for d in c26.DISTRICTS], 1) / DAY,
        "cidx": c}
np.savez(P("expo.npz"), **expo)
np.save(P("clear.npy"), clear)
np.save(P("meas.npy"), ev.meas)

# scores
if span == "val":
    Sc = np.load(os.path.join(WORK, "scv_r2_noD.npy"))
    assert Sc.shape == (LEAD + nT, ev.N), Sc.shape
    Sc = np.ascontiguousarray(Sc[:, c])
else:
    Sc = np.full((LEAD + nT, n), np.nan, np.float32)
    for a in range(i0, i1, DAY):
        Sc[a - i0 + LEAD:a - i0 + LEAD + DAY] = rd("sc_NEW2", a, a + DAY, np.float32)[:, c]
print("scored share of measuring steps", float(np.isfinite(Sc[LEAD:][ev.meas]).mean()), flush=True)
np.save(P("sc.npy"), Sc)
fz = read_json("../2026-crash-reports/frozen2.json")["new"]["levels"]

# best score in the window of each collision
Wp, okp = ev._win(ev.tc[ev.pc])
x = Sc[LEAD + np.clip(Wp, 0, nT - 1), ev.ps[:, None]]
x = np.where(okp & np.isfinite(x), x, -np.inf).max(1)
mx = np.full(ev.nC, -np.inf)
np.maximum.at(mx, ev.pc, x)
col["max_score"] = mx

# far collisions (800-3000 m from the nearest measuring station of their route)
C = pd.read_csv(os.path.join(WORK, "crashes.csv"), keep_default_na=False)
far = C[(C.tmin >= i0 * 5) & (C.tmin < i1 * 5) & (C.route > 0)].copy()
far = far[~far.index.isin(ev.cids)]
_la, _lo = np.nan_to_num(S.lat.values[c]), np.nan_to_num(S.lon.values[c])
tree = cKDTree(xyz(_la, _lo))
fx = xyz(far.lat.values, far.lon.values)
res = tree.query_ball_point(fx, 3000.0)
fwy, sdir = S.fwy.values[c], S["dir"].values[c]
flo, fhi = c26.alarm_window(far.tmin.values.astype(float))
fs, fd = np.full(len(far), -1), np.full(len(far), np.nan)
sx = xyz(_la, _lo)
for j, (r, rt, dr) in enumerate(zip(res, far.route.values, far["dir"].values)):
    best = None
    for s_ in r:
        if fwy[s_] != rt or (dr != "" and sdir[s_] != dr):
            continue
        w = np.arange(flo[j], fhi[j] + 1) - i0
        w = w[(w >= 0) & (w < nT)]
        if ev.meas[w, s_].sum() < 4:
            continue
        d_ = float(np.linalg.norm(fx[j] - sx[s_]))
        if best is None or d_ < best[0]:
            best = (d_, s_)
    if best:
        fd[j], fs[j] = best
far["s"], far["dist"] = fs, fd
far = far[far.s >= 0].copy()
print("far collisions", len(far), flush=True)

up1 = np.where(S.up1.values[c] >= 0, loc[np.maximum(S.up1.values[c], 0)], -1)
dn1 = np.where(S.dn1.values[c] >= 0, loc[np.maximum(S.dn1.values[c], 0)], -1)
for lev in ("day", "week", "month"):
    th, k = fz[lev]["th"], fz[lev]["k"]
    on, F = ev.onsets(Sc, th, k)
    hit, firsts, (W, X) = ev._hit(on)
    det = ev._per_collision(hit)
    d_pair = np.where(hit, (firsts + 1) * 5.0 - ev.tc[ev.pc], np.inf)
    mn = np.full(ev.nC, np.inf)
    np.minimum.at(mn, ev.pc, d_pair)
    col["det_" + lev] = det.astype(int)
    col["delay_" + lev] = np.where(det, mn, np.nan)
    col["base_" + lev] = ev.other_weeks(on)
    detecting = np.zeros_like(on)
    ww, pp = np.nonzero(X)
    detecting[W[ww, pp], ev.ps[ww]] = True
    t, s = np.nonzero(on)
    al = {"t": t + i0, "s": c[s], "sl": s, "clear": clear[t, s], "detecting": detecting[t, s],
          "score": Sc[LEAD + t, s], "state": state[t, s], "bott": bott[t, s], "obs": ob[t, s]}
    r8 = t + 8                                                      # row in slow

    def nb_any(M, off, rows, idx):
        out = np.zeros(len(t), bool)
        have = idx[s] >= 0
        for l in rows:
            rr = np.clip(off + l, 0, M.shape[0] - 1)
            out |= M[rr, np.maximum(idx[s], 0)] & have
        return out
    al["dn_slow_before"] = nb_any(slow, r8, (-3, -2, -1), dn1)
    al["up_slow_before"] = nb_any(slow, r8, (-3, -2, -1), up1)
    al["self_slow_before"] = slow[r8 - 3, s] | slow[r8 - 2, s]
    al["nb_slow_now"] = nb_any(slow, r8, (-2, -1, 0, 1, 2), dn1) | nb_any(slow, r8, (-2, -1, 0, 1, 2), up1)
    al["nb_flag"] = nb_any(F, t, (-3, -2, -1, 0, 1, 2, 3), dn1) | nb_any(F, t, (-3, -2, -1, 0, 1, 2, 3), up1)
    al["has_dn"], al["has_up"] = dn1[s] >= 0, up1[s] >= 0
    np.savez(P(f"alarms_{lev}.npz"), **al)
    # far collisions
    lo_f, hi_f = c26.alarm_window(far.tmin.values.astype(float))
    Wf = lo_f[:, None] + np.arange(8)[None]
    okf = (Wf <= hi_f[:, None]) & (Wf >= i0) & (Wf < i1)
    far["det_" + lev] = (on[np.clip(Wf - i0, 0, nT - 1), far.s.values[:, None]] & okf).any(1).astype(int)
    print(lev, "alarms", len(t), "false", int(al["clear"].sum()), "rate", al["clear"].sum() / ev.clear_days,
          "share", det.mean(), flush=True)
far["day"] = far.tmin // 1440
far.to_csv(P("far.csv"), index_label="ci", lineterminator="\n")
D = pd.DataFrame(col)
A = pd.read_csv(os.path.join(OUT, "crash_attr.csv"), keep_default_na=False, na_values=[""])
D = D.merge(A.drop(columns=["tmin"]), left_on="ci", right_on="idx", how="left")
D.to_csv(P("coll.csv"), index=False, lineterminator="\n")
print("done", flush=True)
