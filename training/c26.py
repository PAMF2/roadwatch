"""Shared definitions for the 2026 statewide collision detector. Every definition is stated in plan.md."""
import json
import os
import sys

sys.dont_write_bytecode = True
for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMBA_NUM_THREADS"):
    os.environ.setdefault(_k, "4")

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(ROOT, "work")
DAYDIR = os.path.join(WORK, "day")
# Folders outside this one (set the two environment variables before running):
ARCH = os.environ.get("ROADWATCH_ARCHIVE_ROOT", "archive")   # holds data/<daily archive files> and crashes_2026.csv
LIVE = os.environ.get("ROADWATCH_LIVE_ROOT", "live")         # holds vds_config.xml.gz and data/<live 5-minute files>
os.makedirs(DAYDIR, exist_ok=True)

DISTRICTS = (3, 4, 5, 6, 7, 8, 10, 11, 12)
T0 = pd.Timestamp("2026-11-01 00:00")      # a Sunday; step 0. Local wall clock (Pacific).
NDAYS = 58                                 # 1 Nov .. 28 Dec 2026
DAY = 288
WEEK = 7 * DAY
NT = NDAYS * DAY
# spans as [first day, last day + 1) counted from 1 Nov
SPANS = {"train": (0, 21), "val": (21, 30), "test": (30, 44), "nov": (0, 30), "late": (44, 58)}
OBS_MIN = 50                               # a station-step is "measuring" when % observed >= 50
D_MAIN = 800.0
BUF_M, BUF_MIN = 3000.0, 90
PRE_MIN, POST_MIN = 5, 30
QUIET = 6
LEAD = 24
SLOW = 0.8
TARGETS = {"day": 1.0, "week": 1.0 / 7.0, "month": 1.0 / 30.4}
SHIFT_DAYS = (-21, -14, -7, 7, 14, 21)
FIELDS = ("speed", "flow", "occ", "lvmin", "lvmax", "lomin", "lomax", "lfrel")   # float16 memmaps [NT, N]


def write_text(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def write_json(path, obj):
    write_text(path, json.dumps(obj, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else float(o)))


def read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def span_idx(name):
    a, b = SPANS[name]
    return a * DAY, b * DAY


def day_name(d):
    return (T0 + pd.Timedelta(days=int(d))).strftime("%Y_%m_%d")


def xyz(lat, lon):
    """Points on a sphere of the Earth's radius, metres. Chord length = great-circle distance to within 1e-8."""
    la, lo = np.radians(np.asarray(lat, float)), np.radians(np.asarray(lon, float))
    return 6371000.0 * np.stack([np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)], -1)


def stations():
    return pd.read_csv(os.path.join(WORK, "stations.csv"))


def mm(name, mode="r", dtype=np.float16, n=None):
    """Memory-mapped [NT, N] array in work/."""
    p = os.path.join(WORK, name + ".dat")
    if n is None:
        n = len(stations())
    if mode == "w+" and os.path.exists(p):
        mode = "r+"
    return np.memmap(p, dtype=dtype, mode=mode, shape=(NT, n))


def n_stations():
    global _N
    try:
        return _N
    except NameError:
        _N = len(stations())
        return _N


def rd(name, lo, hi, dtype=np.float16, n=None):
    """Rows lo..hi-1 of work/<name>.dat as an array [hi-lo, N], read with one plain file read."""
    n = n or n_stations()
    dt = np.dtype(dtype)
    with open(os.path.join(WORK, name + ".dat"), "rb") as f:
        f.seek(lo * n * dt.itemsize)
        a = np.fromfile(f, dtype=dt, count=(hi - lo) * n)
    return a.reshape(hi - lo, n)


def wr(name, lo, arr, dtype=np.float16):
    """Write full rows starting at row lo of work/<name>.dat."""
    a = np.ascontiguousarray(arr, dtype=dtype)
    with open(os.path.join(WORK, name + ".dat"), "r+b") as f:
        f.seek(lo * a.shape[1] * a.dtype.itemsize)
        a.tofile(f)


def create(name, dtype, fill, n=None):
    """Create work/<name>.dat [NT, N] filled with a value, if it does not exist. Returns True if created."""
    p = os.path.join(WORK, name + ".dat")
    if os.path.exists(p):
        return False
    n = n or n_stations()
    row = np.full((DAY, n), fill, dtype)
    with open(p, "wb") as f:
        for _ in range(NDAYS):
            row.tofile(f)
    return True


def alarm_window(tc_min, pre=PRE_MIN, post=POST_MIN):
    """First and last step i whose alarm time a = 5*(i+1) min satisfies tc-pre <= a <= tc+post."""
    lo = np.ceil((np.asarray(tc_min, float) - pre) / 5.0).astype(np.int64) - 1
    hi = np.floor((np.asarray(tc_min, float) + post) / 5.0).astype(np.int64) - 1
    return lo, hi


def flags_from(S, th, k):
    """k = 1 or 2 consecutive steps at or over the threshold; k = (k, n): at least k of the last n steps."""
    F = S >= th                      # NaN -> False
    k, n = (k, k) if np.isscalar(k) else k
    if n == 1:
        return F
    c = np.cumsum(F, axis=0, dtype=np.int32)
    w = c.copy()
    w[n:] -= c[:-n]
    return w >= k


def onsets_from(F):
    """First flagged step of each run; a run ends after QUIET steps without a flag."""
    c = np.cumsum(F, axis=0, dtype=np.int32)
    c = np.vstack([np.zeros((1, F.shape[1]), np.int32), c])
    prev = c[:-1].copy()
    prev[QUIET:] -= c[:-1 - QUIET]
    return F & (prev == 0)


def threshold_grid(S, n=140):
    x = S[np.isfinite(S)]
    if len(x) > 4_000_000:
        x = np.random.default_rng(0).choice(x, 4_000_000, replace=False)
    q = 1.0 - np.logspace(-5.6, -0.12, n)
    return np.unique(np.quantile(x, q)).astype(np.float64)[::-1]


def sun_up(t, lat, lon):
    """True where the sun is above the horizon at the place. t: local wall clock, Nov-Dec 2026 (PST after 1 Nov 02:00)."""
    t = pd.DatetimeIndex(t)
    off = np.where(t < pd.Timestamp("2026-11-01 02:00"), 7.0, 8.0)
    utc_h = t.hour + t.minute / 60.0 + off
    n = t.dayofyear + utc_h / 24.0
    decl = np.radians(-23.44) * np.cos(2 * np.pi / 365.0 * (n + 10))
    B = 2 * np.pi * (n - 81) / 364.0
    eot = 9.87 * np.sin(2 * B) - 7.53 * np.cos(B) - 1.5 * np.sin(B)
    solar = utc_h + np.asarray(lon) / 15.0 + eot / 60.0
    H = np.radians(15.0 * (solar - 12.0))
    la = np.radians(np.asarray(lat))
    elev = np.arcsin(np.sin(la) * np.sin(decl) + np.cos(la) * np.cos(decl) * np.cos(H))
    return np.asarray(np.degrees(elev) > -0.833)


def chain(fwy, direction, abs_pm, ok):
    """For every station: the next stations with ok = True down- and upstream on the same route and direction
    (3 each, -1 = none). Travel goes to larger postmile for N and E (assumed), smaller for S and W."""
    n = len(fwy)
    nb = {f"{k}{j}": np.full(n, -1, np.int64) for k in ("dn", "up") for j in (1, 2, 3)}
    key = np.array([f"{f}|{d}" for f, d in zip(fwy, direction)], dtype=object)
    order = np.lexsort((abs_pm, key))
    ks = key[order]
    start = np.r_[0, np.nonzero(ks[1:] != ks[:-1])[0] + 1, n]
    for a, b in zip(start[:-1], start[1:]):
        o = order[a:b]
        if str(ks[a]).split("|")[1] in ("S", "W"):
            o = o[::-1]
        good = np.nonzero(ok[o])[0]                     # positions of ok stations along the direction of travel
        if len(good) == 0:
            continue
        pos = np.arange(len(o))
        nxt = np.searchsorted(good, pos, side="right")  # first good position > pos
        prv = np.searchsorted(good, pos, side="left") - 1
        for j in (1, 2, 3):
            q = nxt + j - 1
            m = q < len(good)
            nb[f"dn{j}"][o[m]] = o[good[q[m]]]
            q = prv - (j - 1)
            m = q >= 0
            nb[f"up{j}"][o[m]] = o[good[q[m]]]
    return nb
