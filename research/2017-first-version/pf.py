"""Profile-free inputs (plan.md section 12). The same function builds them from the 2017 grid and from the live
files: it only needs a speed matrix [steps, stations], the neighbour indices and the clock of each row."""
import numpy as np

from common import _g

FF_MAX = 36          # steps (3 hours) for the free-flow estimate
HIST = 12            # steps (60 minutes) a station must have to be scored


def pf_names(with_ff):
    n = [f"v{l}" for l in range(12)] + ["d1", "d2", "d3", "d6", "min30", "mean30", "max30", "std30", "mean_prev30",
                                         "min_prev30", "v0_minus_prev30", "max60", "v0_over_max60"]
    if with_ff:
        n += ["ff", "v0_over_ff", "v0_minus_ff", "ff_steps"]
    for nb in ("dn1", "up1"):
        n += [f"{nb}_v{l}" for l in (0, 1, 2, 3, 6)] + [f"{nb}_d2", f"{nb}_dist", f"{nb}_max60"]
    n += ["dn2_v0", "dn2_d2", "up2_v0", "up2_d2", "v0_own_dn1", "v0_own_up1", "d2_own_dn1", "d2_up1_dn1",
          "v0_up1_dn1", "tod_sin", "tod_cos", "dow", "weekend", "lanes"]
    return n


def pf_features(V, ti, si, nb, abs_pm, lanes, tod_step, dow, H=None, with_ff=True):
    """V: [steps, stations] mph (NaN = missing). ti, si: row -> step and station index.
    nb: dict dn1/up1/dn2/up2 -> station index array (-1 = none). tod_step: 0..287, dow: Monday = 0 (per row).
    H: steps of own history to use for the free-flow estimate (per row, 12..36)."""
    import warnings
    warnings.simplefilter("ignore", RuntimeWarning)
    v = np.stack([_g(V, ti, si, l) for l in range(12)], 1)
    mx60 = np.nanmax(v, 1)
    cols = [v[:, j] for j in range(12)]
    cols += [v[:, 0] - v[:, 1], v[:, 0] - v[:, 2], v[:, 0] - v[:, 3], v[:, 0] - v[:, 6],
             np.nanmin(v[:, :6], 1), np.nanmean(v[:, :6], 1), np.nanmax(v[:, :6], 1), np.nanstd(v[:, :6], 1),
             np.nanmean(v[:, 6:], 1), np.nanmin(v[:, 6:], 1), v[:, 0] - np.nanmean(v[:, 6:], 1), mx60,
             v[:, 0] / mx60]
    if with_ff:
        ff = mx60.copy()
        for l in range(12, FF_MAX):
            x = _g(V, ti, si, l)
            x[l >= H] = np.nan
            ff = np.fmax(ff, x)
        cols += [ff, v[:, 0] / ff, v[:, 0] - ff, H.astype(np.float32)]
    keep = {}
    for name in ("dn1", "up1"):
        j = nb[name][si]
        x = {l: _g(V, ti, j, l) for l in (0, 1, 2, 3, 6)}
        d2 = x[0] - x[2]
        dist = np.where(j >= 0, np.abs(abs_pm[np.maximum(j, 0)] - abs_pm[si]), np.nan).astype(np.float32)
        m = x[0].copy()
        for l in range(1, 12):
            m = np.fmax(m, x[l] if l in x else _g(V, ti, j, l))
        cols += [x[l] for l in (0, 1, 2, 3, 6)] + [d2, dist, m]
        keep[name] = (x[0], d2)
    for name in ("dn2", "up2"):
        j = nb[name][si]
        x0 = _g(V, ti, j, 0)
        cols += [x0, x0 - _g(V, ti, j, 2)]
    d2own = v[:, 0] - v[:, 2]
    tod = tod_step * (2 * np.pi / 288)
    cols += [v[:, 0] - keep["dn1"][0], v[:, 0] - keep["up1"][0], d2own - keep["dn1"][1],
             keep["up1"][1] - keep["dn1"][1], keep["up1"][0] - keep["dn1"][0],
             np.sin(tod), np.cos(tod), dow.astype(np.float32), (dow >= 5).astype(np.float32),
             lanes[si].astype(np.float32)]
    return np.stack(cols, 1).astype(np.float32)


def chain(fwy, direction, abs_pm, ok):
    """Up/downstream neighbours among the stations with ok = True. Travel goes to larger postmile for N and E."""
    n = len(fwy)
    nb = {k: np.full(n, -1, np.int64) for k in ("dn1", "up1", "dn2", "up2")}
    idx = np.nonzero(ok)[0]
    key = np.array([f"{f}|{d}" for f, d in zip(fwy[idx], direction[idx])], dtype=object)
    order = np.lexsort((abs_pm[idx], key))
    idx, key = idx[order], key[order]
    start = np.r_[0, np.nonzero(key[1:] != key[:-1])[0] + 1, len(idx)]
    for a, b in zip(start[:-1], start[1:]):
        o = idx[a:b]
        if str(key[a]).split("|")[1] in ("S", "W"):
            o = o[::-1]
        nb["dn1"][o[:-1]] = o[1:]
        nb["up1"][o[1:]] = o[:-1]
        nb["dn2"][o[:-2]] = o[2:]
        nb["up2"][o[2:]] = o[:-2]
    return nb
