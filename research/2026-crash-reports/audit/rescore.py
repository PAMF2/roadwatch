"""Task 3 and leak tests (a)(b), with my own code from the RAW daily files of one district:
raw file -> half-precision arrays -> usual profile from the three earlier same weekdays -> model inputs -> score.
Compared with the saved score work/sc_NEW2.dat.   python rescore.py [district] [day]"""
import json, pickle, sys, time
import numpy as np, pandas as pd
from aud import *

DIST = int(sys.argv[1]) if len(sys.argv) > 1 else 5
DAY = int(sys.argv[2]) if len(sys.argv) > 2 else 37          # 37 = 8 Dec 2026 (Tuesday)
S9 = stations_from_xml()
own = np.nonzero(S9.district.values == DIST)[0]              # global columns
St = S9.iloc[own].reset_index(drop=True)
n = len(St)
pos = pd.Series(np.arange(n), index=St.id.values)


def raw_day(day, fields=True):
    """obs uint8 [288, n] and (speed, flow, occ) float16 [288, n] of the district's mainline stations, from the raw file."""
    ds = (T0 + pd.Timedelta(days=day)).strftime("%Y_%m_%d")
    use = [0, 1, 5, 8] + ([9, 10, 11] if fields else [])
    df = pd.read_csv(f"{ARCH}/data/d{DIST:02d}_text_station_5min_{ds}.txt.gz", header=None, usecols=use,
                     names=["t", "id", "typ", "obs", "flow", "occ", "speed"][:len(use)], dtype={"t": str, "typ": str})
    df = df[df.typ == "ML"]
    step = df.t.str.slice(11, 13).astype(int).values * 12 + df.t.str.slice(14, 16).astype(int).values // 5
    j = pos.reindex(df.id.values).values
    ok = ~np.isnan(j); j = j[ok].astype(int); step = step[ok]
    # first row wins when a stamp repeats (1 Nov, end of summer time): write in reverse order
    o = np.arange(len(j))[::-1]
    obs = np.zeros((288, n), np.uint8); obs[step[o], j[o]] = np.nan_to_num(df.obs.values[ok][o], nan=0).astype(np.uint8)
    if not fields:
        return obs
    out = {}
    for k in ("speed", "flow", "occ"):
        a = np.full((288, n), np.nan, np.float16); a[step[o], j[o]] = df[k].values[ok][o].astype(np.float16); out[k] = a
    return obs, out


# ---------------- good stations (measuring at least half of 1-21 Nov) and neighbours, from the raw files
t0 = time.time()
cnt = np.zeros(n)
for d in range(21):
    cnt += (raw_day(d, False) >= 50).sum(0)
good = cnt / (21 * 288) >= 0.5
RS = pd.read_csv(RES + "/work/stations.csv")
print("district", DIST, "stations", n, "good (mine)", int(good.sum()), "good (stations.csv)", int(RS.good.values[own].sum()),
      "same flags:", bool((good.astype(int) == RS.good.values[own]).all()), round(time.time() - t0), "s")

NBK = ("dn1", "up1", "dn2", "up2", "dn3", "up3")
nbr = {k: np.full(n, -1) for k in NBK}
determined = np.ones(n, bool)
for (fw, dr), g in S9.groupby(["fwy", "dir"]):
    g = g.sort_values("abs_pm", kind="stable")
    idx = g.index.values
    if dr in ("S", "W"):
        idx = idx[::-1]                                       # direction of travel
    isown = S9.district.values[idx] == DIST
    loc = np.where(isown, pos.reindex(S9.id.values[idx]).values, -1).astype(int)
    for p in np.nonzero(isown)[0]:
        me = loc[p]
        for name, rng_ in (("dn", range(p + 1, len(idx))), ("up", range(p - 1, -1, -1))):
            hop = 0
            for q in rng_:
                if not isown[q]:
                    determined[me] = False                    # the chain leaves the district: not checked here
                    break
                if good[loc[q]]:
                    hop += 1
                    if abs(St.abs_pm.values[loc[q]] - St.abs_pm.values[me]) <= 5.0 * hop:
                        nbr[f"{name}{hop}"][me] = loc[q]
                    if hop == 3:
                        break
ownloc = np.full(len(S9), -1); ownloc[own] = np.arange(n)
same_nb = np.ones(n, bool)
for k in NBK:
    theirs = RS[k].values[own]
    th_loc = np.where(theirs >= 0, ownloc[np.maximum(theirs, 0)], -1)
    th_out = (theirs >= 0) & (th_loc < 0)
    same_nb &= (nbr[k] == th_loc) & ~th_out
print("neighbour chains fully inside the district:", int(determined.sum()), "of", n,
      "; of those, my 6 neighbours = stations.csv:", int((same_nb & determined).sum()))

# ---------------- raw arrays: the day and the three earlier same weekdays
obs, A = raw_day(DAY)
ref = {}
for r in (DAY - 7, DAY - 14, DAY - 21):
    ro, ra = raw_day(r)
    ref[r] = {k: np.where(ro >= 50, ra[k].astype(np.float32), np.nan) for k in ra}
# raw values against the research arrays
for k, dt in (("speed", np.float16), ("flow", np.float16), ("occ", np.float16)):
    th = rd(k, DAY * 288, (DAY + 1) * 288, dt, cols=own)
    print(f"raw file vs work/{k}.dat, day {DAY}: cells differing", int(((th != A[k]) & ~(np.isnan(th) & np.isnan(A[k]))).sum()), "of", th.size)
print("raw % observed vs work/obs.dat: differing", int((rd("obs", DAY * 288, (DAY + 1) * 288, np.uint8, cols=own) != obs).sum()))


def usual(field):
    """Median over the 3 earlier same weekdays x slot +-2 steps of the measuring values (steps 2..285 only)."""
    stack = []
    for r in ref:
        x = ref[r][field]
        for sh in (-2, -1, 0, 1, 2):
            y = np.full_like(x, np.nan)
            if sh < 0: y[-sh:] = x[:sh]
            elif sh > 0: y[:-sh] = x[sh:]
            else: y[:] = x
            stack.append(y)
    return np.stack(stack)


import warnings; warnings.simplefilter("ignore")
U = {}
st = usual("speed")
U["speed"] = np.nanmedian(st, 0)
q25, q75 = np.nanpercentile(st, [25, 75], axis=0)
U["spread"] = np.maximum((q75 - q25) / 1.349, 1.0)
U["occ"] = np.nanmedian(usual("occ"), 0); U["flow"] = np.nanmedian(usual("flow"), 0)
U = {k: v.astype(np.float16).astype(np.float32) for k, v in U.items()}       # stored at half precision
for k in U:
    th = rd("u_" + k, DAY * 288, (DAY + 1) * 288, np.float16, cols=own).astype(np.float32)[2:286]
    mine = U[k][2:286]
    bad = (th != mine) & ~(np.isnan(th) & np.isnan(mine))
    print(f"my usual {k} (from raw days {DAY-7}, {DAY-14}, {DAY-21} only) vs work/u_{k}.dat, steps 2..285: differing", int(bad.sum()), "of", th.size,
          "max abs diff", float(np.nanmax(np.abs(th - mine))))

M = pickle.load(open(RES + "/work/" + json.load(open(RES + "/frozen2.json"))["new"]["model_file"], "rb"))
NAMES = list(M["inputs"])
gb = M["model"]
print("model inputs", len(NAMES), "sklearn object", type(gb).__name__, "iterations", gb.n_iter_)


def inputs(arr, obs_, t, s):
    """Model inputs by name for station-steps (t, s) of the day. arr: speed/flow/occ float16 [288, n]; obs_: uint8."""
    m = obs_ >= 50
    V, O, Fw = (np.where(m, arr[k].astype(np.float32), np.nan) for k in ("speed", "occ", "flow"))
    R = V / U["speed"]; DO = O - U["occ"]; RF = Fw / np.maximum(U["flow"], 1.0); Z = (V - U["speed"]) / U["spread"]

    def g(X, lag=0, who=None):
        w = s if who is None else who
        out = X[t - lag, np.maximum(w, 0)].astype(np.float32)
        return np.where(w >= 0, out, np.nan)

    f = {}
    v = [g(V, l) for l in range(36)]
    o = [g(O, l) for l in range(12)]
    fl = [g(Fw, l) for l in range(12)]
    for l in range(18): f[f"A_v{l}"] = v[l]
    for l in (1, 2, 3, 6, 12): f[f"A_dv{l}"] = v[0] - v[l]
    a6, p6 = np.stack(v[0:6]), np.stack(v[6:12])
    f["A_min30"], f["A_mean30"], f["A_max30"], f["A_std30"] = np.nanmin(a6, 0), np.nanmean(a6, 0), np.nanmax(a6, 0), np.nanstd(a6, 0)
    f["A_mean_prev30"], f["A_min_prev30"] = np.nanmean(p6, 0), np.nanmin(p6, 0)
    f["A_v0_minus_prev30"] = v[0] - f["A_mean_prev30"]
    f["A_max90"] = np.nanmax(np.stack(v[:18]), 0); f["A_v0_over_max90"] = v[0] / f["A_max90"]
    f["A_ff"] = np.nanmax(np.stack(v), 0); f["A_v0_over_ff"] = v[0] / f["A_ff"]
    ang = t * (2 * np.pi / 288); dow = (DAY + 6) % 7
    f["A_tod_sin"], f["A_tod_cos"] = np.sin(ang), np.cos(ang)
    f["A_dow"] = np.full(len(t), dow); f["A_weekend"] = np.full(len(t), float(dow >= 5)); f["A_lanes"] = St.lanes.values[s]
    for l in range(12): f[f"B_o{l}"] = o[l]; f[f"B_f{l}"] = fl[l]
    for l in (1, 2, 3, 6): f[f"B_do{l}"] = o[0] - o[l]; f[f"B_df{l}"] = fl[0] - fl[l]
    f["B_o0_over_prev30"] = o[0] / np.maximum(np.nanmean(np.stack(o[6:12]), 0), 1e-3)
    f["B_f0_over_prev30"] = fl[0] / np.maximum(np.nanmean(np.stack(fl[6:12]), 0), 1.0)
    f["B_omax30"], f["B_omean30"] = np.nanmax(np.stack(o[:6]), 0), np.nanmean(np.stack(o[:6]), 0)
    f["B_fmean30"], f["B_fmin30"] = np.nanmean(np.stack(fl[:6]), 0), np.nanmin(np.stack(fl[:6]), 0)
    f["C_uv"], f["C_uo"], f["C_uf"], f["C_spread"] = g(U["speed"]), g(U["occ"]), g(U["flow"]), g(U["spread"])
    for l in (0, 1, 2, 3, 6, 11): f[f"C_r{l}"] = g(R, l)
    f["C_dr2"], f["C_dr6"] = f["C_r0"] - f["C_r2"], f["C_r0"] - f["C_r6"]
    f["C_z0"], f["C_z2"] = g(Z), g(Z, 2)
    for l in (0, 1, 2, 3, 6): f[f"C_do{l}"] = g(DO, l); f[f"C_rf{l}"] = g(RF, l)
    f["C_ddo2"], f["C_drf2"] = f["C_do0"] - f["C_do2"], f["C_rf0"] - f["C_rf2"]
    pm = St.abs_pm.values
    nb = {}
    for k in ("dn1", "up1"):
        j = nbr[k][s]
        nb[k] = dict(v={l: g(V, l, j) for l in (0, 1, 2, 3, 6)}, o={l: g(O, l, j) for l in (0, 1, 2, 3, 6)}, f={l: g(Fw, l, j) for l in (0, 1, 2, 3, 6)})
        for q in "vof":
            for l in (0, 1, 2, 3, 6): f[f"E_{k}_{q}{l}"] = nb[k][q][l]
            f[f"E_{k}_d{q}2"] = nb[k][q][0] - nb[k][q][2]
        f[f"E_{k}_r0"], f[f"E_{k}_r2"], f[f"E_{k}_do0"], f[f"E_{k}_rf0"] = g(R, 0, j), g(R, 2, j), g(DO, 0, j), g(RF, 0, j)
        f[f"E_{k}_dist"] = np.where(j >= 0, np.abs(pm[np.maximum(j, 0)] - pm[s]), np.nan)
    d_, u_ = nb["dn1"], nb["up1"]
    f["E_v0_own_dn"], f["E_v0_own_up"], f["E_v0_up_dn"] = v[0] - d_["v"][0], v[0] - u_["v"][0], u_["v"][0] - d_["v"][0]
    f["E_dv2_own_dn"] = (v[0] - v[2]) - (d_["v"][0] - d_["v"][2]); f["E_dv2_up_dn"] = (u_["v"][0] - u_["v"][2]) - (d_["v"][0] - d_["v"][2])
    f["E_f0_own_dn"], f["E_f0_up_own"] = fl[0] - d_["f"][0], u_["f"][0] - fl[0]
    f["E_occdf_dn"] = o[0] - d_["o"][0]; f["E_occrdf_dn"] = f["E_occdf_dn"] / np.maximum(o[0], 1e-3)
    f["E_docctd_dn"] = (d_["o"][2] - d_["o"][0]) / np.maximum(d_["o"][2], 1e-3)
    f["E_occdf_up"] = u_["o"][0] - o[0]; f["E_occrdf_up"] = f["E_occdf_up"] / np.maximum(u_["o"][0], 1e-3)
    f["E_docctd_up"] = (o[2] - o[0]) / np.maximum(o[2], 1e-3)
    f["E_occdf_dn_d2"] = (o[0] - d_["o"][0]) - (o[2] - d_["o"][2]); f["E_occdf_up_d2"] = (u_["o"][0] - o[0]) - (u_["o"][2] - o[2])
    for k in ("dn2", "up2", "dn3", "up3"):
        j = nbr[k][s]
        f[f"F_{k}_v0"] = g(V, 0, j); f[f"F_{k}_dv2"] = g(V, 0, j) - g(V, 2, j); f[f"F_{k}_o0"] = g(O, 0, j); f[f"F_{k}_do2"] = g(O, 0, j) - g(O, 2, j)
        f[f"F_{k}_r0"] = g(R, 0, j); f[f"F_{k}_dist"] = np.where(j >= 0, np.abs(pm[np.maximum(j, 0)] - pm[s]), np.nan)
    missing = [x for x in NAMES if x not in f]
    assert not missing, missing
    X = np.stack([np.asarray(f[x], np.float32) for x in NAMES], 1)
    X[~np.isfinite(X)] = np.nan
    return X


def scorable(obs_):
    m = obs_ >= 50
    c = np.cumsum(m, 0)
    prev = np.zeros_like(c); prev[1:] = c[:-1]; prev[13:] -= c[:-13]
    return m & (prev >= 9)


saved = rd("sc_NEW2", DAY * 288, (DAY + 1) * 288, np.float32, cols=own)
sc_ok = scorable(obs)
T_LO, T_HI = 48, 285
tt, ss = np.nonzero(sc_ok[T_LO:T_HI + 1] & determined[None]); tt = tt + T_LO
X = inputs(A, obs, tt, ss)
z = gb.decision_function(X)
sv = saved[tt, ss]
d = np.abs(z - sv)
print(f"\nTASK 3. district {DIST}, day {DAY} ({(T0 + pd.Timedelta(days=DAY)).date()}), steps {T_LO}..{T_HI}, stations with chains inside the district:")
print("station-steps rescored from the raw files:", len(z), "; saved score missing there:", int(np.isnan(sv).sum()),
      "; saved score present where I do not score (same steps, same stations):", int((np.isfinite(saved[T_LO:T_HI + 1]) & ~sc_ok[T_LO:T_HI + 1] & determined[None]).sum()))
print("abs difference my score - saved: max", float(np.nanmax(d)), "median", float(np.nanmedian(d)), "share within 1e-4:", float((d < 1e-4).mean()),
      "within 1e-2:", float((d < 1e-2).mean()))
F2 = json.load(open(RES + "/frozen2.json"))["new"]["levels"]
for lv in F2:
    th = F2[lv]["th"]; print("  flags at the", lv, "threshold: mine", int((z >= th).sum()), "saved", int((sv >= th).sum()), "disagree", int(((z >= th) != (sv >= th)).sum()))
res = {"district": DIST, "day": DAY, "n": int(len(z)), "max_abs_diff": float(np.nanmax(d)), "share_within_1e-4": float((d < 1e-4).mean())}

# ---------------- direct leak test: everything after the cut step replaced by garbage, score at the cut step
print("\nLEAK TEST (a)(b): the day's arrays after the cut step are replaced by random values marked as measured;")
print("the usual profile is built from the raw files of the three earlier same weekdays only.")
rng = np.random.default_rng(5)
tr = []
for cut in (60, 100, 150, 200, 250, 285):
    A2 = {k: v.copy() for k, v in A.items()}
    obs2 = obs.copy()
    A2["speed"][cut + 1:] = rng.uniform(3, 80, A2["speed"][cut + 1:].shape).astype(np.float16)
    A2["flow"][cut + 1:] = rng.uniform(0, 900, A2["flow"][cut + 1:].shape).astype(np.float16)
    A2["occ"][cut + 1:] = rng.uniform(0, 0.6, A2["occ"][cut + 1:].shape).astype(np.float16)
    obs2[cut + 1:] = 100
    s_ = np.nonzero(scorable(obs2)[cut] & determined)[0]
    t_ = np.full(len(s_), cut)
    z2 = gb.decision_function(inputs(A2, obs2, t_, s_))
    dd_ = np.abs(z2 - saved[cut, s_])
    tr.append((cut, len(s_), float(np.nanmax(dd_)), int(np.isnan(saved[cut, s_]).sum())))
    print(f"  cut at step {cut} ({cut // 12:02d}:{cut % 12 * 5:02d}): stations scored {len(s_)}, max |score from truncated input - saved score| = {np.nanmax(dd_):.2e}")
res["truncation"] = tr
wtext(f"{W}/rescore_d{DIST:02d}_day{DAY}.json", json.dumps(res, indent=1))
