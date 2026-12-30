"""Inputs of the new model (plan.md section 7) and the step labels. One function builds the inputs from any block of
[steps, stations] arrays, so the archive and the live files go through the same code.
No station identity and no coordinates are used."""
import os
import warnings

import numpy as np
import pandas as pd

from c26 import WORK, NT, DAY, OBS_MIN, PRE_MIN, POST_MIN, stations, alarm_window, rd

warnings.simplefilter("ignore", RuntimeWarning)
HIST = 44                      # steps of history loaded before the first scored step (3 h free-flow window + lags)
FF_STEPS = 36
RAW = ("speed", "occ", "flow", "lvmin", "lvmax", "lomin", "lomax", "lfrel")
NB = ("dn1", "up1", "dn2", "up2", "dn3", "up3")


class Block:
    """Arrays [T, n] (float32, NaN where the station is not measuring) for steps g0..g1-1 and a set of stations."""

    def __init__(self, arrs, obs, usual, S_local, g0):
        """arrs: dict RAW name -> [T, n]; obs: [T, n] uint8; usual: dict speed/occ/flow/spread -> [T, n];
        S_local: DataFrame with lanes, abs_pm and dn1..up3 as local column indices; g0: global step of row 0."""
        self.g0 = g0
        self.meas = obs >= OBS_MIN
        a = {}
        for k in RAW:
            x = np.asarray(arrs[k], dtype=np.float32).copy()
            x[~self.meas] = np.nan
            a[k] = x
        u = {k: np.asarray(v, dtype=np.float32) for k, v in usual.items()}
        a["r"] = a["speed"] / u["speed"]                     # speed / usual
        a["do"] = a["occ"] - u["occ"]                        # occupancy - usual
        a["rf"] = a["flow"] / np.maximum(u["flow"], 1.0)     # flow / usual
        a["z"] = (a["speed"] - u["speed"]) / u["spread"]
        self.a, self.u, self.S = a, u, S_local
        c = np.cumsum(self.meas, axis=0, dtype=np.int32)
        prev12 = np.zeros_like(c)
        prev12[1:] = c[:-1]
        prev12[13:] -= c[:-13]
        self.scorable = self.meas & (prev12 >= 9)            # measuring now and on >= 9 of the 12 steps before
        self.scorable[:12] = False
        # free-flow estimate: highest speed of the last 3 hours
        v = np.where(np.isfinite(a["speed"]), a["speed"], -np.inf)
        ff = v.copy()
        for l in range(1, FF_STEPS):
            ff[l:] = np.maximum(ff[l:], v[:-l])
        ff[~np.isfinite(ff)] = np.nan
        a["ff"] = ff


def load_block(g0, g1, ext, S):
    """Block for global steps [g0, g1) and station columns ext (sorted array of global indices)."""
    lo = max(g0, 0)

    def get(name, dtype=np.float16, fill=np.nan, out=np.float32):
        x = np.full((g1 - g0, len(ext)), fill, out)
        x[lo - g0:] = rd(name, lo, g1, dtype, len(S))[:, ext]
        return x

    arrs = {k: get(k) for k in RAW}
    obs = get("obs", np.uint8, 0, np.uint8)
    usual = {k: get("u_" + k) for k in ("speed", "occ", "flow", "spread")}
    loc = np.full(len(S), -1, np.int64)
    loc[ext] = np.arange(len(ext))
    SL = pd.DataFrame({"lanes": S.lanes.values[ext], "abs_pm": S.abs_pm.values[ext],
                       **{k: np.where(S[k].values[ext] >= 0, loc[np.maximum(S[k].values[ext], 0)], -1) for k in NB}})
    return Block(arrs, obs, usual, SL, g0), loc


def ext_of(own, S):
    """Own stations plus their neighbours (3 hops each way)."""
    e = set(own.tolist())
    for k in NB:
        j = S[k].values[own]
        e |= set(j[j >= 0].tolist())
    return np.array(sorted(e))


def _g(A, ti, si, lag=0):
    t = ti - lag
    bad = (si < 0) | (t < 0)
    out = A[np.where(bad, 0, t), np.where(bad, 0, si)]
    out = out.astype(np.float32, copy=True)
    out[bad] = np.nan
    return out


def build(B, ti, si):
    """Inputs for rows (local step ti, local station si). Returns (X float32 [rows, F], names).
    Names start with the group letter of plan.md section 7 (A speed, B occupancy/flow, C profile, D lanes,
    E first neighbours, F further neighbours)."""
    a, S = B.a, B.S
    cols, names = [], []

    def add(n, x):
        names.append(n)
        cols.append(x.astype(np.float32, copy=False))

    v = [_g(a["speed"], ti, si, l) for l in range(18)]
    for l in range(18):
        add(f"A_v{l}", v[l])
    for l in (1, 2, 3, 6, 12):
        add(f"A_dv{l}", v[0] - v[l])
    last, prev = np.stack(v[:6], 1), np.stack(v[6:12], 1)
    add("A_min30", np.nanmin(last, 1)); add("A_mean30", np.nanmean(last, 1)); add("A_max30", np.nanmax(last, 1))
    add("A_std30", np.nanstd(last, 1)); add("A_mean_prev30", np.nanmean(prev, 1)); add("A_min_prev30", np.nanmin(prev, 1))
    add("A_v0_minus_prev30", v[0] - np.nanmean(prev, 1))
    mx90 = np.nanmax(np.stack(v, 1), 1)
    add("A_max90", mx90); add("A_v0_over_max90", v[0] / mx90)
    ff = _g(a["ff"], ti, si)
    add("A_ff", ff); add("A_v0_over_ff", v[0] / ff)
    g = ti + B.g0
    tod = (g % DAY) * (2 * np.pi / DAY)
    dow = ((g // DAY) + 6) % 7
    add("A_tod_sin", np.sin(tod)); add("A_tod_cos", np.cos(tod)); add("A_dow", dow); add("A_weekend", dow >= 5)
    add("A_lanes", S.lanes.values[si])
    # B occupancy and flow
    o = [_g(a["occ"], ti, si, l) for l in range(12)]
    f = [_g(a["flow"], ti, si, l) for l in range(12)]
    for l in range(12):
        add(f"B_o{l}", o[l])
    for l in range(12):
        add(f"B_f{l}", f[l])
    for l in (1, 2, 3, 6):
        add(f"B_do{l}", o[0] - o[l]); add(f"B_df{l}", f[0] - f[l])
    op, fp = np.nanmean(np.stack(o[6:], 1), 1), np.nanmean(np.stack(f[6:], 1), 1)
    add("B_o0_over_prev30", o[0] / np.maximum(op, 1e-3)); add("B_f0_over_prev30", f[0] / np.maximum(fp, 1.0))
    add("B_omax30", np.nanmax(np.stack(o[:6], 1), 1)); add("B_omean30", np.nanmean(np.stack(o[:6], 1), 1))
    add("B_fmean30", np.nanmean(np.stack(f[:6], 1), 1)); add("B_fmin30", np.nanmin(np.stack(f[:6], 1), 1))
    # C profile
    add("C_uv", _g(B.u["speed"], ti, si)); add("C_uo", _g(B.u["occ"], ti, si)); add("C_uf", _g(B.u["flow"], ti, si))
    add("C_spread", _g(B.u["spread"], ti, si))
    r = {l: _g(a["r"], ti, si, l) for l in (0, 1, 2, 3, 6, 11)}
    for l in r:
        add(f"C_r{l}", r[l])
    add("C_dr2", r[0] - r[2]); add("C_dr6", r[0] - r[6]); add("C_z0", _g(a["z"], ti, si)); add("C_z2", _g(a["z"], ti, si, 2))
    do = {l: _g(a["do"], ti, si, l) for l in (0, 1, 2, 3, 6)}
    rf = {l: _g(a["rf"], ti, si, l) for l in (0, 1, 2, 3, 6)}
    for l in do:
        add(f"C_do{l}", do[l])
    for l in rf:
        add(f"C_rf{l}", rf[l])
    add("C_ddo2", do[0] - do[2]); add("C_drf2", rf[0] - rf[2])
    # D lanes
    for k in ("lvmin", "lvmax", "lomin", "lomax", "lfrel"):
        x = {l: _g(a[k], ti, si, l) for l in (0, 1, 2, 3, 6)}
        for l in x:
            add(f"D_{k}{l}", x[l])
        add(f"D_{k}_d2", x[0] - x[2]); add(f"D_{k}_d6", x[0] - x[6])
        if k == "lvmin":
            lv0 = x
        if k == "lvmax":
            for l in (0, 2, 6):
                add(f"D_lvspread{l}", x[l] - lv0[l])
        if k == "lomin":
            lo0 = x
        if k == "lomax":
            for l in (0, 2, 6):
                add(f"D_lospread{l}", x[l] - lo0[l])
    # E first neighbours
    pm = S.abs_pm.values
    keep = {}
    for nb in ("dn1", "up1"):
        j = S[nb].values[si]
        xv = {l: _g(a["speed"], ti, j, l) for l in (0, 1, 2, 3, 6)}
        xo = {l: _g(a["occ"], ti, j, l) for l in (0, 1, 2, 3, 6)}
        xf = {l: _g(a["flow"], ti, j, l) for l in (0, 1, 2, 3, 6)}
        for l in xv:
            add(f"E_{nb}_v{l}", xv[l])
        for l in xo:
            add(f"E_{nb}_o{l}", xo[l])
        for l in xf:
            add(f"E_{nb}_f{l}", xf[l])
        add(f"E_{nb}_dv2", xv[0] - xv[2]); add(f"E_{nb}_do2", xo[0] - xo[2]); add(f"E_{nb}_df2", xf[0] - xf[2])
        add(f"E_{nb}_r0", _g(a["r"], ti, j)); add(f"E_{nb}_r2", _g(a["r"], ti, j, 2)); add(f"E_{nb}_do0", _g(a["do"], ti, j))
        add(f"E_{nb}_rf0", _g(a["rf"], ti, j))
        add(f"E_{nb}_dist", np.where(j >= 0, np.abs(pm[np.maximum(j, 0)] - pm[si]), np.nan))
        keep[nb] = (xv, xo, xf)
    dv, do_, df_ = keep["dn1"]
    uv, uo, uf = keep["up1"]
    add("E_v0_own_dn", v[0] - dv[0]); add("E_v0_own_up", v[0] - uv[0]); add("E_v0_up_dn", uv[0] - dv[0])
    add("E_dv2_own_dn", (v[0] - v[2]) - (dv[0] - dv[2])); add("E_dv2_up_dn", (uv[0] - uv[2]) - (dv[0] - dv[2]))
    add("E_f0_own_dn", f[0] - df_[0]); add("E_f0_up_own", uf[0] - f[0])
    # California quantities: section station -> downstream, and section upstream -> station
    add("E_occdf_dn", o[0] - do_[0]); add("E_occrdf_dn", (o[0] - do_[0]) / np.maximum(o[0], 1e-3))
    add("E_docctd_dn", (do_[2] - do_[0]) / np.maximum(do_[2], 1e-3))
    add("E_occdf_up", uo[0] - o[0]); add("E_occrdf_up", (uo[0] - o[0]) / np.maximum(uo[0], 1e-3))
    add("E_docctd_up", (o[2] - o[0]) / np.maximum(o[2], 1e-3))
    add("E_occdf_dn_d2", (o[0] - do_[0]) - (o[2] - do_[2])); add("E_occdf_up_d2", (uo[0] - o[0]) - (uo[2] - o[2]))
    # F further neighbours
    for nb in ("dn2", "up2", "dn3", "up3"):
        j = S[nb].values[si]
        x0, x2 = _g(a["speed"], ti, j), _g(a["speed"], ti, j, 2)
        y0, y2 = _g(a["occ"], ti, j), _g(a["occ"], ti, j, 2)
        add(f"F_{nb}_v0", x0); add(f"F_{nb}_dv2", x0 - x2); add(f"F_{nb}_o0", y0); add(f"F_{nb}_do2", y0 - y2)
        add(f"F_{nb}_r0", _g(a["r"], ti, j))
        add(f"F_{nb}_dist", np.where(j >= 0, np.abs(pm[np.maximum(j, 0)] - pm[si]), np.nan))
    X = np.stack(cols, 1)
    X[~np.isfinite(X)] = np.nan
    return X, names


def add_G(X, names, si_global):
    """Append the station-character constants (group G) of the rows' stations."""
    z = np.load(os.path.join(WORK, "station_stats.npz"))
    return np.concatenate([X, z["x"][si_global].astype(X.dtype)], 1), list(names) + [str(n) for n in z["names"]]


def labels(i0, i1, cols, post=POST_MIN):
    """uint8 [i1-i0, N] for steps i0..i1-1: 0 negative, 1 positive, 2 unclear. Only columns in `cols` are filled.
    post: last minute after the recorded time that is positive; steps after it up to +30 min become unclear."""
    S = stations()
    N = len(S)
    Y = np.where(rd("buffer", i0, i1, bool, N), 2, 0).astype(np.uint8)
    C = pd.read_csv(os.path.join(WORK, "crashes.csv"), keep_default_na=False)
    z = np.load(os.path.join(WORK, "pairs.npz"))
    tc = C.tmin.values[z["ci"]]
    lo, hi = alarm_window(tc, PRE_MIN, post)
    lo2, hi2 = alarm_window(tc, PRE_MIN, POST_MIN)
    for s, a, b, b2 in zip(z["si"], lo, hi, hi2):
        if b2 < i0 or a >= i1 or not cols[s]:
            continue
        Y[max(a - i0, 0):max(b2 - i0 + 1, 0), s] = np.maximum(Y[max(a - i0, 0):max(b2 - i0 + 1, 0), s], 2)
    for s, a, b in zip(z["si"], lo, hi):
        if b < i0 or a >= i1 or not cols[s]:
            continue
        Y[max(a - i0, 0):max(b - i0 + 1, 0), s] = 1
    return Y
