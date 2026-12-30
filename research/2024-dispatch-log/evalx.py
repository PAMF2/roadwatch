"""Labels, masks and measures (plan.md sections 3, 5, 6). Used by validation, the sealed test and reports."""
import os

import numpy as np

from common import (WORK, SPANS, WEEK, D_NEAR, D_ANY, PRE, POST, ANY_MIN, STRICT_MIN, EPOCH, incidents, mm,
                    near_pairs, paint, sensors, sun_up, win_steps, alarm_keys)
import pandas as pd

NB = 1000


class Ctx:
    pass


def context(span, build=False):
    """Masks and event tables of a span. Built once and cached."""
    g0, g1 = SPANS[span]
    T = g1 - g0
    p = os.path.join(WORK, f"ctx_{span}")
    s = sensors()
    N = len(s)
    c = Ctx()
    c.span, c.g0, c.g1, c.T, c.N = span, g0, g1, T, N
    if not os.path.exists(p + "_ev.csv"):
        if not build:
            raise RuntimeError("context not built: " + span)
        inc = incidents()
        tr = inc.tmin.values - g0 * 5.0                       # minutes from the start of the span
        sel = (tr > -ANY_MIN - 10) & (tr < T * 5 + ANY_MIN + 10)
        inc, tr = inc[sel].reset_index(drop=True), tr[sel]
        rep = ~np.isnan(np.asarray(mm("V")[g0:g1]))
        np.save(p + "_rep.npy", rep)
        ii, ss, _ = near_pairs(inc, s, D_ANY, False)
        glo, ghi = win_steps(tr[ii], -ANY_MIN, ANY_MIN)
        busy = np.zeros((T, N), bool)
        paint(busy, ss, glo, ghi)
        np.save(p + "_busy.npy", busy)
        del busy
        col = inc[inc.col == 1].reset_index(drop=True)
        tc = col.tmin.values - g0 * 5.0
        ii, ss, _ = near_pairs(col, s, D_NEAR, True)
        nearcol = np.zeros((T, N), bool)
        glo, ghi = win_steps(tc[ii], -STRICT_MIN, STRICT_MIN)
        paint(nearcol, ss, glo, ghi)
        np.save(p + "_nearcol.npy", nearcol)
        del nearcol
        pos = np.zeros((T, N), bool)
        glo, ghi = win_steps(tc[ii], -5.0, POST)
        paint(pos, ss, glo, ghi)
        np.save(p + "_pos.npy", pos)
        del pos
        # events of the span: second-label incidents (collisions are a subset), logged inside the span
        ev = inc[(inc.l2 == 1) & (inc.tmin >= g0 * 5) & (inc.tmin < g1 * 5)].reset_index(drop=True)
        te = ev.tmin.values - g0 * 5.0
        ii, ss, dd = near_pairs(ev, s, D_NEAR, True)
        lo, hi = win_steps(te[ii], -PRE, POST)
        lo0, _ = win_steps(te[ii], 0.0, POST)
        loc, hic = np.clip(lo, 0, T - 1), np.clip(hi, 0, T - 1)
        cs = np.vstack([np.zeros((1, N), np.int32), np.cumsum(rep, 0, dtype=np.int32)])
        nrep = cs[hic + 1, ss] - cs[loc, ss]
        del cs
        live = nrep >= 6
        ev["n_near"] = np.bincount(ii, minlength=len(ev))
        ev["n_live"] = np.bincount(ii[live], minlength=len(ev))
        ii, ss, dd, lo, lo0, hi = ii[live], ss[live], dd[live], lo[live], lo0[live], hi[live]
        near_s = np.full(len(ev), -1, np.int64)
        order = np.argsort(-dd)                                # nearest last, so it wins
        near_s[ii[order]] = ss[order]
        ev["nearest"] = near_s
        when = EPOCH + pd.to_timedelta(ev.tmin.values, unit="m")
        ev["day"] = (te // 1440).astype(int)
        hr = when.hour.values
        ev["rush"] = ((when.dayofweek.values < 5) & (((hr >= 6) & (hr < 10)) | ((hr >= 15) & (hr < 19)))).astype(int)
        ev["sun"] = sun_up(ev.lat.values, ev.lon.values, when).astype(int)
        ev["trel"] = te
        ev.drop(columns=["desc"]).to_csv(p + "_ev.csv", index=False, lineterminator="\n")
        np.savez(p + "_pairs.npz", e=ii, s=ss, d=dd, lo=lo, lo0=lo0, hi=hi)
    c.ev = pd.read_csv(p + "_ev.csv")
    z = np.load(p + "_pairs.npz")
    c.pe, c.ps, c.pd, c.lo, c.lo0, c.hi = z["e"], z["s"], z["d"], z["lo"], z["lo0"], z["hi"]
    c.rep = np.load(p + "_rep.npy", mmap_mode="r")
    c.busy = np.load(p + "_busy.npy")                     # in memory: random look-ups in a mapped file are slow
    c.nearcol = np.load(p + "_nearcol.npy")
    c.inr = c.ev.n_live.values > 0
    c.col = c.ev["col"].values == 1
    rep = np.asarray(c.rep)
    c.rep_day = rep.reshape(T // 288, 288, N).sum((1, 2)) / 288.0                 # sensor-days per day
    c.clear_day = (rep & ~np.asarray(c.busy)).reshape(T // 288, 288, N).sum((1, 2)) / 288.0
    c.rep_s = rep.sum(0)
    return c


def measure(keys, c, shifts=None):
    """All per-event and per-day quantities for one set of alarms (sorted keys s * T + t)."""
    T = c.T
    sa, ta = keys // T, keys % T
    nE = len(c.ev)
    r = {"n_alarms": len(keys)}
    fa = ~c.busy[ta, sa] if len(keys) else np.zeros(0, bool)
    st = ~c.nearcol[ta, sa] if len(keys) else np.zeros(0, bool)
    nd = T // 288
    r["fa_day"] = np.bincount(ta[fa] // 288, minlength=nd).astype(float)
    r["strict_day"] = np.bincount(ta[st] // 288, minlength=nd).astype(float)
    r["alarm_day"] = np.bincount(ta // 288, minlength=nd).astype(float)
    r["fa_rate"] = r["fa_day"].sum() / c.clear_day.sum()
    r["strict_rate"] = r["strict_day"].sum() / c.rep_day.sum()
    r["alarm_rate"] = len(keys) / c.rep_day.sum()
    r["match_col"] = int((~st).sum())
    base = c.ps * T

    def hits(lo, hi):
        ok = (hi >= 0) & (lo < T) & (hi >= lo)
        lo, hi = np.clip(lo, 0, T - 1), np.clip(hi, 0, T - 1)
        i0 = np.searchsorted(keys, base + lo, "left")
        i1 = np.searchsorted(keys, base + hi, "right")
        h = (i1 > i0) & ok
        first = np.where(h, keys[np.minimum(i0, max(len(keys) - 1, 0))] % T if len(keys) else 0, T + 10)
        return h, first

    h, first = hits(c.lo, c.hi)
    det = np.bincount(c.pe, h, minlength=nE) > 0
    f = np.full(nE, T + 10, np.int64)
    np.minimum.at(f, c.pe, first)
    r["det"] = det
    r["delay"] = np.where(det, 5.0 * (f + 1) - c.ev.trel.values, np.nan)
    h0, _ = hits(c.lo0, c.hi)
    r["det0"] = np.bincount(c.pe, h0, minlength=nE) > 0
    # no skill a2: the same alarms against the events moved by whole weeks
    a2h, a2n = np.zeros(nE), np.zeros(nE)
    a2h0 = np.zeros(nE)
    for sh in (shifts if shifts is not None else [k * WEEK for k in (-3, -2, -1, 1, 2, 3)]):
        lo, hi, lo0 = c.lo + sh, c.hi + sh, c.lo0 + sh
        if hasattr(c, "span_lo"):                              # live: each station has its own scored span
            inside = (lo >= c.span_lo[c.ps]) & (hi <= c.span_hi[c.ps])
        else:
            inside = (lo >= 0) & (hi < T)
        hk, _ = hits(np.where(inside, lo, 1), np.where(inside, hi, 0))
        hk0, _ = hits(np.where(inside, lo0, 1), np.where(inside, hi, 0))
        ev_in = np.bincount(c.pe, inside, minlength=nE) > 0
        a2n += ev_in
        a2h += np.bincount(c.pe, hk, minlength=nE) > 0
        a2h0 += np.bincount(c.pe, hk0, minlength=nE) > 0
    r["a2h"], r["a2n"], r["a2h0"] = a2h, a2n, a2h0
    # no skill a1: the same number of alarms per sensor at random steps (closed form)
    n_s = np.bincount(sa, minlength=c.N).astype(float)
    with np.errstate(divide="ignore", invalid="ignore"):
        lam = np.where(c.rep_s > 0, n_s / np.maximum(c.rep_s, 1), 0.0)

    def a1(lo):
        w = np.clip(c.hi, 0, T - 1) - np.clip(lo, 0, T - 1) + 1
        logq = np.log1p(-np.minimum(lam[c.ps], 0.999)) * w
        return 1.0 - np.exp(np.bincount(c.pe, logq, minlength=nE))

    r["a1"], r["a10"] = a1(c.lo), a1(c.lo0)
    return r


def flags_of(S, th):
    with np.errstate(invalid="ignore"):
        return S >= th


def share(det, sel):
    return float(det[sel].mean()) if sel.any() else float("nan")


def boot_share(c, sel, arrs, by="day", rng=None):
    """Bootstrap of sums over events. arrs: list of per-event arrays; returns (NB, len(arrs)) sums and counts."""
    rng = rng or np.random.default_rng(7)
    grp = c.ev.day.values if by == "day" else c.ev.nearest.values
    g = grp[sel]
    u, inv = np.unique(g, return_inverse=True)
    G = len(u)
    per = np.stack([np.bincount(inv, np.asarray(a, float)[sel], minlength=G) for a in arrs] +
                   [np.bincount(inv, minlength=G).astype(float)], 1)       # (G, k+1)
    idx = rng.integers(0, G, (NB, G))
    return per[idx].sum(1)                                                 # (NB, k+1)


def ci(x):
    return [float(np.nanpercentile(x, 2.5)), float(np.nanpercentile(x, 97.5))]


def summary(r, c, sel, with_boot=True):
    """Numbers for one alarm set over the events in sel (bool over c.ev)."""
    n = int(sel.sum())
    o = {"n": n, "det": int(r["det"][sel].sum()), "share": share(r["det"], sel), "share0": share(r["det0"], sel),
         "a2": float(r["a2h"][sel].sum() / max(r["a2n"][sel].sum(), 1)),
         "a2_0": float(r["a2h0"][sel].sum() / max(r["a2n"][sel].sum(), 1)),
         "a1": float(r["a1"][sel].mean()) if n else float("nan"),
         "a1_0": float(r["a10"][sel].mean()) if n else float("nan")}
    d = r["delay"][sel]
    d = d[np.isfinite(d)]
    if len(d):
        o["delay_q"] = [float(x) for x in np.percentile(d, [25, 50, 75])]
        o["before_log"] = float((d < 0).mean())
        o["delay_hist"] = np.histogram(d, bins=np.arange(-15, 36, 5))[0].tolist()
    if with_boot and n:
        for by in ("day", "sensor"):
            b = boot_share(c, sel, [r["det"], r["det0"], r["a2h"], r["a2n"]], by)
            o[f"ci_{by}"] = ci(b[:, 0] / b[:, 4])
            o[f"ci0_{by}"] = ci(b[:, 1] / b[:, 4])
            o[f"ci_minus_a2_{by}"] = ci(b[:, 0] / b[:, 4] - b[:, 2] / np.maximum(b[:, 3], 1))
    return o


def rates(r, c):
    rng = np.random.default_rng(11)
    nd = len(c.rep_day)
    idx = rng.integers(0, nd, (NB, nd))
    return {"alarms": r["n_alarms"], "fa_rate": float(r["fa_rate"]), "strict_rate": float(r["strict_rate"]),
            "alarm_rate": float(r["alarm_rate"]),
            "fa_ci": ci(r["fa_day"][idx].sum(1) / c.clear_day[idx].sum(1)),
            "strict_ci": ci(r["strict_day"][idx].sum(1) / c.rep_day[idx].sum(1)),
            "false_main": int(r["fa_day"].sum()), "false_strict": int(r["strict_day"].sum()),
            "match_col": r["match_col"],
            "match_share": float(r["match_col"] / max(r["n_alarms"], 1))}


def paired(ra, rb, c, sel, by="day"):
    b = boot_share(c, sel, [ra["det"], rb["det"]], by)
    return ci(b[:, 0] / b[:, 2] - b[:, 1] / b[:, 2])


def load_score(name, span, mode="r"):
    g0, g1 = SPANS[span]
    n = len(sensors())
    p = os.path.join(WORK, f"score_{name}_{span}.f16")
    if mode == "w+" and os.path.exists(p):
        mode = "r+"
    return np.memmap(p, dtype=np.float16, mode=mode, shape=(g1 - g0, n))


def grid_for(S, n=48, lo=5e-6, hi=0.08):
    """Thresholds = upper-tail quantiles of the scores, log-spaced tail shares."""
    x = np.asarray(S[::3]).ravel()
    x = x[np.isfinite(x)].astype(np.float32)
    qs = 1.0 - np.geomspace(hi, lo, n)
    return np.unique(np.quantile(x, qs))


def sparse_onsets(key, T, k=1, mask_fn=None):
    """key: sorted keys s * T + t of the steps with score >= threshold. Same result as
    alarm_keys(persist(flags, k) & mask): persistence, then an optional confirmation mask, then run starts."""
    if not len(key):
        return key
    if k > 1:
        brk = np.r_[True, np.diff(key) != 1] | (key % T == 0)          # a new run of consecutive steps
        idx = np.arange(len(key))
        start = np.maximum.accumulate(np.where(brk, idx, 0))
        key = key[idx - start >= k - 1]
    if mask_fn is not None and len(key):
        key = key[mask_fn(key)]
    if not len(key):
        return key
    d = np.diff(key)
    prev_close = np.r_[False, (d <= 6) & (key[1:] // T == key[:-1] // T)]
    return key[~prev_close]


class Cands:
    """The steps of one score array above a cut, held sparsely (little memory): sorted keys and scores."""

    def __init__(self, name, span, cut):
        S = load_score(name, span)
        self.T, self.N = S.shape
        ks, zs = [], []
        with np.errstate(invalid="ignore"):
            for a in range(0, self.T, 720):
                x = np.asarray(S[a:a + 720], np.float32)
                t, s = np.nonzero(x >= cut)
                ks.append(s.astype(np.int64) * self.T + t + a)
                zs.append(x[t, s])
        key, z = np.concatenate(ks), np.concatenate(zs)
        o = np.argsort(key, kind="stable")
        self.key, self.z, self.cut = key[o], z[o], cut

    def keys_ge(self, th):
        return self.key[self.z >= th]

    def alarms(self, th, k=1, mask_fn=None):
        return sparse_onsets(self.keys_ge(th), self.T, k, mask_fn)


def chunk_alarms(T, N, flag_fn, k=1):
    """Alarms from a function giving the flagged steps of rows a..b-1 as a bool array (dense in chunks only)."""
    ks = []
    for a in range(0, T, 720):
        t, s = np.nonzero(flag_fn(a, min(a + 720, T)))
        ks.append(s.astype(np.int64) * T + t + a)
    return sparse_onsets(np.sort(np.concatenate(ks)), T, k)


def member(sorted_keys, q):
    if not len(sorted_keys):
        return np.zeros(len(q), bool)
    j = np.minimum(np.searchsorted(sorted_keys, q), len(sorted_keys) - 1)
    return sorted_keys[j] == q


def persist(f, k):
    if k <= 1:
        return f
    g = f.copy()
    for j in range(1, k):
        g[j:] &= f[:-j]
        g[:j] = False
    return g


def sweep(name, span, c, ths, k=1, sel=None):
    """Curve over thresholds: (threshold, fa_rate, strict_rate, share wide, share narrow, a2, a1)."""
    sel = (c.inr & c.col) if sel is None else sel
    cd = Cands(name, span, float(np.min(ths)))
    out = []
    for th in ths:
        r = measure(cd.alarms(th, k), c)
        out.append((float(th), float(r["fa_rate"]), float(r["strict_rate"]), share(r["det"], sel),
                    share(r["det0"], sel), float(r["a2h"][sel].sum() / max(r["a2n"][sel].sum(), 1)),
                    float(r["a1"][sel].mean())))
    return np.array(out)


def pick(curve, target):
    """Row of the curve with most detections at a false-alarm rate <= target (None if none)."""
    ok = curve[:, 1] <= target
    if not ok.any():
        return None
    j = np.nonzero(ok)[0]
    return curve[j[np.argmax(curve[j, 3])]]
