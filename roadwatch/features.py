"""Live inputs of the model: the same arithmetic as the research code that trained it.

One row is one (station, 5-minute step). The inputs come in groups, named by their first letter:
A speed history, B occupancy and flow, C comparison with the station's usual profile, E the first station up- and
downstream, F the second and third. Group D (single lanes) is not built: the live feed has no lane values, and a
model that asks for it is refused by `model.py`. No station identity and no coordinates are used.

`build` is a line-by-line copy of the research function (`f26.py`); `tests/test_equality.py` checks that scores
made from it equal the research scorer's to 1e-6. Do not "tidy" the arithmetic without re-running that test.
"""
import warnings

import numpy as np

from .common import DAY, OBS_MIN

warnings.simplefilter("ignore", RuntimeWarning)          # all-NaN slices are expected (stations not measuring)
FF_STEPS = 36                                             # free-flow speed = highest speed of the last 3 hours
NEIGHBOURS = ("dn1", "up1", "dn2", "up2", "dn3", "up3")


class Block:
    """Arrays [T, n] for consecutive steps g0, g0+1, ... and a set of stations, ready for `build`.

    speed, flow, occ: float [T, n]; obs: % observed [T, n]; usual: dict speed / occ / flow / spread -> [T, n];
    lanes, abs_pm: [n]; nb: dict dn1..up3 -> [n] column of the neighbour inside this block (-1 = none)."""

    def __init__(self, speed, flow, occ, obs, usual, lanes, abs_pm, nb, g0):
        self.g0 = g0
        self.meas = obs >= OBS_MIN
        a = {}
        for k, x in (("speed", speed), ("occ", occ), ("flow", flow)):
            x = np.asarray(x, dtype=np.float32).copy()
            x[~self.meas] = np.nan                        # values PeMS filled in do not react: treat as missing
            a[k] = x
        u = {k: np.asarray(v, dtype=np.float32) for k, v in usual.items()}
        a["r"] = a["speed"] / u["speed"]                  # speed / usual
        a["do"] = a["occ"] - u["occ"]                     # occupancy - usual
        a["rf"] = a["flow"] / np.maximum(u["flow"], 1.0)  # flow / usual
        a["z"] = (a["speed"] - u["speed"]) / u["spread"]
        self.a, self.u = a, u
        self.lanes, self.abs_pm, self.nb = lanes, abs_pm, nb
        c = np.cumsum(self.meas, axis=0, dtype=np.int32)
        prev12 = np.zeros_like(c)
        prev12[1:] = c[:-1]
        prev12[13:] -= c[:-13]
        self.scorable = self.meas & (prev12 >= 9)         # measuring now and on >= 9 of the 12 steps before
        self.scorable[:12] = False
        v = np.where(np.isfinite(a["speed"]), a["speed"], -np.inf)
        ff = v.copy()
        for lag in range(1, FF_STEPS):
            ff[lag:] = np.maximum(ff[lag:], v[:-lag])
        ff[~np.isfinite(ff)] = np.nan
        a["ff"] = ff


def _g(A, ti, si, lag=0):
    """A[ti - lag, si] as float32, NaN where the station (si < 0) or the step does not exist."""
    t = ti - lag
    bad = (si < 0) | (t < 0)
    out = A[np.where(bad, 0, t), np.where(bad, 0, si)]
    out = out.astype(np.float32, copy=True)
    out[bad] = np.nan
    return out


def build(B, ti, si):
    """Inputs for rows (step ti, station si), both as positions inside the block. Returns (X [rows, F], names)."""
    a = B.a
    cols, names = [], []

    def add(n, x):
        names.append(n)
        cols.append(x.astype(np.float32, copy=False))

    # A speed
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
    dow = ((g // DAY) + 6) % 7                            # Monday = 0 (step 0 is a Sunday)
    add("A_tod_sin", np.sin(tod)); add("A_tod_cos", np.cos(tod)); add("A_dow", dow); add("A_weekend", dow >= 5)
    add("A_lanes", B.lanes[si])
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
    # C usual profile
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
    # E first neighbours
    pm = B.abs_pm
    keep = {}
    for nb in ("dn1", "up1"):
        j = B.nb[nb][si]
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
    # the quantities of the classic California algorithm: station -> downstream, upstream -> station
    add("E_occdf_dn", o[0] - do_[0]); add("E_occrdf_dn", (o[0] - do_[0]) / np.maximum(o[0], 1e-3))
    add("E_docctd_dn", (do_[2] - do_[0]) / np.maximum(do_[2], 1e-3))
    add("E_occdf_up", uo[0] - o[0]); add("E_occrdf_up", (uo[0] - o[0]) / np.maximum(uo[0], 1e-3))
    add("E_docctd_up", (o[2] - o[0]) / np.maximum(o[2], 1e-3))
    add("E_occdf_dn_d2", (o[0] - do_[0]) - (o[2] - do_[2])); add("E_occdf_up_d2", (uo[0] - o[0]) - (uo[2] - o[2]))
    # F further neighbours
    for nb in ("dn2", "up2", "dn3", "up3"):
        j = B.nb[nb][si]
        x0, x2 = _g(a["speed"], ti, j), _g(a["speed"], ti, j, 2)
        y0, y2 = _g(a["occ"], ti, j), _g(a["occ"], ti, j, 2)
        add(f"F_{nb}_v0", x0); add(f"F_{nb}_dv2", x0 - x2); add(f"F_{nb}_o0", y0); add(f"F_{nb}_do2", y0 - y2)
        add(f"F_{nb}_r0", _g(a["r"], ti, j))
        add(f"F_{nb}_dist", np.where(j >= 0, np.abs(pm[np.maximum(j, 0)] - pm[si]), np.nan))
    X = np.stack(cols, 1)
    X[~np.isfinite(X)] = np.nan
    return X, names


def block_columns(own, S):
    """Own stations plus every neighbour they look at (sorted row numbers of the station table)."""
    e = set(own.tolist())
    for k in NEIGHBOURS:
        j = S[k].values[own]
        e |= set(j[j >= 0].tolist())
    return np.array(sorted(e))
