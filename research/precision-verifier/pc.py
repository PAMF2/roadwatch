"""Shared definitions of the precision work (plan.md). Reads DetectorXT's arrays read-only; never December."""
import json
import os
import sys

sys.dont_write_bytecode = True
for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_k, "4")

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(ROOT, "work")
DATA = os.path.join(ROOT, "data")
XT = "../2024-dispatch-log"
XTW = XT + "/work"
sys.path.insert(0, XT + "/pylib")                 # lightgbm (read only)

Y0 = pd.Timestamp("2024-01-01")
DAY, WEEK = 288, 2016
N = 8601
CUT = 1.0                                         # candidate step: first-stage score >= CUT
QUIET = 6                                         # alarm: no fired step at the sensor in the 30 minutes before
EV_MI, EV_STEPS = 2.0, 3                          # event: alarms within 2 miles and 15 minutes
M = 1_000_000                                     # key = sensor * M + minute of 2024
KC = 6                                            # corridor: 6 stations up- and downstream
THREADS = int(os.environ.get("P_NT", "4"))


def write_text(path, s):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(s)


def write_json(path, o):
    write_text(path, json.dumps(o, indent=1, default=float))


class World:
    """A block of months on one 5-minute axis. xt = DetectorXT's arrays (September-November only),
    su = June-August prepared here."""

    def __init__(self, name):
        self.name = name
        if name == "xt":
            self.epoch, self.T, self.limit, self.dir, self.pre = pd.Timestamp("2024-09-01"), 122 * DAY, 91 * DAY, XTW, ""
        else:
            self.epoch, self.T, self.limit, self.dir, self.pre = pd.Timestamp("2024-06-01"), 92 * DAY, 92 * DAY, WORK, "su_"
        self.e_min = int((self.epoch - Y0) / pd.Timedelta(minutes=1))
        self._mm = {}
        self.hist = self                          # the world the earlier days are read from

    def path(self, k):
        return os.path.join(self.dir, self.pre + k + ".f16")

    def mm(self, k, mode="r"):
        if mode != "r":
            assert self.name == "su"
            return np.memmap(self.path(k), np.float16, mode, shape=(self.T, N))
        if k not in self._mm:
            self._mm[k] = np.memmap(self.path(k), np.float16, "r", shape=(self.T, N))
        return self._mm[k]

    def blk(self, k, a, b):
        """float32 copy of steps [a, b); NaN before the start of the world. December is refused."""
        assert b <= self.limit, "December 2024 is DetectorXT's sealed month"
        A = self.mm(k)
        if a >= 0:
            return np.asarray(A[a:b], np.float32)
        return np.vstack([np.full((-a, N), np.nan, np.float32), np.asarray(A[0:max(b, 0)], np.float32)])

    def tabs(self, g):
        """Minute of 2024 at which the value of step g is known (stamp + 5 minutes)."""
        return self.e_min + 5 * (np.asarray(g, np.int64) + 1)


class SynWorld(World):
    """The train span with synthetic incidents written over it (07_synth.py). Earlier days stay real."""

    def __init__(self):
        super().__init__("xt")
        self.name = "syn"
        self.hist = World("xt")
        self.g0, self.g1 = SPANS["train"][1:]

    def blk(self, k, a, b):
        X = self.hist.blk(k, a, b)
        if k in ("V", "O", "Q"):
            S = np.memmap(os.path.join(WORK, f"syn_{k}.f16"), np.float16, "r", shape=(self.g1 - self.g0, N))
            lo, hi = max(a, self.g0), min(b, self.g1)
            if hi > lo:
                X[lo - a:hi - a] = S[lo - self.g0:hi - self.g0]
        return X


SPANS = {"train": ("xt", 21 * DAY, 61 * DAY), "val": ("xt", 61 * DAY, 91 * DAY), "aug": ("su", 61 * DAY, 92 * DAY),
         "syn": ("syn", 21 * DAY, 61 * DAY), "jul": ("su", 30 * DAY, 61 * DAY)}
SPAN_NAME = {"train": "22 September - 31 October 2024", "val": "November 2024", "aug": "August 2024"}


def world_of(span):
    w = SPANS[span][0]
    return SynWorld() if w == "syn" else World(w)


def score_path(span):
    return {"train": os.path.join(WORK, "score_train.f16"), "val": XTW + "/score_GB_val.f16",
            "aug": os.path.join(WORK, "score_aug.f16"), "syn": os.path.join(WORK, "score_syn.f16"),
            "jul": os.path.join(WORK, "score_jul.f16")}[span]


def score_mm(span, mode="r"):
    _, g0, g1 = SPANS[span]
    return np.memmap(score_path(span), np.float16, mode, shape=(g1 - g0, N))


def sensors():
    return pd.read_csv(os.path.join(WORK, "sensors.csv"))


def incidents():
    return pd.read_csv(os.path.join(WORK, "incidents.csv"))


def corridor(s):
    """C[n, k]: sensor at corridor position k - KC (negative = upstream), -1 if none. D: signed miles."""
    up1, dn1, pm = s.up1.values, s.dn1.values, s.abs_pm.values
    C = np.full((len(s), 2 * KC + 1), -1, np.int64)
    C[:, KC] = np.arange(len(s))
    for k in range(1, KC + 1):
        for col, nb in ((KC - k, up1), (KC + k, dn1)):
            prev = C[:, col + (1 if nb is up1 else -1)]
            C[:, col] = np.where(prev >= 0, nb[np.maximum(prev, 0)], -1)
    D = np.where(C >= 0, np.abs(pm[np.maximum(C, 0)] - pm[:, None]), np.nan).astype(np.float32)
    D[:, :KC] *= -1
    return C, D


# ---------------------------------------------------------------- truth keys
R_EARTH = 6371008.8


def xyz(lat, lon):
    la, lo = np.radians(np.asarray(lat, float)), np.radians(np.asarray(lon, float))
    return np.c_[np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)] * R_EARTH


def ball_pairs(inc, sen, radius):
    from scipy.spatial import cKDTree
    tree = cKDTree(xyz(sen.lat.values, sen.lon.values))
    p = xyz(inc.lat.values, inc.lon.values)
    res = tree.query_ball_point(p, 2 * R_EARTH * np.sin(radius / (2 * R_EARTH)))
    ii = np.repeat(np.arange(len(inc)), [len(r) for r in res])
    ss = np.fromiter((j for r in res for j in r), np.int64, len(ii))
    return ii, ss


class Truth:
    """Sorted keys sensor * M + logged minute for each matching rule (built once by 01_prepare.py)."""

    def __init__(self):
        z = np.load(os.path.join(WORK, "truth.npz"))
        self.z = {k: z[k] for k in z.files}
        self.inc = incidents()

    def has(self, name, s, t, lo, hi):
        K = self.z["K_" + name]
        base = np.asarray(s, np.int64) * M + np.asarray(t, np.int64)
        return np.searchsorted(K, base + lo, "left") < np.searchsorted(K, base + hi, "right")

    def nearest(self, name, s, t, lo, hi):
        """Logged minute minus t of the incident of the window nearest in time (NaN if none)."""
        K = self.z["K_" + name]
        s, t = np.asarray(s, np.int64), np.asarray(t, np.int64)
        base = s * M + t
        a, b = np.searchsorted(K, base + lo, "left"), np.searchsorted(K, base + hi, "right")
        j = np.clip(np.searchsorted(K, base, "left"), a, np.maximum(b - 1, a))
        out = np.full(len(s), np.nan)
        ok = b > a
        if ok.any():
            j1 = np.clip(j, 0, len(K) - 1)
            j0 = np.clip(j - 1, a, np.maximum(b - 1, a)).clip(0, len(K) - 1)
            d1, d0 = (K[j1] - base).astype(float), (K[j0] - base).astype(float)
            out[ok] = np.where(np.abs(d1) <= np.abs(d0), d1, d0)[ok]
        return out

    def since(self, name, s, t, cap=1440):
        """Minutes since the last incident logged at or before t (cap if none within cap)."""
        K = self.z["K_" + name]
        base = np.asarray(s, np.int64) * M + np.asarray(t, np.int64)
        j = np.searchsorted(K, base, "right") - 1
        d = base - K[np.maximum(j, 0)]
        return np.where((j >= 0) & (d <= cap), d, cap).astype(np.float32)


# ---------------------------------------------------------------- alarms and events
def alarm_rows(s, g):
    """Indices of the fired steps that are alarms (no fired step at the sensor in the 30 minutes before)."""
    o = np.lexsort((g, s))
    ss, gg = s[o], g[o]
    first = np.ones(len(o), bool)
    first[1:] = (ss[1:] != ss[:-1]) | (gg[1:] - gg[:-1] > QUIET)
    return o[first]


def merge(grp, pm, g):
    """Event label of each alarm: same route and direction, <= 2 miles and <= 15 minutes apart, chained."""
    n = len(g)
    if n == 0:
        return np.zeros(0, np.int64)
    o = np.lexsort((g, grp))
    gs, ts, p = grp[o], g[o], pm[o]
    rows, cols = [], []
    d = 1
    while d < n:
        same = (gs[d:] == gs[:-d]) & (ts[d:] - ts[:-d] <= EV_STEPS)
        if not same.any():
            break
        i = np.nonzero(same & (np.abs(p[d:] - p[:-d]) <= EV_MI))[0]
        rows.append(i)
        cols.append(i + d)
        d += 1
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    r = np.concatenate(rows) if rows else np.zeros(0, np.int64)
    c = np.concatenate(cols) if cols else np.zeros(0, np.int64)
    _, lab = connected_components(coo_matrix((np.ones(len(r), bool), (r, c)), shape=(n, n)), directed=False)
    out = np.empty(n, np.int64)
    out[o] = lab
    return out


def event_rows(s, g, grp, pm):
    """Fired steps (sensor, step) -> indices of the first alarm of each event."""
    a = alarm_rows(s, g)
    if not len(a):
        return a
    lab = merge(grp[s[a]], pm[s[a]], g[a])
    o = np.lexsort((s[a], g[a], lab))
    keep = np.r_[True, lab[o][1:] != lab[o][:-1]]
    return a[o[keep]]
