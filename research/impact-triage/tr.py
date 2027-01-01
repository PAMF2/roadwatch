"""Shared set-up of impact-triage: 4 threads, below-normal priority, paths, time bases, small helpers.
Definitions are in plan.md."""
import ctypes
import json
import os
import sys

for _k in ("OMP_NUM_THREADS", "NUMBA_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_k] = "4"
sys.dont_write_bytecode = True
try:
    ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)   # below normal
except Exception:
    pass

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)).replace("\\", "/")
WORK = HERE + "/work"
MODELS = HERE + "/models"
for _p in (WORK, MODELS, HERE + "/logs"):
    os.makedirs(_p, exist_ok=True)
W24 = "../../local/pooled/work24"
W26 = "../../local/pooled/work26"
L24 = "../2024-dispatch-log/data/incidents_y2024.csv"
PRODUCT = "../.."
DAY = 288
T0 = {2024: pd.Timestamp("2023-12-31 00:00"), 2026: pd.Timestamp("2026-11-01 00:00")}   # Sundays, local wall clock
NDAYS = {2024: 367, 2026: 58}
NST = {2024: 8601, 2026: 10081}


def D(y, s):
    return int((pd.Timestamp(s) - T0[y]).days)


D_LO, D_HI = D(2024, "2024-03-22"), D(2024, "2025-01-01")            # usable sensor days of 2024 [lo, hi)
SPANS = {"FIT": (D(2024, "2024-03-22"), D(2024, "2024-09-01")),
         "CHOOSE": (D(2024, "2024-09-01"), D(2024, "2024-11-01")),
         "TEST": (D(2024, "2024-11-01"), D(2024, "2025-01-01"))}
SHIFTS = (-28, -21, -14, -7, 7, 14, 21, 28)
SGN = {"N": 1, "E": 1, "S": -1, "W": -1}
COLLISION = r"collision|hit and run"
# geometry of the outcome and of the inputs (plan sections 2-4)
DOWN, NS = 0.5, (2.0, 5.0, 10.0)          # stretch: DOWN miles downstream .. N miles upstream; N = NS[1] is the headline
CAP = 1.0                                 # a station covers at most CAP miles to each side
SLOW, VMIN = 0.8, 5.0
QSCENE, QGAP, QMAX = 2.0, 3.0, 15.0       # queue: starts within QSCENE miles upstream, gaps <= QGAP, followed to QMAX
REL0, NREL = -6, 42                       # series: steps i0-6 .. i0+35
NZREL = 9                                 # zone values: steps i0-6 .. i0+2
ZONES = ((-2.5, -0.5), (-0.5, 1.0), (1.0, 3.0), (3.0, 5.0), (5.0, 10.0))
HS = (5, 10, 20)                          # decision times, minutes after the log minute


def K_of(h):
    """Newest known step, relative to i0, at decision time t + h (plan section 3)."""
    return h // 5 - 2


def write_text(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def write_json(path, obj):
    write_text(path, json.dumps(obj, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else float(o)))


def read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def xyz(lat, lon):
    la, lo = np.radians(np.asarray(lat, float)), np.radians(np.asarray(lon, float))
    return 6371000.0 * np.stack([np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)], -1)


def stations(year):
    return pd.read_csv((W24 if year == 2024 else W26) + "/stations.csv")


def rd(folder, name, lo, hi, n, dtype=np.float16, nsteps=None):
    """Rows lo..hi-1 of an array file [steps, n]; rows outside the file come back as NaN / 0. One plain read."""
    dt = np.dtype(dtype)
    p = f"{folder}/{name}.dat"
    total = os.path.getsize(p) // (n * dt.itemsize) if nsteps is None else nsteps
    out = np.zeros((hi - lo, n), dt) if dt.kind in "ub" else np.full((hi - lo, n), np.nan, dt)
    a, b = max(lo, 0), min(hi, total)
    if b > a:
        with open(p, "rb") as f:
            f.seek(a * n * dt.itemsize)
            out[a - lo:b - lo] = np.fromfile(f, dtype=dt, count=(b - a) * n).reshape(b - a, n)
    return out


def chains(S):
    """Chain id per station, x = -sgn * postmile (grows upstream), station order inside chains, chain bounds, map."""
    sgn = S["dir"].map(SGN).values
    x = -sgn * S.abs_pm.values
    key = S.fwy.astype(str) + S["dir"].astype(str)
    codes, uniq = pd.factorize(key, sort=True)
    order = np.lexsort((x, codes))
    cs = np.searchsorted(codes[order], np.arange(len(uniq)))
    ce = np.append(cs[1:], len(S))
    return (codes.astype(np.int64), x.astype(np.float64), order.astype(np.int64), cs.astype(np.int64), ce.astype(np.int64),
            {k: i for i, k in enumerate(uniq)})


def ci(x, lo=2.5, hi=97.5):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    return (float(np.percentile(x, lo)), float(np.percentile(x, hi))) if len(x) else (float("nan"), float("nan"))


def span_of(day):
    day = np.asarray(day)
    out = np.full(day.shape, "", dtype=object)
    for k, (a, b) in SPANS.items():
        out[(day >= a) & (day < b)] = k
    return out
