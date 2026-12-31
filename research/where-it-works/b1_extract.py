"""Base B (2024): per-collision and per-alarm tables and helper matrices for one span (val = November,
test = December). Usage: python b1_extract.py val|test"""
import os
import sys

for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_k] = "2"
sys.dont_write_bytecode = True
sys.path.insert(0, "../2024-dispatch-log")
import json
import numpy as np
import pandas as pd
from scipy.spatial import cKDTree
import common as cm
from common import WORK, SPANS, T_ALL, xyz, win_steps
import evalx

span = sys.argv[1]
OUT = "./w"
P = lambda n: os.path.join(OUT, f"B_{span}_{n}")
g0, g1 = SPANS[span]
T = g1 - g0
sen = cm.sensors()
N = len(sen)
c = evalx.context(span)
ev = c.ev
nE = len(ev)
print(span, "events", nE, "collisions in range", int((c.inr & c.col).sum()), flush=True)


def rdB(name, lo, hi):
    """Steps lo..hi-1 (relative to the span start) of work/<name>.f16 as float32; NaN outside the file."""
    a, b = max(lo + g0, 0), min(hi + g0, T_ALL)
    with open(os.path.join(WORK, name + ".f16"), "rb") as f:
        f.seek(a * N * 2)
        x = np.fromfile(f, np.float16, (b - a) * N).reshape(b - a, N).astype(np.float32)
    if a > lo + g0 or b < hi + g0:
        full = np.full((hi - lo, N), np.nan, np.float32)
        full[a - (lo + g0):a - (lo + g0) + (b - a)] = x
        return full
    return x


# ---- scores, alarms, detection
Sc = np.fromfile(os.path.join(WORK, f"score_GB_{span}.f16"), np.float16).reshape(T, N)
fz = json.load(open("../2024-dispatch-log/frozen.json"))["detectors"]["GB"]
tr = ev.trel.values
ic = np.floor(tr / 5.0).astype(np.int64)
near = ev.nearest.values
col = {"id": ev.id.values, "trel": tr, "day": ev.day.values, "nearest": near, "rush": ev.rush.values,
       "sun": ev["sun"].values, "col": ev["col"].values, "inr": c.inr.astype(int), "n_live": ev.n_live.values,
       "duration": ev.duration.values, "fwy": ev.fwy.values, "dir": ev["dir"].values, "abs_pm": ev.abs_pm.values,
       "lat": ev.lat.values, "lon": ev.lon.values}
# best score in the wide window
mx = np.full(nE, -np.inf)
for j in range(10):
    w = np.clip(c.lo + j, 0, T - 1)
    x = Sc[w, c.ps].astype(np.float32)
    x = np.where((c.lo + j <= c.hi) & (c.lo + j >= 0) & (c.lo + j < T) & np.isfinite(x), x, -np.inf)
    np.maximum.at(mx, c.pe, x)
col["max_score"] = mx
dmin = np.full(nE, np.inf)
np.minimum.at(dmin, c.pe, c.pd)
col["dist"] = dmin
# side of the sensors: +1 sensor upstream of the incident, -1 downstream (postmile grows for N and E)
sgn = np.where(np.isin(ev["dir"].values, ["N", "E"]), 1.0, np.where(np.isin(ev["dir"].values, ["S", "W"]), -1.0, np.nan))
dpm = (ev.abs_pm.values[c.pe] - sen.abs_pm.values[c.ps]) * sgn[c.pe]        # > 0: sensor is upstream
n_up = np.bincount(c.pe, dpm > 0.03, minlength=nE)
n_dn = np.bincount(c.pe, dpm < -0.03, minlength=nE)
n_at = np.bincount(c.pe, np.abs(dpm) <= 0.03, minlength=nE)
col["n_up"], col["n_dn"], col["n_at"] = n_up, n_dn, n_at

up1, dn1 = sen.up1.values, sen.dn1.values
keys_lev = {}
for lev in ("day", "week", "month"):
    th, k = fz[lev]["th"], int(fz[lev]["k"])
    with np.errstate(invalid="ignore"):
        s_, t_ = np.nonzero(Sc.T >= np.float16(th))
    key = s_.astype(np.int64) * T + t_
    keys = evalx.sparse_onsets(key, T, k)
    keys_lev[lev] = keys
    r = evalx.measure(keys, c)
    col["det_" + lev], col["det0_" + lev], col["delay_" + lev] = r["det"].astype(int), r["det0"].astype(int), r["delay"]
    col["a2h_" + lev], col["a2n_" + lev] = r["a2h"], r["a2n"]
    sa, ta = keys // T, keys % T
    F = np.zeros((T, N), bool)
    F[t_, s_] = True

    def nb_any(M, rows, idx, off=0):
        out = np.zeros(len(ta), bool)
        have = idx[sa] >= 0
        for l in rows:
            out |= M[np.clip(ta + off + l, 0, M.shape[0] - 1), np.maximum(idx[sa], 0)] & have
        return out
    al = {"t": ta, "s": sa, "clear": ~c.busy[ta, sa], "strict": c.nearcol[ta, sa], "score": Sc[ta, sa].astype(np.float32),
          "nb_flag": nb_any(F, range(-3, 4), dn1) | nb_any(F, range(-3, 4), up1)}
    np.savez(P(f"alarms_{lev}.npz"), **al)
    del F
    sel = c.inr & c.col
    print(lev, "alarms", len(keys), "fa_rate", r["fa_rate"], "share", r["det"][sel].mean(), flush=True)
del Sc
rep = np.asarray(c.rep)
clear = rep & ~c.busy
dist_codes = sen.district.values
dlist = np.unique(dist_codes)
nd = T // 288
expo = {"clear_day": clear.reshape(nd, -1).sum(1) / 288.0, "clear_sta": clear.sum(0) / 288.0, "rep_sta": rep.sum(0) / 288.0,
        "rep_day": rep.reshape(nd, -1).sum(1) / 288.0, "dlist": dlist,
        "clear_dist_day": np.stack([clear[:, dist_codes == d].reshape(nd, -1).sum(1) for d in dlist], 1) / 288.0}
np.save(P("clear.npy"), clear)
del c.busy, c.nearcol

# ---- traffic state, slow, bottleneck (chunks of two days)
state = np.full((T + 1, N), 4, np.uint8)
slow = np.zeros((T + 8, N), bool)
bott = np.zeros((T, N), bool)
PVs = rdB("PV", 0, T)[::4]
free = np.nanpercentile(PVs, 90, axis=0)
del PVs
rc = np.clip(ic + 1, 0, T)
ns = np.maximum(near, 0)
for nm in ("v6", "o6", "q6", "u_speed"):
    col[nm] = np.full(nE, np.nan)
CH = 576
for a in range(0, T + 1, CH):
    b = min(a + CH, T + 1)
    V = rdB("V", a - 8, b)
    O = rdB("O", a - 8, b)
    Q = rdB("Q", a - 8, b)
    U = rdB("PV", a - 8, b)
    L = b - a
    ok6 = np.zeros((L, N), np.uint8)
    av, ao, aq = (np.zeros((L, N), np.float32) for _ in range(3))
    for k in range(6):
        x = V[k:k + L]
        ok = np.isfinite(x)
        ok6 += ok
        av += np.where(ok, x, 0)
        ao += np.where(ok, np.nan_to_num(O[k:k + L]), 0)
        aq += np.where(ok, np.nan_to_num(Q[k:k + L]), 0)
    with np.errstate(invalid="ignore", divide="ignore"):
        v6, o6, q6 = av / ok6, ao / ok6, aq / ok6
        okk = ok6 >= 3
        st = state[a:b]
        st[okk & (v6 >= 50) & (o6 < 0.03)] = 0
        st[okk & (v6 >= 50) & (o6 >= 0.03) & (o6 < 0.07)] = 1
        st[okk & (v6 >= 50) & (o6 >= 0.07)] = 2
        st[okk & (v6 < 50)] = 3
        sl = V <= 0.8 * U                                      # rows = steps a-8 .. b-1
        slow[a:a + sl.shape[0]] = sl[:slow.shape[0] - a]
        bb = min(b, T)
        bott[a:bb] = U[8:8 + bb - a] <= 0.8 * free[None]
    m = (rc >= a) & (rc < b) & (near >= 0)
    col["v6"][m], col["o6"][m], col["q6"][m] = v6[rc[m] - a, ns[m]], o6[rc[m] - a, ns[m]], q6[rc[m] - a, ns[m]]
    m2 = (ic >= a) & (ic < b) & (near >= 0) & (ic < T)
    col["u_speed"][m2] = U[8 + ic[m2] - a, ns[m2]]
    del V, O, Q, U, av, ao, aq, v6, o6, q6
np.save(P("state.npy"), state)
np.save(P("slow.npy"), slow)
np.save(P("bott.npy"), bott)
col["state"] = np.where(near >= 0, state[rc, ns], 4)
col["bott"] = np.where(near >= 0, bott[np.clip(ic, 0, T - 1), ns], False).astype(int)
col["free_speed"] = free[ns]
st_e = state[:T]
expo["clear_state"] = np.stack([(clear & (st_e == k)).reshape(nd, -1).sum(1) for k in range(5)], 1) / 288.0
expo["clear_bott"] = (clear & bott).reshape(nd, -1).sum(1) / 288.0
np.savez(P("expo.npz"), **expo)


def look(M, steps, idx, off):
    """Count of True in M at the given steps (per event) for station idx (-1 = none)."""
    out = np.zeros(nE, np.int32)
    for l in steps:
        r_ = ic + l + off
        okr = (r_ >= 0) & (r_ < M.shape[0]) & (idx >= 0)
        out += M[np.clip(r_, 0, M.shape[0] - 1), np.maximum(idx, 0)] & okr
    return out


col["slow_before"] = (look(slow, (-3, -2, -1), near, 8) > 0).astype(int)
col["vis_speed"] = (look(slow, range(-1, 6), near, 8) > 0).astype(int)
col["slow_after90"] = look(slow, range(0, 18), near, 8)
u1 = np.where(near >= 0, up1[ns], -1)
u2 = np.where(u1 >= 0, up1[np.maximum(u1, 0)], -1)
col["queue_after"] = look(slow, range(6, 24), near, 8) + look(slow, range(6, 24), u1, 8) + look(slow, range(6, 24), u2, 8)
col["queue_n"] = (near >= 0).astype(int) + (u1 >= 0) + (u2 >= 0)

for lev in ("day", "week", "month"):
    z = dict(np.load(P(f"alarms_{lev}.npz")))
    ta, sa = z["t"], z["s"]

    def nb_any(M, rows, idx, off=0):
        out = np.zeros(len(ta), bool)
        have = idx[sa] >= 0
        for l in rows:
            out |= M[np.clip(ta + off + l, 0, M.shape[0] - 1), np.maximum(idx[sa], 0)] & have
        return out
    z["state"], z["bott"] = state[ta, sa], bott[ta, sa]
    z["dn_slow_before"] = nb_any(slow, (-3, -2, -1), dn1, 8)
    z["up_slow_before"] = nb_any(slow, (-3, -2, -1), up1, 8)
    z["nb_slow_now"] = nb_any(slow, range(-2, 3), dn1, 8) | nb_any(slow, range(-2, 3), up1, 8)
    z["has_dn"], z["has_up"] = dn1[sa] >= 0, up1[sa] >= 0
    np.savez(P(f"alarms_{lev}.npz"), **z)

D = pd.DataFrame(col)
inc = cm.incidents()
D = D.merge(inc[["id", "desc"]].drop_duplicates("id"), on="id", how="left")
vis = np.load(os.path.join(WORK, f"visible_any_{span}.npy"))
print("visible array", vis.shape, vis.dtype, "events", nE)
if len(vis) == nE:
    D["vis_any"] = vis.astype(int)
# a SIG alert or traffic break logged within 3 km and 0..90 min after
sig = inc[inc.desc.str.contains("SIG Alert|BREAK", case=False, na=False)]
tree = cKDTree(xyz(sig.lat.values, sig.lon.values))
res = tree.query_ball_point(xyz(D.lat.values, D.lon.values), 3000.0)
ts = sig.tmin.values
tabs = D.trel.values + g0 * 5.0
D["sig"] = [int(np.any((ts[r] - t0 >= 0) & (ts[r] - t0 <= 90))) if r else 0 for r, t0 in zip(res, tabs)]
D.to_csv(P("coll.csv"), index=False, lineterminator="\n")
print("done", flush=True)
