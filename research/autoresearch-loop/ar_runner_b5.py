# ar_runner.py : autoresearch loop for the freeway collision detector (XTraffic 2024, Colab T4).
#
# One file, fetched by URL and run with %run. It (a) rebuilds or reuses the prepared data, (b) holds the fixed
# evaluate() (plan.md section 3) that no experiment can change, (c) runs a batch of experiments, each a function
# exp_*(ctx) under the same wall-time budget, (d) prints one table and one line "AR_RESULT {json}" per experiment
# and saves ROOT/ar/batch_K.json, (e) prints "AR_BATCH_DONE K".
#
# Research use only (data licence CC BY-NC 4.0, Kaggle gpxlcj/xtraffic, Gou et al., TraffiDent, NeurIPS 2025).
# Environment: AR_BATCH (default below), AR_SMOKE=1 (one district, three days per span, path test only),
# AR_ROOT (default /content), AR_DATA (folder with the Kaggle files), AR_ONLY=e01,e05 (subset), AR_BUDGET (s).

BATCH_DEFAULT = 5

import gc, hashlib, json, math, os, subprocess, sys, time, traceback, urllib.request, warnings, zipfile
import numpy as np
import pandas as pd

BATCH = int(os.environ.get("AR_BATCH", BATCH_DEFAULT))
SMOKE = os.environ.get("AR_SMOKE") == "1"
# Where things live. Colab: everything under /content. Kaggle Notebooks: results under /kaggle/working/ar (kept, 20 GB
# limit), prepared arrays and downloads under /kaggle/temp (scratch, large), the XTraffic dataset read-only under
# /kaggle/input (add the dataset gpxlcj/xtraffic to the notebook: nothing is downloaded then). All can be set:
# AR_ROOT (results), AR_WORK (prepared arrays), AR_DATA (downloads), AR_INPUT (folders searched for the dataset
# files, separated by the path separator). The machine may be empty: everything needed is fetched or rebuilt.
ON_KAGGLE = os.path.isdir("/kaggle/working") and not os.environ.get("AR_ROOT")
ROOT = os.environ.get("AR_ROOT") or ("/kaggle/working" if ON_KAGGLE else "/content")


def _scratch(sub):
    for base in ("/kaggle/temp", "/tmp"):
        try:
            os.makedirs(os.path.join(base, sub), exist_ok=True)
            return os.path.join(base, sub)
        except OSError:
            continue
    return os.path.join(ROOT, sub)


DATA = os.environ.get("AR_DATA") or (_scratch("ar_data") if ON_KAGGLE else os.path.join(ROOT, "xt"))
WORKD = os.environ.get("AR_WORK") or (_scratch("ar_work") if ON_KAGGLE else os.path.join(ROOT, "work"))
ARD = os.path.join(ROOT, "ar")
INPUT_ROOTS = [p for p in os.environ.get("AR_INPUT", "/kaggle/input").split(os.pathsep) if p and os.path.isdir(p)]
for d_ in (DATA, WORKD, ARD):
    os.makedirs(d_, exist_ok=True)
BUDGET = float(os.environ.get("AR_BUDGET", 360.0))
ONLY = [x for x in os.environ.get("AR_ONLY", "").split(",") if x]
T00 = time.time()
LOGF = open(os.path.join(ARD, f"batch_{BATCH}.log"), "a", encoding="utf-8", newline="\n")


def log(*a):
    s = f"[{(time.time() - T00) / 60:6.1f} min] " + " ".join(str(x) for x in a)
    print(s, flush=True)
    LOGF.write(s + "\n")
    LOGF.flush()


def out(s):
    print(s, flush=True)
    LOGF.write(s + "\n")
    LOGF.flush()


import torch
DEV = "cuda" if torch.cuda.is_available() else "cpu"
try:
    import xgboost as xgb
    HAVE_XGB = True
except ImportError:
    HAVE_XGB = False
log("AR runner batch", BATCH, "device", DEV, "torch", torch.__version__, "xgboost", xgb.__version__ if HAVE_XGB else None,
    "SMOKE" if SMOKE else "FULL", "budget", BUDGET)
GB = 1024.0 ** 3


def gpu_line(tag):
    """Free and used device memory (printed at the start and before every experiment)."""
    if DEV != "cuda":
        return None
    free, total = torch.cuda.mem_get_info()
    out(f"AR_GPU {tag} free={free / GB:.2f}GB total={total / GB:.2f}GB torch_allocated={torch.cuda.memory_allocated() / GB:.2f}GB "
        f"torch_reserved={torch.cuda.memory_reserved() / GB:.2f}GB")
    return free


def free_previous_runs():
    """%run keeps every global of the previous run alive until the new run ends (functions hold their namespace), and
    cells of other work may have left tensors on the device. Drop both before anything is allocated."""
    try:
        ns = get_ipython().user_ns                          # noqa: F821 (only inside a notebook kernel)
    except NameError:
        return 0
    mine, n = globals(), 0
    old = {}
    for v in list(ns.values()):
        g = getattr(v, "__globals__", None)
        if isinstance(g, dict) and g is not mine and g is not ns and "EVAL_SHA" in g and "BATCHES" in g:
            old[id(g)] = g
    for g in old.values():                                  # namespaces of earlier runs of this runner
        for k in list(g):
            if not k.startswith("__") and k in ns and ns[k] is g[k]:
                del ns[k]
                n += 1
        g.clear()

    def on_device(x, depth=0):
        if torch.is_tensor(x):
            return x.is_cuda
        if isinstance(x, torch.nn.Module):
            return True
        if depth < 2 and isinstance(x, dict):
            return any(on_device(v, depth + 1) for v in list(x.values())[:50])
        if depth < 2 and isinstance(x, (list, tuple)):
            return any(on_device(v, depth + 1) for v in x[:50])
        if depth < 2 and getattr(type(x), "__module__", "") == "__main__" and hasattr(x, "__dict__"):
            return any(on_device(v, depth + 1) for v in list(vars(x).values())[:50])      # a Store, a Lab, a context
        return False
    for k in list(ns):                                      # device tensors left by any earlier cell
        if not k.startswith("_") and ns is not mine and on_device(ns[k]):
            del ns[k]
            n += 1
    gc.collect()
    if DEV == "cuda":
        torch.cuda.empty_cache()
        try:
            import cupy as cp
            cp.get_default_memory_pool().free_all_blocks()
        except Exception:
            pass
    return n


gpu_line("at start")
log("names of earlier runs released:", free_previous_runs())
FREE0 = gpu_line("after releasing earlier runs")
if DEV == "cuda" and FREE0 < 12.0 * GB:
    out(f"AR_WARNING only {FREE0 / GB:.1f} GB of device memory is free at the start: something outside this file holds the "
        "rest; restart the runtime (files in /content survive) and run the cell again if an experiment fails for memory")

MDAYS = {1: 31, 2: 29, 3: 31, 4: 30, 5: 31, 6: 30, 7: 31, 8: 31, 9: 30, 10: 31, 11: 30, 12: 31}
if SMOKE:
    A_MONTHS, X_MONTHS, Z_MONTHS = [10, 11], [12], [12]
    SPAN_DATES = {"train": ("2024-10-22", "2024-10-26"), "fit": ("2024-10-22", "2024-10-24"),
                  "tune": ("2024-10-24", "2024-10-26"), "val": ("2024-11-01", "2024-11-04"),
                  "conf": ("2024-11-04", "2024-11-07"), "d10": ("2024-10-25", "2024-10-26"),
                  "d20": ("2024-10-24", "2024-10-26"), "x1": ("2024-12-24", "2024-12-26"),
                  "x2": ("2024-12-22", "2024-12-24"), "prior": ("2024-10-01", "2024-10-22"),
                  "test": ("2024-12-26", "2024-12-29")}
else:
    A_MONTHS, X_MONTHS, Z_MONTHS = [9, 10, 11], [3, 4, 5, 6, 7, 8], [1, 2]
    SPAN_DATES = {"train": ("2024-09-22", "2024-11-01"), "fit": ("2024-09-22", "2024-10-21"),
                  "tune": ("2024-10-21", "2024-11-01"), "val": ("2024-11-01", "2024-11-16"),
                  "conf": ("2024-11-16", "2024-12-01"), "d10": ("2024-10-22", "2024-11-01"),
                  "d20": ("2024-10-12", "2024-11-01"), "x1": ("2024-06-22", "2024-09-01"),
                  "x2": ("2024-03-22", "2024-06-22"), "prior": ("2024-03-01", "2024-09-22"),
                  "test": ("2024-02-01", "2024-03-01")}
SMOKE_DISTRICT = 7
HIST, WEEK, DAY = 12, 2016, 288
MAX_GAP_MI, PROF_WEEKS, PROF_MIN = 3.0, 6, 3
R_EARTH = 6371008.8
D_NEAR, D_ANY, PRE, POST, ANY_MIN, STRICT_MIN = 800.0, 3000.0, 15.0, 30.0, 90.0, 30.0
TARGETS = {"day": 1.0, "week": 1 / 7.0, "month": 1 / 30.4}
NB = 1000
LAGS_V = list(range(12)); NB_LAGS = list(range(6)); PV_LAGS = (0, 1, 2, 3, 5, 8, 11); PO_LAGS = (0, 1, 2, 5)
KNB = 4
SEED = 1
ROUNDS = 30 if SMOKE else 300
NEG_RATE = 0.05 if SMOKE else 0.011

# ====================================================================================== 1. data services
BASE = "https://www.kaggle.com/api/v1/datasets/download/gpxlcj/xtraffic/"
SHA = {"incidents_y2024.csv": "3d7dc7a080a3b15273b383c38a657a6b68ddc77a18ac57be9928dd5eeb90ba6b",
       "node_order.npy": "b69aae88cacbca49e0f0e4355009127f0ef3961fe7f689d2cee80d7172d486b7"}
SIZE = {"incidents_y2024.csv": 64241283, "sensor_meta_feature.csv": 3805662, "node_order.npy": 135904}
for m_, d_ in MDAYS.items():
    SIZE[f"2024_p{m_:02d}.npy"] = 128 + 16972 * d_ * 288 * 3 * 8
    SIZE[f"2023_p{m_:02d}.npy"] = 128 + 16972 * (28 if m_ == 2 else d_) * 288 * 3 * 4      # the 2023 files are float32
PREP = {}                                   # name -> seconds of shared data services (not inside any budget)


def svc(name, fn, *a, **k):
    t0 = time.time()
    r = fn(*a, **k)
    PREP[name] = round(PREP.get(name, 0.0) + time.time() - t0, 1)
    out(f"AR_PREP {name} {PREP[name]:.0f}s")
    return r


MOUNTED = {}


def mounted(name):
    """Path of a dataset file under a read-only input folder (Kaggle mount), or None. Size checked when known."""
    if not MOUNTED and INPUT_ROOTS:
        for r in INPUT_ROOTS:
            for d, _, fs in os.walk(r):
                for f in fs:
                    MOUNTED.setdefault(f, os.path.join(d, f))
        MOUNTED.setdefault("", "")                           # walked once
    p = MOUNTED.get(name)
    return p if p and os.path.getsize(p) == SIZE.get(name, os.path.getsize(p)) else None


def fetch(name):
    p = mounted(name)
    if p:
        return p
    p = os.path.join(DATA, name)
    want = SIZE.get(name)
    last, still = -1, 0
    while os.path.exists(p) and want and os.path.getsize(p) < want and still < 6:   # another download is writing it
        now = os.path.getsize(p)
        still = still + 1 if now == last else 0
        last = now
        time.sleep(10)
    if os.path.exists(p) and os.path.getsize(p) == SIZE.get(name, os.path.getsize(p)):
        return p
    url = BASE + (name if not (name[:4].isdigit() and name[4:6] == "_p") else f"year_{name[:4]}%2Fyear_{name[:4]}%2F" + name)
    t0 = time.time()
    for attempt in range(4):
        try:                                   # plain curl user agent (a browser user agent gets a captcha)
            subprocess.run(["curl", "-sS", "-L", "--retry", "5", "-C", "-", "-o", p, url], check=True)
        except Exception:
            req = urllib.request.Request(url, headers={"User-Agent": "curl/8.5.0"})
            with urllib.request.urlopen(req) as r, open(p, "wb") as f:
                while True:
                    b = r.read(1 << 24)
                    if not b:
                        break
                    f.write(b)
        if os.path.getsize(p) == SIZE.get(name, os.path.getsize(p)):
            break
        log("size mismatch, retry", name, os.path.getsize(p))
    assert os.path.getsize(p) == SIZE.get(name, os.path.getsize(p)), ("download failed", name)
    log("downloaded", name, f"{os.path.getsize(p) / 1e9:.2f} GB in {time.time() - t0:.0f} s")
    return p


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while True:
            b = f.read(1 << 24)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def chain_k(fwy, direction, pm, valid, K=KNB):
    """k-th measuring sensor up- and downstream on the same route and direction (-1 = none; 3 miles per hop)."""
    n = len(fwy)
    o_ = {f"{w}{k}": np.full(n, -1, np.int64) for w in ("up", "dn") for k in range(1, K + 1)}
    df = pd.DataFrame({"f": fwy, "d": direction, "pm": pm, "i": np.arange(n)})
    for (f, d), grp in df.groupby(["f", "d"]):
        grp = grp.sort_values("pm")
        idx, pmv = grp.i.values, grp.pm.values.astype(float)
        if d in ("S", "W"):
            idx, pmv = idx[::-1], -pmv[::-1]
        vi = np.nonzero(valid[idx])[0]
        if not len(vi):
            continue
        pos = np.arange(len(idx))
        nxt, prv = np.searchsorted(vi, pos, "right"), np.searchsorted(vi, pos, "left") - 1
        for k in range(1, K + 1):
            j = nxt + (k - 1)
            ok = j < len(vi)
            t = vi[np.minimum(j, len(vi) - 1)]
            ok &= np.abs(pmv[t] - pmv) <= MAX_GAP_MI * k
            o_[f"dn{k}"][idx[ok]] = idx[t[ok]]
            j = prv - (k - 1)
            ok = j >= 0
            t = vi[np.maximum(j, 0)]
            ok &= np.abs(pmv[t] - pmv) <= MAX_GAP_MI * k
            o_[f"up{k}"][idx[ok]] = idx[t[ok]]
    for w in ("up", "dn"):
        for k in range(2, K + 1):
            o_[f"{w}{k}"][o_[f"{w}{k - 1}"] < 0] = -1
    return o_


def sensor_table():
    m = pd.read_csv(fetch("sensor_meta_feature.csv"), sep="\t")
    order = np.load(fetch("node_order.npy"))
    m["row"] = pd.Series(np.arange(len(order)), index=order).reindex(m.station_id).values
    s = m[(m.Type == "Mainline") & m.Lat.notna() & m.Lng.notna() & m.row.notna()]
    if SMOKE:
        s = s[s.District == SMOKE_DISTRICT]
    s = pd.DataFrame({"id": s.station_id.values, "row": s.row.values.astype(int), "district": s.District.values,
                      "fwy": s.Fwy.values.astype(int), "dir": s.Direction.values, "abs_pm": s["Abs PM"].values,
                      "lat": s.Lat.values, "lon": s.Lng.values})
    return s.sort_values(["fwy", "dir", "abs_pm", "id"]).reset_index(drop=True)


class TL:
    """A timeline of consecutive months of 2024: memmaps (T, N) float16 for V O Q (speed, occupancy, flow), PV PO PQ."""

    def __init__(self, name, months, n, year=2024):
        self.name, self.months, self.n, self.year = name, months, n, year
        self.md = MDAYS if year % 4 == 0 else {**MDAYS, 2: 28}
        self.epoch = pd.Timestamp(f"{year}-{months[0]:02d}-01")
        self.T = sum(self.md[m] for m in months) * 288
        self.a = {}

    def mm(self, k):
        p = os.path.join(WORKD, f"{self.name}_{k}.f16")
        if k not in self.a:
            if os.path.exists(p) and os.path.getsize(p) != self.T * self.n * 2:
                os.remove(p)                                               # another layout: rebuild
            self.a[k] = np.memmap(p, np.float16, "r+" if os.path.exists(p) else "w+", shape=(self.T, self.n))
        return self.a[k]

    def g(self, date):
        return int((pd.Timestamp(date) - self.epoch) / pd.Timedelta(minutes=5))

    def ok_files(self):
        return all(os.path.exists(os.path.join(WORKD, f"{self.name}_{k}.f16")) and
                   os.path.getsize(os.path.join(WORKD, f"{self.name}_{k}.f16")) == self.T * self.n * 2
                   for k in ("V", "O", "Q", "PV", "PO", "PQ"))


def load_months(tl, s):
    rows = s.row.values
    order = np.argsort(rows)
    g0 = 0
    for mo in tl.months:
        T = tl.md[mo] * 288
        raw = fetch(f"{tl.year}_p{mo:02d}.npy")
        src = np.load(raw, mmap_mode="r")
        assert src.shape == (16972, T, 3), src.shape
        o_ = [np.empty((T, tl.n), np.float16) for _ in range(3)]
        for a in range(0, tl.n, 500):
            j = order[a:a + 500]
            blk = np.asarray(src[rows[j]])
            for c in range(3):
                o_[c][:, j] = blk[:, :, c].T
        miss = ~(o_[2] > 0)
        for c, k in ((2, "V"), (1, "O"), (0, "Q")):
            o_[c][miss] = np.nan
            tl.mm(k)[g0:g0 + T] = o_[c]
        g0 += T
        del src, o_
        if tl.year != 2024 and os.path.dirname(os.path.abspath(raw)) == os.path.abspath(DATA):
            gc.collect()                                   # a downloaded month of another year is not kept (disk)
            os.remove(raw)
        log(tl.name, "month", mo, "loaded; missing share", round(float(miss.mean()), 4))


def clean(tl):
    V = tl.mm("V")
    est = np.zeros((tl.T, tl.n), bool)
    for a in range(0, tl.T, WEEK):
        b = min(a + WEEK, tl.T)
        a1 = max(a - 1, 0)
        cur = np.asarray(V[a1:b])
        ref = np.asarray(V[a1 - WEEK:b - WEEK]) if a1 - WEEK >= 0 else np.asarray(V[a1 + WEEK:b + WEEK])
        if ref.shape[0] < cur.shape[0]:
            ref = np.vstack([ref, np.full((cur.shape[0] - ref.shape[0], tl.n), np.nan, np.float16)])
        eq = cur == ref
        e = eq.copy()
        e[1:] &= eq[:-1]
        if a1 == a:
            e[0] = eq[0] & eq[1]
        est[a:b] = e[a - a1:]
    for k in ("V", "O", "Q"):
        A_ = tl.mm(k)
        for a in range(0, tl.T, WEEK):
            blk = np.asarray(A_[a:a + WEEK]).copy()
            blk[est[a:a + WEEK]] = np.nan
            A_[a:a + WEEK] = blk
    log(tl.name, "estimated steps set to missing:", round(float(est.mean()), 4))


def profile(tl):
    for src, dst in (("V", "PV"), ("O", "PO"), ("Q", "PQ")):
        A_, P = tl.mm(src), tl.mm(dst)
        P[:] = np.nan
        for g0 in range(WEEK * PROF_MIN, tl.T, 288):
            st = []
            for k in range(1, PROF_WEEKS + 1):
                a = g0 - k * WEEK
                if a < 0:
                    break
                x = np.asarray(A_[max(a - 1, 0):min(a + 289, tl.T)], np.float32)
                if a - 1 < 0:
                    x = np.vstack([np.full((1, tl.n), np.nan, np.float32), x])
                if x.shape[0] < 290:
                    x = np.vstack([x, np.full((290 - x.shape[0], tl.n), np.nan, np.float32)])
                st.append(x)
            st = np.sort(np.stack(st), 0)
            cnt = np.isfinite(st).sum(0)
            lo = np.take_along_axis(st, np.maximum(cnt - 1, 0)[None] // 2, 0)[0]
            hi = np.take_along_axis(st, (cnt // 2)[None].clip(max=st.shape[0] - 1), 0)[0]
            med = 0.5 * (lo + hi)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                med[cnt < PROF_MIN] = np.nan
                sm = np.nanmean(np.stack([med[:-2], med[1:-1], med[2:]]), 0)
            sm[np.isnan(med[1:-1])] = np.nan
            P[g0:g0 + 288] = sm[:min(288, tl.T - g0)]
    log(tl.name, "profile built")


def is_done(tag):
    return os.path.exists(os.path.join(WORKD, tag + ".done"))


def mark(tag):
    open(os.path.join(WORKD, tag + ".done"), "w").write(time.strftime("%Y-%m-%d %H:%M:%S"))


def ensure_tl(name, months, year=2024):
    """Timeline with cleaned values and profile; rebuilt when its files are absent or of another layout."""
    tl = TL(name, months, N, year)
    if not (is_done(f"{name}_loaded") and is_done(f"{name}_profile") and tl.ok_files()):
        if year == 2024:
            for m_ in months:
                fetch(f"2024_p{m_:02d}.npy")
        load_months(tl, S)
        clean(tl)
        mark(f"{name}_loaded")
        profile(tl)
        mark(f"{name}_profile")
        for a_ in tl.a.values():
            a_.flush()
    return tl


KINDS = (("collision", 1), ("hit and run", 1), ("traffic hazard", 2), ("fire", 3), ("animal", 4), ("construction", 5),
         ("maintenance", 5), ("traffic break", 6), ("sig alert", 6), ("closure", 6), ("spinout", 7), ("wrong way", 8))


def read_incidents(months, tl):
    """Incident rows of the given months only (the sealed month is read only by the final run, after the freeze)."""
    i = pd.read_csv(fetch(f"incidents_y{tl.year}.csv"), sep="\t", low_memory=False)
    t = pd.to_datetime(i.dt, format="%m/%d/%Y %H:%M:%S", errors="coerce")
    keep = t.dt.month.isin(months).values
    i, t = i[keep], t[keep]
    d = i.Freeway_direction.str.upper()
    low = i.DESCRIPTION.astype(str).str.lower()
    kind = np.zeros(len(i), np.int64)
    for txt, code in reversed(KINDS):
        kind[low.str.contains(txt, regex=False).values] = code
    o = pd.DataFrame({"tmin": ((t - tl.epoch) / pd.Timedelta(minutes=1)).values, "fwy": i.Fwy.fillna(-1).astype(int).values,
                      "dir": d.where(d.isin(["N", "S", "E", "W"])).values, "abs_pm": i["Abs PM"].values,
                      "lat": pd.to_numeric(i.Latitude, errors="coerce").values,
                      "lon": pd.to_numeric(i.Longitude, errors="coerce").values,
                      "col": (low.str.contains("collision", regex=False) | low.str.contains("hit and run", regex=False)).values.astype(int),
                      "kind": kind, "dur": pd.to_numeric(i.duration, errors="coerce").values})
    o = o[np.isfinite(o.tmin) & np.isfinite(o.lat) & np.isfinite(o.lon) & o.lat.between(32, 42.5) & o.lon.between(-125, -114)]
    return o.sort_values("tmin").reset_index(drop=True)


# ====================================================================================== 2. the fixed metric
# >>> FIXED (the SHA-256 of this section is printed by every batch; experiments cannot change it)
def xyz(lat, lon):
    la, lo = np.radians(np.asarray(lat, float)), np.radians(np.asarray(lon, float))
    return np.c_[np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)] * R_EARTH


def near_pairs(inc, sen, radius, same_road):
    """(incident row, sensor row, metres) for every sensor within radius; same route and direction if asked
    (either direction when the log gives none)."""
    from scipy.spatial import cKDTree
    tree = cKDTree(xyz(sen.lat.values, sen.lon.values))
    p = xyz(inc.lat.values, inc.lon.values)
    chord = 2 * R_EARTH * np.sin(radius / (2 * R_EARTH))
    res = tree.query_ball_point(p, chord)
    ii = np.repeat(np.arange(len(inc)), [len(r) for r in res])
    ss = np.fromiter((j for r in res for j in r), np.int64, len(ii))
    if same_road:
        idir = inc["dir"].fillna("").values[ii]
        ok = (inc.fwy.values[ii] == sen.fwy.values[ss]) & ((idir == "") | (idir == sen["dir"].values[ss]))
        ii, ss = ii[ok], ss[ok]
    d = np.linalg.norm(p[ii] - xyz(sen.lat.values[ss], sen.lon.values[ss]), axis=1)
    return ii, ss, d


def win_steps(tmin, lo_min, hi_min):
    """Steps g (same origin as tmin, minutes) whose alarm time a = 5(g+1) lies in [tmin+lo_min, tmin+hi_min]."""
    glo = np.ceil((tmin + lo_min) / 5.0).astype(np.int64) - 1
    ghi = np.floor((tmin + hi_min) / 5.0).astype(np.int64) - 1
    return glo, ghi


def paint(mask, ss, glo, ghi):
    T = mask.shape[0]
    glo = np.clip(glo, 0, T)
    ghi = np.clip(ghi + 1, 0, T)
    for s, a, b in zip(ss.tolist(), glo.tolist(), ghi.tolist()):
        if b > a:
            mask[a:b, s] = True


class Ctx:
    pass


def make_ctx(tl, g0, g1, inc, s, train=False):
    """Masks and collision events of the steps g0..g1-1 of a timeline (in memory)."""
    T, N_ = g1 - g0, tl.n
    c = Ctx()
    c.tl, c.g0, c.g1, c.T, c.N = tl, g0, g1, T, N_
    tr = inc.tmin.values - g0 * 5.0
    sel = (tr > -ANY_MIN - 10) & (tr < T * 5 + ANY_MIN + 10)
    ic, tr = inc[sel].reset_index(drop=True), tr[sel]
    rep = ~np.isnan(np.asarray(tl.mm("V")[g0:g1]))
    ii, ss, _ = near_pairs(ic, s, D_ANY, False)
    c.busy = np.zeros((T, N_), bool)
    paint(c.busy, ss, *win_steps(tr[ii], -ANY_MIN, ANY_MIN))
    col = ic[ic["col"] == 1].reset_index(drop=True)
    tc = col.tmin.values - g0 * 5.0
    ii, ss, _ = near_pairs(col, s, D_NEAR, True)
    c.nearcol = np.zeros((T, N_), bool)
    paint(c.nearcol, ss, *win_steps(tc[ii], -STRICT_MIN, STRICT_MIN))
    if train:
        c.pos = np.zeros((T, N_), bool)
        paint(c.pos, ss, *win_steps(tc[ii], -5.0, POST))
        c.tr_pairs = (col, ii, ss, tc)                    # collisions, pair rows, sensors, minute in the span
        c.inc_near = (ic, tr) + near_pairs(ic, s, D_NEAR, True)[:2]      # every incident type: for label experiments
    ev = col[(tc >= 0) & (tc < T * 5)].reset_index(drop=True)
    te = ev.tmin.values - g0 * 5.0
    ii, ss, dd = near_pairs(ev, s, D_NEAR, True)
    lo, hi = win_steps(te[ii], -PRE, POST)
    lo0, _ = win_steps(te[ii], 0.0, POST)
    cs = np.vstack([np.zeros((1, N_), np.int32), np.cumsum(rep, 0, dtype=np.int32)])
    live = cs[np.clip(hi, 0, T - 1) + 1, ss] - cs[np.clip(lo, 0, T - 1), ss] >= 6
    del cs
    ev["n_near"] = np.bincount(ii, minlength=len(ev))
    ev["n_live"] = np.bincount(ii[live], minlength=len(ev))
    ii, ss, dd, lo, lo0, hi = ii[live], ss[live], dd[live], lo[live], lo0[live], hi[live]
    near_s = np.full(len(ev), -1, np.int64)
    o = np.argsort(-dd)
    near_s[ii[o]] = ss[o]
    ev["nearest"], ev["day"], ev["trel"] = near_s, (te // 1440).astype(int), te
    c.ev, c.pe, c.ps, c.lo, c.lo0, c.hi = ev, ii, ss, lo, lo0, hi
    c.inr = ev.n_live.values > 0
    c.rep = rep
    c.rep_day = rep.reshape(T // 288, 288, N_).sum((1, 2)) / 288.0
    c.clear_day = (rep & ~c.busy).reshape(T // 288, 288, N_).sum((1, 2)) / 288.0
    c.rep_s = rep.sum(0)
    return c


def measure(keys, c, light=False):
    """Per-event and per-day quantities for one set of alarms (sorted keys s * T + t)."""
    T = c.T
    sa, ta = keys // T, keys % T
    nE = len(c.ev)
    r = {"n_alarms": len(keys)}
    fa = ~c.busy[ta, sa] if len(keys) else np.zeros(0, bool)
    st = ~c.nearcol[ta, sa] if len(keys) else np.zeros(0, bool)
    r["fa_rate"] = fa.sum() / c.clear_day.sum()
    r["strict_rate"] = st.sum() / c.rep_day.sum()
    r["match_col"] = int((~st).sum())
    base = c.ps * T

    def hits(lo, hi):
        ok = (hi >= 0) & (lo < T) & (hi >= lo)
        lo, hi = np.clip(lo, 0, T - 1), np.clip(hi, 0, T - 1)
        i0 = np.searchsorted(keys, base + lo, "left")
        i1 = np.searchsorted(keys, base + hi, "right")
        return (i1 > i0) & ok

    r["det"] = np.bincount(c.pe, hits(c.lo, c.hi), minlength=nE) > 0
    if light:
        return r
    r["det0"] = np.bincount(c.pe, hits(c.lo0, c.hi), minlength=nE) > 0
    a2h, a2n = np.zeros(nE), np.zeros(nE)                # no skill a2: the same alarms, events moved by whole weeks
    for sh in [k * WEEK for k in (-3, -2, -1, 1, 2, 3)]:
        lo, hi = c.lo + sh, c.hi + sh
        inside = (lo >= 0) & (hi < T)
        hk = hits(np.where(inside, lo, 1), np.where(inside, hi, 0))
        a2n += np.bincount(c.pe, inside, minlength=nE) > 0
        a2h += np.bincount(c.pe, hk, minlength=nE) > 0
    r["a2h"], r["a2n"] = a2h, a2n
    return r


def share(det, sel):
    return float(det[sel].mean()) if sel.any() else float("nan")


def sparse_onsets(key, T, k=1):
    """key: sorted keys s * T + t of the steps with score >= threshold -> alarm starts (persistence k, then runs:
    a flagged step with no flag on that sensor in the 30 minutes before)."""
    if not len(key):
        return key
    if k > 1:
        brk = np.r_[True, np.diff(key) != 1] | (key % T == 0)
        idx = np.arange(len(key))
        start = np.maximum.accumulate(np.where(brk, idx, 0))
        key = key[idx - start >= k - 1]
    if not len(key):
        return key
    d = np.diff(key)
    prev_close = np.r_[False, (d <= 6) & (key[1:] // T == key[:-1] // T)]
    return key[~prev_close]


def pick(curve, target):
    """Row of the curve with most detections at a false-alarm rate <= target (None if none)."""
    ok = curve[:, 1] <= target
    if not ok.any():
        return None
    j = np.nonzero(ok)[0]
    return curve[j[np.argmax(curve[j, 3])]]


def cands(Sc, cut):
    """Sorted keys s * T + t and scores of the steps with score >= cut (Sc: (T, N), NaN = no score)."""
    T = Sc.shape[0]
    ks, zs = [], []
    with np.errstate(invalid="ignore"):
        for a in range(0, T, 720):
            x = np.asarray(Sc[a:a + 720], np.float32)
            t, s = np.nonzero(x >= cut)
            ks.append(s.astype(np.int64) * T + t + a)
            zs.append(x[t, s])
    key, z = np.concatenate(ks), np.concatenate(zs)
    o = np.argsort(key, kind="stable")
    return key[o], z[o]


def tail_grid(Sc, n, lo, hi):
    x = np.asarray(Sc[::max(1, Sc.shape[0] // 1200)], np.float32).ravel()
    x = x[np.isfinite(x)]
    return np.unique(np.quantile(x, 1.0 - np.geomspace(hi, lo, n)))


def curve_from_cands(key, z, c, ths):
    rows = []
    for th in ths:
        kk = key[z >= th]
        for k in (1, 2):
            r = measure(sparse_onsets(kk, c.T, k), c, light=True)
            rows.append((float(th), float(r["fa_rate"]), float(r["strict_rate"]), share(r["det"], c.inr), k))
    return np.array(rows)


class Events:
    """Alarm events (alarms on the same route and direction, at most 3 km and 15 min apart, merged) and whether an
    incident of any type ("any") or a collision ("col") was logged on the same route number within 3 km, from 30
    minutes before to 60 minutes after the event."""

    LO, HI, M = -30.0, 60.0, 1_000_000.0

    def __init__(self, c, inc, s):
        self.c, self.s, self.T = c, s, c.T
        self.grp = pd.factorize(s.fwy.astype(str) + s["dir"].astype(str))[0]
        self.lim = (float(inc.tmin.min()), float(inc.tmin.max()))
        ii, ss, _ = near_pairs(inc, s, 3000.0, False)
        ok = inc.fwy.values[ii] == s.fwy.values[ss]
        ii, ss = ii[ok], ss[ok]
        m = inc["col"].values[ii] == 1
        self.K = {"any": np.sort(ss * self.M + inc.tmin.values[ii] + 1000.0),
                  "col": np.sort(ss[m] * self.M + inc.tmin.values[ii[m]] + 1000.0)}

    def events(self, keys):
        T = self.T
        if not len(keys):
            return np.zeros(0, np.int64), np.zeros(0)
        s, t = keys // T, keys % T
        o = np.lexsort((t, self.grp[s]))
        gs, ts, pm = self.grp[s][o], t[o], self.s.abs_pm.values[s][o]
        n = len(o)
        rows, cols = [], []
        d = 1
        while d < n:
            same = (gs[d:] == gs[:-d]) & (ts[d:] - ts[:-d] <= 3)
            if not same.any():
                break
            i = np.nonzero(same & (np.abs(pm[d:] - pm[:-d]) <= 3.0 / 1.609344))[0]
            rows.append(i)
            cols.append(i + d)
            d += 1
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import connected_components
        r = np.concatenate(rows) if rows else np.zeros(0, np.int64)
        c_ = np.concatenate(cols) if cols else np.zeros(0, np.int64)
        _, lab = connected_components(coo_matrix((np.ones(len(r), bool), (r, c_)), shape=(n, n)), directed=False)
        first = np.lexsort((ts, lab))
        keep = first[np.r_[True, lab[first][1:] != lab[first][:-1]]]
        return s[o][keep], 5.0 * (self.c.g0 + ts[keep] + 1)

    def matched(self, d, es, ea, shift=0.0):
        K = self.K[d]
        a = np.searchsorted(K, es * self.M + ea + shift + self.LO + 1000.0, "left")
        b = np.searchsorted(K, es * self.M + ea + shift + self.HI + 1000.0, "right")
        return b > a

    def chance(self, d, es, ea):
        h = n = 0
        for k in (-3, -2, -1, 1, 2, 3):
            sh = k * WEEK * 5.0
            ok = (ea + sh - 60 >= self.lim[0]) & (ea + sh + 60 <= self.lim[1])
            h += self.matched(d, es[ok], ea[ok], sh).sum()
            n += ok.sum()
        return float(h / n) if n else float("nan")


def evaluate(Sc, c, evs, ref=None, frozen=None, light=False):
    """THE METRIC. Sc: (T, N) score of every sensor and step of the span of c (NaN = no alarm possible).
    M = mean share of in-range collisions found at 1 false alarm per sensor per day / week / month (thresholds from
    a fixed grid on this span, or `frozen` from the search slice); P5, P20 = precision of the alarm events at 5 and
    20 events per day. ref: the result of the bar on the same span (paired day bootstrap of M)."""
    Sc = np.asarray(Sc, np.float32)
    assert Sc.shape == (c.T, c.N), (Sc.shape, c.T, c.N)
    Sc = np.where(np.isfinite(Sc), Sc, np.nan)
    days = c.T // 288
    o = {"n": int(c.inr.sum()), "days": days, "levels": {}, "share": {}, "narrow": {}, "a2": {}, "fa": {}, "strict": {},
         "P": {}, "det": {}}
    if not np.isfinite(Sc).any():
        o.update(M=0.0, a2m=0.0, skill=0.0)
        return o
    if frozen is None:
        ths = tail_grid(Sc, 40, 5e-6, 0.08)
        key, z = cands(Sc, float(ths.min()))
        curve = curve_from_cands(key, z, c, ths)
        for lv, tg in TARGETS.items():
            row = pick(curve, tg)
            if row is not None:
                o["levels"][lv] = {"th": float(row[0]), "k": int(row[4])}
    else:
        o["levels"] = {lv: dict(e) for lv, e in frozen["levels"].items()}
        cut = [e["th"] for e in o["levels"].values()] + [p["th"] for p in frozen["P"].values() if p.get("th") is not None]
        key, z = cands(Sc, float(min(cut)))
    for lv in TARGETS:
        if lv not in o["levels"]:
            o["share"][lv], o["narrow"][lv], o["a2"][lv], o["fa"][lv], o["strict"][lv] = 0.0, 0.0, 0.0, 0.0, 0.0
            o["det"][lv] = np.zeros(len(c.ev), bool)
            continue
        e = o["levels"][lv]
        r = measure(sparse_onsets(key[z >= e["th"]], c.T, e["k"]), c, light=light)
        o["det"][lv] = r["det"]
        o["share"][lv] = share(r["det"], c.inr)
        o["fa"][lv], o["strict"][lv] = float(r["fa_rate"]), float(r["strict_rate"])
        if not light:
            o["narrow"][lv] = share(r["det0"], c.inr)
            o["a2"][lv] = float(r["a2h"][c.inr].sum() / max(r["a2n"][c.inr].sum(), 1))
    o["M"] = float(np.mean([o["share"][lv] for lv in TARGETS]))
    if not light:
        o["a2m"] = float(np.mean([o["a2"][lv] for lv in TARGETS]))
        o["skill"] = o["M"] - o["a2m"]
        order = np.argsort(-z, kind="stable")

        def ev_top(n):
            return evs.events(sparse_onsets(np.sort(key[order[:n]]), c.T, 1))

        for name, per_day in (("5", 5), ("20", 20)):
            target = per_day * days
            if not len(order):
                break
            if frozen is not None:
                th = frozen["P"].get(name, {}).get("th")
                if th is None:
                    continue
                es, ea = evs.events(sparse_onsets(key[z >= th], c.T, 1))
            else:
                n = 1
                while n < len(order) and len(ev_top(n)[0]) <= target:
                    n *= 2
                lo_, hi_ = max(n // 2, 1), min(n, len(order))
                while hi_ - lo_ > 1:
                    mid = (lo_ + hi_) // 2
                    if len(ev_top(mid)[0]) <= target:
                        lo_ = mid
                    else:
                        hi_ = mid
                th = float(z[order[lo_ - 1]])
                es, ea = ev_top(lo_)
            ne = len(es)
            o["P"][name] = {"th": th, "events": int(ne), "per_day": ne / days,
                            "any": float(evs.matched("any", es, ea).mean()) if ne else float("nan"),
                            "col": float(evs.matched("col", es, ea).mean()) if ne else float("nan"),
                            "chance_any": evs.chance("any", es, ea) if ne else float("nan")}
    if ref is not None:
        sel = c.inr
        u, inv = np.unique(c.ev.day.values[sel], return_inverse=True)
        num = np.zeros(len(u))
        for lv in TARGETS:
            num += np.bincount(inv, o["det"][lv][sel].astype(float) - ref["det"][lv][sel].astype(float), minlength=len(u))
        num /= len(TARGETS)
        cnt = np.bincount(inv, minlength=len(u)).astype(float)
        idx = np.random.default_rng(7).integers(0, len(u), (NB, len(u)))
        d = num[idx].sum(1) / cnt[idx].sum(1)
        o["dM"] = o["M"] - ref["M"]
        o["dM_ci"] = [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]
    return o
# <<< FIXED


def eval_sha():
    try:
        src = open(__file__, encoding="utf-8").read()
        a, b = src.index("# >>> FIXED"), src.index("# <<< FIXED")
        return hashlib.sha256(src[a:b].replace("\r\n", "\n").encode("utf-8")).hexdigest()[:16]
    except Exception as e:                                             # __file__ missing (pasted cell)
        return "unknown:" + type(e).__name__


EVAL_SHA = eval_sha()
out(f"AR_EVAL_SHA {EVAL_SHA}")

# ====================================================================================== 3. prepared data
for name in ("incidents_y2024.csv", "sensor_meta_feature.csv", "node_order.npy"):
    p_ = fetch(name)
    if name in SHA:
        assert sha256_file(p_) == SHA[name], ("sha256 mismatch", name)
S = sensor_table()
N = len(S)
A = svc("timeline_A", ensure_tl, "A", A_MONTHS)
gt0, gt1 = A.g(SPAN_DATES["train"][0]), A.g(SPAN_DATES["train"][1])
alive = np.isfinite(np.asarray(A.mm("V")[gt0:gt1])).mean(0) >= 0.5
NBR = chain_k(S.fwy.values, S["dir"].values, S.abs_pm.values, alive)
pmv = S.abs_pm.values
DIST_UP = np.where(NBR["up1"] >= 0, np.abs(pmv[np.maximum(NBR["up1"], 0)] - pmv), np.nan)
DIST_DN = np.where(NBR["dn1"] >= 0, np.abs(pmv[np.maximum(NBR["dn1"], 0)] - pmv), np.nan)
INC_A = read_incidents(A_MONTHS, A)


def span_ctx(name, train=False):
    return make_ctx(A, A.g(SPAN_DATES[name][0]), A.g(SPAN_DATES[name][1]), INC_A, S, train=train)


CT = svc("ctx_train", span_ctx, "train", True)
CV = svc("ctx_val", span_ctx, "val")
EV_V = svc("events_val", Events, CV, INC_A, S)
log("PREPARED", json.dumps({"sensors": int(N), "measuring_half_of_train": int(alive.sum()),
                            "train_collisions_in_range": int(CT.inr.sum()), "val_collisions": int(len(CV.ev)),
                            "val_in_range": int(CV.inr.sum()), "val_sensor_days": round(float(CV.rep_day.sum())),
                            "val_clear_sensor_days": round(float(CV.clear_day.sum()))}))

# ====================================================================================== 4. GPU engine
NANF = float("nan")
NB_T = {k: torch.from_numpy(np.where(v >= 0, v, N)).to(DEV) for k, v in NBR.items()}        # missing -> column N (NaN)
DIST_T = torch.from_numpy(np.stack([np.r_[DIST_UP, np.nan], np.r_[DIST_DN, np.nan]], 1).astype(np.float32)).to(DEV)


class Store:
    """Steps base..g1-1 of a timeline on the device: float16 (steps, N + 1) per channel; column N is NaN."""

    CH = ("V", "O", "Q", "PV", "PO", "PQ")

    def __init__(self, tl, g0=0, g1=None, pad=0):
        self.tl = tl
        self.base, self.g1 = max(g0 - pad, 0), tl.T if g1 is None else g1
        self.len = self.g1 - self.base
        self.D = {}
        for k in self.CH:
            t = torch.full((self.len, tl.n + 1), NANF, dtype=torch.float16, device=DEV)
            for a in range(0, self.len, 4032):
                x = np.ascontiguousarray(tl.mm(k)[self.base + a:self.base + min(a + 4032, self.len)])
                t[a:a + x.shape[0], :tl.n] = torch.from_numpy(x).to(DEV)
            self.D[k] = t
        self.dow0 = int(tl.epoch.dayofweek)

    def get(self, ch, t, s):
        """Channel value at steps t (timeline steps, long) and sensors s (long, N = none); NaN outside the store."""
        tt = t - self.base
        ok = (tt >= 0) & (tt < self.len)
        v = self.D[ch][tt.clamp(0, self.len - 1), s].float()
        return torch.where(ok, v, torch.full_like(v, NANF))

    def clock(self, t, s=None):
        return t % DAY, (self.dow0 + torch.div(t, DAY, rounding_mode="floor")) % 7

    def nb(self, name, s):
        return NB_T[name][s]

    def dist(self, s):
        return DIST_T[s]


def nanmean(xs):
    return torch.nanmean(torch.stack(xs, 1), 1)


def nanmax(xs):
    x = torch.stack(xs, 1)
    m = torch.where(torch.isnan(x), torch.full_like(x, -float("inf")), x).amax(1)
    return torch.where(torch.isinf(m), torch.full_like(m, NANF), m)


def nanmin(xs):
    return -nanmax([-x for x in xs])


def nanstd(xs):
    x = torch.stack(xs, 1)
    mu = torch.nanmean(x, 1, keepdim=True)
    return torch.sqrt(torch.nanmean((x - mu) ** 2, 1))


def blk_base(st, t, s, profile=True):
    """The inputs of the bar (same columns and order as common.features of the base work), for rows (t, s)."""
    def g(ch, k=0, nb=None):
        return st.get(ch, t - k, s if nb is None else st.nb(nb, s))
    v = [g("V", k) for k in LAGS_V]
    o = [g("O", k) for k in LAGS_V]
    q = [g("Q", k) for k in LAGS_V]
    c = v + o + q[:6]
    q_prev, v_prev, o_prev = nanmean(q[6:]), nanmean(v[6:]), nanmean(o[6:])
    c += [q_prev, v[0] - v[1], v[0] - v[2], v[0] - v[3], v[0] - v[6], v[0] - nanmax(v), v[0] - v_prev, nanstd(v)]
    c += [o[0] - o[1], o[0] - o[2], o[0] - o[3], o[0] - o_prev, o[0] / (o_prev + 0.01), q[0] / (q_prev + 1.0)]
    Vu = [g("V", k, "up1") for k in NB_LAGS]; Ou = [g("O", k, "up1") for k in NB_LAGS]; Qu = [g("Q", k, "up1") for k in range(3)]
    Vd = [g("V", k, "dn1") for k in NB_LAGS]; Od = [g("O", k, "dn1") for k in NB_LAGS]; Qd = [g("Q", k, "dn1") for k in range(3)]
    c += Vu + Ou + Qu + Vd + Od + Qd
    for k in range(3):
        c += [Ou[k] - o[k], o[k] - Od[k], Ou[k] - Od[k]]
    c += [(Ou[0] - Od[0]) / (Ou[0] + 0.01), (o[0] - Od[0]) / (o[0] + 0.01), (Ou[0] - o[0]) / (Ou[0] + 0.01),
          (Od[2] - Od[0]) / (Od[2] + 0.01), (o[2] - o[0]) / (o[2] + 0.01)]
    c += [Vu[0] - v[0], v[0] - Vd[0], (Vu[0] - v[0]) - (Vu[3] - v[3]), (v[0] - Vd[0]) - (v[3] - Vd[3])]
    dist = st.dist(s)
    c += [dist[:, 0], dist[:, 1]]
    for key in ("up2", "dn2"):
        a0, a2 = g("V", 0, key), g("V", 2, key)
        c += [a0, g("O", 0, key), a0 - a2]
    tod, dow = st.clock(t, s)
    c += [tod.float(), dow.float(), (dow >= 5).float()]
    if profile:
        c += [v[k] - g("PV", k) for k in PV_LAGS] + [o[k] - g("PO", k) for k in PO_LAGS]
        c += [q[0] / (g("PQ", 0) + 1.0), q[2] / (g("PQ", 2) + 1.0), g("PV"), g("PO"), g("PQ")]
        for k in (0, 2):
            c += [Vu[k] - g("PV", k, "up1"), Vd[k] - g("PV", k, "dn1"), Ou[k] - g("PO", k, "up1"), Od[k] - g("PO", k, "dn1")]
    return torch.stack(c, 1)


def cupy_view(X):
    import cupy as cp
    try:
        return cp.from_dlpack(X)
    except Exception:
        return cp.asarray(X)


XGB_GPU = {"ok": DEV == "cuda" and HAVE_XGB}     # device arrays straight into xgboost; falls back to numpy on any error
BASE_PAR = dict(objective="binary:logistic", eta=0.08, max_leaves=63, max_depth=0, grow_policy="lossguide",
                min_child_weight=20, reg_lambda=1.0, colsample_bytree=0.8, max_bin=256, tree_method="hist")


def _to_xgb(X):
    if XGB_GPU["ok"]:
        try:
            return cupy_view(X.contiguous())
        except Exception as e:
            XGB_GPU["ok"] = False
            log("cupy path off:", type(e).__name__, str(e)[:120])
    return X.detach().cpu().numpy()


FITTED = []                                    # boosters fitted since the last Lab.start() (saved by the final run)
NETS = []                                      # corridor networks trained since the last Lab.start()


class Booster:
    """Gradient boosting on device tensors. XGBoost when present (GPU on Colab), else scikit-learn (local test)."""

    def __init__(self, X, y, w=None, rounds=None, seed=SEED, deadline=None, par=None, base=None, obj=None):
        rounds = ROUNDS if rounds is None else rounds
        yn = None if isinstance(y, (list, tuple)) else (y.detach().float().cpu().numpy() if torch.is_tensor(y) else np.asarray(y, np.float32))
        wn = None if w is None else (w.detach().float().cpu().numpy() if torch.is_tensor(w) else np.asarray(w, np.float32))
        self.rounds_done = rounds
        if HAVE_XGB:
            p = dict(BASE_PAR, device=DEV, seed=seed)
            p.update(par or {})
            stop = self._stopper(deadline)
            try:
                if isinstance(X, (list, tuple)):          # batches of float16 inputs: quantised one batch at a time
                    dm = xgb.QuantileDMatrix(self._batches(X, y), max_bin=p["max_bin"])
                else:
                    dm = xgb.QuantileDMatrix(_to_xgb(X), label=yn, weight=wn, max_bin=p["max_bin"])
            except Exception as e:
                if isinstance(X, (list, tuple)):
                    raise
                log("QuantileDMatrix failed, plain DMatrix:", type(e).__name__, str(e)[:120])
                XGB_GPU["ok"] = False
                dm = xgb.DMatrix(X.detach().cpu().numpy(), label=yn, weight=wn)
            self.m = xgb.train(p, dm, rounds, obj=obj, callbacks=[stop] if stop else None, xgb_model=base.m if base else None)
            self.m.set_param({"device": DEV})
            self.rounds_done = self.m.num_boosted_rounds()
            self.kind = "xgb"
            FITTED.append(self.m)
            del dm
        else:
            from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
            reg = (par or {}).get("objective", "").startswith("reg")
            cls = HistGradientBoostingRegressor if reg else HistGradientBoostingClassifier
            self.m = cls(max_iter=rounds, learning_rate=0.08, max_leaf_nodes=63, min_samples_leaf=20, random_state=seed)
            self.m.fit(X.detach().cpu().numpy(), yn if reg else (yn > 0.5).astype(int), sample_weight=wn)
            self.kind = "skr" if reg else "skc"

    @staticmethod
    def _batches(Xs, ys):
        class It(xgb.DataIter):
            def __init__(self):
                self.i, self.hold = 0, None
                super().__init__()

            def next(self, input_data):
                if self.i == len(Xs):
                    return False
                self.hold = Xs[self.i].float()
                input_data(data=_to_xgb(self.hold), label=ys[self.i].detach().float().cpu().numpy())
                self.i += 1
                return True

            def reset(self):
                self.i, self.hold = 0, None
        return It()

    @staticmethod
    def _stopper(deadline):
        if deadline is None:
            return None

        class Stop(xgb.callback.TrainingCallback):
            def after_iteration(self, model, epoch, evals_log):
                return time.time() > deadline
        return Stop()

    def predict(self, X):
        """Margin (log-odds for classifiers) as a float32 tensor on the device."""
        if self.kind == "xgb":
            if XGB_GPU["ok"]:
                try:
                    z = self.m.inplace_predict(cupy_view(X.contiguous()), predict_type="margin")
                    return torch.as_tensor(z, device=DEV).float()
                except Exception as e:
                    XGB_GPU["ok"] = False
                    log("cupy predict off:", type(e).__name__, str(e)[:120])
            z = self.m.inplace_predict(X.detach().cpu().numpy(), predict_type="margin")
            return torch.as_tensor(np.asarray(z), device=DEV).float()
        Xn = X.detach().cpu().numpy()
        z = self.m.predict(Xn) if self.kind == "skr" else self.m.decision_function(Xn)
        return torch.as_tensor(z, device=DEV).float()


def free_gpu():
    gc.collect()
    if DEV == "cuda":
        torch.cuda.empty_cache()
        try:
            import cupy as cp
            cp.get_default_memory_pool().free_all_blocks()
        except Exception:
            pass


def tmask(c, name):
    """A boolean (T, N) mask of a span context on the device (cached on the context)."""
    if not hasattr(c, "_t"):
        c._t = {}
    if name not in c._t:
        c._t[name] = torch.from_numpy(getattr(c, name)).to(DEV)
    return c._t[name]


def sample_rows(c, pos=None, rate=NEG_RATE, seed=3, lo=None, hi=None, neg_ok=None):
    """Training rows of a span: every measuring positive step and a random share of the clear steps.
    pos, neg_ok: (T, N) bool tensors (default: collision label, not busy). Returns timeline steps, sensors, labels."""
    pos = tmask(c, "pos") if pos is None else pos
    rep = tmask(c, "rep")
    neg_ok = ~tmask(c, "busy") if neg_ok is None else neg_ok
    gen = torch.Generator(device=DEV).manual_seed(seed)
    lo, hi = 0 if lo is None else max(lo - c.g0, 0), c.T if hi is None else min(hi - c.g0, c.T)
    ts, ss, ys = [], [], []
    for a in range(lo, hi, 2016):
        b = min(a + 2016, hi)
        p = pos[a:b]
        keep = rep[a:b] & (p | (neg_ok[a:b] & (torch.rand(p.shape, generator=gen, device=DEV) < rate)))
        ti, si = keep.nonzero(as_tuple=True)
        ts.append(ti + a + c.g0); ss.append(si); ys.append(p[ti, si].float())
    return torch.cat(ts), torch.cat(ss), torch.cat(ys)


def build_X(blocks, st, t, s, chunk=400000):
    return torch.cat([torch.cat([b(st, t[i:i + chunk], s[i:i + chunk]) for b in blocks], 1) for i in range(0, len(t), chunk)])


def score_span(c, st, rows_fn, steps=None):
    """(T, N) float32 tensor on the device: rows_fn(st, t, s) for every measuring step of the span, NaN elsewhere."""
    steps = steps or (144 if DEV == "cuda" else 36)
    Sc = None
    rep = tmask(c, "rep")
    for a in range(0, c.T, steps):
        ti, si = rep[a:a + steps].nonzero(as_tuple=True)
        if len(ti):
            z = rows_fn(st, ti + a + c.g0, si)
            z = z if isinstance(z, tuple) else (z,)                  # several outputs: one (T, N) tensor each
            if Sc is None:
                Sc = [torch.full((c.T, c.N), NANF, dtype=torch.float32, device=DEV) for _ in z]
            for S_, z_ in zip(Sc, z):
                S_[ti + a, si] = z_.float()
    if Sc is None:
        return torch.full((c.T, c.N), NANF, dtype=torch.float32, device=DEV)
    return Sc[0] if len(Sc) == 1 else tuple(Sc)


class Model:
    """Input blocks + a booster; predict(span context) -> (T, N) score."""

    def __init__(self, blocks):
        self.blocks = blocks
        self.b = None

    def X(self, st, t, s):
        return build_X(self.blocks, st, t, s)

    def fit(self, X, y, **k):
        self.b = Booster(X, y, **k)
        return self

    def rows(self, st, t, s):
        return self.b.predict(torch.cat([b(st, t, s) for b in self.blocks], 1))

    def predict(self, c, st=None):
        return score_span(c, st or store_of(c), self.rows)


STA = svc("store_A_on_device", Store, A)
STORES = {}


def store_of(c):
    """The device store of the timeline a span context belongs to (the sealed month has its own timeline)."""
    if c.tl is A:
        return STA
    if c.tl.name not in STORES:
        STORES[c.tl.name] = Store(c.tl)
    return STORES[c.tl.name]


class Lab:
    """What an experiment may touch: the train span (labels included), the store, the clock. Not the scored span's
    labels: predict() receives a span context and must use only its measuring mask (c.rep) and steps."""

    def __init__(self):
        self.train, self.A, self.store, self.S, self.inc = CT, A, STA, S, INC_A
        self.t_score = 120.0 if DEV == "cuda" else 60.0          # seconds one scoring of the search slice took (measured)
        self.shared = {}
        self.t0 = self.deadline = self.charged = 0.0
        self.note = {}
        self._tune = None

    def start(self):
        FITTED.clear()
        NETS.clear()
        self.t0, self.charged, self.note = time.time(), 0.0, {}
        self.deadline = self.t0 + BUDGET

    def left(self):
        return self.deadline - time.time() - self.charged

    def fit_deadline(self, n_scores=1.0, slack=20.0):
        """Latest moment a fit may end so that n_scores scorings of the search slice still fit in the budget."""
        return self.deadline - self.charged - n_scores * self.t_score - slack

    def g(self, name):
        return A.g(SPAN_DATES[name][0]), A.g(SPAN_DATES[name][1])

    def tune(self):
        """Context of the tune slice (inside train); its labels may be used."""
        if self._tune is None:
            self._tune = span_ctx("tune", True)
        return self._tune

    def share_once(self, key, fn):
        """Something computed once and used by several experiments: its time is charged in full to each user."""
        if key not in self.shared:
            t0 = time.time()
            self.shared[key] = (fn(), time.time() - t0)
        else:
            self.charged += self.shared[key][1]
        return self.shared[key][0]


LAB = Lab()

# ====================================================================================== 5. experiments
EXPS = {}                                      # name -> (function, family, one line)


def experiment(name, family, line):
    def deco(fn):
        EXPS[name] = (fn, family, line)
        return fn
    return deco


def bar_rows(lab, seed=3, lo=None, hi=None, pos=None, rate=NEG_RATE):
    return sample_rows(lab.train, pos=pos, rate=rate, seed=seed, lo=lo, hi=hi)


def fit_plain(lab, blocks, t, s, y, w=None, seed=SEED, extra=None, **k):
    m = Model(blocks)
    X = m.X(lab.store, t, s)
    if extra is not None:                                    # (inputs, labels) of rows outside the train span
        X, y = torch.cat([X, extra[0]]), torch.cat([y, extra[1]])
        del extra
        free_gpu()
    lab.note.update(rows=int(len(y)), pos=int(float(y.sum())), inputs=int(X.shape[1]))
    m.fit(X, y, w=w, seed=seed, deadline=lab.fit_deadline(), **k)
    lab.note["rounds"] = int(m.b.rounds_done)
    del X
    return m


@experiment("e01_bar", "control", "the booster bar refit: same inputs, labels, sample rate, 300 rounds")
def exp_bar(lab):
    t, s, y = bar_rows(lab)
    return fit_plain(lab, [blk_base], t, s, y).predict


@experiment("e02_bar_seed2", "control", "the bar with another negative sample and seed (noise floor)")
def exp_bar2(lab):
    t, s, y = bar_rows(lab, seed=13)
    return fit_plain(lab, [blk_base], t, s, y, seed=2).predict


@experiment("e03_days10", "data size", "learning curve: last 10 days of the train span only")
def exp_d10(lab):
    t, s, y = bar_rows(lab, lo=lab.g("d10")[0])
    return fit_plain(lab, [blk_base], t, s, y).predict


@experiment("e04_days20", "data size", "learning curve: last 20 days of the train span only")
def exp_d20(lab):
    t, s, y = bar_rows(lab, lo=lab.g("d20")[0])
    return fit_plain(lab, [blk_base], t, s, y).predict


def visible_rows(st, t, s):
    """Something visible at the row: speed 20% under usual, 8 mph lost in 10 minutes, occupancy 1.5 x usual + 0.02,
    or flow 30% under a usual flow of at least 20 vehicles per 5 minutes."""
    v0, v2, o0, q0 = st.get("V", t, s), st.get("V", t - 2, s), st.get("O", t, s), st.get("Q", t, s)
    pv, po, pq = st.get("PV", t, s), st.get("PO", t, s), st.get("PQ", t, s)
    return (v0 <= 0.8 * pv) | ((v2 - v0) >= 8.0) | (o0 >= 1.5 * po + 0.02) | ((q0 <= 0.7 * pq) & (pq >= 20.0))


@experiment("e05_impact_labels", "labels", "positives only where an impact is visible at the row; invisible positive rows left out")
def exp_impact(lab):
    t, s, y = bar_rows(lab)
    vis = visible_rows(lab.store, t, s)
    keep = (y < 0.5) | vis
    lab.note["pos_kept_share"] = round(float(vis[y > 0.5].float().mean()), 3)
    return fit_plain(lab, [blk_base], t[keep], s[keep], y[keep]).predict


def any_incident_mask(c, kinds=None):
    """(T, N) bool tensor: an incident (of the given kinds; all if None) near the sensor (800 m, same route and
    direction), logged 5 minutes before to 30 minutes after the alarm time."""
    ic, tr, ii, ss = c.inc_near
    m = np.zeros((c.T, c.N), bool)
    if kinds is not None:
        k = np.isin(ic["kind"].values[ii], kinds)
        ii, ss = ii[k], ss[k]
    paint(m, ss, *win_steps(tr[ii], -5.0, POST))
    return torch.from_numpy(m).to(DEV)


@experiment("e06_any_incident_pos", "labels", "every incident type near the sensor is a positive (2.4 times more positives)")
def exp_anypos(lab):
    pos = any_incident_mask(lab.train) | tmask(lab.train, "pos")
    t, s, y = bar_rows(lab, pos=pos)
    return fit_plain(lab, [blk_base], t, s, y).predict


def state_of(st, t, s):
    """0 night (21-05 h), 1 usually free (usual speed >= 60 mph), 2 usually slower, 3 no usual value."""
    tod, _ = st.clock(t)
    pv = st.get("PV", t, s)
    stt = torch.where(pv >= 60.0, torch.ones_like(tod), torch.full_like(tod, 2))
    stt = torch.where(torch.isnan(pv), torch.full_like(tod, 3), stt)
    return torch.where((tod >= 252) | (tod < 60), torch.zeros_like(tod), stt)


@experiment("e07_state_thresholds", "decision", "per-state score offsets (night / usually free / usually slow) chosen on the tune slice")
def exp_state(lab):
    g0, g1 = lab.g("fit")
    t, s, y = bar_rows(lab, lo=g0, hi=g1)
    m = fit_plain(lab, [blk_base], t, s, y)
    ct = lab.tune()
    Sc = m.predict(ct)
    stt = score_span(ct, lab.store, lambda st, t_, s_: state_of(st, t_, s_).float())
    Scn, stn = Sc.cpu().numpy(), stt.cpu().numpy()
    del Sc, stt
    ths = tail_grid(Scn, 24, 5e-6, 0.08)
    key, z = cands(Scn, float(ths.min()) - 0.8)
    kst = stn[key % ct.T, key // ct.T].astype(int)

    def M_of(off):
        curve = curve_from_cands(key, z + off[kst], ct, ths)
        r = [pick(curve, tg) for tg in TARGETS.values()]
        return float(np.mean([x[3] if x is not None else 0.0 for x in r]))

    off = np.zeros(4)
    best = M_of(off)
    lab.note["tune_M_before"] = round(100 * best, 2)
    for j in (0, 1, 2):
        for d in (-0.6, -0.3, 0.3, 0.6):
            if lab.left() < 2.2 * lab.t_score + 30:
                break
            trial = off.copy()
            trial[j] = d
            v = M_of(trial)
            if v > best:
                best, off[j] = v, d
    lab.note.update(tune_M_after=round(100 * best, 2), offsets=[float(x) for x in off])
    offt = torch.tensor(off, dtype=torch.float32, device=DEV)

    def predict(c):
        base = m.predict(c)
        stv = score_span(c, store_of(c), lambda st, t_, s_: state_of(st, t_, s_).float())
        shifted = base + offt[torch.nan_to_num(stv, nan=3.0).long()]
        return shifted, {"same_model_no_offsets": base}
    return predict


def prior_tables():
    """Collisions and incidents per sensor and day in the months before the train span, by time band and weekday or
    weekend (800 m, same route and direction). Uses only the log dated before the train span."""
    lo_d, hi_d = SPAN_DATES["prior"]
    months = sorted(set(range(pd.Timestamp(lo_d).month, pd.Timestamp(hi_d).month + 1)))
    inc = read_incidents(months, A)
    t0, t1 = A.g(lo_d) * 5.0, A.g(hi_d) * 5.0
    inc = inc[(inc.tmin >= t0) & (inc.tmin < t1)].reset_index(drop=True)
    ii, ss, _ = near_pairs(inc, S, D_NEAR, True)
    stamp = A.epoch + pd.to_timedelta(inc.tmin.values[ii], unit="m")
    hour = stamp.hour.values
    band = np.where((hour >= 21) | (hour < 5), 0, np.where(hour < 10, 1, np.where(hour < 15, 2, 3)))
    wk = (stamp.dayofweek.values >= 5).astype(int)
    days = pd.date_range(lo_d, pd.Timestamp(hi_d) - pd.Timedelta(days=1))
    nd = np.array([(days.dayofweek < 5).sum(), (days.dayofweek >= 5).sum()], float)
    tabs = np.zeros((2, N + 1, 4, 2), np.float32)
    for j, m in enumerate((inc["col"].values[ii] == 1, np.ones(len(ii), bool))):
        np.add.at(tabs[j], (ss[m], band[m], wk[m]), 1.0)
    rate_band = tabs / np.maximum(nd, 1.0)[None, None, None, :]
    rate_all = tabs.sum((2, 3)) / max(nd.sum(), 1.0)
    rate_band[:, N], rate_all[:, N] = np.nan, np.nan
    return torch.from_numpy(rate_band).to(DEV), torch.from_numpy(rate_all).to(DEV)


def blk_prior(st, t, s):
    rb, ra = PRIOR["tabs"]
    tod, dow = st.clock(t)
    hour = torch.div(tod, 12, rounding_mode="floor")
    band = 1 + (hour >= 10).long() + (hour >= 15).long()
    band = torch.where((hour >= 21) | (hour < 5), torch.zeros_like(band), band)
    wk = (dow >= 5).long()
    c = [ra[0, s], ra[1, s], rb[0, s, band, wk], rb[1, s, band, wk], ra[0, NB_T["up1"][s]], ra[0, NB_T["dn1"][s]]]
    return torch.log1p(torch.stack(c, 1) * 30.0)


PRIOR = {}


@experiment("e08_location_prior", "prior", "collisions per sensor in earlier months, by time band, as inputs")
def exp_prior(lab):
    if "tabs" not in PRIOR:
        PRIOR["tabs"] = svc("prior_tables", prior_tables)
    t, s, y = bar_rows(lab)
    return fit_plain(lab, [blk_base, blk_prior], t, s, y).predict


def blk_conserve(st, t, s):
    """Vehicle conservation between consecutive stations: cars in minus cars out, accumulated over 15 / 30 / 60 min,
    against the usual imbalance (which holds the usual ramp flows). Positive = vehicles stored in the segment."""
    def lagsum(ch, nb, w):
        x = torch.stack([st.get(ch, t - k, s if nb is None else NB_T[nb][s]) for k in range(w)], 1)
        return x
    c = []
    q, pq = lagsum("Q", None, 12), lagsum("PQ", None, 12)
    for nb, sign in (("up1", 1.0), ("dn1", -1.0)):
        qn, pqn = lagsum("Q", nb, 12), lagsum("PQ", nb, 12)
        d = sign * ((qn - q) - (pqn - pq))                       # excess storage per step in the segment
        raw = sign * (qn - q)
        for w in (3, 6, 12):
            n = torch.isfinite(d[:, :w]).sum(1).float()
            acc = torch.nansum(d[:, :w], 1) * w / n.clamp(min=1)
            acc = torch.where(n >= w / 2, acc, torch.full_like(acc, NANF))
            c += [acc, acc / (torch.nansum(pq[:, :w], 1) + 10.0)]
        c += [torch.nansum(raw[:, :6], 1) / (torch.nansum(qn[:, :6] + q[:, :6], 1) + 1.0),
              torch.nansum(qn[:, :6], 1) / (torch.nansum(pqn[:, :6], 1) + 1.0),
              torch.nansum(qn[:, :12], 1) / (torch.nansum(pqn[:, :12], 1) + 1.0)]
    c += [torch.nansum(q[:, :6], 1) / (torch.nansum(pq[:, :6], 1) + 1.0),
          torch.nansum(q[:, :12], 1) / (torch.nansum(pq[:, :12], 1) + 1.0)]
    return torch.stack(c, 1)


@experiment("e09_conservation", "new framing", "vehicle conservation between stations (storage against usual, 15-60 min) as inputs")
def exp_conserve(lab):
    t, s, y = bar_rows(lab)
    return fit_plain(lab, [blk_base, blk_conserve], t, s, y).predict


def blk_history(st, t, s):
    """Longer context: the same clock on the previous 6 weeks and the previous day; the last 2 to 6 hours."""
    v0, o0, pv = st.get("V", t, s), st.get("O", t, s), st.get("PV", t, s)
    hv = [st.get("V", t - k * WEEK, s) for k in range(1, 7)]
    ho = [st.get("O", t - k * WEEK, s) for k in range(1, 7)]
    hv_min, hv_std, ho_max = nanmin(hv), nanstd(hv), nanmax(ho)
    H = torch.stack(hv, 1)
    n_ok = torch.isfinite(H).sum(1).float()
    n_slow = (H < 0.8 * pv[:, None]).sum(1).float()
    rank = (H <= v0[:, None]).sum(1).float() / n_ok.clamp(min=1)
    yv = st.get("V", t - DAY, s) - st.get("PV", t - DAY, s)
    c = [hv_min, hv_std, v0 - hv_min, (v0 - nanmean(hv)) / (hv_std + 2.0), n_slow, n_ok, rank, ho_max, o0 - ho_max, yv]
    for k in (24, 36, 72):
        c.append(st.get("V", t - k, s) - st.get("PV", t - k, s))
    dev = [st.get("V", t - k, s) - st.get("PV", t - k, s) for k in range(12, 36, 4)]
    c += [nanmean(dev), nanmin(dev)]
    return torch.stack(c, 1)


@experiment("e10_history", "inputs", "longer context: same clock on the previous 6 weeks and day, last 2-6 hours")
def exp_history(lab):
    t, s, y = bar_rows(lab)
    return fit_plain(lab, [blk_base, blk_history], t, s, y).predict


XTL = {}


def extra_rows(span):
    """Standard training rows (collision label, standard negative rate) of an extra-month span; cached on disk."""
    p = os.path.join(ARD, f"rows_{span}_{'smoke' if SMOKE else 'full'}.npz")
    if os.path.exists(p):
        z = np.load(p)
        return z["t"], z["s"], z["y"]
    X = XTL["tl"]
    inc = read_incidents(X_MONTHS, X)
    g0, g1 = X.g(SPAN_DATES[span][0]), X.g(SPAN_DATES[span][1])
    ts, ss, ys = [], [], []
    for a in range(g0, g1, 30 * DAY):
        c = make_ctx(X, a, min(a + 30 * DAY, g1), inc, S, train=True)
        t, s, y = sample_rows(c, seed=3 + a)
        ts.append(t.cpu().numpy()); ss.append(s.cpu().numpy()); ys.append(y.cpu().numpy())
        del c
        free_gpu()
    t, s, y = np.concatenate(ts), np.concatenate(ss), np.concatenate(ys)
    np.savez(p, t=t, s=s, y=y)
    return t, s, y


def rows_X(tl, rows, blocks, pad=HIST + 2, half=False, store=None):
    """Inputs of rows (t, s, y) of a timeline, one 31-day window of it on the device at a time (or from a store
    that is already on the device): lists of X, y."""
    t, s, y = rows
    Xs, ys = [], []
    for a in range(int(t.min()), int(t.max()) + 1, 31 * DAY):
        m = (t >= a) & (t < a + 31 * DAY)
        if not m.any():
            continue
        st = store or Store(tl, a, min(a + 31 * DAY, tl.T), pad=pad)
        tt, sv = torch.from_numpy(t[m]).to(DEV), torch.from_numpy(s[m]).to(DEV)
        x = build_X(blocks, st, tt, sv, chunk=200000)
        Xs.append(x.clamp(-60000, 60000).half() if half else x)
        ys.append(torch.from_numpy(y[m]).to(DEV))
        del st
        free_gpu()
    return Xs, ys


def extra_X(lab, spans, blocks, pad=HIST + 2):
    """Inputs of the extra-month rows (22 Mar - 31 Aug 2024)."""
    Xs, ys = [], []
    for span in spans:
        a, b = rows_X(XTL["tl"], extra_rows(span), blocks, pad)
        Xs += a
        ys += b
    return torch.cat(Xs), torch.cat(ys)


def ensure_extra():
    if "tl" not in XTL:
        XTL["tl"] = svc("timeline_X_months_" + "_".join(map(str, X_MONTHS)), ensure_tl, "ARX", X_MONTHS)
        for span in ("x1", "x2"):
            svc("rows_" + span, extra_rows, span)


@experiment("e11_days111", "data size", "learning curve: train span + 22 Jun - 31 Aug (111 days)")
def exp_d111(lab):
    t, s, y = bar_rows(lab)
    return fit_plain(lab, [blk_base], t, s, y, extra=extra_X(lab, ["x1"], [blk_base])).predict


@experiment("e12_days203", "data size", "learning curve: train span + 22 Mar - 31 Aug (203 days)")
def exp_d203(lab):
    t, s, y = bar_rows(lab)
    return fit_plain(lab, [blk_base], t, s, y, extra=extra_X(lab, ["x1", "x2"], [blk_base])).predict


# ------------------------------------------------------------------------------- batch 2: networks, RL, generators
import copy
import torch.nn as nn
import torch.nn.functional as F

AMP = DEV == "cuda"
T_NET = float(os.environ.get("AR_TNET", 6.0 if SMOKE else 110.0))     # seconds of self-supervised training in an experiment
T_SUP = float(os.environ.get("AR_TSUP", 8.0 if SMOKE else 200.0))     # seconds of supervised network training
COR5 = torch.stack([NB_T["up2"], NB_T["up1"], torch.arange(N, device=DEV), NB_T["dn1"], NB_T["dn2"]], 1)
COR5 = torch.cat([COR5, torch.full((1, 5), N, device=DEV, dtype=COR5.dtype)])        # row N: no station
ALIVE_T = torch.from_numpy(np.nonzero(alive)[0]).to(DEV)


def amp_ctx():
    return torch.autocast(device_type="cuda", dtype=torch.float16, enabled=AMP)


def norm_field(st, g0, g1):
    """(8, g1 - g0, N + 1) float16 for timeline steps g0..g1-1: speed / 70, occupancy x 5, flow / 500, their
    deviations from the usual value, measuring flag, usual-value flag. Zero where missing or outside the store."""
    L = g1 - g0
    o_ = torch.zeros((8, L, st.tl.n + 1), dtype=torch.float16, device=DEV)
    for a in range(0, L, 2016):
        idx = torch.arange(g0 + a, min(g0 + a + 2016, g1), device=DEV) - st.base
        inside = (idx >= 0) & (idx < st.len)
        r = idx.clamp(0, st.len - 1)
        v, o, q, pv, po, pq = (st.D[k][r].float() for k in Store.CH)
        okv = torch.isfinite(v) & inside[:, None]
        okp = okv & torch.isfinite(pv)
        z = torch.zeros_like(v)
        ch = [torch.where(okv, v / 70.0, z), torch.where(okv, (o * 5.0).clamp(max=5.0), z), torch.where(okv, q / 500.0, z),
              torch.where(okp, (v - pv) / 20.0, z), torch.where(okp, ((o - po) * 10.0).clamp(-5, 5), z),
              torch.where(okp, ((q - pq) / (pq + 20.0)).clamp(-5, 5), z), okv.float(), okp.float()]
        o_[:, a:a + len(idx)] = torch.stack(ch).half()
    return o_


def cor_windows(X, xb, t, s, L):
    """Corridor windows ending at timeline steps t for sensors s: (rows, 5 stations x channels, L) float32.
    X: norm_field (or some of its channels) starting at timeline step xb. Steps before the field are zeros."""
    ti = (t - xb)[:, None] - (L - 1) + torch.arange(L, device=DEV)[None, :]
    ok = (ti >= 0)
    x = X[:, ti.clamp(0, X.shape[1] - 1)[:, :, None], COR5[s][:, None, :]]           # (C, rows, L, 5)
    x = x * ok[None, :, :, None]
    return x.permute(1, 3, 0, 2).reshape(len(t), -1, L).float()


class TCN(nn.Module):
    """Temporal convolutions without padding: output j belongs to input step j + rf - 1 (causal)."""

    def __init__(self, cin, d=64, dil=(1, 2, 4)):
        super().__init__()
        self.convs = nn.ModuleList([nn.Conv1d(cin if i == 0 else d, d, 3, dilation=k) for i, k in enumerate(dil)])
        self.rf = 1 + 2 * sum(dil)

    def forward(self, x):
        for c in self.convs:
            x = F.gelu(c(x))
        return x


class SSL(nn.Module):
    """Corridor (5 stations) predictive model. latent=True: JEPA, the predictor predicts the EMA target encoder's
    latents of what happens 15 and 30 minutes later (and of the present from a masked context); no values are
    reconstructed. latent=False: the same encoder and predictor sizes predict the values themselves."""

    def __init__(self, latent, d=64):
        super().__init__()
        self.latent, self.d = latent, d
        self.enc = TCN(40, d)
        hs = (0, 3, 6) if latent else (3, 6)
        self.heads = nn.ModuleDict({str(h): nn.Sequential(nn.Conv1d(d, 128, 1), nn.GELU(), nn.Conv1d(128, d if latent else 15, 1)) for h in hs})
        if latent:
            self.tgt = copy.deepcopy(self.enc)
            for p in self.tgt.parameters():
                p.requires_grad_(False)

    def targets(self, x):
        """What the predictor must hit, aligned with the encoder outputs: (B, d or 15, Lz), and a mask."""
        rf = self.enc.rf
        if self.latent:
            with torch.no_grad():
                zt = self.tgt(x)
                zt = F.layer_norm(zt.transpose(1, 2), (self.d,)).transpose(1, 2)
            return zt, None
        B, _, L = x.shape
        xv = x.view(B, 5, 8, L)
        return xv[:, :, 3:6].reshape(B, 15, L)[:, :, rf - 1:], xv[:, :, 7:8].expand(B, 5, 3, L).reshape(B, 15, L)[:, :, rf - 1:]

    def surprise(self, zc, tgt, mask, h):
        """Per step error of the prediction made h steps earlier: (B, Lz - h); second output: centre station only."""
        p = self.heads[str(h)](zc[:, :, :zc.shape[2] - h] if h else zc).float()
        e = F.smooth_l1_loss(p, tgt[:, :, h:].float(), reduction="none")
        if mask is None:
            return e.mean(1), None
        m = mask[:, :, h:].float()
        return (e * m).sum(1) / m.sum(1).clamp(min=1), (e[:, 6:9] * m[:, 6:9]).sum(1) / m[:, 6:9].sum(1).clamp(min=1)

    def loss(self, x):
        xc = x
        if self.latent:                                       # masked context: one neighbour station hidden per sample
            B, _, L = x.shape
            drop = torch.randint(0, 5, (B,), device=x.device)
            keep = (torch.arange(5, device=x.device)[None, :] != drop[:, None]) | (drop[:, None] == 2) | (torch.rand(B, 1, device=x.device) < 0.5)
            xc = (x.view(B, 5, 8, L) * keep[:, :, None, None]).view(B, 40, L)
        zc = self.enc(xc)
        tgt, mask = self.targets(x)
        l = sum(self.surprise(zc, tgt, mask, int(h))[0].mean() for h in self.heads)
        if self.latent:                                       # keep the latent from collapsing (variance hinge)
            std = zc.float().transpose(0, 1).reshape(self.d, -1).std(1)
            l = l + F.relu(1.0 - std).mean()
        return l

    @torch.no_grad()
    def ema(self, tau=0.99):
        for pt, pe in zip(self.tgt.parameters(), self.enc.parameters()):
            pt.mul_(tau).add_(pe.detach(), alpha=1 - tau)


def train_ssl(net, X, xb, g_lo, g_hi, seconds, seed=1, B=384, L=64):
    """Unlabelled corridor windows drawn from timeline steps g_lo..g_hi of the field X."""
    net.to(DEV).train()
    opt = torch.optim.AdamW([p for p in net.parameters() if p.requires_grad], 2e-3, weight_decay=1e-4)
    scaler = torch.amp.GradScaler(enabled=AMP)
    gen = torch.Generator(device=DEV).manual_seed(seed)
    t0, n, last = time.time(), 0, float("nan")
    if SMOKE:
        B, L = 64, 40
    while time.time() - t0 < seconds:
        t = torch.randint(g_lo + L, g_hi, (B,), generator=gen, device=DEV)
        s = ALIVE_T[torch.randint(0, len(ALIVE_T), (B,), generator=gen, device=DEV)]
        x = cor_windows(X, xb, t, s, L)
        with amp_ctx():
            loss = net.loss(x)
        opt.zero_grad(set_to_none=True)
        scaler.scale(loss).backward()
        scaler.step(opt)
        scaler.update()
        if net.latent:
            net.ema()
        n += 1
        last = float(loss.detach())
    net.eval()
    return n, last


@torch.no_grad()
def ssl_fields(net, X, xb, g0, g1):
    """Surprise of every sensor and step g0..g1-1: dict name -> (g1 - g0, N + 1) float16 (column N is NaN)."""
    names = ["s3", "s6"] + ([] if net.latent else ["c3", "c6"])
    Fd = {k: torch.full((g1 - g0, N + 1), NANF, dtype=torch.float16, device=DEV) for k in names}
    pad = net.enc.rf - 1 + 6
    nodes = torch.arange(N, device=DEV)
    for a in range(g0, g1, 1008):
        b = min(a + 1008, g1)
        ti = (torch.arange(a - pad, b, device=DEV) - xb)
        Xt = X[:, ti.clamp(0, X.shape[1] - 1)] * (ti >= 0)[None, :, None]                 # (8, Lc, N + 1)
        for i in range(0, N, 512):
            nb_ = nodes[i:i + 512]
            x = Xt[:, :, COR5[nb_]].permute(2, 3, 0, 1).reshape(len(nb_), 40, -1).float()  # (nb, 5 x 8, Lc)
            with amp_ctx():
                zc = net.enc(x)
                tgt, mask = net.targets(x)
                for h in (3, 6):
                    e, ec = net.surprise(zc[:, :, 6 - h:], tgt[:, :, 6 - h:], None if mask is None else mask[:, :, 6 - h:], h)
                    Fd[f"s{h}"][a - g0:b - g0, nb_] = e.t().half()
                    if ec is not None:
                        Fd[f"c{h}"][a - g0:b - g0, nb_] = ec.t().half()
    return Fd


def seg_block(Fd, g0):
    """Inputs from fields that start at timeline step g0: now, 5 and 10 minutes ago, and at both first neighbours."""
    def blk(st, t, s):
        cols = []
        for F_ in Fd.values():
            def g(dt=0, ss=s):
                tt = t - dt - g0
                v = F_[tt.clamp(0, F_.shape[0] - 1), ss].float()
                return torch.where((tt >= 0) & (tt < F_.shape[0]), v, torch.full_like(v, NANF))
            cols += [g(), g(1), g(2), g(0, NB_T["up1"][s]), g(0, NB_T["dn1"][s])]
        return torch.stack(cols, 1)
    return blk


def ssl_experiment(lab, latent, embed=False):
    """Pretrain on unlabelled corridor windows before the search slice; surprise (and optionally the frozen
    encoder's embedding) as inputs to the booster; the surprise alone is evaluated as a variant."""
    g0, g1 = lab.g("train")
    t, s, y = bar_rows(lab)
    Xb = build_X([blk_base], lab.store, t, s)
    X = norm_field(lab.store, 0, g1)
    net = SSL(latent)
    torch.manual_seed(SEED)
    secs = min(T_NET - (30.0 if embed else 0.0), lab.left() - 2.5 * lab.t_score - 80.0) if not SMOKE else T_NET
    n, last = train_ssl(net, X, 0, 0, g1, max(secs, 5.0))
    lab.note.update(net_steps=n, net_loss=round(last, 4), net_params=sum(p.numel() for p in net.parameters()))
    Fd = ssl_fields(net, X, 0, g0, g1)

    def emb(Xf, xb, t_, s_):
        o_ = []
        with torch.no_grad(), amp_ctx():
            for i in range(0, len(t_), 100000):
                o_.append(net.enc(cor_windows(Xf, xb, t_[i:i + 100000], s_[i:i + 100000], net.enc.rf))[:, :, 0].float())
        return torch.cat(o_)

    parts = [Xb, seg_block(Fd, g0)(lab.store, t, s)] + ([emb(X, 0, t, s)] if embed else [])
    del X, Fd
    free_gpu()
    Xall = torch.cat(parts, 1)
    del parts, Xb
    lab.note.update(rows=int(len(y)), inputs=int(Xall.shape[1]))
    b = Booster(Xall, y, deadline=lab.fit_deadline(1.6))
    lab.note["rounds"] = int(b.rounds_done)
    del Xall

    def predict(c):
        xb = c.g0 - 64
        Xv = norm_field(store_of(c), xb, c.g1)
        Fv = ssl_fields(net, Xv, xb, c.g0, c.g1)
        sb = seg_block(Fv, c.g0)

        def rows(st, t_, s_):
            p = [blk_base(st, t_, s_), sb(st, t_, s_)] + ([emb(Xv, xb, t_, s_)] if embed else [])
            return b.predict(torch.cat(p, 1))
        main = score_span(c, store_of(c), rows)
        alone = (Fv["s3"][:, :N].float() + Fv["s6"][:, :N].float())
        alone = torch.where(tmask(c, "rep"), alone, torch.full_like(alone, NANF))
        del Xv, Fv
        free_gpu()
        return main, {"surprise_alone": alone}
    return predict


@experiment("e21_jepa_surprise", "representation", "JEPA on unlabelled corridor windows: latent surprise (15 and 30 min ahead) as booster inputs; surprise alone as variant")
def exp_jepa(lab):
    return ssl_experiment(lab, latent=True)


@experiment("e22_jepa_embed", "representation", "JEPA: frozen encoder embedding (64) + latent surprise as booster inputs (probe on the labels)")
def exp_jepa_embed(lab):
    return ssl_experiment(lab, latent=True, embed=True)


@experiment("e23_forecast_surprise", "representation", "same network predicting VALUES 15 and 30 min ahead (counterfactual forecast): forecast error as booster inputs; alone as variant")
def exp_forecast(lab):
    return ssl_experiment(lab, latent=False)


class Ganomaly(nn.Module):
    """Encoder - decoder - encoder generator and a discriminator on corridor windows (5 stations x 13 steps,
    deviations from usual + measuring flag), trained on incident-free windows only (after GANomaly)."""

    W = 13

    def __init__(self):
        super().__init__()
        def enc(act):
            return nn.Sequential(nn.Conv1d(20, 48, 3), act(), nn.Conv1d(48, 48, 3, dilation=2), act(), nn.Conv1d(48, 32, 3, dilation=3))
        self.e1, self.e2, self.df = enc(nn.GELU), enc(nn.GELU), enc(lambda: nn.LeakyReLU(0.2))
        self.dec = nn.Sequential(nn.Linear(32, 128), nn.GELU(), nn.Linear(128, 20 * self.W))
        self.dout = nn.Linear(32, 1)

    def gen(self, x):
        z = self.e1(x)[:, :, 0]
        xh = self.dec(z).view(-1, 20, self.W)
        return z, xh, self.e2(xh)[:, :, 0]

    def scores(self, x):
        """Latent reconstruction error, discriminator feature distance, value reconstruction error (per window)."""
        z, xh, zh = self.gen(x)
        f, fh = self.df(x)[:, :, 0], self.df(xh)[:, :, 0]
        return ((z - zh).float() ** 2).mean(1), ((f - fh).float() ** 2).mean(1), (x - xh).float().abs().mean((1, 2))


GAN_CH = [3, 4, 5, 6]


@experiment("e24_ganomaly", "generative", "GANomaly-like adversarial autoencoder on incident-free corridor windows: latent error + discriminator distance as booster inputs; alone as variant")
def exp_ganomaly(lab):
    g0, g1 = lab.g("train")
    t, s, y = bar_rows(lab)
    Xb = build_X([blk_base], lab.store, t, s)
    X = norm_field(lab.store, g0 - 64, g1)[GAN_CH]
    xb = g0 - 64
    tn, sn, _ = sample_rows(lab.train, pos=torch.zeros_like(tmask(lab.train, "pos")), rate=3 * NEG_RATE, seed=41)
    net = Ganomaly().to(DEV)
    torch.manual_seed(SEED)
    og = torch.optim.Adam(list(net.e1.parameters()) + list(net.e2.parameters()) + list(net.dec.parameters()), 1e-3, betas=(0.5, 0.999))
    od = torch.optim.Adam(list(net.df.parameters()) + list(net.dout.parameters()), 1e-3, betas=(0.5, 0.999))
    secs = (min(T_NET, lab.left() - 2.5 * lab.t_score - 80.0) if not SMOKE else T_NET)
    t0, n, B = time.time(), 0, (256 if SMOKE else 4096)
    gen = torch.Generator(device=DEV).manual_seed(5)
    while time.time() - t0 < max(secs, 5.0):
        i = torch.randint(0, len(tn), (B,), generator=gen, device=DEV)
        x = cor_windows(X, xb, tn[i], sn[i], Ganomaly.W)
        z, xh, zh = net.gen(x)
        d_real, d_fake = net.dout(net.df(x)[:, :, 0]), net.dout(net.df(xh.detach())[:, :, 0])
        ld = F.binary_cross_entropy_with_logits(d_real, torch.ones_like(d_real)) + F.binary_cross_entropy_with_logits(d_fake, torch.zeros_like(d_fake))
        od.zero_grad(set_to_none=True)
        ld.backward()
        od.step()
        f, fh = net.df(x)[:, :, 0].detach(), net.df(xh)[:, :, 0]
        lg = ((f - fh) ** 2).mean() + 50.0 * (x - xh).abs().mean() + ((z - zh) ** 2).mean()
        og.zero_grad(set_to_none=True)
        lg.backward()
        og.step()
        n += 1
    net.eval()
    lab.note.update(net_steps=n, loss_g=round(float(lg), 4), loss_d=round(float(ld), 4), clean_windows=int(len(tn)))

    @torch.no_grad()
    def gan_cols(Xf, xbf, t_, s_):
        o_ = []
        for i in range(0, len(t_), 200000):
            a, f_, r = net.scores(cor_windows(Xf, xbf, t_[i:i + 200000], s_[i:i + 200000], Ganomaly.W))
            o_.append(torch.log1p(torch.stack([a, f_, r, a + f_], 1)))
        return torch.cat(o_)

    Xall = torch.cat([Xb, gan_cols(X, xb, t, s)], 1)
    del X, Xb
    free_gpu()
    lab.note.update(rows=int(len(y)), inputs=int(Xall.shape[1]))
    b = Booster(Xall, y, deadline=lab.fit_deadline(1.6))
    lab.note["rounds"] = int(b.rounds_done)
    del Xall

    def predict(c):
        xbv = c.g0 - 64
        Xv = norm_field(store_of(c), xbv, c.g1)[GAN_CH]

        def rows(st, t_, s_):
            g = gan_cols(Xv, xbv, t_, s_)
            return b.predict(torch.cat([blk_base(st, t_, s_), g], 1)), g[:, 3]
        main, alone = score_span(c, store_of(c), rows)
        del Xv
        free_gpu()
        return main, {"anomaly_alone": alone}
    return predict


class SynthStore(Store):
    """K synthetic corridor windows of W steps: sample i owns columns 5i..5i+4 (up2, up1, itself, dn1, dn2)."""

    def __init__(self, vals, s0, tod, dow):
        K, _, W = vals["V"].shape
        self.base, self.len, self.K, self.W = 0, W, K, W
        self.D = {}
        for ch, x in vals.items():
            t = torch.full((W, 5 * K + 1), NANF, dtype=torch.float16, device=DEV)
            t[:, :5 * K] = x.permute(2, 0, 1).reshape(W, 5 * K).half()
            self.D[ch] = t
        self._dist, self._tod, self._dow = DIST_T[s0], tod, dow

    def rows(self):
        return torch.full((self.K,), self.W - 1, device=DEV, dtype=torch.long), torch.arange(self.K, device=DEV) * 5 + 2

    def clock(self, t, s=None):
        i = torch.div(s, 5, rounding_mode="floor")
        return self._tod[i], self._dow[i]

    def nb(self, name, s):
        return s + {"up1": -1, "up2": -2, "dn1": 1, "dn2": 2}[name]

    def dist(self, s):
        return self._dist[torch.div(s, 5, rounding_mode="floor")]


def window_vals(st, t0, s0, W):
    """Raw values of the 5-station corridor of rows (t0, s0) over the W steps ending at t0: dict ch -> (K, 5, W)."""
    K = len(t0)
    ti = (t0[:, None, None] - (W - 1) + torch.arange(W, device=DEV)[None, None, :]).expand(K, 5, W)
    si = COR5[s0][:, :, None].expand(K, 5, W)
    return {ch: st.get(ch, ti, si) for ch in Store.CH}


def target_base_rows(lab, n, seed):
    """Clear negative rows at night or in light traffic (usual flow under 35% of the sensor's capacity): the
    states where real positives are rare. Returns rows and the sensor capacity (vehicles per 5 minutes)."""
    g0, g1 = lab.g("train")
    cap = torch.full((N + 1,), NANF, device=DEV)
    for i in range(0, N, 1000):
        q = lab.store.D["Q"][g0 - lab.store.base:g1 - lab.store.base:3, i:i + 1000].float()
        cap[i:i + 1000] = torch.nanquantile(q, 0.995, dim=0)
    t, s, _ = sample_rows(lab.train, pos=torch.zeros_like(tmask(lab.train, "pos")), rate=NEG_RATE, seed=seed)
    tod, _ = lab.store.clock(t)
    pq = lab.store.get("PQ", t, s)
    ok = ((tod >= 252) | (tod < 60) | (pq < 0.35 * cap[s])) & torch.isfinite(cap[s])
    t, s = t[ok], s[ok]
    i = torch.randperm(len(t), generator=torch.Generator(device=DEV).manual_seed(seed), device=DEV)[:n]
    return t[i], s[i], cap[s[i]]


def physics_inject(vals, cap, seed):
    """A crude capacity-drop incident written into clean windows. The incident is just downstream of the sensor
    (60%) or just upstream; it removes 30-90% of capacity, 0-30 minutes before the row. Upstream stations: when
    demand exceeds what is left, flow falls to it, occupancy rises to the queue value and speed follows flow /
    occupancy, one station further per step; in light traffic only the nearest station slows 5-25%. Downstream
    stations: flow capped at what is left, occupancy in proportion, speed unchanged."""
    v, o, q = vals["V"].clone(), vals["O"].clone(), vals["Q"].clone()
    K, _, W = v.shape
    gen = torch.Generator(device=DEV).manual_seed(seed)
    r = lambda *sh: torch.rand(*sh, generator=gen, device=DEV)
    first_up = 1 + (r(K) < 0.6).long()
    on = (W - 1 - (r(K) * 7).long())[:, None]
    b = 0.3 + 0.6 * r(K)
    R = ((1 - b) * cap)[:, None]
    step = torch.arange(W, device=DEV)[None, :]
    rub = (0.75 + 0.2 * r(K))[:, None]
    for j in range(5):
        up = (j <= first_up)[:, None]
        hops = torch.where(up[:, 0], first_up - j, j - first_up - 1)[:, None]
        act = step >= on + torch.where(up, hops, torch.zeros_like(hops))
        qj, vj, oj = q[:, j], v[:, j], o[:, j]
        over = qj > R
        q_new = torch.minimum(qj, R)
        o_queue = (0.12 + 0.3 * b[:, None]).expand_as(oj)
        v_queue = (vj * (q_new / qj.clamp(min=1.0)) * (oj.clamp(min=0.02) / o_queue)).clamp(min=4.0)
        v_up = torch.where(over, torch.minimum(v_queue, vj), torch.where(hops == 0, vj * rub, vj))
        o_up = torch.where(over, torch.maximum(o_queue, oj), torch.where(hops == 0, oj / rub, oj))
        q_up = torch.where(over, q_new, qj)
        o_dn = oj * (q_new / qj.clamp(min=1.0))
        v[:, j] = torch.where(act, torch.where(up, v_up, vj), vj)
        o[:, j] = torch.where(act, torch.where(up, o_up, o_dn), oj)
        q[:, j] = torch.where(act, torch.where(up, q_up, q_new), qj)
    noise = lambda x: x * (1 + 0.04 * torch.randn(x.shape, generator=gen, device=DEV))
    return dict(vals, V=noise(v), O=noise(o).clamp(0, 1), Q=noise(q).clamp(min=0))


def fit_augmented(lab, synth_vals, tb, sb):
    """The bar's rows plus synthetic positive rows (features of the synthetic windows)."""
    t, s, y = bar_rows(lab)
    tod, dow = lab.store.clock(tb)
    ss = SynthStore(synth_vals, sb, tod, dow)
    Xs = build_X([blk_base], ss, *ss.rows())
    lab.note.update(synthetic_pos=int(len(Xs)), real_pos=int(float(y.sum())))
    return fit_plain(lab, [blk_base], t, s, y, extra=(Xs, torch.ones(len(Xs), device=DEV)))


@experiment("e25_aug_physics", "generative", "rare positives added by a physics injection (capacity drop into clean night / light-traffic windows), +25% positives")
def exp_aug_physics(lab):
    npos = int(float((tmask(lab.train, "pos") & tmask(lab.train, "rep")).sum()) * 0.25)
    tb, sb, cap = target_base_rows(lab, npos, 51)
    vals = physics_inject(window_vals(lab.store, tb, sb, 24), cap, 52)
    return fit_augmented(lab, vals, tb, sb).predict


def float_paint(c, values):
    """(T, N) float32: the largest value among the collisions near the sensor in the label window (-5..+30 min)."""
    col, ii, ss, tc = c.tr_pairs
    m = np.zeros((c.T, c.N), np.float32)
    lo, hi = win_steps(tc[ii], -5.0, POST)
    lo, hi = np.clip(lo, 0, c.T), np.clip(hi + 1, 0, c.T)
    for s_, a, b, x in zip(ss.tolist(), lo.tolist(), hi.tolist(), values[ii].tolist()):
        if b > a:
            m[a:b, s_] = np.maximum(m[a:b, s_], x)
    return torch.from_numpy(m).to(DEV)


def gan_pack(vals):
    """Windows as deviations from usual: (K, 180) values, (K, 60) mask of station-steps with a value and a usual."""
    dv = (vals["V"] - vals["PV"]) / 20.0
    do = (vals["O"] - vals["PO"]) * 10.0
    dq = (vals["Q"] - vals["PQ"]) / (vals["PQ"] + 20.0)
    m = torch.isfinite(dv) & torch.isfinite(do) & torch.isfinite(dq)
    x = torch.stack([dv, do, dq], 2).clamp(-5, 5)                              # (K, 5, 3, W)
    x = torch.where(m[:, :, None, :], x, torch.zeros_like(x))
    return x.reshape(len(x), -1), m.float().reshape(len(m), -1)


def gan_cond(st, t, s, dur):
    tod, dow = st.clock(t)
    a = tod.float() * (2 * math.pi / 288)
    pv, po, pq = st.get("PV", t, s), st.get("PO", t, s), st.get("PQ", t, s)
    c = [torch.sin(a), torch.cos(a), (dow >= 5).float(), pv / 70.0, po * 5.0, pq / 500.0,
         ((tod >= 252) | (tod < 60)).float(), torch.log1p(dur) / 5.0]
    return torch.nan_to_num(torch.stack(c, 1), nan=0.0)


@experiment("e26_aug_cgan", "generative", "rare positives added by a conditional GAN of incident windows (state, hour, duration), same count and states as the physics injection")
def exp_aug_cgan(lab):
    W = 12
    t, s, y = bar_rows(lab)
    tp, sp = t[y > 0.5], s[y > 0.5]
    durf = float_paint(lab.train, np.nan_to_num(lab.train.tr_pairs[0]["dur"].values.astype(np.float32), nan=30.0))
    dur = durf[tp - lab.train.g0, sp]
    del durf
    xr, mr = gan_pack(window_vals(lab.store, tp, sp, W))
    cr = gan_cond(lab.store, tp, sp, dur)
    torch.manual_seed(SEED)
    G = nn.Sequential(nn.Linear(16 + 8 + 60, 256), nn.LeakyReLU(0.2), nn.Linear(256, 256), nn.LeakyReLU(0.2), nn.Linear(256, 180)).to(DEV)
    D = nn.Sequential(nn.Linear(180 + 60 + 8, 256), nn.LeakyReLU(0.2), nn.Linear(256, 256), nn.LeakyReLU(0.2), nn.Linear(256, 1)).to(DEV)
    og, od = torch.optim.Adam(G.parameters(), 2e-4, betas=(0.5, 0.9)), torch.optim.Adam(D.parameters(), 2e-4, betas=(0.5, 0.9))
    gen = torch.Generator(device=DEV).manual_seed(9)
    secs = (min(T_NET, lab.left() - 1.3 * lab.t_score - 90.0) if not SMOKE else T_NET)
    t0, n, B = time.time(), 0, min(1024, len(xr))
    mexp = lambda m: m.view(-1, 5, 1, W).expand(-1, 5, 3, W).reshape(len(m), 180)
    while time.time() - t0 < max(secs, 5.0):
        i = torch.randint(0, len(xr), (B,), generator=gen, device=DEV)
        z = torch.randn(B, 16, generator=gen, device=DEV)
        fake = G(torch.cat([z, cr[i], mr[i]], 1)) * mexp(mr[i])
        ld = F.relu(1 - D(torch.cat([xr[i], mr[i], cr[i]], 1))).mean() + F.relu(1 + D(torch.cat([fake.detach(), mr[i], cr[i]], 1))).mean()
        od.zero_grad(set_to_none=True)
        ld.backward()
        od.step()
        lg = -D(torch.cat([fake, mr[i], cr[i]], 1)).mean()
        og.zero_grad(set_to_none=True)
        lg.backward()
        og.step()
        n += 1
    npos = int(float((tmask(lab.train, "pos") & tmask(lab.train, "rep")).sum()) * 0.25)
    tb, sb, _ = target_base_rows(lab, npos, 51)
    vb = window_vals(lab.store, tb, sb, W)
    _, mb = gan_pack(vb)
    cb = gan_cond(lab.store, tb, sb, dur[torch.randint(0, len(dur), (len(tb),), generator=gen, device=DEV)])
    with torch.no_grad():
        fx = (G(torch.cat([torch.randn(len(tb), 16, generator=gen, device=DEV), cb, mb], 1)) * mexp(mb)).view(-1, 5, 3, W)
    real_sd, fake_sd = float(xr.std()), float(fx.std())
    lab.note.update(gan_steps=n, loss_g=round(float(lg), 3), loss_d=round(float(ld), 3), real_sd=round(real_sd, 3), fake_sd=round(fake_sd, 3))
    ok = mb.view(-1, 5, W) > 0.5
    vals = dict(vb)
    vals["V"] = torch.where(ok, (vb["PV"] + 20.0 * fx[:, :, 0]).clamp(min=3.0), vb["V"])
    vals["O"] = torch.where(ok, (vb["PO"] + fx[:, :, 1] / 10.0).clamp(0.0, 1.0), vb["O"])
    vals["Q"] = torch.where(ok, (vb["PQ"] + fx[:, :, 2] * (vb["PQ"] + 20.0)).clamp(min=0.0), vb["Q"])
    del G, D
    return fit_augmented(lab, vals, tb, sb).predict


def graph_edges(full):
    """Neighbours of every station: itself, two up- and two downstream on the route (types 0, 1, 2) and, if full,
    up to 6 stations within 600 m on another carriageway: the opposite direction of the same route (type 3) and
    crossing routes at interchanges (type 4). Returns (N, K) index (N = none), type, mask."""
    cols = [np.arange(N), NBR["up1"], NBR["up2"], NBR["dn1"], NBR["dn2"]]
    typ = [np.zeros(N, int), np.ones(N, int), np.ones(N, int), np.full(N, 2), np.full(N, 2)]
    ncross = 0
    if full:
        from scipy.spatial import cKDTree
        p = xyz(S.lat.values, S.lon.values)
        tree = cKDTree(p)
        dd, jj = tree.query(p, k=min(25, N), distance_upper_bound=600.0)
        fw, di = S.fwy.values, S["dir"].values
        cross = np.full((N, 6), -1)
        ctyp = np.zeros((N, 6), int)
        for i in range(N):
            k = 0
            for d_, j in zip(dd[i], jj[i]):
                if not np.isfinite(d_) or j >= N or j == i or not alive[j] or (fw[j] == fw[i] and di[j] == di[i]):
                    continue
                cross[i, k], ctyp[i, k] = j, 3 if fw[j] == fw[i] else 4
                k += 1
                if k == 6:
                    break
        cols += [cross[:, k] for k in range(6)]
        typ += [ctyp[:, k] for k in range(6)]
        ncross = int((cross >= 0).sum())
    idx = np.stack(cols, 1)
    mask = idx >= 0
    return (torch.from_numpy(np.where(mask, idx, N)).to(DEV), torch.from_numpy(np.stack(typ, 1)).to(DEV),
            torch.from_numpy(mask).to(DEV), ncross)


class GAtt(nn.Module):
    """Attention of every station over its graph neighbours, per time step (query = the station, key = neighbour
    + edge type)."""

    def __init__(self, d):
        super().__init__()
        self.q, self.k, self.v = nn.Conv1d(d, d, 1), nn.Conv1d(d, d, 1), nn.Conv1d(d, d, 1)
        self.te = nn.Embedding(5, d)
        self.d = d

    def forward(self, h, idx, typ, mask):
        hp = torch.cat([h, torch.zeros_like(h[:1])])                              # station N: none
        kk = self.k(hp)[idx] + self.te(typ)[:, :, :, None].to(h.dtype)             # (N, K, d, L)
        a = (self.q(h)[:, None] * kk).sum(2) / math.sqrt(self.d)                   # (N, K, L)
        a = a.float().masked_fill(~mask[:, :, None], -1e4).softmax(1).to(h.dtype)
        return (a[:, :, None] * self.v(hp)[idx]).sum(1)


class GraphNet(nn.Module):
    """Temporal convolution per station, attention over graph neighbours, twice; one logit per station and step."""

    def __init__(self, edges, d=32):
        super().__init__()
        self.idx, self.typ, self.mask = edges[:3]
        self.tcn = TCN(8, d)
        self.a1, self.a2 = GAtt(d), GAtt(d)
        self.mid = nn.Conv1d(d, d, 3)
        self.head = nn.Conv1d(d, 1, 1)
        self.rf = self.tcn.rf + 2

    def forward(self, x):                                                          # (N, 8, L) -> (N, L - rf + 1)
        h = self.tcn(x)
        h = h + self.a1(h, self.idx, self.typ, self.mask)
        h = F.gelu(self.mid(h))
        h = h + self.a2(h, self.idx, self.typ, self.mask)
        return self.head(h)[:, 0]


def graph_experiment(lab, full):
    g0, g1 = lab.g("train")
    c = lab.train
    edges = graph_edges(full)
    torch.manual_seed(SEED)
    net = GraphNet(edges).to(DEV)
    pad = net.rf - 1
    X = norm_field(lab.store, g0 - pad, g1)
    pos, wgt = tmask(c, "pos"), tmask(c, "rep") & (tmask(c, "pos") | ~tmask(c, "busy"))
    opt = torch.optim.AdamW(net.parameters(), 2e-3, weight_decay=1e-4)
    scaler = torch.amp.GradScaler(enabled=AMP)
    gen = torch.Generator(device=DEV).manual_seed(3)
    L = 24 if SMOKE else 48
    secs = (min(T_SUP, lab.left() - 1.5 * lab.t_score - 40.0) if not SMOKE else T_SUP)
    t0, n = time.time(), 0
    net.train()
    while time.time() - t0 < max(secs, 5.0):
        a = int(torch.randint(0, c.T - L, (1,), generator=gen, device=DEV))
        x = X[:, a:a + L + pad, :N].permute(2, 0, 1).float()
        for gp in opt.param_groups:                                                # cosine decay over the time budget
            gp["lr"] = 2e-3 * (0.05 + 0.95 * 0.5 * (1 + math.cos(math.pi * min((time.time() - t0) / max(secs, 5.0), 1.0))))
        with amp_ctx():
            z = net(x)
        yb, wb = pos[a:a + L].t().float(), wgt[a:a + L].t().float()
        loss = (F.binary_cross_entropy_with_logits(z.float(), yb, reduction="none") * wb * (1 + 9 * yb)).sum() / wb.sum().clamp(min=1)
        opt.zero_grad(set_to_none=True)
        scaler.scale(loss).backward()
        scaler.step(opt)
        scaler.update()
        n += 1
    net.eval()
    del X
    lab.note.update(net_steps=n, net_loss=round(float(loss), 4), cross_edges=edges[3], passes_over_train=round(n * L / c.T, 2),
                    net_params=sum(p.numel() for p in net.parameters()))

    @torch.no_grad()
    def predict(cc):
        Xv = norm_field(store_of(cc), cc.g0 - pad, cc.g1)
        Sc = torch.full((cc.T, cc.N), NANF, dtype=torch.float32, device=DEV)
        step = 96 if DEV == "cuda" else 48
        for a in range(0, cc.T, step):
            b = min(a + step, cc.T)
            with amp_ctx():
                Sc[a:b] = net(Xv[:, a:b + pad, :N].permute(2, 0, 1).float()).float().t()
        return torch.where(tmask(cc, "rep"), Sc, torch.full_like(Sc, NANF))
    return predict


@experiment("e27_gat_graph", "graph", "graph attention network over the road graph (route neighbours + opposite carriageway + crossing routes within 600 m), temporal convolution per station")
def exp_gat(lab):
    return graph_experiment(lab, True)


@experiment("e28_net_corridor", "graph", "the same network with route neighbours only (the 1-D corridor), equal training time")
def exp_corridor_net(lab):
    return graph_experiment(lab, False)


def wide_true_mask(c):
    """(T, N) bool: an alarm of this sensor at this step would count as finding an in-range collision."""
    m = np.zeros((c.T, c.N), bool)
    paint(m, c.ps, c.lo, c.hi)
    return torch.from_numpy(m).to(DEV)


def episode_states(c, Sc, tau, st):
    """State of every attention step (score >= tau) of a span: the developing event at the sensor and in its corridor.
    Returns keys (t, s), inputs (n, 17), and the index of the next step of the same episode (-1 = it ends)."""
    att = torch.nan_to_num(Sc, nan=-1e9) >= tau
    run = torch.zeros_like(Sc)
    zmax = torch.full_like(Sc, -1e9)
    z0 = torch.nan_to_num(Sc, nan=-1e9)
    for t in range(c.T):
        if t:
            run[t] = (run[t - 1] + 1) * att[t]
            zmax[t] = torch.where(att[t], torch.maximum(zmax[t - 1], z0[t]), torch.full_like(z0[t], -1e9))
        else:
            run[t], zmax[t] = att[t].float(), torch.where(att[t], z0[t], zmax[t])
    ti, si = att.nonzero(as_tuple=True)
    pos_of = torch.full((c.T, c.N), -1, dtype=torch.long, device=DEV)
    pos_of[ti, si] = torch.arange(len(ti), device=DEV)
    nxt = torch.where(ti + 1 < c.T, pos_of[(ti + 1).clamp(max=c.T - 1), si], torch.full_like(ti, -1))
    Sp = torch.cat([z0, torch.full((c.T, 1), -1e9, device=DEV)], 1)
    tg = ti + c.g0
    z = z0[ti, si]
    zprev = torch.where(ti > 0, z0[(ti - 1).clamp(min=0), si], torch.full_like(z, -1e9)).clamp(min=-12)
    nbz = torch.stack([Sp[ti, NB_T[k][si]] for k in ("up1", "up2", "dn1", "dn2")], 1).clamp(min=-12)

    def slow(k, lag=0):
        v, pv = st.get("V", tg - lag, NB_T[k][si]), st.get("PV", tg - lag, NB_T[k][si])
        return (v < 0.8 * pv).float()
    q_now = slow("up1") * (1 + slow("up2") * (1 + slow("up3") * (1 + slow("up4"))))            # slow stations in a row upstream
    q_was = slow("up1", 3) * (1 + slow("up2", 3) * (1 + slow("up3", 3) * (1 + slow("up4", 3))))
    v, pv, o, po = st.get("V", tg, si), st.get("PV", tg, si), st.get("O", tg, si), st.get("PO", tg, si)
    vd, pvd = st.get("V", tg, NB_T["dn1"][si]), st.get("PV", tg, NB_T["dn1"][si])
    tod, dow = st.clock(tg)
    X = torch.stack([z, zprev, z - zprev, zmax[ti, si], zmax[ti, si] - z, run[ti, si].clamp(max=12), nbz[:, 0], nbz[:, 1],
                     nbz[:, 2], nbz[:, 3], (nbz >= tau).float().sum(1), q_now, q_now - q_was, v - pv, o - po, vd - pvd,
                     tod.float()], 1)
    return ti, si, X, nxt


@experiment("e31_rl_fire_wait", "decision", "offline RL decision layer: fire / wait / dismiss per developing event (fitted Q iteration on corridor episodes of the tune slice)")
def exp_rl_decision(lab):
    g0, g1 = lab.g("fit")
    t, s, y = bar_rows(lab, lo=g0, hi=g1)
    m = fit_plain(lab, [blk_base], t, s, y)
    ct = lab.tune()
    Sc = m.predict(ct)
    fin = Sc[torch.isfinite(Sc)]
    tau = float(torch.quantile(fin[torch.randint(0, len(fin), (min(len(fin), 2000000),), device=DEV)], 0.90))
    ti, si, X, nxt = episode_states(ct, Sc, tau, lab.store)
    del Sc
    true = wide_true_mask(ct)[ti, si].float()
    false = (~tmask(ct, "busy"))[ti, si].float() * (1 - true)
    reg = {"objective": "reg:squarederror", "eta": 0.1, "max_leaves": 31}
    b_true = Booster(X, true, rounds=40 if SMOKE else 120, par=reg)
    b_false = Booster(X, false, rounds=40 if SMOKE else 120, par=reg)
    p_true, p_false = b_true.predict(X), b_false.predict(X)
    lab.note.update(episode_steps=int(len(ti)), true_share=round(float(true.mean()), 4), false_share=round(float(false.mean()), 4), tau=round(tau, 3))
    eps, cont = 0.002, (nxt >= 0)
    costs = {"c07": 0.07, "c025": 0.025, "c15": 0.15}
    Qw = {}
    for name, cst in costs.items():                           # fitted Q iteration for the value of waiting
        qf = p_true - cst * p_false
        qw, bw = torch.zeros_like(qf), None
        for it in range(4):
            if lab.left() < 2.6 * lab.t_score + 30:
                break
            v_next = torch.maximum(torch.maximum(qf, qw), torch.zeros_like(qf))
            target = -eps + torch.where(cont, v_next[nxt.clamp(min=0)], torch.zeros_like(qf))
            bw = Booster(X, target, rounds=30 if SMOKE else 60, par=reg)
            qw = bw.predict(X)
        Qw[name] = bw
        lab.note[f"wait_better_{name}"] = round(float((qw > torch.maximum(qf, torch.zeros_like(qf))).float().mean()), 4)
    del X

    def predict(c):
        base = m.predict(c)
        ti_, si_, Xv, _ = episode_states(c, base, tau, store_of(c))
        pt, pf = b_true.predict(Xv), b_false.predict(Xv)
        outs = {}
        for name, cst in costs.items():
            qf = pt - cst * pf
            if Qw[name] is not None:
                qf = torch.where(Qw[name].predict(Xv) > qf, qf - 10.0, qf)       # waiting is worth more: do not fire yet
            o_ = torch.full_like(base, NANF)
            o_[ti_, si_] = qf
            outs[name] = o_
        st2 = torch.full_like(base, NANF)
        st2[ti_, si_] = pt - 0.07 * pf
        return outs.pop("c07"), {"wait_c025": outs["c025"], "wait_c15": outs["c15"], "no_wait_stage2": st2, "same_model_plain": base}
    return predict


@experiment("e32_rl_sampler", "loss/sampling", "sampler policy for negatives: Thompson bandit over strata (score rank x state), reward = gain on the tune slice after a short fine-tune")
def exp_rl_sampler(lab):
    g0, g1 = lab.g("fit")
    t, s, y = bar_rows(lab, lo=g0, hi=g1)
    Xb = build_X([blk_base], lab.store, t, s)
    r0 = 20 if SMOKE else 200
    m = Model([blk_base])
    m.b = Booster(Xb, y, rounds=r0)
    tp, sp, _ = sample_rows(lab.train, pos=torch.zeros_like(tmask(lab.train, "pos")), rate=4 * NEG_RATE, seed=77, lo=g0, hi=g1)
    Xp = build_X([blk_base], lab.store, tp, sp)
    zp = m.b.predict(Xp)
    stp = state_of(lab.store, tp, sp).clamp(max=2)
    qs = torch.quantile(zp[:1000000], torch.tensor([0.9, 0.99, 0.999], device=DEV))
    arm_of = torch.bucketize(zp, qs) * 3 + stp
    ct = lab.tune()
    Sct = m.predict(ct).cpu().numpy()
    ths = tail_grid(Sct, 24, 5e-6, 0.03)
    key, _ = cands(Sct, float(ths.min()))
    del Sct
    tc_, sc_ = torch.from_numpy(key % ct.T + ct.g0).to(DEV), torch.from_numpy(key // ct.T).to(DEV)
    Xc = build_X([blk_base], lab.store, tc_, sc_)

    def tune_M(b):
        curve = curve_from_cands(key, b.predict(Xc).cpu().numpy(), ct, ths)
        return 100.0 * float(np.mean([x[3] if x is not None else 0.0 for x in (pick(curve, tg) for tg in TARGETS.values())]))

    cur, cur_M = m.b, tune_M(m.b)
    lab.note["tune_M_start"] = round(cur_M, 2)
    names = [f"{a}_{b}" for a in ("rank<90", "90-99", "99-99.9", "top0.1") for b in ("night", "free", "slow")] + ["no_new_rows"]
    n_arm = len(names)
    mu, cnt, tot = np.zeros(n_arm), np.zeros(n_arm), np.zeros(n_arm)
    rng = np.random.default_rng(4)
    used = torch.zeros(len(zp), dtype=torch.bool, device=DEV)
    addX, n_draw, pulls = [], (300 if SMOKE else 15000), 0
    while lab.left() > 1.4 * lab.t_score + 45 and pulls < (6 if SMOKE else 40):
        a = int(np.argmax(rng.normal(mu, 1.0 / np.sqrt(1.0 + cnt))))            # Thompson draw, unit noise in points
        new = None
        if a < n_arm - 1:
            idx = ((arm_of == a) & ~used).nonzero()[:, 0]
            if len(idx) == 0:                                                    # stratum used up: never drawn again
                mu[a], cnt[a] = -9.0, 1e6
                continue
            idx = idx[torch.randperm(len(idx), device=DEV)[:n_draw]]
            new = Xp[idx]
        parts = [Xb] + addX + ([new] if new is not None else [])
        Xt = torch.cat(parts)
        yt = torch.cat([y, torch.zeros(len(Xt) - len(y), device=DEV)])
        trial = Booster(Xt, yt, rounds=4 if SMOKE else 15, base=cur)
        del Xt
        M_new = tune_M(trial)
        reward = M_new - cur_M
        cnt[a] += 1
        tot[a] += reward
        mu[a] = tot[a] / (1.0 + cnt[a])
        pulls += 1
        if reward > 0:
            cur, cur_M = trial, M_new
            if new is not None:
                addX.append(new)
                used[idx] = True
    lab.note.update(pulls=pulls, tune_M_end=round(cur_M, 2), rounds=int(cur.rounds_done), added_rows=int(sum(len(x) for x in addX)),
                    arms={names[i]: [int(cnt[i]), round(float(tot[i] / max(cnt[i], 1)), 3)] for i in range(n_arm) if 0 < cnt[i] < 1e6})
    del Xp, Xc, Xb, addX
    m0 = m.b
    final = Model([blk_base])
    final.b = cur

    def predict(c):
        m.b = m0
        return final.predict(c), {"same_model_plain": m.predict(c)}
    return predict


@experiment("e33_self_training", "labels", "self-training: negatives that a cross-fitted model scores in its top 0.5% leave the negatives (variant: become positives)")
def exp_self(lab):
    t, s, y = bar_rows(lab)
    X = build_X([blk_base], lab.store, t, s)
    fold = (torch.div(t, DAY if SMOKE else WEEK, rounding_mode="floor") % 2)      # alternate weeks
    z = torch.zeros(len(y), device=DEV)
    for f in (0, 1):
        b = Booster(X[fold != f], y[fold != f], rounds=ROUNDS // 2)
        z[fold == f] = b.predict(X[fold == f])
    neg = y < 0.5
    thr = torch.quantile(z[neg][:2000000], 0.995)
    suspect = neg & (z >= thr)
    lab.note.update(rows=int(len(y)), suspects=int(suspect.sum()), thr=round(float(thr), 3))
    mA = Model([blk_base]).fit(X[~suspect], y[~suspect], deadline=lab.fit_deadline(2.2))
    mB = None
    if lab.left() > 2.2 * lab.t_score + 70:
        mB = Model([blk_base]).fit(X, torch.where(suspect, torch.ones_like(y), y), deadline=lab.fit_deadline(2.1))
    del X

    def predict(c):
        return (mA.predict(c), {"suspects_as_positives": mB.predict(c)}) if mB is not None else mA.predict(c)
    return predict


# ------------------------------------------------------------------------------- batch 3 candidates
BIG = {"rounds": ROUNDS * 3, "par": {"eta": 0.04, "max_leaves": 127}}


@experiment("e51_days203_big", "data size", "203 days with a larger booster (3 times the rounds at half the step, 127 leaves): uses the unused part of the budget")
def exp_d203_big(lab):
    t, s, y = bar_rows(lab)
    return fit_plain(lab, [blk_base], t, s, y, extra=extra_X(lab, ["x1", "x2"], [blk_base]), **BIG).predict


@experiment("e54_days203_history", "data size", "203 days + the longer-history inputs (the two positive results of batch 1 combined)")
def exp_d203_hist(lab):
    t, s, y = bar_rows(lab)
    ex = extra_X(lab, ["x1", "x2"], [blk_base, blk_history], pad=6 * WEEK + 300)
    return fit_plain(lab, [blk_base, blk_history], t, s, y, extra=ex).predict


@experiment("e56_days203_recent", "data size", "203 days with the extra months at half weight (does distance in time matter?)")
def exp_d203_recent(lab):
    t, s, y = bar_rows(lab)
    ex = extra_X(lab, ["x1", "x2"], [blk_base])
    w = torch.cat([torch.ones(len(y), device=DEV), torch.full((len(ex[1]),), 0.5, device=DEV)])
    return fit_plain(lab, [blk_base], t, s, y, w=w, extra=ex).predict


def ensure_prior():
    if "tabs" not in PRIOR:
        PRIOR["tabs"] = svc("prior_tables", prior_tables)


@experiment("e57_history_prior", "inputs", "longer history + location prior together on the train span (history helped the day level, the prior the week and month)")
def exp_hist_prior(lab):
    t, s, y = bar_rows(lab)
    return fit_plain(lab, [blk_base, blk_history, blk_prior], t, s, y).predict


YTL = {}
Y_YEAR, Y_MONTHS = (2024, [9]) if SMOKE else (2023, list(range(3, 13)))
Y_SPAN = ("2024-09-22", "2024-09-25") if SMOKE else ("2023-03-22", "2024-01-01")


def y_rows():
    """Standard training rows of the 2023 months (22 Mar - 31 Dec 2023); cached on disk."""
    p = os.path.join(ARD, f"rows_y_{'smoke' if SMOKE else 'full'}.npz")
    if os.path.exists(p):
        z = np.load(p)
        return z["t"], z["s"], z["y"]
    Y = YTL["tl"]
    inc = read_incidents(Y_MONTHS, Y)
    assert int(inc["col"].sum()) > 1000 or SMOKE, ("the incident file of that year has no readable collisions", int(inc["col"].sum()))
    g0, g1 = Y.g(Y_SPAN[0]), Y.g(Y_SPAN[1])
    ts, ss, ys = [], [], []
    for a in range(g0, g1, 30 * DAY):
        c = make_ctx(Y, a, min(a + 30 * DAY, g1), inc, S, train=True)
        t, s, y = sample_rows(c, seed=3 + a)
        ts.append(t.cpu().numpy()); ss.append(s.cpu().numpy()); ys.append(y.cpu().numpy())
        del c
        free_gpu()
    t, s, y = np.concatenate(ts), np.concatenate(ss), np.concatenate(ys)
    np.savez(p, t=t, s=s, y=y)
    return t, s, y


def ensure_y():
    ensure_extra()
    if "tl" not in YTL:
        YTL["tl"] = svc(f"timeline_Y_{Y_YEAR}_months_" + "_".join(map(str, Y_MONTHS)), ensure_tl, "ARY", Y_MONTHS, Y_YEAR)
        YTL["rows"] = svc("rows_y", y_rows)


@experiment("e53_days488", "data size", "learning curve further: train span + 22 Mar - 31 Aug 2024 + 22 Mar - 31 Dec 2023 (488 days); 2023 files downloaded and removed month by month")
def exp_d488(lab, **k):
    t, s, y = bar_rows(lab)
    Xs, ys = [build_X([blk_base], lab.store, t, s).clamp(-60000, 60000).half()], [y]
    for span in ("x1", "x2"):
        a, b = rows_X(XTL["tl"], extra_rows(span), [blk_base], half=True)
        Xs += a
        ys += b
    a, b = rows_X(YTL["tl"], YTL["rows"], [blk_base], half=True)
    Xs += a
    ys += b
    n = int(sum(len(x) for x in Xs))
    lab.note.update(rows=n, pos=int(sum(float(v.sum()) for v in ys)), batches=len(Xs))
    m = Model([blk_base])
    m.b = Booster(Xs, ys, deadline=lab.fit_deadline(3.0 if k else 1.0), **k)
    lab.note["rounds"] = int(m.b.rounds_done)
    del Xs
    return m.predict


@experiment("e71_days488_big", "data size", "488 days (with 2023) and the larger booster of e51: the two confirmed levers together")
def exp_d488_big(lab):
    return exp_d488(lab, **BIG)


@experiment("e72_days203_bigger", "data size", "203 days, larger still: 1,200 rounds at step 0.03, 127 leaves (is e51's capacity enough?)")
def exp_d203_bigger(lab):
    t, s, y = bar_rows(lab)
    return fit_plain(lab, [blk_base], t, s, y, extra=extra_X(lab, ["x1", "x2"], [blk_base]), rounds=ROUNDS * 4,
                     par={"eta": 0.03, "max_leaves": 127}).predict


@experiment("e73_days203_big_history", "inputs", "e51 (203 days, larger booster) + the longer-history inputs")
def exp_d203_big_hist(lab):
    t, s, y = bar_rows(lab)
    ex = extra_X(lab, ["x1", "x2"], [blk_base, blk_history], pad=6 * WEEK + 300)
    return fit_plain(lab, [blk_base, blk_history], t, s, y, extra=ex, **BIG).predict


@experiment("e34_duration", "labels", "the log's duration as a target: positives weighted by how long the collision stayed open (variant: only collisions open 30 min or more)")
def exp_duration(lab):
    t, s, y = bar_rows(lab)
    durf = float_paint(lab.train, np.nan_to_num(lab.train.tr_pairs[0]["dur"].values.astype(np.float32), nan=20.0))
    d = durf[t - lab.train.g0, s]
    del durf
    w = torch.where(y > 0.5, 1.0 + torch.log2(1.0 + d / 15.0).clamp(max=3.0), torch.ones_like(y))
    lab.note["median_minutes"] = round(float(d[y > 0.5].median()), 1)
    X = build_X([blk_base], lab.store, t, s)
    m = Model([blk_base]).fit(X, y, w=w * (len(w) / w.sum()), deadline=lab.fit_deadline(2.2))
    m2 = None
    if lab.left() > 2.2 * lab.t_score + 70:
        keep = (y < 0.5) | (d >= 30.0)
        m2 = Model([blk_base]).fit(X[keep], y[keep], deadline=lab.fit_deadline(2.1))
        lab.note["long_pos_share"] = round(float((d[y > 0.5] >= 30.0).float().mean()), 3)
    del X

    def predict(c):
        return (m.predict(c), {"long_collisions_only": m2.predict(c)}) if m2 is not None else m.predict(c)
    return predict


@experiment("e36_tail_weights", "loss/sampling", "low false-alarm region: 4 times more negatives; variant: negatives in the top 2% of a cross-fitted score weighted 5")
def exp_tail(lab):
    t, s, y = bar_rows(lab, rate=4 * NEG_RATE)
    X = build_X([blk_base], lab.store, t, s)
    lab.note.update(rows=int(len(y)), pos=int(float(y.sum())))
    m = Model([blk_base]).fit(X, y, deadline=lab.fit_deadline(2.3))
    lab.note["rounds"] = int(m.b.rounds_done)
    m2 = None
    if lab.left() > 2.3 * lab.t_score + 110:
        fold = (torch.div(t, DAY if SMOKE else WEEK, rounding_mode="floor") % 2)
        z = torch.zeros(len(y), device=DEV)
        for f in (0, 1):
            z[fold == f] = Booster(X[fold != f], y[fold != f], rounds=ROUNDS // 3).predict(X[fold == f])
        neg = y < 0.5
        hard = neg & (z >= torch.quantile(z[neg][:2000000], 0.98))
        m2 = Model([blk_base]).fit(X, y, w=torch.where(hard, 5.0, 1.0), deadline=lab.fit_deadline(1.2))
    del X

    def predict(c):
        return (m.predict(c), {"hard_negatives_x5": m2.predict(c)}) if m2 is not None else m.predict(c)
    return predict


def footprint_mask(c, km_up=5.0, minutes=45.0):
    """(T, N) bool tensor: sensors up to km_up upstream of a collision on its carriageway (by postmile), from the
    logged minute to `minutes` later: where its queue would be."""
    col = c.tr_pairs[0]
    tc = col.tmin.values - c.g0 * 5.0
    m = np.zeros((c.T, c.N), bool)
    sg = S.groupby(["fwy", "dir"]).indices
    cc = col[col["dir"].notna() & np.isfinite(col.abs_pm.values)]
    tcc = cc.tmin.values - c.g0 * 5.0
    for (f, d), irows in cc.groupby(["fwy", "dir"]).indices.items():
        if (f, d) not in sg:
            continue
        srows = sg[(f, d)]
        spm = S.abs_pm.values[srows]
        o = np.argsort(spm)
        srows, spm = srows[o], spm[o]
        ipm = cc.abs_pm.values[irows]
        up = km_up / 1.609344
        lo_ = ipm - up if d in ("N", "E") else ipm
        hi_ = ipm if d in ("N", "E") else ipm + up
        a_, b_ = np.searchsorted(spm, lo_, "left"), np.searchsorted(spm, hi_, "right")
        g_lo, g_hi = win_steps(tcc[irows], 0.0, minutes)
        for a, b, gl, gh in zip(a_, b_, g_lo, g_hi):
            gl, gh = max(gl, 0), min(gh + 1, c.T)
            if b > a and gh > gl:
                m[gl:gh, srows[a:b]] = True
    return torch.from_numpy(m).to(DEV)


@experiment("e37_footprint", "new framing", "footprint labels: the queue upstream of a collision (up to 5 km, 45 min, where traffic is visibly slow) is positive too")
def exp_footprint(lab):
    foot = footprint_mask(lab.train)
    pos = tmask(lab.train, "pos")
    t, s, y = sample_rows(lab.train, pos=pos | foot)
    slow = lab.store.get("V", t, s) <= 0.8 * lab.store.get("PV", t, s)
    plain = pos[t - lab.train.g0, s]
    keep = (y < 0.5) | plain | slow                              # footprint rows that are not slow are left out
    lab.note.update(footprint_pos=int((keep & ~plain & (y > 0.5)).sum()), plain_pos=int(plain.sum()))
    return fit_plain(lab, [blk_base], t[keep], s[keep], y[keep]).predict


def finetune(enc, X, xb, t, s, y, seconds, seed=1):
    """Encoder + linear head trained on the labels of the given rows (corridor windows ending at the row)."""
    head = nn.Conv1d(enc.convs[-1].out_channels, 1, 1).to(DEV)
    enc.train()
    opt = torch.optim.AdamW(list(enc.parameters()) + list(head.parameters()), 1e-3, weight_decay=1e-4)
    scaler = torch.amp.GradScaler(enabled=AMP)
    gen = torch.Generator(device=DEV).manual_seed(seed)
    B, t0, n = (256 if SMOKE else 2048), time.time(), 0
    while time.time() - t0 < seconds:
        i = torch.randint(0, len(t), (B,), generator=gen, device=DEV)
        with amp_ctx():
            z = head(enc(cor_windows(X, xb, t[i], s[i], enc.rf)))[:, 0, 0]
        loss = F.binary_cross_entropy_with_logits(z.float(), y[i], weight=1 + 4 * y[i])
        opt.zero_grad(set_to_none=True)
        scaler.scale(loss).backward()
        scaler.step(opt)
        scaler.update()
        n += 1
    enc.eval()
    return head, n


@torch.no_grad()
def net_field(enc, head, st, c):
    """(T, N) score of a span from an encoder + head, every sensor and step (NaN where not measuring)."""
    pad = enc.rf - 1
    xb = c.g0 - pad
    X = norm_field(st, xb, c.g1)
    Sc = torch.full((c.T, c.N), NANF, dtype=torch.float32, device=DEV)
    nodes = torch.arange(N, device=DEV)
    for a in range(0, c.T, 1008):
        b = min(a + 1008, c.T)
        Xt = X[:, a:b + pad]
        for i in range(0, N, 512):
            nb_ = nodes[i:i + 512]
            with amp_ctx():
                z = head(enc(Xt[:, :, COR5[nb_]].permute(2, 3, 0, 1).reshape(len(nb_), 40, -1).float()))[:, 0]
            Sc[a:b, nb_] = z.float().t()
    return torch.where(tmask(c, "rep"), Sc, torch.full_like(Sc, NANF))


@experiment("e38_jepa_finetune", "representation", "JEPA (c): the pretrained encoder fine-tuned on the labels, against the same encoder trained on the labels from scratch for the same time (networks alone)")
def exp_jepa_ft(lab):
    g0, g1 = lab.g("train")
    t, s, y = bar_rows(lab)
    X = norm_field(lab.store, 0, g1)
    third = T_NET if SMOKE else max(min(75.0, (lab.left() - 2 * lab.t_score - 60.0) / 3.0), 10.0)
    torch.manual_seed(SEED)
    net = SSL(True)
    n_pre, last = train_ssl(net, X, 0, 0, g1, third)
    head, n_ft = finetune(net.enc, X, 0, t, s, y, third)
    torch.manual_seed(SEED)
    scratch = TCN(40).to(DEV)
    head0, n_sc = finetune(scratch, X, 0, t, s, y, third)
    del X
    lab.note.update(pretrain_steps=n_pre, pretrain_loss=round(last, 4), finetune_steps=n_ft, scratch_steps=n_sc)

    def predict(c):
        return net_field(net.enc, head, store_of(c), c), {"from_scratch_same_time": net_field(scratch, head0, store_of(c), c)}
    return predict


# seed family from the base work's third GPU round (colab/xt_gpu3.py): 13 stations x 120 minutes, top-3 bag loss
NBR6 = chain_k(S.fwy.values, S["dir"].values, S.abs_pm.values, alive, K=6)
_c13 = np.stack([NBR6[f"up{k}"] for k in range(6, 0, -1)] + [np.arange(N)] + [NBR6[f"dn{k}"] for k in range(1, 7)], 1)
COR13 = torch.from_numpy(np.vstack([np.where(_c13 >= 0, _c13, N), np.full((1, 13), N)])).to(DEV)
SIDE_S = torch.nan_to_num(DIST_T / 3.0, nan=1.0)
CH13, LM13 = 24, 24


def chan8(x):
    """(B, 6, 13, L) raw V O Q PV PO PQ -> (B, 8, 13, L) float32 inputs (as in xt_gpu3.py)."""
    x = x.float()
    v, o, q, pv, po, pq = x.unbind(1)
    ok = torch.isfinite(v)
    okp = ok & torch.isfinite(pv)
    z = torch.zeros_like(v)
    c = [torch.where(ok, v / 70.0, z), torch.where(ok, (o * 5.0).clamp(max=5.0), z), torch.where(ok, q / 500.0, z),
         torch.where(okp, (v - pv) / 20.0, z), torch.where(okp, ((o - po) * 5.0).clamp(-5, 5), z),
         torch.where(okp, (q / (pq + 1.0) - 1.0).clamp(-3, 3), z), ok.float(), okp.float()]
    return torch.nan_to_num(torch.stack(c, 1))


class Net13(nn.Module):
    """Temporal convolution over (station, time); no padding in time, receptive field exactly 24 steps."""

    def __init__(self):
        super().__init__()
        self.c1 = nn.Conv2d(8, 48, 3, padding=(1, 0))
        self.c2 = nn.Conv2d(48, 64, 3, padding=(1, 0), dilation=(1, 2))
        self.c3 = nn.Conv2d(64, 96, 3, padding=(1, 0), dilation=(1, 4))
        self.c3b = nn.Conv2d(96, 96, 3, padding=(1, 0), dilation=(1, 3))
        self.c4 = nn.Conv2d(96, 96, (1, 4))
        self.head = nn.Sequential(nn.Linear(96 * 13 + 5, 128), nn.GELU(), nn.Linear(128, 1))
        self.act = nn.GELU()
        nn.init.constant_(self.head[2].bias, -3.0)

    def body(self, x):
        for c in (self.c1, self.c2, self.c3, self.c3b, self.c4):
            x = self.act(c(x))
        return x

    def forward(self, x, side):                           # windows: x (B, 8, 13, 24), side (B, 5)
        return self.head(torch.cat([self.body(x).flatten(1), side], 1)).squeeze(1)

    def seq(self, x, side):                               # x (S, 8, 13, L), side (S, L - 23, 5)
        h = self.body(x).permute(0, 3, 1, 2).flatten(2)
        return self.head(torch.cat([h, side], 2)).squeeze(2)


def side13(st, t, s):
    tod, dow = st.clock(t)
    a = tod.float() * (2 * math.pi / 288)
    return torch.cat([torch.stack([torch.sin(a), torch.cos(a), (dow >= 5).float()], 1), SIDE_S[s]], 1)


def win13(st, t, s):
    """Raw windows of 13 stations x 24 steps ending at timeline steps t: (B, 6, 13, 24) float16."""
    tt = t[:, None, None] - (CH13 - 1) + torch.arange(CH13, device=DEV)[None, None, :] - st.base
    ss = COR13[s][:, :, None]
    x = torch.stack([st.D[k][tt.clamp(0, st.len - 1), ss] for k in Store.CH], 1)
    return torch.where((tt >= 0)[:, None], x, torch.full_like(x, NANF))


def bags_of(c):
    """Bags of a span: for every in-range collision the measuring steps of its near sensors with alarm time -15..+30
    min of the log (at most 24). Returns timeline steps, sensors, mask, plain-label flag (alarm time >= log - 5)."""
    order = np.argsort(c.pe, kind="stable")
    pe, ps, lo, hi = c.pe[order], c.ps[order], c.lo[order], c.hi[order]
    ids = np.unique(pe)
    BT, BS = np.zeros((len(ids), LM13), np.int64), np.zeros((len(ids), LM13), np.int64)
    BM, BP = np.zeros((len(ids), LM13), bool), np.zeros((len(ids), LM13), bool)
    starts = np.searchsorted(pe, ids)
    ends = np.r_[starts[1:], len(pe)]
    for i, (a, b) in enumerate(zip(starts, ends)):
        rng_ = [np.arange(max(lo[j], 0), min(hi[j], c.T - 1) + 1) for j in range(a, b)]
        tt = np.concatenate(rng_)
        ss = np.concatenate([np.full(len(r), ps[j]) for r, j in zip(rng_, range(a, b))])
        pl = np.concatenate([r >= lo[j] + 2 for r, j in zip(rng_, range(a, b))])
        ok = c.rep[tt, ss]
        tt, ss, pl = tt[ok][:LM13], ss[ok][:LM13], pl[ok][:LM13]
        BT[i, :len(tt)], BS[i, :len(tt)], BM[i, :len(tt)], BP[i, :len(tt)] = tt + c.g0, ss, True, pl
    good = BM.any(1)
    return BT[good], BS[good], BM[good], BP[good]


def extra_bags():
    """Bags and a 2% sample of the clear steps of the extra months (22 Mar - 31 Aug); cached on disk."""
    p = os.path.join(ARD, f"bags_extra_{'smoke' if SMOKE else 'full'}.npz")
    if os.path.exists(p):
        return dict(np.load(p))
    X = XTL["tl"]
    inc = read_incidents(X_MONTHS, X)
    acc = {k: [] for k in ("BT", "BS", "BM", "BP", "nt", "ns")}
    for span in ("x2", "x1"):
        g0, g1 = X.g(SPAN_DATES[span][0]), X.g(SPAN_DATES[span][1])
        for a in range(g0, g1, 30 * DAY):
            c = make_ctx(X, a, min(a + 30 * DAY, g1), inc, S, train=True)
            for k, v in zip(("BT", "BS", "BM", "BP"), bags_of(c)):
                acc[k].append(v)
            t, s, _ = sample_rows(c, pos=torch.zeros_like(tmask(c, "pos")), rate=0.02, seed=9 + a)
            acc["nt"].append(t.cpu().numpy()); acc["ns"].append(s.cpu().numpy())
            del c
            free_gpu()
    o_ = {k: np.concatenate(v) for k, v in acc.items()}
    np.savez(p, **o_)
    return o_


def store_bytes(steps, n=None):
    """Device bytes of a Store: 6 channels, float16, one extra column."""
    return 6 * steps * ((N if n is None else n) + 1) * 2


def ensure_extra_net():
    ensure_extra()
    if "bags" not in XTL:
        XTL["bags"] = svc("bags_extra", extra_bags)
    if "store" not in XTL:
        X = XTL["tl"]
        g0 = X.g(SPAN_DATES["x2"][0])
        need = store_bytes(X.T - g0 + 64)
        free_gpu()
        if DEV == "cuda":
            free = torch.cuda.mem_get_info()[0]
            if free < need + 3.0 * GB:                              # 3 GB for a training batch and for scoring
                raise MemoryError(f"the extra-month store needs {need / GB:.2f} GB + 3 GB of working room, {free / GB:.2f} GB free")
        XTL["store"] = svc("store_extra_on_device", Store, X, g0, X.T, 64)
        gpu_line("extra-month store loaded")


def drop_extra_store():
    XTL.pop("store", None)
    free_gpu()


def train_net13(parts, seconds, seed=1, n_bags=64, n_neg=1536, shape=False):
    """parts: list of (store, bags dict of device tensors). Top-3 bag loss + 0.2 x plain-label term + focal negatives."""
    torch.manual_seed(seed)
    net = (Net13S() if shape else Net13()).to(DEV)
    net.use_shape = shape
    opt = torch.optim.AdamW(net.parameters(), 3e-4, weight_decay=1e-4)
    scaler = torch.amp.GradScaler(enabled=AMP)
    gen = torch.Generator(device=DEV).manual_seed(seed)
    probs = torch.tensor([float(len(p[1]["BT"])) for p in parts])
    probs = probs / probs.sum()
    sp = F.softplus
    if SMOKE:
        n_bags, n_neg = 16, 384
    t0, n = time.time(), 0
    net.train()
    while time.time() - t0 < seconds:
        fr = (time.time() - t0) / seconds                           # one cycle over the time budget
        lr = 3e-3 * (0.1 + 0.9 * fr / 0.25) if fr < 0.25 else 3e-3 * (0.02 + 0.98 * 0.5 * (1 + math.cos(math.pi * (fr - 0.25) / 0.75)))
        for gp in opt.param_groups:
            gp["lr"] = lr
        st, b = parts[int(torch.multinomial(probs, 1))]
        bi = torch.randint(0, len(b["BT"]), (n_bags,), generator=gen, device=DEV)
        ni = torch.randint(0, len(b["nt"]), (n_neg,), generator=gen, device=DEV)
        bm, bp = b["BM"][bi], b["BP"][bi]
        t_all, s_all = torch.cat([b["BT"][bi].flatten(), b["nt"][ni]]), torch.cat([b["BS"][bi].flatten(), b["ns"][ni]])
        side = side13(st, t_all, s_all)
        if shape:
            side = torch.cat([side, side_shape(st, t_all, s_all)], 1)
        with amp_ctx():
            z = net(chan8(win13(st, t_all, s_all)), side).float()
        zb, zn = z[:n_bags * LM13].view(n_bags, LM13), z[n_bags * LM13:]
        top = torch.topk(zb.masked_fill(~bm, -1e4), 3, dim=1).values
        nv = bm.sum(1).clamp(max=3)
        mt = torch.arange(3, device=DEV)[None, :] < nv[:, None]
        l_bag = sp(-(top * mt).sum(1) / nv.clamp(min=1)).mean() + 0.2 * (sp(-zb) * bp).sum() / bp.sum().clamp(min=1)
        l_neg = (torch.sigmoid(zn).pow(2) * sp(zn)).mean() * 4.0
        loss = l_bag + l_neg
        opt.zero_grad(set_to_none=True)
        scaler.scale(loss).backward()
        scaler.unscale_(opt)
        torch.nn.utils.clip_grad_norm_(net.parameters(), 1.0)
        scaler.step(opt)
        scaler.update()
        n += 1
    net.eval()
    NETS.append(net)
    return net, n, float(l_bag.detach()), float(l_neg.detach())


@torch.no_grad()
def score_net13(net, st, c):
    """(T, N) scores of a span, fully convolutional in time."""
    Sc = torch.full((c.T, c.N), NANF, dtype=torch.float32, device=DEV)
    SB = 600 if DEV == "cuda" else 100
    for a in range(0, c.T, 288):
        b = min(a + 288, c.T)
        tg = torch.arange(c.g0 + a - (CH13 - 1), c.g0 + b, device=DEV) - st.base
        okt = tg >= 0
        D = torch.stack([st.D[k][tg.clamp(0, st.len - 1)] for k in Store.CH])                   # (6, L, N + 1)
        D = torch.where(okt[None, :, None], D, torch.full_like(D, NANF))
        tcur = torch.arange(c.g0 + a, c.g0 + b, device=DEV)
        for s0 in range(0, c.N, SB):
            ss = torch.arange(s0, min(s0 + SB, c.N), device=DEV)
            x = D[:, :, COR13[ss]].permute(2, 0, 3, 1)                                        # (S, 6, 13, L)
            tt, sv = tcur[None, :].expand(len(ss), -1).reshape(-1), ss[:, None].expand(-1, len(tcur)).reshape(-1)
            side = side13(st, tt, sv)
            if getattr(net, "use_shape", False):
                side = torch.cat([side, side_shape(st, tt, sv)], 1)
            side = side.view(len(ss), len(tcur), -1)                                          # (S, b - a, 5 or 34)
            with amp_ctx():
                Sc[a:b, ss] = net.seq(chan8(x), side).float().t()
    return torch.where(tmask(c, "rep"), Sc, torch.full_like(Sc, NANF))


def part_A(lab):
    BT, BS, BM, BP = bags_of(lab.train)
    nt, ns, _ = sample_rows(lab.train, pos=torch.zeros_like(tmask(lab.train, "pos")), rate=0.02, seed=9)
    b = {k: torch.from_numpy(v).to(DEV) for k, v in zip(("BT", "BS", "BM", "BP"), (BT, BS, BM, BP))}
    b.update(nt=nt, ns=ns)
    return (lab.store, b)


def part_X():
    return (XTL["store"], {k: torch.from_numpy(v).to(DEV) for k, v in XTL["bags"].items()})


def net13_experiment(lab, extra, stack=False, shape=False):
    parts = [part_A(lab)] + ([part_X()] if extra else [])
    secs = T_SUP if SMOKE else min(T_SUP - (70.0 if stack else 0.0) - (40.0 if shape else 0.0),
                                   lab.left() - (2.4 if stack else 1.2) * lab.t_score - 60.0)
    net, n, lb, ln = train_net13(parts, max(secs, 5.0), shape=shape)
    lab.note.update(net_steps=n, bag_loss=round(lb, 4), neg_loss=round(ln, 4), bags=[int(len(p[1]["BT"])) for p in parts],
                    windows_seen=int(n * (16 * 24 + 384 if SMOKE else 64 * 24 + 1536)))
    del parts
    free_gpu()
    if not stack:
        return lambda c: score_net13(net, store_of(c), c)
    t, s, y = bar_rows(lab)
    m = fit_plain(lab, [blk_base], t, s, y)

    def z(x):
        f = x[torch.isfinite(x)]
        f = f[torch.randint(0, len(f), (min(len(f), 4000000),), device=DEV)]
        return (x - f.mean()) / f.std().clamp(min=1e-6)

    def predict(c):
        sn, sg = score_net13(net, store_of(c), c), m.predict(c)
        return 0.5 * z(sn) + 0.5 * z(sg), {"network_alone": sn, "booster_alone": sg}
    return predict


@experiment("e41_cnn13_40d", "seed network", "seed family: 13 stations x 120 min corridor network, top-3 bag loss + plain term, train span only (40 days), one seed, no mining")
def exp_cnn13(lab):
    return net13_experiment(lab, False)


@experiment("e42_cnn13_203d", "seed network", "the same network and training time on 203 days (train span + 22 Mar - 31 Aug)")
def exp_cnn13x(lab):
    return net13_experiment(lab, True)


@experiment("e43_stack_203d", "seed network", "stack: mean of the standardized scores of the 203-day network (shorter training) and the bar booster; each alone as variant")
def exp_stack13(lab):
    return net13_experiment(lab, True, stack=True)


# seed family from the precision round (../precision-verifier): a second-stage verifier on candidate steps
_pm = np.r_[S.abs_pm.values.astype(float), np.nan]
_sg = np.r_[np.where(np.isin(S["dir"].values, ["N", "E"]), 1.0, -1.0), 1.0]
_cn = COR13.cpu().numpy()
D13 = torch.from_numpy(((_pm[_cn] - _pm[np.arange(N + 1)][:, None]) * _sg[:, None]).astype(np.float32)).to(DEV)   # signed miles
DISTRICT_T = torch.from_numpy(np.r_[S.district.values.astype(np.float32), np.nan]).to(DEV)


def slow_of(v, pv):
    return (v < 0.75 * pv) | (v < 40.0)


def shape_feats(st, t, s):
    """The verifier's corridor inputs that need no first-stage score: values, corridor shape (13 stations), queue
    summary, recurrence over the 14 earlier days, sensor health, context. Dict name -> (rows,) or (rows, k)."""
    cs = COR13[s]
    tc = t[:, None]

    def gc(ch, lag=0):
        return st.get(ch, tc - lag, cs)

    def lg(ch, col, L=12):
        return st.get(ch, tc - torch.arange(L, device=DEV)[None, :], col[:, None])
    f = {}
    vl, ol, ql, pvl = lg("V", s), lg("O", s), lg("Q", s), lg("PV", s)
    pv0, po0, pq0 = pvl[:, 0], st.get("PO", t, s), st.get("PQ", t, s)
    f["own"] = torch.cat([vl[:, [0, 1, 2, 3, 6, 11]], ol[:, [0, 1, 2, 3, 6, 11]], ql[:, [0, 1, 2, 3, 6]],
                          torch.stack([pv0, po0, pq0, vl[:, 0] - pv0, ol[:, 0] - po0, ql[:, 0] / (pq0 + 1.0)], 1)], 1)
    vc, pvc, oc, poc, qc, pqc = gc("V"), gc("PV"), gc("O"), gc("PO"), gc("Q"), gc("PQ")
    vc3, pvc3, oc3, poc3 = gc("V", 3), gc("PV", 3), gc("O", 3), gc("PO", 3)
    dvc, qrc = vc - pvc, qc / (pqc + 1.0)
    f["cor"] = torch.cat([dvc, vc3 - pvc3, oc - poc, oc3 - poc3, qrc, vc], 1)                     # 78
    Dk = D13[s]
    f["dist"] = Dk[:, [0, 3, 4, 5, 7, 8, 9, 12]]

    def queue(slow):
        own = slow[:, 6].float()
        n_dn = torch.cumprod(slow[:, 7:].float(), 1).sum(1) * own
        n_up = torch.cumprod(slow[:, :6].flip(1).float(), 1).sum(1) * own
        head = torch.nan_to_num(Dk.gather(1, (6 + n_dn.long())[:, None])[:, 0])
        tail = -torch.nan_to_num(Dk.gather(1, (6 - n_up.long())[:, None])[:, 0])
        return own, n_dn, n_up, head, tail
    s0, s3, s6 = slow_of(vc, pvc), slow_of(vc3, pvc3), slow_of(gc("V", 6), gc("PV", 6))
    own, n_dn, n_up, head, tail = queue(s0)
    _, n_dn3, n_up3, head3, tail3 = queue(s3)
    hk = (6 + n_dn.long())[:, None]
    past = (hk + 1).clamp(max=12)
    okp = (hk + 1 < 13)[:, 0]
    nanv = torch.full_like(own, NANF)
    pick_ = lambda A, i: A.gather(1, i)[:, 0]
    fall = lambda x: nanmax([x[:, k + 1] - x[:, k] for k in range(6)])
    up1, dn1 = cs[:, 5], cs[:, 7]
    vu, vd = lg("V", up1), lg("V", dn1)
    f["queue"] = torch.stack([own, n_dn, n_up, head, tail, head + tail, n_dn3, n_up3, head3 + tail3, (tail - tail3) * 4.0,
                              (head - head3) * 4.0, s0.float().sum(1), s3.float().sum(1), s6.float().sum(1),
                              torch.where(okp, pick_(qrc, past), nanv), torch.where(okp, pick_(oc, hk) - pick_(oc, past), nanv),
                              torch.where(okp, pick_(vc, past) - pick_(vc, hk), nanv), torch.where(okp, pick_(dvc, past), nanv),
                              torch.cumprod(slow_of(vl, pvl).float(), 1).sum(1),
                              torch.cumprod(slow_of(vu, lg("PV", up1)).float(), 1).sum(1),
                              torch.cumprod(slow_of(vd, lg("PV", dn1)).float(), 1).sum(1),
                              fall(vl), fall(vu), fall(vd), nanmax([ol[:, k] - ol[:, k + 1] for k in range(6)])], 1)     # 25
    v0 = vl[:, 0]
    valid, asslow, slow75 = torch.zeros_like(v0), torch.zeros_like(v0), torch.zeros_like(v0)
    mn = torch.full_like(v0, float("inf"))
    for d in range(1, 15):
        x = nanmin([st.get("V", t - d * DAY + e, s) for e in (-1, 0, 1)])
        ok = torch.isfinite(x)
        valid += ok
        asslow += x <= v0 + 5.0
        slow75 += x < 0.75 * pv0
        mn = torch.where(ok, torch.minimum(mn, x), mn)
    den = valid.clamp(min=1.0)
    f["rec"] = torch.stack([valid, asslow / den, slow75 / den, torch.where(torch.isinf(mn), nanv, mn - v0)], 1)
    leff = torch.log((v0 * ol[:, 0] / (ql[:, 0] + 0.5) + 1e-4) / (pv0 * po0 / (pq0 + 0.5) + 1e-4))
    nbm = nanmean([dvc[:, 5], dvc[:, 7]])
    lone = ((dvc[:, 5].abs() < 5) & (dvc[:, 7].abs() < 5) & (dvc[:, 6] < -15)).float()
    f["health"] = torch.stack([torch.isfinite(vl).float().mean(1), torch.isfinite(vu).float().mean(1), torch.isfinite(vd).float().mean(1),
                               (vl[:, 1:] == vl[:, :-1]).float().sum(1), (ql[:, 1:] == ql[:, :-1]).float().sum(1),
                               (ol[:, 1:] == ol[:, :-1]).float().sum(1), (ql == 0).float().sum(1), leff, dvc[:, 6] - nbm, lone,
                               torch.isfinite(vc).float().sum(1)], 1)                                                    # 11
    tod, dow = st.clock(t)
    f["ctx"] = torch.stack([tod.float(), dow.float(), (dow >= 5).float(), DISTRICT_T[s]], 1)
    return f


def score_feats(Fs, g0, tau, t, s):
    """The verifier's inputs from the first-stage score field Fs ((T, N + 1), NaN column N) that starts at step g0."""
    def gs(tt, ss):
        i = tt - g0
        v = Fs[i.clamp(0, Fs.shape[0] - 1), ss]
        return torch.where((i >= 0) & (i < Fs.shape[0]), v, torch.full_like(v, NANF))
    lag12 = torch.arange(12, device=DEV)[None, :]
    lag24 = torch.arange(24, device=DEV)[None, :]
    gb = gs(t[:, None] - lag12, s[:, None])
    cl = (gs(t[:, None] - lag24, s[:, None]) >= tau).float()
    cs = COR13[s]
    gbc = gs(t[:, None], cs)
    cc = (gs(t[:, None, None] - lag24[:, None, :], cs[:, :, None]) >= tau).float()                 # (rows, 13, 24)
    mx3 = lambda col: nanmax([gs(t - k, col) for k in range(3)])
    cols = [gb[:, k] for k in range(6)] + [nanmax(list(gb.unbind(1))), torch.nanmean(gb, 1), torch.cumprod(cl, 1).sum(1), cl.sum(1)]
    cols += [gbc[:, k] for k in (3, 4, 5, 7, 8, 9)] + [mx3(cs[:, 5]), mx3(cs[:, 7])]
    cols += [cc[:, :, 0].sum(1), cc[:, :, :6].sum((1, 2)), cc[:, :, 6:].sum((1, 2)), cc[:, 7:, :6].sum((1, 2)),
             cc[:, :6, :6].sum((1, 2)), cc[:, 7:, 6:].sum((1, 2)), cc[:, :6, 6:].sum((1, 2))]
    return torch.stack(cols, 1)                                                                   # 25


def verifier_X(st, Fs, g0, tau, t, s, chunk=60000):
    o_ = []
    for i in range(0, len(t), chunk):
        f = shape_feats(st, t[i:i + chunk], s[i:i + chunk])
        o_.append(torch.cat([score_feats(Fs, g0, tau, t[i:i + chunk], s[i:i + chunk])] + list(f.values()), 1))
    return torch.cat(o_) if o_ else torch.zeros((0, 178), device=DEV)


def route_mask(c, col_only=False):
    """(T, N) bool: the dispatch log has an incident (or a collision) on the station's route number within 3 km,
    logged from 30 minutes before to 60 minutes after the step's alarm time (the event precision definition)."""
    ic, tr = c.inc_near[0], c.inc_near[1]
    ii, ss, _ = near_pairs(ic, S, 3000.0, False)
    ok = ic.fwy.values[ii] == S.fwy.values[ss]
    if col_only:
        ok &= ic["col"].values[ii] == 1
    m = np.zeros((c.T, c.N), bool)
    paint(m, ss[ok], *win_steps(tr[ii[ok]], -60.0, 30.0))
    return torch.from_numpy(m).to(DEV)


def with_nan_col(Sc):
    return torch.cat([Sc, torch.full((Sc.shape[0], 1), NANF, device=DEV)], 1)


def verifier_experiment(lab, first):
    """First stage fitted without the tune slice; verifier fitted on the candidate steps (top 1.5%) of the tune
    slice; on a scored span the candidates are ranked by the verifier, above every other step."""
    g0, g1 = lab.g("fit")
    if first == "booster":
        t, s, y = bar_rows(lab, lo=g0, hi=g1)
        m = fit_plain(lab, [blk_base], t, s, y)
        stage1 = m.predict
    else:
        pa = part_A(lab)
        b = pa[1]
        kb, kn = b["BT"][:, 0] < g1, b["nt"] < g1
        pa = (pa[0], {"BT": b["BT"][kb], "BS": b["BS"][kb], "BM": b["BM"][kb], "BP": b["BP"][kb], "nt": b["nt"][kn], "ns": b["ns"][kn]})
        secs = T_SUP if SMOKE else min(T_SUP - (110.0 if first == "stack" else 60.0), lab.left() - 2.6 * lab.t_score - 70.0)
        net, n, lb, ln = train_net13([pa, part_X()], max(secs, 5.0))
        lab.note.update(net_steps=n, bag_loss=round(lb, 4))
        del pa
        free_gpu()
        if first == "stack":                                     # network + booster, neither has seen the tune slice
            t, s, y = bar_rows(lab, lo=g0, hi=g1)
            m = fit_plain(lab, [blk_base], t, s, y)
            stage1 = lambda c: 0.5 * zscore(score_net13(net, store_of(c), c)) + 0.5 * zscore(m.predict(c))
        else:
            stage1 = lambda c: score_net13(net, store_of(c), c)
    ct = lab.tune()
    Sct = stage1(ct)
    fin = Sct[torch.isfinite(Sct)]
    tau = float(torch.quantile(fin[torch.randint(0, len(fin), (min(len(fin), 4000000),), device=DEV)], 0.985))
    ti, si = (torch.nan_to_num(Sct, nan=-1e9) >= tau).nonzero(as_tuple=True)
    X = verifier_X(lab.store, with_nan_col(Sct), ct.g0, tau, ti + ct.g0, si)
    ya, yt = route_mask(ct)[ti, si].float(), wide_true_mask(ct)[ti, si].float()
    par = {"eta": 0.05, "max_leaves": 31}
    ba = Booster(X, ya, rounds=40 if SMOKE else 250, par=par)
    bt = Booster(X, yt, rounds=40 if SMOKE else 250, par=par)
    lab.note.update(candidates=int(len(ti)), share_any=round(float(ya.mean()), 3), share_true=round(float(yt.mean()), 4),
                    tau=round(tau, 3), verifier_inputs=int(X.shape[1]))
    del X, Sct

    def predict(c):
        base = stage1(c)
        cand = torch.nan_to_num(base, nan=-1e9) >= tau
        ti_, si_ = cand.nonzero(as_tuple=True)
        Xv = verifier_X(store_of(c), with_nan_col(base), c.g0, tau, ti_ + c.g0, si_)
        outs = []
        for b_ in (ba, bt):
            z = b_.predict(Xv) if len(ti_) else torch.zeros(0, device=DEV)
            o_ = base.clone()
            if len(ti_):
                o_[ti_, si_] = tau + 1.0 + (z - z.min())
            outs.append(o_)
        return outs[0], {"head_collision_window": outs[1], "first_stage_plain": base}
    return predict


@experiment("e44_verifier_booster", "verifier", "seed family: second-stage verifier (score trajectory, corridor shape, queue, recurrence, health) on the booster's candidate steps")
def exp_verifier(lab):
    return verifier_experiment(lab, "booster")


@experiment("e45_verifier_net203", "verifier", "the verifier on the candidates of the 203-day corridor network (the first stage nobody has verified yet)")
def exp_verifier_net(lab):
    return verifier_experiment(lab, "net")


def side_shape(st, t, s):
    """29 of the verifier's queue / recurrence / health numbers, scaled, for the head of the corridor network."""
    f = shape_feats(st, t, s)
    q, r, h = f["queue"], f["rec"], f["health"]
    x = torch.cat([q[:, :3] / torch.tensor([1.0, 6.0, 6.0], device=DEV), q[:, 3:6] / 6.0, q[:, 6:8] / 6.0, q[:, 8:9] / 6.0,
                   (q[:, 9:11] / 12.0).clamp(-3, 3), q[:, 11:14] / 13.0, q[:, 14:15].clamp(0, 3), (q[:, 15:16] * 5.0).clamp(-3, 3),
                   (q[:, 16:18] / 20.0).clamp(-3, 3), q[:, 18:21] / 12.0, (q[:, 21:24] / 20.0).clamp(-3, 3),
                   r[:, :1] / 14.0, r[:, 1:3], (r[:, 3:4] / 20.0).clamp(-3, 3), h[:, :1]], 1)
    return torch.nan_to_num(x, nan=0.0)


class Net13S(Net13):
    """The corridor network with the verifier's summary inputs added to the head (5 + 29 side inputs)."""

    def __init__(self):
        super().__init__()
        self.head = nn.Sequential(nn.Linear(96 * 13 + 5 + 29, 128), nn.GELU(), nn.Linear(128, 1))
        nn.init.constant_(self.head[2].bias, -3.0)


@experiment("e62_verifier_stack", "verifier", "the verifier on the candidates of the stack (203-day network + booster)")
def exp_verifier_stack(lab):
    return verifier_experiment(lab, "stack")


@experiment("e46_cnn13_shape_203d", "verifier", "the 203-day corridor network with the verifier's queue / recurrence / health summary added to its head")
def exp_cnn13_shape(lab):
    return net13_experiment(lab, True, shape=True)


class Found:
    """Which logged collisions an alarm event finds, by the event rule (same route number, within 3 km, logged from
    30 minutes before to 60 minutes after the event). Denominator: collisions of the span with a mainline station of
    their route within 3 km ("coverable")."""

    M = 1_000_000.0

    def __init__(self, c, inc, s):
        col = inc[(inc["col"].values == 1) & (inc.tmin.values >= c.g0 * 5) & (inc.tmin.values < c.g1 * 5)].reset_index(drop=True)
        ii, ss, _ = near_pairs(col, s, 3000.0, False)
        ok = col.fwy.values[ii] == s.fwy.values[ss]
        self.pi, self.ps, self.t = ii[ok], ss[ok], col.tmin.values[ii[ok]]
        self.n = len(np.unique(self.pi))

    def share(self, es, ea):
        if not len(es) or not self.n:
            return 0.0
        E = np.sort(es * self.M + ea)
        a = np.searchsorted(E, self.ps * self.M + self.t - 60.0, "left")
        b = np.searchsorted(E, self.ps * self.M + self.t + 30.0, "right")
        return len(np.unique(self.pi[b > a])) / self.n


def prec_at_found(Sc, c, evs, fnd, targets=(0.02, 0.05)):
    """Second metric of the verifier family (plan addition 2): precision ("any") of the alarm events at the threshold
    where the events find 2% and 5% of the coverable collisions. None when the top 3% of steps do not reach it."""
    Sc = np.asarray(Sc, np.float32)
    o_ = {}
    if not np.isfinite(Sc).any():
        return o_
    key, z = cands(Sc, float(tail_grid(Sc, 2, 0.03, 0.03).min()))
    order = np.argsort(-z, kind="stable")
    memo = {}

    def at(n):
        if n not in memo:
            es, ea = evs.events(sparse_onsets(np.sort(key[order[:n]]), c.T, 1))
            memo[n] = (fnd.share(es, ea), float(evs.matched("any", es, ea).mean()) if len(es) else float("nan"),
                       float(evs.matched("col", es, ea).mean()) if len(es) else float("nan"), len(es))
        return memo[n]
    for tg in targets:
        n = 256
        while n < len(order) and at(n)[0] < tg:
            n *= 2
        n = min(n, len(order))
        if at(n)[0] < tg:
            continue
        lo_, hi_ = n // 2, n
        while hi_ - lo_ > max(8, hi_ // 100):
            mid = (lo_ + hi_) // 2
            if at(mid)[0] >= tg:
                hi_ = mid
            else:
                lo_ = mid
        f, pa, pc_, ne = at(hi_)
        o_[str(tg)] = {"any": pa, "col": pc_, "events_per_day": ne / (c.T // 288), "found": f}
    return o_


# ------------------------------------------------------------------------------- batch 4 candidates
def blk_shape(st, t, s):
    """The verifier's corridor inputs (13 stations: shape, queue summary, 14-day recurrence, sensor health, district)
    for every row, as inputs of the first stage (127 numbers; the station's own values are already in blk_base)."""
    f = shape_feats(st, t, s)
    return torch.cat([f["cor"], f["dist"], f["queue"], f["rec"], f["health"], f["ctx"][:, 3:4]], 1)


def fit_batches(lab, blocks, spans=("x1", "x2"), pad=HIST + 2, store=None, **k):
    """Train span + extra-month rows as float16 batches (memory), one booster."""
    t, s, y = bar_rows(lab)
    Xs, ys = [build_X(blocks, lab.store, t, s, chunk=200000).clamp(-60000, 60000).half()], [y]
    for span in spans:
        a, b = rows_X(XTL["tl"], extra_rows(span), blocks, pad=pad, half=True, store=store)
        Xs += a
        ys += b
    lab.note.update(rows=int(sum(len(x) for x in Xs)), pos=int(sum(float(v.sum()) for v in ys)), inputs=int(Xs[0].shape[1]))
    n_scores = k.pop("n_scores", 1.0)
    m = Model(blocks)
    m.b = Booster(Xs, ys, deadline=lab.fit_deadline(n_scores), **k)
    lab.note["rounds"] = int(m.b.rounds_done)
    return m


@experiment("e65_booster_shape", "verifier", "the verifier's corridor inputs (13 stations, queue, recurrence, health) given to the FIRST stage for every row (train span)")
def exp_booster_shape(lab):
    t, s, y = bar_rows(lab)
    return fit_plain(lab, [blk_base, blk_shape], t, s, y).predict


@experiment("e66_days203_shape", "verifier", "e65 on 203 days: wider context and more months in one booster")
def exp_d203_shape(lab):
    return fit_batches(lab, [blk_base, blk_shape], pad=15 * DAY, n_scores=6.0, rounds=int(ROUNDS * 1.5), par={"eta": 0.06, "max_leaves": 127}).predict


def opposite_map():
    """For every station the nearest measuring station of the same route in the other direction within 300 m."""
    from scipy.spatial import cKDTree
    p = xyz(S.lat.values, S.lon.values)
    dd, jj = cKDTree(p).query(p, k=min(12, N), distance_upper_bound=300.0)
    fw, di = S.fwy.values, S["dir"].values
    opp = np.full(N + 1, N, np.int64)
    for i in range(N):
        for d_, j in zip(dd[i], jj[i]):
            if np.isfinite(d_) and j < N and j != i and alive[j] and fw[j] == fw[i] and di[j] != di[i]:
                opp[i] = j
                break
    return torch.from_numpy(opp).to(DEV)


OPP = {}


def blk_opposite(st, t, s):
    """The other carriageway at the same place: its speed, occupancy and flow against usual, now and 10 min ago
    (onlookers slow the opposite direction; a closure empties it)."""
    o = OPP["map"][s]
    v0, v2, pv = st.get("V", t, o), st.get("V", t - 2, o), st.get("PV", t, o)
    oc, po, q, pq = st.get("O", t, o), st.get("PO", t, o), st.get("Q", t, o), st.get("PQ", t, o)
    own = st.get("V", t, s) - st.get("PV", t, s)
    return torch.stack([v0, v0 - pv, v0 - v2, oc, oc - po, q / (pq + 1.0), st.get("V", t - 6, o) - st.get("PV", t - 6, o),
                        own - (v0 - pv), st.get("O", t - 2, o) - oc, st.get("Q", t - 2, o) - q], 1)


def ensure_opp():
    if "map" not in OPP:
        OPP["map"] = svc("opposite_map", opposite_map)


@experiment("e67_opposite", "new measurement", "the opposite carriageway of the same route within 300 m as inputs (onlooker slowdown, emptied road)")
def exp_opposite(lab):
    lab.note["stations_with_opposite"] = round(float((OPP["map"][:N] < N).float().mean()), 3)
    t, s, y = bar_rows(lab)
    return fit_plain(lab, [blk_base, blk_opposite], t, s, y).predict


def zscore(x):
    f = x[torch.isfinite(x)]
    f = f[torch.randint(0, len(f), (min(len(f), 4000000),), device=DEV)]
    return (x - f.mean()) / f.std().clamp(min=1e-6)


@experiment("e61_stack_203both", "seed network", "stack of the 203-day network and the 203-day booster (both parts with the extra months)")
def exp_stack_both(lab):
    parts = [part_A(lab), part_X()]
    secs = T_SUP if SMOKE else min(T_SUP - 80.0, lab.left() - 2.6 * lab.t_score - 110.0)
    net, n, lb, ln = train_net13(parts, max(secs, 5.0))
    lab.note.update(net_steps=n, bag_loss=round(lb, 4))
    del parts
    free_gpu()
    m = fit_batches(lab, [blk_base], store=XTL["store"], n_scores=1.6)

    def predict(c):
        sn, sg = score_net13(net, store_of(c), c), m.predict(c)
        return 0.5 * zscore(sn) + 0.5 * zscore(sg), {"network_alone": sn, "booster_203_alone": sg}
    return predict


@experiment("e63_cnn13_3seeds", "seed network", "three 203-day networks of a third of the training time each, scores averaged (the seed family's 3-seed recipe at equal total time)")
def exp_cnn13_3seeds(lab):
    parts = [part_A(lab), part_X()]
    secs = T_SUP if SMOKE else min(T_SUP, lab.left() - 2.0 * lab.t_score - 60.0)
    nets, steps = [], []
    for sd in (1, 2, 3):
        net, n, _, _ = train_net13(parts, max(secs / 3.0, 3.0), seed=sd)
        nets.append(net)
        steps.append(n)
    lab.note.update(net_steps=steps)
    del parts
    free_gpu()

    def predict(c):
        acc = None
        for net in nets:
            z = score_net13(net, store_of(c), c)
            acc = z if acc is None else acc + z
        return acc / len(nets)
    return predict


def equal_fa(Sc, c, ref):
    """Share found when the false-alarm rate may not exceed the rate the bar obtained at each level (plan addition 1).
    Built from the fixed functions; an 80-point threshold grid."""
    Sc = np.asarray(Sc, np.float32)
    if not np.isfinite(Sc).any():
        return {lv: 0.0 for lv in TARGETS}
    ths = np.union1d(tail_grid(Sc, 40, 5e-6, 0.08), tail_grid(Sc, 80, 5e-6, 0.08))   # holds the grid of evaluate()
    key, z = cands(Sc, float(ths.min()))
    curve = curve_from_cands(key, z, c, ths)
    o_ = {}
    for lv in TARGETS:
        row = pick(curve, ref["fa"][lv] * 1.0000001)
        o_[lv] = float(row[3]) if row is not None else 0.0
    return o_


HOVR = {}


def hov_ramp_service():
    """HOV-lane and ramp detectors of the same files (not used by any earlier round): a second timeline (values,
    estimates removed, usual values) and, for every mainline station, its HOV detector (same route and direction,
    within 0.3 mile) and the nearest on- and off-ramp up- and downstream within 1.5 miles."""
    m = pd.read_csv(fetch("sensor_meta_feature.csv"), sep="\t")
    order = np.load(fetch("node_order.npy"))
    m["row"] = pd.Series(np.arange(len(order)), index=order).reindex(m.station_id).values
    h = m[m.Type.isin(["HOV", "On Ramp", "Off Ramp"]) & m.row.notna() & m["Abs PM"].notna()]
    if SMOKE:
        h = h[h.District == SMOKE_DISTRICT]
    h = pd.DataFrame({"row": h.row.values.astype(int), "typ": h.Type.values, "fwy": h.Fwy.values.astype(int),
                      "dir": h.Direction.values, "pm": h["Abs PM"].values.astype(float)}).reset_index(drop=True)
    n2 = len(h)
    tl = TL("ARH", A_MONTHS, n2)
    if not (is_done("ARH_ready") and tl.ok_files()):
        rows = h.row.values
        order_ = np.argsort(rows)
        isr = (h.typ.values != "HOV")
        g0 = 0
        for mo in tl.months:
            T = MDAYS[mo] * 288
            src = np.load(fetch(f"2024_p{mo:02d}.npy"), mmap_mode="r")
            o_ = [np.empty((T, n2), np.float16) for _ in range(3)]
            for a in range(0, n2, 500):
                j = order_[a:a + 500]
                blk = np.asarray(src[rows[j]])
                for c in range(3):
                    o_[c][:, j] = blk[:, :, c].T
            q, oc, v = o_[0], o_[1], o_[2]
            miss = ~(v > 0)
            # ramps report no speed: a ramp-day is alive when at least 30% of its steps from 06 to 22 h carry flow
            day_live = (q.reshape(MDAYS[mo], 288, n2)[:, 72:264] > 0).mean(1) >= 0.3
            miss[:, isr] = ~np.repeat(day_live, 288, axis=0)[:, isr]
            v[:, isr] = np.nan
            for c, k in ((2, "V"), (1, "O"), (0, "Q")):
                x = o_[c]
                x[miss] = np.nan
                tl.mm(k)[g0:g0 + T] = x
            g0 += T
            del src, o_
        Q = tl.mm("Q")                                           # estimates: flow equal to the week before, twice in a row
        for a in range(WEEK, tl.T, WEEK):
            b = min(a + WEEK, tl.T)
            lo_ = max(a - 1, WEEK)
            cur, ref = np.asarray(Q[lo_:b]), np.asarray(Q[lo_ - WEEK:b - WEEK])
            eq = (cur == ref) & (cur > 0)
            e = eq.copy()
            e[1:] &= eq[:-1]
            if lo_ == a:
                e[0] = eq[0] & eq[1]
            e = e[a - lo_:]
            for k in ("V", "O", "Q"):
                A_ = tl.mm(k)
                blk = np.asarray(A_[a:b]).copy()
                blk[e] = np.nan
                A_[a:b] = blk
        profile(tl)
        mark("ARH_ready")
    liv = np.isfinite(np.asarray(tl.mm("Q")[gt0:gt1:6])).mean(0) >= 0.5
    sign = np.where(np.isin(S["dir"].values, ["N", "E"]), 1.0, -1.0)
    maps = {k: np.full(N, n2, np.int64) for k in ("hov", "on_up", "on_dn", "off_up", "off_dn")}
    hg = {key: g for key, g in h[liv].groupby(["fwy", "dir"])}
    for (f, d), srows in S.groupby(["fwy", "dir"]).indices.items():
        if (f, d) not in hg:
            continue
        g = hg[(f, d)]
        for typ, names, reach in (("HOV", ("hov",), 0.3), ("On Ramp", ("on_up", "on_dn"), 1.5), ("Off Ramp", ("off_up", "off_dn"), 1.5)):
            gg = g[g.typ == typ]
            if not len(gg):
                continue
            rel = (gg.pm.values[None, :] - S.abs_pm.values[srows][:, None]) * sign[srows][:, None]    # > 0: downstream
            if typ == "HOV":
                j = np.abs(rel).argmin(1)
                ok = np.abs(rel)[np.arange(len(srows)), j] <= reach
                maps["hov"][srows[ok]] = gg.index.values[j[ok]]
            else:
                for nm, r_ in ((names[0], np.where(rel <= 0, -rel, np.inf)), (names[1], np.where(rel > 0, rel, np.inf))):
                    j = r_.argmin(1)
                    ok = r_[np.arange(len(srows)), j] <= reach
                    maps[nm][srows[ok]] = gg.index.values[j[ok]]
    HOVR.update(tl=tl, n2=n2, maps={k: torch.from_numpy(np.r_[v, n2]).to(DEV) for k, v in maps.items()},
                share={k: round(float((v < n2).mean()), 3) for k, v in maps.items()})
    return HOVR


def blk_hov_ramp(st, t, s):
    """Inputs from the HOV detector and the ramps of the station (the main store st gives the mainline values)."""
    h, mp = HOVR["store"], HOVR["maps"]
    hv = mp["hov"][s]
    v = [h.get("V", t - k, hv) for k in range(3)]
    c = v + [h.get("O", t, hv), h.get("O", t - 2, hv), h.get("Q", t, hv), h.get("Q", t - 2, hv)]
    vm0, vm2, pvm, pvh = st.get("V", t, s), st.get("V", t - 2, s), st.get("PV", t, s), h.get("PV", t, hv)
    c += [v[0] - vm0, v[2] - vm2, (v[0] - vm0) - (v[2] - vm2), v[0] - pvh, (v[0] - vm0) - (pvh - pvm),
          h.get("O", t, hv) - h.get("PO", t, hv), h.get("Q", t, hv) / (h.get("PQ", t, hv) + 1.0)]
    for nm in ("on_up", "on_dn", "off_up", "off_dn"):
        r = mp[nm][s]
        q = torch.stack([h.get("Q", t - k, r) for k in range(6)], 1)
        pq = torch.stack([h.get("PQ", t - k, r) for k in range(3)], 1)
        now, before = torch.nansum(q[:, :3], 1), torch.nansum(q[:, 3:], 1)
        ok = torch.isfinite(q[:, 0])
        nanv = torch.full_like(now, NANF)
        c += [torch.where(ok, now, nanv), torch.where(ok, now / (torch.nansum(pq, 1) + 1.0), nanv),
              torch.where(ok, now - before, nanv), h.get("O", t, r) - h.get("PO", t, r)]
    return torch.stack(c, 1)


@experiment("e35_hov_ramps", "new measurement", "HOV-lane and ramp detectors as inputs (HOV minus mainline speed, ramp flow against usual): detectors no round has used")
def exp_hov(lab):
    lab.note.update(detectors=int(HOVR["n2"]), stations_with=HOVR["share"])
    t, s, y = bar_rows(lab)
    pred = fit_plain(lab, [blk_base, blk_hov_ramp], t, s, y).predict

    def predict(c):
        if c.tl is not A:
            raise RuntimeError("the HOV and ramp timeline exists for September to November only")
        return pred(c)
    return predict


BATCHES = {1: ["e01_bar", "e02_bar_seed2", "e03_days10", "e04_days20", "e05_impact_labels", "e06_any_incident_pos",
               "e07_state_thresholds", "e08_location_prior", "e09_conservation", "e10_history", "e11_days111",
               "e12_days203"],
           2: ["e01_bar", "e21_jepa_surprise", "e23_forecast_surprise", "e22_jepa_embed", "e24_ganomaly", "e27_gat_graph",
               "e28_net_corridor", "e31_rl_fire_wait", "e32_rl_sampler", "e33_self_training", "e25_aug_physics",
               "e26_aug_cgan"],
           3: ["e01_bar", "e12_days203", "e54_days203_history", "e51_days203_big", "e56_days203_recent", "e57_history_prior",
               "e34_duration", "e36_tail_weights", "e37_footprint", "e44_verifier_booster", "e35_hov_ramps", "e38_jepa_finetune",
               "e41_cnn13_40d", "e42_cnn13_203d", "e43_stack_203d", "e46_cnn13_shape_203d", "e45_verifier_net203", "e53_days488"],
           4: ["e01_bar", "e42_cnn13_203d", "e43_stack_203d", "e45_verifier_net203", "e46_cnn13_shape_203d", "e38_jepa_finetune",
               "e53_days488"],
           5: ["e01_bar", "e51_days203_big", "e73_days203_big_history", "e67_opposite", "e65_booster_shape", "e72_days203_bigger",
               "e66_days203_shape", "e71_days488_big", "e61_stack_203both", "e63_cnn13_3seeds", "e62_verifier_stack"]}


def ensure_hov():
    if "tl" not in HOVR:
        svc("hov_ramp_timeline", hov_ramp_service)
    if "store" not in HOVR:
        HOVR["store"] = svc("hov_ramp_store", Store, HOVR["tl"])


def memory_plan():
    """Device memory the full-size batch needs at its peaks, from the sizes alone (checked in SMOKE too)."""
    n_full, a_steps = 8601, 91 * DAY
    sta = store_bytes(a_steps, n_full)
    xs = store_bytes(163 * DAY + 64, n_full)
    net = 3.0 * GB                                                   # training batch of 3,072 windows; scoring 600 stations
    rows488 = 11.3e6
    d488 = rows488 * 127 * 2 + store_bytes(31 * DAY + HIST + 2, n_full) + rows488 * 127 + 1.5e6 * 127 * 4 + 1.0 * GB
    jepa = 8 * (61 * DAY) * (n_full + 1) * 2 + 2.0 * GB
    plan = {"store_A": sta, "extra_month_store": xs, "network_203d_peak": sta + xs + net, "days488_peak": sta + d488,
            "jepa_finetune_peak": sta + jepa}
    out("AR_MEMPLAN " + json.dumps({k: round(v / GB, 2) for k, v in plan.items()}) + " GB; device " +
        (f"{torch.cuda.mem_get_info()[1] / GB:.2f} GB" if DEV == "cuda" else "none (size check only)"))
    assert max(plan.values()) < 13.5 * GB, ("the batch does not fit a 15 GB device", plan)
    return plan


# shared data services an experiment needs before its clock starts (plan section 4)
PRE_SVC = {"e11_days111": ensure_extra, "e12_days203": ensure_extra, "e35_hov_ramps": ensure_hov,
           "e51_days203_big": ensure_extra, "e54_days203_history": ensure_extra, "e56_days203_recent": ensure_extra,
           "e57_history_prior": ensure_prior, "e53_days488": ensure_y, "e66_days203_shape": ensure_extra, "e67_opposite": ensure_opp,
           "e71_days488_big": ensure_y, "e72_days203_bigger": ensure_extra, "e73_days203_big_history": ensure_extra,
           "e61_stack_203both": ensure_extra_net, "e63_cnn13_3seeds": ensure_extra_net, "e62_verifier_stack": ensure_extra_net,
           "e42_cnn13_203d": ensure_extra_net, "e43_stack_203d": ensure_extra_net, "e45_verifier_net203": ensure_extra_net,
           "e46_cnn13_shape_203d": ensure_extra_net}
BAR = "e01_bar"
# points. Batch 1 measured it: its two bar runs gave M 25.01 and 25.03, so the floor is the plan's minimum, 0.30
# (hard-coded here because a new machine does not have batch 1's file).
NOISE_FLOOR = None if BATCH == 1 else 0.30

# ====================================================================================== 6. the batch
def pct(x):
    return None if x is None or (isinstance(x, float) and not math.isfinite(x)) else round(100.0 * x, 2)


def compact(name, res, status, sec, extra):
    fam, line = EXPS[name][1], EXPS[name][2]
    j = {"b": BATCH, "exp": name, "family": fam, "status": status, "sec": round(sec, 1), "sha": EVAL_SHA}
    if res is not None:
        j.update(M=pct(res["M"]), day=pct(res["share"]["day"]), week=pct(res["share"]["week"]), month=pct(res["share"]["month"]),
                 a2=pct(res.get("a2m")), skill=pct(res.get("skill")),
                 narrow=[pct(res["narrow"].get(lv)) for lv in TARGETS] if res.get("narrow") else None,
                 fa=[round(res["fa"][lv], 4) for lv in TARGETS], strict=[round(res["strict"][lv], 4) for lv in TARGETS],
                 k=[res["levels"].get(lv, {}).get("k") for lv in TARGETS],
                 th=[round(res["levels"].get(lv, {}).get("th", float("nan")), 3) for lv in TARGETS])
        for n_ in ("5", "20"):
            p = res["P"].get(n_)
            if p:
                j[f"P{n_}"], j[f"P{n_}c"], j[f"P{n_}ch"], j[f"P{n_}n"] = pct(p["any"]), pct(p["col"]), pct(p["chance_any"]), p["events"]
                j[f"P{n_}th"] = round(p["th"], 3)
        if "dM" in res:
            j["dM"], j["dM_ci"] = pct(res["dM"]), [pct(res["dM_ci"][0]), pct(res["dM_ci"][1])]
        j.update(res.get("second", {}))
    if extra:
        j["x"] = extra
    return j


SECOND = BATCH >= 3                              # equal-false-alarm shares and precision at a fixed found share
FOUND_V = svc("found_val", Found, CV, INC_A, S) if SECOND else None


def second_metrics(Sc, ref):
    """Meq (plan addition 1) and the precision of the events at 2% and 5% of collisions found (addition 2)."""
    o_ = {}
    eq = equal_fa(Sc, CV, ref)
    o_["eq"] = [pct(eq[lv]) for lv in TARGETS]
    o_["Meq"] = pct(float(np.mean([eq[lv] for lv in TARGETS])))
    pf = prec_at_found(Sc, CV, EV_V, FOUND_V)
    for tg, nm in (("0.02", "PF2"), ("0.05", "PF5")):
        if tg in pf:
            o_[nm], o_[nm + "c"], o_[nm + "n"] = pct(pf[tg]["any"]), pct(pf[tg]["col"]), round(pf[tg]["events_per_day"], 1)
    return o_


def to_np(x):
    return x.detach().float().cpu().numpy() if torch.is_tensor(x) else np.asarray(x, np.float32)


def run_one(name, ref):
    fn = EXPS[name][0]
    free_gpu()
    LAB.start()
    status, res, extra, pred = "ok", None, {}, None
    try:
        pred = fn(LAB)
        t1 = time.time()
        got = pred(CV)
        variants = {}
        if isinstance(got, tuple):
            got, variants = got
        Sc = to_np(got)
        del got
        sec = time.time() - LAB.t0 + LAB.charged
        if name == BAR:
            LAB.t_score = max(time.time() - t1, 5.0)
        extra = dict(LAB.note)
        if sec > BUDGET:
            status = "over_budget"
        res = evaluate(Sc, CV, EV_V, ref=ref)
        if SECOND:
            res["second"] = second_metrics(Sc, ref or res)
        del Sc
        for vn, vs in variants.items():
            vs = to_np(vs)
            rv = evaluate(vs, CV, EV_V, ref=ref)
            extra["var_" + vn] = {"M": pct(rv["M"]), "skill": pct(rv["skill"]), "dM": pct(rv.get("dM")),
                                  "lv": [pct(rv["share"][lv]) for lv in TARGETS],
                                  "P5": pct(rv["P"].get("5", {}).get("any")), "P20": pct(rv["P"].get("20", {}).get("any"))}
            if SECOND:
                extra["var_" + vn].update(second_metrics(vs, ref or res))
        del variants
    except Exception as e:
        sec = time.time() - LAB.t0 + LAB.charged
        status = "error"
        extra = {"error": f"{type(e).__name__}: {str(e)[:300]}", "trace": traceback.format_exc()[-600:]}
        pred = None
    free_gpu()
    return status, res, sec, extra, pred


def table(rows):
    cols = ["exp", "status", "sec", "M", "dM", "dM_ci", "day", "week", "month", "a2", "skill", "P5", "P5c", "P20", "P20c"]
    cols += ["Meq", "PF2", "PF5", "PF5n"] if SECOND else []
    df = pd.DataFrame([{k: r.get(k) for k in cols} for r in rows])
    return df.to_string(index=False)


def main():
    memory_plan()
    names = [n for n in BATCHES[BATCH] if not ONLY or n in ONLY or n == BAR]
    pj = os.path.join(ARD, f"batch_{BATCH}{'_smoke' if SMOKE else ''}.json")
    done = {}
    if os.path.exists(pj) and os.environ.get("AR_FORCE") != "1":
        try:
            prev = json.load(open(pj, encoding="utf-8"))
            if prev.get("sha") == EVAL_SHA:
                done = {r["exp"]: r for r in prev["results"] if r["status"] in ("ok", "over_budget")}
        except Exception:
            done = {}
    rows, full, preds = [], {}, {}
    ref = None

    def save(final=False, conf=None):
        js = {"batch": BATCH, "sha": EVAL_SHA, "smoke": SMOKE, "budget": BUDGET, "device": DEV, "prep": PREP,
              "n_val_in_range": int(CV.inr.sum()), "results": rows, "final": final, "confirmation": conf,
              "written": time.strftime("%Y-%m-%d %H:%M:%S")}
        with open(pj, "w", encoding="utf-8", newline="\n") as f:
            json.dump(js, f, indent=1)

    for name in names:
        if name in PRE_SVC and not (name in done and name != BAR):
            try:
                PRE_SVC[name]()
            except Exception as e:                                   # a failed data service fails its experiment only
                j = {"b": BATCH, "exp": name, "family": EXPS[name][1], "status": "error", "sec": 0.0, "sha": EVAL_SHA,
                     "x": {"error": f"data service: {type(e).__name__}: {str(e)[:300]}", "trace": traceback.format_exc()[-600:]}}
                rows.append(j)
                out("AR_RESULT " + json.dumps(j, separators=(",", ":")))
                save()
                continue
        if PRE_SVC.get(name) is not ensure_extra_net:
            drop_extra_store()                                       # the extra months leave the device when not needed
        if PRE_SVC.get(name) is not ensure_hov and "store" in HOVR:
            HOVR.pop("store")
            free_gpu()
        gpu_line("before " + name)
        if name in done and name != BAR:
            rows.append(done[name])
            out("AR_RESULT " + json.dumps(done[name], separators=(",", ":")) + "  (kept from the earlier run of this batch)")
            continue
        log("START", name, "|", EXPS[name][2])
        status, res, sec, extra, pred = run_one(name, ref)
        if name == BAR:
            if res is None:
                raise SystemExit("the bar failed: " + json.dumps(extra))
            ref = res
        full[name], preds[name] = res, pred
        j = compact(name, res, status, sec, extra)
        rows.append(j)
        out("AR_RESULT " + json.dumps(j, separators=(",", ":")))
        save()
    out("\nAR_TABLE batch " + str(BATCH) + " (shares and precisions in %, dM = M minus the bar, interval by day bootstrap)")
    out(table(rows))
    # ---- keep rule and confirmation (plan section 3): mechanical
    by = {r["exp"]: r for r in rows}
    noise = NOISE_FLOOR
    if noise is None:                                      # twice the difference of the two bar runs of batch 1
        src = by
        p1 = os.path.join(ARD, f"batch_1{'_smoke' if SMOKE else ''}.json")
        if BATCH != 1 and os.path.exists(p1):
            src = {r["exp"]: r for r in json.load(open(p1, encoding="utf-8"))["results"]}
        two = [src[n]["M"] for n in ("e01_bar", "e02_bar_seed2") if n in src and src[n].get("M") is not None]
        noise = max(2 * abs(two[0] - two[1]), 0.3) if len(two) == 2 else 0.3
    bar = by[BAR]
    gains = [r for r in rows if r["exp"] != BAR and r["status"] == "ok" and r.get("M") is not None
             and r["M"] > bar["M"] + noise and r["skill"] >= bar["skill"] and EXPS[r["exp"]][1] != "control"
             and (not SECOND or (r.get("Meq") or -1) > (bar.get("Meq") or bar["M"]))]
    if SMOKE and os.environ.get("AR_TEST_CONFIRM") == "1":               # path test of the confirmation step only
        gains = [r for r in rows if r["exp"] != BAR and r["status"] == "ok"]
    gains.sort(key=lambda r: -r["M"])
    out(f"AR_KEEP noise_floor={noise:.2f} bar_M={bar['M']} gains={[r['exp'] for r in gains]}")
    conf = None
    if gains:
        conf = svc("confirmation", confirm, [BAR] + [r["exp"] for r in gains[:2]], full, preds)
    save(final=True, conf=conf)
    with zipfile.ZipFile(os.path.join(ARD, f"batch_{BATCH}.zip"), "w", zipfile.ZIP_DEFLATED) as z:
        z.write(pj, os.path.basename(pj))
        LOGF.flush()
        z.write(LOGF.name, os.path.basename(LOGF.name))
    out(f"AR_BATCH_DONE {BATCH}")


def confirm(names, full, preds):
    """16-30 Nov, thresholds frozen on the search slice: the bar and the best two gains of the batch."""
    CC = span_ctx("conf")
    EC = Events(CC, INC_A, S)
    res, ref = {}, None
    for name in names:
        pred = preds.get(name)
        if pred is None or full.get(name) is None:               # kept from an earlier run: fit again
            LAB.start()
            LAB.deadline = time.time() + 10 * BUDGET
            pred = EXPS[name][0](LAB)
            got = pred(CV)
            full[name] = evaluate(to_np(got[0] if isinstance(got, tuple) else got), CV, EV_V)
        got = pred(CC)
        r = evaluate(to_np(got[0] if isinstance(got, tuple) else got), CC, EC, ref=ref, frozen=full[name])
        if ref is None:
            ref = r
        j = {"exp": name, "M": pct(r["M"]), "day": pct(r["share"]["day"]), "week": pct(r["share"]["week"]),
             "month": pct(r["share"]["month"]), "a2": pct(r["a2m"]), "skill": pct(r["skill"]),
             "fa": [round(r["fa"][lv], 4) for lv in TARGETS], "n": r["n"],
             "P5": pct(r["P"].get("5", {}).get("any")), "P5n": r["P"].get("5", {}).get("events"),
             "P20": pct(r["P"].get("20", {}).get("any")), "P20n": r["P"].get("20", {}).get("events"),
             "dM": pct(r.get("dM")), "dM_ci": [pct(x) for x in r["dM_ci"]] if "dM_ci" in r else None}
        res[name] = j
        out("AR_CONFIRM " + json.dumps(j, separators=(",", ":")))
        free_gpu()
    return res


FINAL_WINNER = os.environ.get("AR_WINNER", "")          # set at the end of the loop; empty = the bar alone


def boot_share(det, c, nb=NB):
    """95% day-bootstrap interval of the share of in-range collisions found."""
    sel = c.inr
    u, inv = np.unique(c.ev.day.values[sel], return_inverse=True)
    k, n = np.bincount(inv, det[sel].astype(float), minlength=len(u)), np.bincount(inv, minlength=len(u)).astype(float)
    idx = np.random.default_rng(7).integers(0, len(u), (nb, len(u)))
    x = k[idx].sum(1) / n[idx].sum(1)
    return [pct(float(np.percentile(x, 2.5))), pct(float(np.percentile(x, 97.5)))]


def final_run():
    """AR_BATCH=99: fit the bar and the winner, freeze their search thresholds in ROOT/ar/freeze.json, and only then
    read the sealed month (February 2024; January only as earlier weeks) and score it once."""
    pf = os.path.join(ARD, "sealed_smoke.json" if SMOKE else "sealed.json")
    if os.path.exists(pf) and not SMOKE:
        out("AR_SEALED_ALREADY_OPENED " + open(pf, encoding="utf-8").read()[:3000])
        return
    names = [BAR]
    for w in FINAL_WINNER.split(","):                           # several models may be frozen together
        if w.startswith("auto"):                                # "auto4": the confirmed gain of that batch, if any
            pb, pick_ = os.path.join(ARD, f"batch_{w[4:]}{'_smoke' if SMOKE else ''}.json"), None
            if os.path.exists(pb):
                cf = json.load(open(pb, encoding="utf-8")).get("confirmation") or {}
                good = [(v["M"], k) for k, v in cf.items() if k != BAR and v.get("dM_ci") and v["dM_ci"][0] is not None and v["dM_ci"][0] > 0]
                pick_ = max(good)[1] if good else None
            out(f"AR_FINAL_AUTO {w} -> {pick_} (rule: highest confirmed M among that batch's gains whose confirmed interval is above 0)")
            w = pick_
        if w and w not in names:
            names.append(w)
    full, preds, ref = {}, {}, None
    for name in names:
        if name in PRE_SVC:
            PRE_SVC[name]()
        if PRE_SVC.get(name) is not ensure_extra_net:
            drop_extra_store()
        gpu_line("final, before " + name)
        LAB.start()
        pred = EXPS[name][0](LAB)
        got = pred(CV)
        full[name] = evaluate(to_np(got[0] if isinstance(got, tuple) else got), CV, EV_V, ref=ref)
        ref = ref or full[name]
        preds[name] = pred
        for i, b_ in enumerate(FITTED):                           # every booster of the model, in fitting order
            b_.save_model(os.path.join(ARD, f"final_{name}_{i}.json"))
        for i, n_ in enumerate(NETS):                             # and its corridor networks (weights)
            torch.save({k: v.detach().cpu() for k, v in n_.state_dict().items()}, os.path.join(ARD, f"final_{name}_net{i}.pt"))
        free_gpu()
    freeze = {"written": time.strftime("%Y-%m-%d %H:%M:%S"), "sha": EVAL_SHA, "sealed_month": SPAN_DATES["test"],
              "models": {n: {"levels": full[n]["levels"], "P": {k: {"th": v["th"]} for k, v in full[n]["P"].items()},
                             "search_M": pct(full[n]["M"])} for n in names}}
    with open(os.path.join(ARD, "freeze.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(freeze, f, indent=1)
    out("AR_FREEZE " + json.dumps(freeze, separators=(",", ":")))
    drop_extra_store()
    gpu_line("final, before the sealed month")
    Z = svc("timeline_Z_sealed", ensure_tl, "ARZ", Z_MONTHS)
    inc_z = read_incidents(Z_MONTHS, Z)                       # the first read of the sealed month's incident rows
    CZ = make_ctx(Z, Z.g(SPAN_DATES["test"][0]), Z.g(SPAN_DATES["test"][1]), inc_z, S)
    EZ = Events(CZ, inc_z, S)
    res, refz = {}, None
    for name in names:
        got = preds[name](CZ)
        r = evaluate(to_np(got[0] if isinstance(got, tuple) else got), CZ, EZ, ref=refz, frozen=full[name])
        refz = refz or r
        j = {"exp": name, "n": r["n"], "M": pct(r["M"]), "a2": pct(r["a2m"]), "skill": pct(r["skill"]),
             "share": {lv: pct(r["share"][lv]) for lv in TARGETS}, "ci": {lv: boot_share(r["det"][lv], CZ) for lv in TARGETS},
             "narrow": {lv: pct(r["narrow"][lv]) for lv in TARGETS}, "a2_lv": {lv: pct(r["a2"][lv]) for lv in TARGETS},
             "fa": {lv: round(r["fa"][lv], 4) for lv in TARGETS}, "strict": {lv: round(r["strict"][lv], 4) for lv in TARGETS},
             "P": {k: {"any": pct(v["any"]), "col": pct(v["col"]), "chance": pct(v["chance_any"]), "events": v["events"],
                       "per_day": round(v["per_day"], 2)} for k, v in r["P"].items()},
             "dM": pct(r.get("dM")), "dM_ci": [pct(x) for x in r["dM_ci"]] if "dM_ci" in r else None,
             "search_M": pct(full[name]["M"])}
        res[name] = j
        out("AR_SEALED " + json.dumps(j, separators=(",", ":")))
        free_gpu()
    with open(pf, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"freeze": freeze, "sealed": res, "opened": time.strftime("%Y-%m-%d %H:%M:%S")}, f, indent=1)
    with zipfile.ZipFile(os.path.join(ARD, "final.zip"), "w", zipfile.ZIP_DEFLATED) as z:
        for fn in sorted(os.listdir(ARD)):
            if fn.startswith("final_") and fn.endswith((".json", ".pt")) or fn in ("freeze.json", os.path.basename(pf)):
                z.write(os.path.join(ARD, fn), fn)
    out("AR_BATCH_DONE 99")


if __name__ == "__main__":
    if BATCH == 99:
        final_run()
    else:
        main()
