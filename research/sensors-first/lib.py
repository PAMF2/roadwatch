"""Shared code of the 'sensors first' study (plan.md). Reads the earlier study's files with plain file reads."""
import json
import os

os.environ.setdefault("OMP_NUM_THREADS", "4")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "4")
os.environ.setdefault("MKL_NUM_THREADS", "4")

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "work")
XT = os.path.normpath(os.path.join(ROOT, "..", "2024-dispatch-log")).replace(os.sep, "/")
XW = XT + "/work"
EPOCH = pd.Timestamp("2024-09-01 00:00")
DAY, WEEK = 288, 2016
T_ALL = 122 * DAY
SPANS = {"nov": (61 * DAY, 91 * DAY, "val"), "dec": (91 * DAY, 122 * DAY, "test")}
LOG_END = T_ALL * 5.0                 # minutes from EPOCH: the log ends 31 Dec 2024 24:00
M = 1_000_000.0                       # key = sensor * M + minutes + 1000
R_EARTH = 6371008.8
GAP_MI = 3.0 / 1.609344
KM = 1.609344
D_SILENT, PRE_SILENT = 3000.0, 90.0
D_FOLLOW, D_WIDE = 800.0, 3000.0
HS = (15, 30, 60, 120)
GS = (5, 0, 10)
SHIFTS = (-3, -2, -1, 1, 2, 3)
NBOOT = 2000
SLOW = 0.8
GROUPS = ("collision", "hazard", "animal", "debris", "fire", "closure", "roadwork", "weather", "other")


def write_text(path, s):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(s)


def write_json(path, o):
    write_text(path, json.dumps(o, indent=1, default=float))


def read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def sensors():
    return pd.read_csv(XW + "/sensors.csv")


N = 8601


def rows(name, g0, g1, cols=None):
    """float32 (g1 - g0, N) of a time-major float16 file of the earlier study (V O Q PV PO PQ), steps from EPOCH."""
    a = np.fromfile(f"{XW}/{name}.f16", dtype=np.float16, count=(g1 - g0) * N, offset=g0 * N * 2).reshape(g1 - g0, N)
    if cols is not None:
        a = a[:, cols]
    return a.astype(np.float32)


def score(name, span):
    """float16 (T, N) score array of a span (whole file; 150 MB)."""
    g0, g1, tag = SPANS[span]
    return np.fromfile(f"{XW}/score_{name}_{tag}.f16", dtype=np.float16).reshape(g1 - g0, N)


# ---------------------------------------------------------------- log
def group_of(desc):
    d = desc.lower()
    if "collision" in d or "hit and run" in d:
        return "collision"
    if d == "1125-traffic hazard":
        return "hazard"
    if "animal" in d:
        return "animal"
    if "object flying" in d or "spill" in d:
        return "debris"
    if "fire" in d:
        return "fire"
    if "closure" in d or "sig alert" in d or "traffic break" in d:
        return "closure"
    if "construction" in d or "maintenance" in d or "1184" in d:
        return "roadwork"
    if any(w in d for w in ("1013", "flood", "fog", "wind", "snow", "slide", "chains", "escort", "snofl")):
        return "weather"
    return "other"


def incidents():
    i = pd.read_csv(XW + "/incidents.csv")
    i["grp"] = i.desc.astype(str).map(group_of)
    i["dir"] = i["dir"].fillna("")
    return i


def xyz(lat, lon):
    la, lo = np.radians(np.asarray(lat, float)), np.radians(np.asarray(lon, float))
    return np.c_[np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)] * R_EARTH


def near_pairs(inc, sen, radius):
    """(incident row, sensor row, metres) for every sensor within radius (great circle)."""
    from scipy.spatial import cKDTree
    tree = cKDTree(xyz(sen.lat.values, sen.lon.values))
    p = xyz(inc.lat.values, inc.lon.values)
    chord = 2 * R_EARTH * np.sin(radius / (2 * R_EARTH))
    res = tree.query_ball_point(p, chord)
    ii = np.repeat(np.arange(len(inc)), [len(r) for r in res])
    ss = np.fromiter((j for r in res for j in r), np.int64, len(ii))
    d = np.linalg.norm(p[ii] - xyz(sen.lat.values[ss], sen.lon.values[ss]), axis=1)
    return ii, ss, d


def road_pairs(inc, sen, up_km=1.0, down_km=10.0):
    """(incident row, sensor row) where the entry lies from up_km upstream to down_km downstream of the sensor,
    same route and direction (either direction when the log gives none), by postmile."""
    out_i, out_s = [], []
    by_fwy = inc.groupby("fwy").indices
    idir_all, ipm = inc["dir"].values, inc.abs_pm.values
    for (f, d), idx in sen.groupby(["fwy", "dir"]).indices.items():
        ii = by_fwy.get(f)
        if ii is None:
            continue
        ii = ii[(idir_all[ii] == "") | (idir_all[ii] == d)]
        w = 1.0 if d in ("N", "E") else -1.0
        pi = ipm[ii] * w * KM
        ps = sen.abs_pm.values[idx] * w * KM
        o = np.argsort(ps)
        ps, idx = ps[o], idx[o]
        lo, hi = np.searchsorted(ps, pi - down_km, "left"), np.searchsorted(ps, pi + up_km, "right")
        out_i.append(np.repeat(ii, hi - lo))
        out_s.append(np.concatenate([idx[a:b] for a, b in zip(lo.tolist(), hi.tolist())] or [np.zeros(0, np.int64)]))
    return np.concatenate(out_i), np.concatenate(out_s)


class Log:
    """Sorted keys (sensor * M + logged minute + 1000) for each rule, so that a window is two searches."""

    def __init__(self, sen=None, inc=None):
        self.sen = sen = sensors() if sen is None else sen
        self.inc = inc = incidents() if inc is None else inc
        ii, ss, dd = near_pairs(inc, sen, D_SILENT)
        t = inc.tmin.values
        self.K3 = np.sort(ss * M + t[ii] + 1000.0)                       # any type, any road, 3 km
        same_route = inc.fwy.values[ii] == sen.fwy.values[ss]
        same_dir = same_route & ((inc["dir"].values[ii] == "") | (inc["dir"].values[ii] == sen["dir"].values[ss]))
        f = same_dir & (dd <= D_FOLLOW)
        self.fi, self.fs = ii[f], ss[f]                                  # follow-up pairs (800 m, same way)
        g = inc.grp.values[self.fi]
        kf = self.fs * M + t[self.fi] + 1000.0
        o = np.argsort(kf, kind="stable")
        self.Kf, self.Kf_inc = kf[o], self.fi[o]
        self.Kg = {name: np.sort(kf[g == name]) for name in GROUPS}
        w = same_route
        kw = ss[w] * M + t[ii[w]] + 1000.0
        self.Kw = np.sort(kw)
        self.Kw_col = np.sort(kw[inc.grp.values[ii[w]] == "collision"])
        ri, rs = road_pairs(inc, sen)
        kr = rs * M + t[ri] + 1000.0
        self.Kr = np.sort(kr)
        self.Kr_col = np.sort(kr[inc.grp.values[ri] == "collision"])

    @staticmethod
    def count(K, s, lo, hi, lo_open=False):
        """Entries of sensor s with lo <= t <= hi (lo < t when lo_open). Vectorised."""
        base = np.asarray(s, np.float64) * M + 1000.0
        i0 = np.searchsorted(K, base + lo, "right" if lo_open else "left")
        i1 = np.searchsorted(K, base + hi, "right")
        return i1 - i0, i0

    def silent(self, s, a, G):
        n, _ = self.count(self.K3, s, a - PRE_SILENT, a + G)
        return n == 0

    def followed(self, K, s, a, G, H):
        n, _ = self.count(K, s, a + G, a + H, lo_open=True)
        return n > 0

    def first(self, s, a, G, H):
        """(lead minutes or NaN, incident row or -1) of the first 800 m entry in (a + G, a + H]."""
        n, i0 = self.count(self.Kf, s, a + G, a + H, lo_open=True)
        ok = n > 0
        j = np.minimum(i0, len(self.Kf) - 1)
        lead = np.where(ok, self.Kf[j] - np.asarray(s, np.float64) * M - 1000.0 - a, np.nan)
        return lead, np.where(ok, self.Kf_inc[j], -1)


# ---------------------------------------------------------------- alarms
def sparse_onsets(key, T, k=1, mask_fn=None, flagged=False):
    """key: sorted keys s * T + t of the steps with score >= threshold. Persistence, then the confirmation
    mask, then run starts (no flag in the 30 minutes before). flagged=True returns the flagged steps instead."""
    if not len(key):
        return key
    if k > 1:
        brk = np.r_[True, np.diff(key) != 1] | (key % T == 0)
        idx = np.arange(len(key))
        start = np.maximum.accumulate(np.where(brk, idx, 0))
        key = key[idx - start >= k - 1]
    if mask_fn is not None and len(key):
        key = key[mask_fn(key)]
    if flagged or not len(key):
        return key
    d = np.diff(key)
    prev_close = np.r_[False, (d <= 6) & (key[1:] // T == key[:-1] // T)]
    return key[~prev_close]


def member(sorted_keys, q):
    if not len(sorted_keys):
        return np.zeros(len(q), bool)
    j = np.minimum(np.searchsorted(sorted_keys, q), len(sorted_keys) - 1)
    return sorted_keys[j] == q


class Cands:
    """The steps of the GB score of a span at or above a cut, with the three confirmation bits."""

    def __init__(self, span, cut, sen):
        self.span, self.sen = span, sen
        g0, g1, _ = SPANS[span]
        self.T, self.g0 = g1 - g0, g0
        S = score("GB", span)
        with np.errstate(invalid="ignore"):
            t, s = np.nonzero(S >= np.float16(cut))
        z = S[t, s].astype(np.float32)
        del S
        key = s.astype(np.int64) * self.T + t
        o = np.argsort(key, kind="stable")
        self.key, self.z, self.cut = key[o], z[o], cut
        t, s = self.key % self.T, self.key // self.T
        bits = np.zeros(len(self.key), np.uint8)
        with np.errstate(invalid="ignore"):
            R = score("R2", span)
            r2 = R >= np.float16(8.0)
            bits |= (r2[t, s] | (r2[np.maximum(t - 1, 0), s] & (t > 0))).astype(np.uint8)
            del R, r2
            R = score("R1", span)
            bits |= (R[t, s] >= np.float16(0.30)).astype(np.uint8) << 1
            del R
            C1, C3 = score("CA1", span), score("CA3", span)
            bits |= ((C1[t, s] >= np.float16(0.08)) & (C3[t, s] >= np.float16(0.10))).astype(np.uint8) << 2
            del C1, C3
        self.bits = bits

    def keys_ge(self, th):
        return self.key[self.z >= th]

    def mask_fn(self, name, th):
        if name == "none":
            return None
        T = self.T
        parts = name.split("+")
        nbk = self.keys_ge(th - 1.0) if "nb" in parts else None
        up1, dn1 = self.sen.up1.values, self.sen.dn1.values

        def fn(key):
            ok = np.ones(len(key), bool)
            b = self.bits[np.searchsorted(self.key, key)]
            for part in parts:
                if part == "nb":
                    sn, t = key // T, key % T
                    m = np.zeros(len(key), bool)
                    for nb in (up1, dn1):
                        ns = nb[sn]
                        for j in (0, 1, 2):
                            m |= (ns >= 0) & (t - j >= 0) & member(nbk, np.maximum(ns, 0) * T + t - j)
                    ok &= m
                else:
                    ok &= (b >> {"drop": 0, "slow": 1, "sig": 2}[part]) & 1 > 0
            return ok

        return fn

    def alarms(self, th, k=1, conf="none", flagged=False):
        return sparse_onsets(self.keys_ge(th), self.T, k, self.mask_fn(conf, th), flagged)


def events(keys, T, sen, grp):
    """Merge alarms (same route and direction, <= 3 km along the road, <= 15 minutes apart, chains merge).
    Returns station and step (within the span) of each event's first alarm."""
    if not len(keys):
        return np.zeros(0, np.int64), np.zeros(0, np.int64)
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    s, t = keys // T, keys % T
    o = np.lexsort((t, grp[s]))
    gs, ts, pm = grp[s][o], t[o], sen.abs_pm.values[s][o]
    n = len(o)
    rr, cc = [], []
    d = 1
    while d < n:
        same = (gs[d:] == gs[:-d]) & (ts[d:] - ts[:-d] <= 3)
        if not same.any():
            break
        i = np.nonzero(same & (np.abs(pm[d:] - pm[:-d]) <= GAP_MI))[0]
        rr.append(i)
        cc.append(i + d)
        d += 1
    r = np.concatenate(rr) if rr else np.zeros(0, np.int64)
    c_ = np.concatenate(cc) if cc else np.zeros(0, np.int64)
    _, lab = connected_components(coo_matrix((np.ones(len(r), bool), (r, c_)), shape=(n, n)), directed=False)
    first = np.lexsort((ts, lab))
    keep = first[np.r_[True, lab[first][1:] != lab[first][:-1]]]
    es, et = s[o][keep], ts[keep]
    o2 = np.lexsort((es, et))
    return es[o2], et[o2]


def frozen_levels():
    f = read_json(XT + "/frozen.json")["detectors"]["GB"]
    p = read_json(XT + "/frozen_precision.json")["settings"]
    L = {lv: (f[lv]["th"], f[lv]["k"], "none") for lv in ("day", "week", "month")}
    for name, src in (("p70", "GB_b70"), ("p80", "GB_b80"), ("p90", "GB_b90"), ("pc", "GB_a90")):
        L[name] = (p[src]["th"], p[src]["k"], p[src]["conf"])
    return L


# ---------------------------------------------------------------- intervals
def ci(x):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if not len(x):
        return [float("nan"), float("nan")]
    return [float(np.percentile(x, 2.5)), float(np.percentile(x, 97.5))]


def boot_idx(nd, seed=7):
    return np.random.default_rng(seed).integers(0, nd, (NBOOT, nd))


def day_sums(day, nd, *arrs):
    return [np.bincount(day, np.asarray(a, float), minlength=nd) for a in arrs]


def ratio_ci(num_d, den_d, idx):
    with np.errstate(invalid="ignore", divide="ignore"):
        return ci(num_d[idx].sum(1) / den_d[idx].sum(1))
