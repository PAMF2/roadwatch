# %%
# %% [markdown]
# # XTraffic GPU round, file 3: a NEW candidate network, sealed month MAY 2024
#
# Declared on **2026-12-30**, before this file was run on a GPU and before any May 2024 value or incident was read
# by anyone in this work. Research use only (CC BY-NC 4.0, Kaggle `gpxlcj/xtraffic`).
#
# `xt_gpu.py` froze a first network and opened July 2024 once (network alone under the booster, stack +1.8 points
# at the weekly level; its second mining round collapsed on November). A changed network is a new candidate and
# needs a month nobody scored: **May 2024** (the file of April is loaded a second time, apart, as earlier weeks
# for the May profile). Validation is November 2024 as before; same definitions, measures and precision tiers as
# the first cell of `xt_gpu.py` (three levels; tiers `any`, `collision`, `strict`, `queue10` with the repaired
# pairing; targets 90 / 80 / 70 / 50%). The May incident log is read only after `out3/freeze.json` is written.
# July and August 2024 are not used for anything here.
#
# **What is new (all fixed here, before any result of it):**
# - **more training months**: 22 Jan - 30 Apr 2024 added to 22 Sep - 31 Oct 2024 (about 6 months instead of 2).
#   Gradients are clipped at norm 1. A learning-curve line is printed: the same first round on the 2 months alone against the 6 months.
# - **bigger corridor**: 13 consecutive stations (6 up, 6 down) x 24 steps (120 minutes), one more dilated layer.
# - **loss**: cross-entropy on the mean of the three highest rows of each bag (top-k multiple-instance, bag = near
#   sensors, alarm time -15..+30 min of the log) + 0.2 x plain-label term on the bag rows at -5..+30 min + focal
#   loss on negatives; output bias starts at -3.
# - **stable mining**: round 1 on random negatives (3,000 steps, peak learning rate 3e-3); later rounds 1,500 steps
#   at 1e-3 with 25% mined negatives, mined on a random 30% of the train days as the top 1% of clear steps minus
#   the very top 0.05% (likely unlogged incidents); after every round November decides: the best round is kept and
#   training stops at the first round that does not improve the weekly level (at most 3 rounds).
# - **three seeds**, their scores averaged.
# - The booster is **the same frozen booster** of `xt_gpu.py` (`out/booster.json`); May is its first look at May
#   too. Stack weight of the network chosen on November among 0.15, 0.25, 0.35, 0.5.
#
# Reuses from disk: the prepared September-November arrays, the booster and its November scores.

# %%
SMOKE = False          # True: one district, three days per span, a few minutes (path test only)
VERSION = 3            # NEW CANDIDATE network, sealed month May 2024; reuses the prepared arrays and the booster of xt_gpu.py

import hashlib, json, math, os, subprocess, sys, time, urllib.request, warnings, zipfile
import numpy as np
import pandas as pd

SMOKE = SMOKE or os.environ.get("XT_SMOKE") == "1"
ROOT = os.environ.get("XT_ROOT", "/content")
DATA = os.environ.get("XT_LOCAL_DATA") or os.path.join(ROOT, "xt")         # files already there are reused
WORKD, OUT = os.path.join(ROOT, "work"), os.path.join(ROOT, "out3")
OUT1 = os.path.join(ROOT, "out")                    # outputs of xt_gpu.py (booster reused from there)
for d in (DATA, WORKD, OUT):
    os.makedirs(d, exist_ok=True)
T00 = time.time()


def log(*a):
    print(f"[{(time.time() - T00) / 60:6.1f} min]", *a, flush=True)


import torch
DEV = "cuda" if torch.cuda.is_available() else "cpu"
log("device", DEV, torch.__version__, "SMOKE" if SMOKE else "FULL")

MDAYS = {1: 31, 2: 29, 3: 31, 4: 30, 5: 31, 6: 30, 7: 31, 9: 30, 10: 31, 11: 30, 12: 31}
B_MONTHS = [int(x) for x in os.environ.get("XT_LOCAL_B", "4,5").split(",")]   # local path test may use 11,12
A_MONTHS = [10, 11] if SMOKE else [9, 10, 11]
TESTM = B_MONTHS[-1]
if SMOKE:
    SPAN_DATES = {"train": ("2024-10-22", "2024-10-25"), "val": ("2024-11-01", "2024-11-04"),
                  "test": (f"2024-{TESTM:02d}-01", f"2024-{TESTM:02d}-04")}
else:
    SPAN_DATES = {"train": ("2024-09-22", "2024-11-01"), "val": ("2024-11-01", "2024-12-01"),
                  "test": (f"2024-{TESTM:02d}-01", f"2024-{TESTM:02d}-{MDAYS[TESTM]}")}
    SPAN_DATES["test"] = (SPAN_DATES["test"][0], str((pd.Timestamp(SPAN_DATES["test"][1]) + pd.Timedelta(days=1)).date()))
SMOKE_DISTRICT = 7
HIST, CH, WEEK, DAY = 12, 24, 2016, 288
MAX_GAP_MI, PROF_WEEKS, PROF_MIN = 3.0, 6, 3
R_EARTH = 6371008.8
D_NEAR, D_ANY, PRE, POST, ANY_MIN, STRICT_MIN = 800.0, 3000.0, 15.0, 30.0, 90.0, 30.0
TARGETS = {"day": 1.0, "week": 1 / 7.0, "month": 1 / 30.4}
P_TARGETS = (0.9, 0.8, 0.7, 0.5)
MIN_EVENTS = 20 if SMOKE else 100
NB = 1000
LAGS_V = list(range(12)); NB_LAGS = list(range(6)); PV_LAGS = (0, 1, 2, 3, 5, 8, 11); PO_LAGS = (0, 1, 2, 5)
COR_LAGS = (0, 1, 2, 3, 5)
KNB = 6                                    # neighbours each way: 13 consecutive stations
NST = 2 * KNB + 1
E_MONTHS = [int(x) for x in os.environ.get("XT_LOCAL_E", "4" if SMOKE else "1,2,3,4").split(",")]   # extra train months
SEEDS = (1, 2) if SMOKE else (1, 2, 3)
SEED = 1

# %%
BASE = "https://www.kaggle.com/api/v1/datasets/download/gpxlcj/xtraffic/"
SHA = {"incidents_y2024.csv": "3d7dc7a080a3b15273b383c38a657a6b68ddc77a18ac57be9928dd5eeb90ba6b",
       "node_order.npy": "b69aae88cacbca49e0f0e4355009127f0ef3961fe7f689d2cee80d7172d486b7"}
SIZE = {"incidents_y2024.csv": 64241283, "sensor_meta_feature.csv": 3805662, "node_order.npy": 135904}
for m_, d_ in MDAYS.items():
    SIZE[f"2024_p{m_:02d}.npy"] = 128 + 16972 * d_ * 288 * 3 * 8


def fetch(name):
    p = os.path.join(DATA, name)
    want = SIZE.get(name)
    last, still = -1, 0
    while os.path.exists(p) and want and os.path.getsize(p) < want and still < 6:   # another download is writing it
        now = os.path.getsize(p)
        still = still + 1 if now == last else 0
        last = now
        if still == 0:
            log("waiting for", name, f"{now / 1e9:.2f} of {want / 1e9:.2f} GB")
        time.sleep(10)
    if os.path.exists(p) and os.path.getsize(p) == SIZE.get(name, os.path.getsize(p)):
        return p
    url = BASE + (name if not name.startswith("2024_p") else "year_2024%2Fyear_2024%2F" + name)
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


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while True:
            b = f.read(1 << 24)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


SOURCES = {}
for name in ("incidents_y2024.csv", "sensor_meta_feature.csv", "node_order.npy"):
    p = fetch(name)
    SOURCES[name] = {"bytes": os.path.getsize(p), "sha256": sha256(p)}
    if name in SHA:
        assert SOURCES[name]["sha256"] == SHA[name], ("sha256 mismatch", name)
for m_ in A_MONTHS:
    fetch(f"2024_p{m_:02d}.npy")
log("small files checked; months of the train/validation timeline present:", A_MONTHS)

# %%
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
    """Steps g (relative to the same origin as tmin, minutes) whose alarm time a = 5(g+1) lies in
    [tmin+lo_min, tmin+hi_min]. Returns inclusive (g_lo, g_hi)."""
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


def feature_names(profile=True):
    n = [f"v{k}" for k in LAGS_V] + [f"o{k}" for k in LAGS_V] + [f"q{k}" for k in range(6)] + ["q_prev"]
    n += ["dv1", "dv2", "dv3", "dv6", "v_minus_max", "v_minus_prev", "v_std"]
    n += ["do1", "do2", "do3", "o_minus_prev", "o_ratio_prev", "q_ratio_prev"]
    for w in ("u", "d"):
        n += [f"v{w}{k}" for k in NB_LAGS] + [f"o{w}{k}" for k in NB_LAGS] + [f"q{w}{k}" for k in range(3)]
    for k in range(3):
        n += [f"ou_o_{k}", f"o_od_{k}", f"ou_od_{k}"]
    n += ["occrdf_ud", "occrdf_sd", "occrdf_us", "docctd_d", "docctd_s"]
    n += ["vu_v", "v_vd", "vu_v_chg", "v_vd_chg", "dist_up", "dist_dn"]
    n += ["v_up2", "o_up2", "dv_up2", "v_dn2", "o_dn2", "dv_dn2"]
    n += ["tod", "dow", "weekend"]
    if profile:
        n += [f"v_dev{k}" for k in PV_LAGS] + [f"o_dev{k}" for k in PO_LAGS] + ["q_rel0", "q_rel2"]
        n += ["uv", "uo", "uq", "vu_dev0", "vd_dev0", "ou_dev0", "od_dev0", "vu_dev2", "vd_dev2", "ou_dev2",
              "od_dev2"]
    return n


def features(V, O, Q, P, nb, dist_up, dist_dn, tod, dow, rows=None, hist=HIST, corridor=False):
    """Features for the LAST nt steps of the given arrays.
    V, O, Q: float32 (HIST - 1 + nt, N) speed mph, occupancy fraction, flow veh / 5 min; NaN = missing.
    P: None or (PV, PO, PQ) usual values, same shape. nb: dict up1 dn1 up2 dn2 (index or -1).
    tod, dow: (nt,) step of day and weekday of each scored step.
    Returns float32 (nt, N, F) or, with rows=(ti, si), (len(ti), F)."""
    L, N = V.shape
    nt = L - (hist - 1)

    def lag(A, k):                      # (nt, N): value k steps before each scored step
        return A[hist - 1 - k:L - k]

    def nbr(A, idx):                    # columns of the neighbour, NaN where none
        B = A[:, np.maximum(idx, 0)]
        B[:, idx < 0] = np.nan
        return B

    cols = []
    add = cols.append
    v = [lag(V, k) for k in LAGS_V]
    o = [lag(O, k) for k in LAGS_V]
    q = [lag(Q, k) for k in LAGS_V]
    for a in v:
        add(a)
    for a in o:
        add(a)
    for a in q[:6]:
        add(a)
    with np.errstate(invalid="ignore", divide="ignore"), __import__("warnings").catch_warnings():
        __import__("warnings").simplefilter("ignore")
        q_prev = np.nanmean(np.stack(q[6:]), 0)
        v_prev = np.nanmean(np.stack(v[6:]), 0)
        o_prev = np.nanmean(np.stack(o[6:]), 0)
        vs = np.stack(v)
        add(q_prev)
        add(v[0] - v[1]); add(v[0] - v[2]); add(v[0] - v[3]); add(v[0] - v[6])
        add(v[0] - np.nanmax(vs, 0)); add(v[0] - v_prev); add(np.nanstd(vs, 0))
        del vs
        add(o[0] - o[1]); add(o[0] - o[2]); add(o[0] - o[3]); add(o[0] - o_prev)
        add(o[0] / (o_prev + 0.01)); add(q[0] / (q_prev + 1.0))
        Vu, Ou, Qu = nbr(V, nb["up1"]), nbr(O, nb["up1"]), nbr(Q, nb["up1"])
        Vd, Od, Qd = nbr(V, nb["dn1"]), nbr(O, nb["dn1"]), nbr(Q, nb["dn1"])
        for (A, B, C) in ((Vu, Ou, Qu), (Vd, Od, Qd)):
            for k in NB_LAGS:
                add(lag(A, k))
            for k in NB_LAGS:
                add(lag(B, k))
            for k in range(3):
                add(lag(C, k))
        for k in range(3):
            add(lag(Ou, k) - o[k]); add(o[k] - lag(Od, k)); add(lag(Ou, k) - lag(Od, k))
        ou0, od0 = lag(Ou, 0), lag(Od, 0)
        add((ou0 - od0) / (ou0 + 0.01)); add((o[0] - od0) / (o[0] + 0.01)); add((ou0 - o[0]) / (ou0 + 0.01))
        od2 = lag(Od, 2)
        add((od2 - od0) / (od2 + 0.01)); add((o[2] - o[0]) / (o[2] + 0.01))
        vu0, vd0 = lag(Vu, 0), lag(Vd, 0)
        add(vu0 - v[0]); add(v[0] - vd0)
        add((vu0 - v[0]) - (lag(Vu, 3) - v[3])); add((v[0] - vd0) - (v[3] - lag(Vd, 3)))
        add(np.broadcast_to(dist_up.astype(np.float32), (nt, N)))
        add(np.broadcast_to(dist_dn.astype(np.float32), (nt, N)))
        for key in ("up2", "dn2"):
            A, B = nbr(V, nb[key]), nbr(O, nb[key])
            add(lag(A, 0)); add(lag(B, 0)); add(lag(A, 0) - lag(A, 2))
            del A, B
        add(np.broadcast_to(tod.astype(np.float32)[:, None], (nt, N)))
        add(np.broadcast_to(dow.astype(np.float32)[:, None], (nt, N)))
        add(np.broadcast_to((dow >= 5).astype(np.float32)[:, None], (nt, N)))
        if P is not None:
            PV, PO, PQ = P
            for k in PV_LAGS:
                add(v[k] - lag(PV, k))
            for k in PO_LAGS:
                add(o[k] - lag(PO, k))
            add(q[0] / (lag(PQ, 0) + 1.0)); add(q[2] / (lag(PQ, 2) + 1.0))
            add(lag(PV, 0)); add(lag(PO, 0)); add(lag(PQ, 0))
            PVu, PVd, POu, POd = nbr(PV, nb["up1"]), nbr(PV, nb["dn1"]), nbr(PO, nb["up1"]), nbr(PO, nb["dn1"])
            for k in (0, 2):
                add(lag(Vu, k) - lag(PVu, k)); add(lag(Vd, k) - lag(PVd, k))
                add(lag(Ou, k) - lag(POu, k)); add(lag(Od, k) - lag(POd, k))
        if corridor:                    # 7 stations by 90 minutes: appended after everything else
            for k in range(12, 18):
                add(lag(V, k))
            for k in range(12, 18):
                add(lag(O, k))
            far = {"u2": nb["up2"], "d2": nb["dn2"],
                   "u3": np.where(nb["up2"] >= 0, nb["up1"][np.maximum(nb["up2"], 0)], -1),
                   "d3": np.where(nb["dn2"] >= 0, nb["dn1"][np.maximum(nb["dn2"], 0)], -1)}
            v0, o0 = {}, {}
            for w in ("u2", "u3", "d2", "d3"):
                A, B = nbr(V, far[w]), nbr(O, far[w])
                for k in COR_LAGS:
                    add(lag(A, k))
                for k in COR_LAGS:
                    add(lag(B, k))
                add(lag(A, 0) - lag(nbr(P[0], far[w]), 0)); add(lag(B, 0) - lag(nbr(P[1], far[w]), 0))
                v0[w], o0[w] = lag(A, 0), lag(B, 0)
                del A, B
            add(v0["u3"] - v0["u2"]); add(v0["u2"] - vu0); add(vd0 - v0["d2"]); add(v0["d2"] - v0["d3"])
            add(o0["u3"] - o0["u2"]); add(o0["u2"] - ou0); add(od0 - o0["d2"]); add(o0["d2"] - o0["d3"])
    if rows is not None:
        ti, si = rows
        X = np.empty((len(ti), len(cols)), np.float32)
        for j, c in enumerate(cols):
            X[:, j] = c[ti, si]
        return X
    X = np.empty((nt, N, len(cols)), np.float32)
    for j, c in enumerate(cols):
        X[:, :, j] = c
    return X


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


def member(sorted_keys, q):
    if not len(sorted_keys):
        return np.zeros(len(q), bool)
    j = np.minimum(np.searchsorted(sorted_keys, q), len(sorted_keys) - 1)
    return sorted_keys[j] == q


def pick(curve, target):
    """Row of the curve with most detections at a false-alarm rate <= target (None if none)."""
    ok = curve[:, 1] <= target
    if not ok.any():
        return None
    j = np.nonzero(ok)[0]
    return curve[j[np.argmax(curve[j, 3])]]



def chain_k(fwy, direction, pm, valid, K=KNB):
    """k-th measuring sensor up- and downstream on the same route and direction (-1 = none; 3 miles per hop)."""
    n = len(fwy)
    out = {f"{w}{k}": np.full(n, -1, np.int64) for w in ("up", "dn") for k in range(1, K + 1)}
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
            out[f"dn{k}"][idx[ok]] = idx[t[ok]]
            j = prv - (k - 1)
            ok = j >= 0
            t = vi[np.maximum(j, 0)]
            ok &= np.abs(pmv[t] - pmv) <= MAX_GAP_MI * k
            out[f"up{k}"][idx[ok]] = idx[t[ok]]
    for w in ("up", "dn"):
        for k in range(2, K + 1):
            out[f"{w}{k}"][out[f"{w}{k - 1}"] < 0] = -1
    return out


def sensor_table():
    m = pd.read_csv(os.path.join(DATA, "sensor_meta_feature.csv"), sep="\t")
    order = np.load(os.path.join(DATA, "node_order.npy"))
    m["row"] = pd.Series(np.arange(len(order)), index=order).reindex(m.station_id).values
    s = m[(m.Type == "Mainline") & m.Lat.notna() & m.Lng.notna() & m.row.notna()]
    if SMOKE:
        s = s[s.District == SMOKE_DISTRICT]
    s = pd.DataFrame({"id": s.station_id.values, "row": s.row.values.astype(int), "district": s.District.values,
                      "fwy": s.Fwy.values.astype(int), "dir": s.Direction.values, "abs_pm": s["Abs PM"].values,
                      "lat": s.Lat.values, "lon": s.Lng.values})
    return s.sort_values(["fwy", "dir", "abs_pm", "id"]).reset_index(drop=True)


class TL:
    """A timeline of consecutive months: memmaps (T, N) float16 for V O Q (speed, occupancy, flow) and PV PO PQ."""

    def __init__(self, name, months, n):
        self.name, self.months, self.n = name, months, n
        self.epoch = pd.Timestamp(f"2024-{months[0]:02d}-01")
        self.T = sum(MDAYS[m] for m in months) * 288
        self.a = {}

    def mm(self, k, mode="r+"):
        p = os.path.join(WORKD, f"{self.name}_{k}.f16")
        if k not in self.a:
            self.a[k] = np.memmap(p, np.float16, "r+" if os.path.exists(p) else "w+", shape=(self.T, self.n))
        return self.a[k]

    def g(self, date):
        return int((pd.Timestamp(date) - self.epoch) / pd.Timedelta(minutes=5))


def load_months(tl, s):
    rows = s.row.values
    order = np.argsort(rows)
    g0 = 0
    for mo in tl.months:
        T = MDAYS[mo] * 288
        src = np.load(fetch(f"2024_p{mo:02d}.npy"), mmap_mode="r")
        assert src.shape == (16972, T, 3), src.shape
        out = [np.empty((T, tl.n), np.float16) for _ in range(3)]
        for a in range(0, tl.n, 500):
            j = order[a:a + 500]
            blk = np.asarray(src[rows[j]])
            for c in range(3):
                out[c][:, j] = blk[:, :, c].T
        miss = ~(out[2] > 0)
        for c, k in ((2, "V"), (1, "O"), (0, "Q")):
            out[c][miss] = np.nan
            tl.mm(k)[g0:g0 + T] = out[c]
        g0 += T
        del src, out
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
        A = tl.mm(k)
        for a in range(0, tl.T, WEEK):
            blk = np.asarray(A[a:a + WEEK]).copy()
            blk[est[a:a + WEEK]] = np.nan
            A[a:a + WEEK] = blk
    log(tl.name, "estimated steps set to missing:", round(float(est.mean()), 4))


def profile(tl):
    for src, dst in (("V", "PV"), ("O", "PO"), ("Q", "PQ")):
        A, P = tl.mm(src), tl.mm(dst)
        P[:] = np.nan
        for g0 in range(WEEK * PROF_MIN, tl.T, 288):
            st = []
            for k in range(1, PROF_WEEKS + 1):
                a = g0 - k * WEEK
                if a < 0:
                    break
                x = np.asarray(A[max(a - 1, 0):min(a + 289, tl.T)], np.float32)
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


def read_incidents(months, tl):
    """Incident rows of the given months only (the sealed month is read after the freeze)."""
    i = pd.read_csv(os.path.join(DATA, "incidents_y2024.csv"), sep="\t", low_memory=False)
    t = pd.to_datetime(i.dt, format="%m/%d/%Y %H:%M:%S", errors="coerce")
    keep = t.dt.month.isin(months).values
    i, t = i[keep], t[keep]
    d = i.Freeway_direction.str.upper()
    low = i.DESCRIPTION.astype(str).str.lower()
    o = pd.DataFrame({"tmin": ((t - tl.epoch) / pd.Timedelta(minutes=1)).values, "fwy": i.Fwy.fillna(-1).astype(int).values,
                      "dir": d.where(d.isin(["N", "S", "E", "W"])).values, "abs_pm": i["Abs PM"].values,
                      "lat": pd.to_numeric(i.Latitude, errors="coerce").values,
                      "lon": pd.to_numeric(i.Longitude, errors="coerce").values,
                      "col": (low.str.contains("collision", regex=False) | low.str.contains("hit and run", regex=False)).values.astype(int)})
    o = o[np.isfinite(o.tmin) & np.isfinite(o.lat) & np.isfinite(o.lon) & o.lat.between(32, 42.5) & o.lon.between(-125, -114)]
    return o.sort_values("tmin").reset_index(drop=True)


class Ctx:
    pass


def make_ctx(tl, span, inc, s, train=False):
    """Masks and collision events of a span (in memory)."""
    g0, g1 = tl.g(SPAN_DATES[span][0]), tl.g(SPAN_DATES[span][1])
    T, N = g1 - g0, tl.n
    c = Ctx()
    c.g0, c.g1, c.T, c.N = g0, g1, T, N
    tr = inc.tmin.values - g0 * 5.0
    sel = (tr > -ANY_MIN - 10) & (tr < T * 5 + ANY_MIN + 10)
    ic, tr = inc[sel].reset_index(drop=True), tr[sel]
    rep = ~np.isnan(np.asarray(tl.mm("V")[g0:g1]))
    ii, ss, _ = near_pairs(ic, s, D_ANY, False)
    c.busy = np.zeros((T, N), bool)
    paint(c.busy, ss, *win_steps(tr[ii], -ANY_MIN, ANY_MIN))
    col = ic[ic["col"] == 1].reset_index(drop=True)
    tc = col.tmin.values - g0 * 5.0
    ii, ss, _ = near_pairs(col, s, D_NEAR, True)
    c.nearcol = np.zeros((T, N), bool)
    paint(c.nearcol, ss, *win_steps(tc[ii], -STRICT_MIN, STRICT_MIN))
    if train:
        c.pos = np.zeros((T, N), bool)
        paint(c.pos, ss, *win_steps(tc[ii], -5.0, POST))
    ev = col[(tc >= 0) & (tc < T * 5)].reset_index(drop=True)
    te = ev.tmin.values - g0 * 5.0
    ii, ss, dd = near_pairs(ev, s, D_NEAR, True)
    lo, hi = win_steps(te[ii], -PRE, POST)
    lo0, _ = win_steps(te[ii], 0.0, POST)
    cs = np.vstack([np.zeros((1, N), np.int32), np.cumsum(rep, 0, dtype=np.int32)])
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
    c.col = np.ones(len(ev), bool)
    c.rep = rep
    c.rep_day = rep.reshape(T // 288, 288, N).sum((1, 2)) / 288.0
    c.clear_day = (rep & ~c.busy).reshape(T // 288, 288, N).sum((1, 2)) / 288.0
    c.rep_s = rep.sum(0)
    return c


t0 = time.time()
S = sensor_table()
N = len(S)
def is_done(tag):
    return os.path.exists(os.path.join(WORKD, tag + ".done"))


def mark(tag):
    open(os.path.join(WORKD, tag + ".done"), "w").write(time.strftime("%Y-%m-%d %H:%M:%S"))


A = TL("A", A_MONTHS, N)
if not is_done("A_loaded"):
    load_months(A, S)
    clean(A)
    mark("A_loaded")
gt0, gt1 = A.g(SPAN_DATES["train"][0]), A.g(SPAN_DATES["train"][1])
alive = np.isfinite(np.asarray(A.mm("V")[gt0:gt1])).mean(0) >= 0.5
NBR = chain_k(S.fwy.values, S["dir"].values, S.abs_pm.values, alive)
pmv = S.abs_pm.values
DIST_UP = np.where(NBR["up1"] >= 0, np.abs(pmv[np.maximum(NBR["up1"], 0)] - pmv), np.nan)
DIST_DN = np.where(NBR["dn1"] >= 0, np.abs(pmv[np.maximum(NBR["dn1"], 0)] - pmv), np.nan)
COR = np.stack([NBR[f"up{k}"] for k in range(KNB, 0, -1)] + [np.arange(N)] + [NBR[f"dn{k}"] for k in range(1, KNB + 1)], 1)
if not is_done("A_profile"):
    profile(A)
    mark("A_profile")
INC_A = read_incidents(A_MONTHS, A)
CT, CV = make_ctx(A, "train", INC_A, S, train=True), make_ctx(A, "val", INC_A, S)
E = TL("E", E_MONTHS, N)
if not is_done("E_loaded"):
    load_months(E, S)
    clean(E)
    profile(E)
    mark("E_loaded")
e0 = pd.Timestamp(f"2024-{E_MONTHS[0]:02d}-22")
SPAN_DATES["trainE"] = (str(e0.date()), str((e0 + pd.Timedelta(days=3)).date()) if SMOKE else
                        str((E.epoch + pd.Timedelta(minutes=5 * E.T)).date()))
INC_E = read_incidents(E_MONTHS, E)
CE = make_ctx(E, "trainE", INC_E, S, train=True)
log("extra train span", SPAN_DATES["trainE"], "collisions in range", int(CE.inr.sum()), "sensor-days", round(float(CE.rep_day.sum())))
prep = {"sensors": int(N), "measuring_half_of_train": int(alive.sum()),
        "train": {"collisions_in_range": int(CT.inr.sum()), "sensor_days": float(CT.rep_day.sum())},
        "val": {"collisions_logged": int(len(CV.ev)), "collisions_in_range": int(CV.inr.sum()),
                "sensor_days": float(CV.rep_day.sum()), "clear_sensor_days": float(CV.clear_day.sum())}}
log("PREPARED", json.dumps(prep))
print(pd.DataFrame(prep).T.to_string() if False else pd.Series({"mainline sensors": N, "measuring >= half of train": int(alive.sum()),
      "train collisions in range": prep["train"]["collisions_in_range"], "November collisions logged": prep["val"]["collisions_logged"],
      "November collisions in range": prep["val"]["collisions_in_range"],
      "November sensor-days": round(prep["val"]["sensor_days"]), "November clear sensor-days": round(prep["val"]["clear_sensor_days"])}).to_string())

# %%
def clock(tl, g):
    g = np.asarray(g)
    return g % DAY, (tl.epoch.dayofweek + g // DAY) % 7


def cands(Sc, cut):
    """Sorted keys s * T + t and scores of the steps with score >= cut (Sc: (T, N) float16/32, NaN = no score)."""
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


def level_curve(Sc, c, n=40):
    ths = tail_grid(Sc, n, 5e-6, 0.08)
    key, z = cands(Sc, float(ths.min()))
    rows = []
    for th in ths:
        for k in (1, 2):
            r = measure(sparse_onsets(key[z >= th], c.T, k), c)
            rows.append((float(th), float(r["fa_rate"]), float(r["strict_rate"]), share(r["det"], c.inr), k))
    return np.array(rows), (key, z)


def choose_levels(curve):
    out = {}
    for lv, tg in TARGETS.items():
        row = pick(curve, tg)
        if row is not None:
            out[lv] = {"th": float(row[0]), "k": int(row[4]), "val_fa": float(row[1]), "val_strict": float(row[2]),
                       "val_share": float(row[3])}
    return out


def level_table(Sc, c, levels, kz=None):
    key, z = kz if kz is not None else cands(Sc, min(e["th"] for e in levels.values()))
    out, keep = {}, {}
    for lv, e in levels.items():
        r = measure(sparse_onsets(key[z >= e["th"]], c.T, e["k"]), c)
        keep[lv] = r
        out[lv] = {"setting": e, "col": summary(r, c, c.inr), "rates": rates(r, c)}
    return out, keep


class Tiers:
    """Alarm events and the four match definitions for one span."""

    DEFS = {"any": (-30.0, 60.0), "collision": (-30.0, 60.0), "strict": (-30.0, 30.0), "queue10": (-60.0, 60.0)}
    M = 1_000_000.0

    def __init__(self, tl, c, inc, s):
        self.c, self.s, self.T = c, s, c.T
        self.grp = pd.factorize(s.fwy.astype(str) + s["dir"].astype(str))[0]
        self.t_abs0 = c.g0 * 5.0
        self.lim = (float(inc.tmin.min()), float(inc.tmin.max()))
        in_span = (inc.tmin.values >= c.g0 * 5) & (inc.tmin.values < c.g1 * 5)
        self.n_col, self.n_inc = int((in_span & (inc["col"].values == 1)).sum()), int(in_span.sum())
        ii, ss, _ = near_pairs(inc, s, 3000.0, False)
        ok = inc.fwy.values[ii] == s.fwy.values[ss]
        pairs = {"any": (ii[ok], ss[ok])}
        m = inc["col"].values[ii[ok]] == 1
        pairs["collision"] = (ii[ok][m], ss[ok][m])
        colr = np.nonzero(inc["col"].values == 1)[0]
        i2, s2, _ = near_pairs(inc.iloc[colr].reset_index(drop=True), s, 800.0, True)
        pairs["strict"] = (colr[i2], s2)
        qi, qs = [], []                                           # queue10: along the road, by postmile
        sign = np.where(np.isin(s["dir"].values, ["N", "E"]), 1.0, -1.0)
        sg = s.groupby(["fwy", "dir"]).indices
        sub = inc[inc["dir"].notna()]
        for (f, d), pos_ in sub.groupby(["fwy", "dir"]).indices.items():
            if (f, d) not in sg:
                continue
            irows = sub.index.values[pos_]                        # rows of the incident table (fixed in version 2)
            srows = sg[(f, d)]
            spm = s.abs_pm.values[srows]
            o = np.argsort(spm)
            srows, spm = srows[o], spm[o]
            ipm = inc.abs_pm.values[irows]
            sgn = 1.0 if d in ("N", "E") else -1.0
            # sensor position p_s with (p_i - p_s) * sgn in [-1 km, +10 km]
            lo_ = np.where(sgn > 0, ipm - 10 / 1.609344, ipm - 1 / 1.609344)
            hi_ = np.where(sgn > 0, ipm + 1 / 1.609344, ipm + 10 / 1.609344)
            a_, b_ = np.searchsorted(spm, lo_, "left"), np.searchsorted(spm, hi_, "right")
            cnt = np.maximum(b_ - a_, 0)
            qi.append(np.repeat(irows, cnt))
            qs.append(srows[np.concatenate([np.arange(x, y) for x, y in zip(a_, b_)]) if cnt.sum() else np.zeros(0, int)])
        pairs["queue10"] = (np.concatenate(qi) if qi else np.zeros(0, int), np.concatenate(qs) if qs else np.zeros(0, int))
        self.K, self.R = {}, {}
        for d, (pi, ps) in pairs.items():
            self.K[d] = np.sort(ps * self.M + inc.tmin.values[pi] + 1000.0)
            m = in_span[pi]
            self.R[d] = (pi[m], ps[m], inc.tmin.values[pi[m]])
        self.is_col = inc["col"].values == 1
        self.in_span = in_span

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
        lo_, hi_ = self.DEFS[d]
        K = self.K[d]
        a = np.searchsorted(K, es * self.M + ea + shift + lo_ + 1000.0, "left")
        b = np.searchsorted(K, es * self.M + ea + shift + hi_ + 1000.0, "right")
        return b > a

    def chance(self, d, es, ea):
        h = n = 0
        for k in (-3, -2, -1, 1, 2, 3):
            sh = k * WEEK * 5.0
            ok = (ea + sh - 60 >= self.lim[0]) & (ea + sh + 60 <= self.lim[1])
            h += self.matched(d, es[ok], ea[ok], sh).sum()
            n += ok.sum()
        return float(h / n) if n else float("nan")

    def found(self, d, es, ea):
        lo_, hi_ = self.DEFS[d]
        pi, ps, t = self.R[d]
        E = np.sort(es * self.M + ea)
        a = np.searchsorted(E, ps * self.M + t - hi_, "left")
        b = np.searchsorted(E, ps * self.M + t - lo_, "right")
        f = np.zeros(len(self.in_span), bool)
        f[pi[b > a]] = True
        return f

    def delay(self, d, es, ea):
        lo_, hi_ = self.DEFS[d]
        K = self.K[d]
        q = es * self.M + ea + 1000.0
        j = np.searchsorted(K, q)
        out = np.full(len(es), np.nan)
        for jj in (j - 1, j):
            jj = np.clip(jj, 0, max(len(K) - 1, 0))
            if not len(K):
                break
            dlt = q - K[jj]
            ok = (dlt >= -hi_) & (dlt <= -lo_)
            better = ok & (np.isnan(out) | (np.abs(dlt) < np.abs(out)))
            out[better] = dlt[better]
        return out

    def stats(self, keys, full=False):
        es, ea = self.events(keys)
        n = len(es)
        o = {"events": int(n), "events_per_day": n / (self.T / 288.0)}
        pack = {"s": es, "a": ea}
        for d in self.DEFS:
            m = self.matched(d, es, ea)
            pack[d] = m
            o[f"prec_{d}"] = float(m.mean()) if n else float("nan")
            o[f"matched_{d}"] = int(m.sum())
            if full:
                f = self.found(d, es, ea)
                o[f"chance_{d}"] = self.chance(d, es, ea)
                o[f"found_col_{d}"] = float((f & self.is_col & self.in_span).sum() / max(self.n_col, 1))
                o[f"found_inc_{d}"] = float((f & self.in_span).sum() / max(self.n_inc, 1))
                day = ((ea / 5.0 - self.c.g0) // 288).astype(int)
                nd = self.T // 288
                idx = np.random.default_rng(3).integers(0, nd, (NB, nd))
                tot = np.bincount(day, minlength=nd).astype(float)
                k = np.bincount(day, m.astype(float), minlength=nd)
                o[f"ci_{d}"] = ci(k[idx].sum(1) / np.maximum(tot[idx].sum(1), 1))
                dl = self.delay(d, es, ea)
                dl = dl[np.isfinite(dl)]
                if len(dl):
                    o[f"delay_{d}"] = [float(x) for x in np.percentile(dl, [25, 50, 75])]
        return o, pack


def tier_grid(Sc, tiers):
    ths = tail_grid(Sc, 14, 1e-5, 5e-3)
    key, z = cands(Sc, float(ths.min()))
    rows = []
    for th in ths:
        for k in (1, 2, 3):
            o, _ = tiers.stats(sparse_onsets(key[z >= th], tiers.T, k))
            rows.append(dict(th=float(th), k=k, **o))
    return rows


def choose_tiers(rows):
    out = {}
    ok_rows = [r for r in rows if r["events"] >= MIN_EVENTS]
    for d in Tiers.DEFS:
        for tg in P_TARGETS:
            name = f"{d}_{int(100 * tg)}"
            good = [r for r in ok_rows if r[f"prec_{d}"] >= tg]
            if good:
                r = max(good, key=lambda r: r[f"matched_{d}"])
                out[name] = dict(th=r["th"], k=r["k"], reached=True, val_events=r["events"], val_prec=r[f"prec_{d}"])
            elif ok_rows:
                r = max(ok_rows, key=lambda r: r[f"prec_{d}"])
                out[name] = dict(th=r["th"], k=r["k"], reached=False, val_events=r["events"], val_prec=r[f"prec_{d}"])
    return out


def show_levels(title, tabs):
    rows = []
    for name, tab in tabs.items():
        for lv, o in tab.items():
            c_ = o["col"]
            rows.append({"model": name, "level": lv, "found %": round(100 * c_["share"], 1),
                         "interval": f"{100 * c_['ci_day'][0]:.1f}-{100 * c_['ci_day'][1]:.1f}" if "ci_day" in c_ else "",
                         "narrow 0..30 %": round(100 * c_["share0"], 1), "no skill a2 %": round(100 * c_["a2"], 1),
                         "a1 %": round(100 * c_["a1"], 1), "false/sensor/day": round(o["rates"]["fa_rate"], 3),
                         "strict/sensor/day": round(o["rates"]["strict_rate"], 3),
                         "alarms matched %": round(100 * o["rates"]["match_share"], 1),
                         "delay median": c_.get("delay_q", [None, None, None])[1]})
    print("\n" + title)
    print(pd.DataFrame(rows).to_string(index=False))


log("measure functions ready")

# %%
def booster_fit(X, y):
    try:
        import xgboost as xgb
        par = dict(objective="binary:logistic", eta=0.08, max_leaves=63, max_depth=0, grow_policy="lossguide",
                   min_child_weight=20, reg_lambda=1.0, colsample_bytree=0.8, max_bin=256, tree_method="hist",
                   device=DEV, seed=SEED)
        m = xgb.train(par, xgb.DMatrix(X, label=y), 30 if SMOKE else 300)
        m.set_param({"device": DEV})
        return ("xgb", m)
    except ImportError:                                           # local test without xgboost
        import lightgbm as lgb
        par = dict(objective="binary", learning_rate=0.08, num_leaves=63, min_data_in_leaf=200, lambda_l2=1.0,
                   feature_fraction=0.8, verbose=-1, seed=SEED)
        return ("lgb", lgb.train(par, lgb.Dataset(X, label=y), 30 if SMOKE else 300))


def booster_predict(model, X):
    kind, m = model
    if kind == "xgb":
        return m.inplace_predict(X, predict_type="margin")
    return m.predict(X, raw_score=True)


def tl_block(tl, g0, g1, hist):
    a = g0 - (hist - 1)
    out = []
    for k in ("V", "O", "Q", "PV", "PO", "PQ"):
        A_ = tl.mm(k)
        x = np.asarray(A_[max(a, 0):g1], np.float32)
        if a < 0:
            x = np.vstack([np.full((-a, tl.n), np.nan, np.float32), x])
        out.append(x)
    return out


def gb_features(tl, g0, g1, rows):
    V, O, Q, PV, PO, PQ = tl_block(tl, g0, g1, HIST)
    tod, dow = clock(tl, np.arange(g0, g1))
    return features(V, O, Q, (PV, PO, PQ), NBR, DIST_UP, DIST_DN, tod, dow, rows), V


def gb_sample(tl, c, rate=0.011):
    rng = np.random.default_rng(3)
    Xs, ys = [], []
    for a in range(0, c.T, 48):
        b = min(a + 48, c.T)
        p = c.pos[a:b]
        keep = c.rep[a:b] & (p | (~c.busy[a:b] & (rng.random(p.shape) < rate)))
        ti, si = np.nonzero(keep)
        if len(ti):
            X, _ = gb_features(tl, c.g0 + a, c.g0 + b, (ti, si))
            Xs.append(X)
            ys.append(p[ti, si])
    return np.vstack(Xs), np.concatenate(ys).astype(np.float32)


def gb_score(tl, c, model, tag):
    if is_done(f"score_gb_{tag}"):
        return np.load(os.path.join(WORKD, f"score_gb_{tag}.npy"), mmap_mode="r")
    out = np.lib.format.open_memmap(os.path.join(WORKD, f"score_gb_{tag}.npy"), "w+", np.float16, (c.T, tl.n))
    t0 = time.time()
    for a in range(0, c.T, 36):
        b = min(a + 36, c.T)
        z = np.full((b - a, tl.n), np.nan, np.float32)
        ti, si = np.nonzero(c.rep[a:b])
        for i in range(0, len(ti), 100000):
            X, _ = gb_features(tl, c.g0 + a, c.g0 + b, (ti[i:i + 100000], si[i:i + 100000]))
            z[ti[i:i + 100000], si[i:i + 100000]] = booster_predict(model, X)
        out[a:b] = z
        if a % (36 * 80) == 0:
            log("booster scoring", tag, f"step {a} of {c.T}", f"{time.time() - t0:.0f} s")
    out.flush()
    mark(f"score_gb_{tag}")
    return out


def booster_stage():
    pj, pt = os.path.join(OUT, "booster.json"), os.path.join(OUT, "booster.txt")
    for f_ in ("booster.json", "booster.txt"):               # the booster frozen by xt_gpu.py is the bar here too
        if os.path.exists(os.path.join(OUT1, f_)) and not os.path.exists(os.path.join(OUT, f_)):
            import shutil
            shutil.copy(os.path.join(OUT1, f_), os.path.join(OUT, f_))
    if os.path.exists(pj):
        import xgboost as xgb
        m = xgb.Booster()
        m.load_model(pj)
        m.set_param({"device": DEV})
        return ("xgb", m)
    if os.path.exists(pt):
        import lightgbm as lgb
        return ("lgb", lgb.Booster(model_file=pt))
    Xtr, ytr = gb_sample(A, CT, 0.05 if SMOKE else 0.011)
    log("booster rows", len(ytr), "positive", int(ytr.sum()))
    model = booster_fit(Xtr, ytr)
    model[1].save_model(pj if model[0] == "xgb" else pt)
    return model


GBM = booster_stage()
S_GB_V = gb_score(A, CV, GBM, "val")
curve_gb, kz_gb = level_curve(S_GB_V, CV)
LV_GB = choose_levels(curve_gb)
tab_gb_val, _ = level_table(S_GB_V, CV, LV_GB, kz_gb)
show_levels("NOVEMBER, booster bar", {"booster": tab_gb_val})

# %%
import torch.nn as nn

torch.manual_seed(SEED)
AMP = DEV == "cuda"
COR_T = torch.from_numpy(np.where(COR >= 0, COR, N)).to(DEV)                    # missing neighbour -> NaN column
SIDE_S = torch.from_numpy(np.stack([np.nan_to_num(DIST_UP, nan=3.0) / 3.0, np.nan_to_num(DIST_DN, nan=3.0) / 3.0], 1).astype(np.float32)).to(DEV)


def to_gpu(tl, g0, g1):
    """(6, CH - 1 + T, N + 1) float16 on the device: V O Q PV PO PQ for steps g0-(CH-1) .. g1-1; last column NaN."""
    a = g0 - (CH - 1)
    out = torch.full((6, g1 - a, tl.n + 1), float("nan"), dtype=torch.float16, device=DEV)
    for i, k in enumerate(("V", "O", "Q", "PV", "PO", "PQ")):
        x = np.asarray(tl.mm(k)[max(a, 0):g1])
        out[i, max(-a, 0):, :tl.n] = torch.from_numpy(np.ascontiguousarray(x)).to(DEV)
    return out


def channels(x):
    """x: (B, 6, 9, L) raw values -> (B, 8, 9, L) float32 inputs."""
    x = x.float()
    v, o, q, pv, po, pq = x.unbind(1)
    ok = torch.isfinite(v)
    okp = ok & torch.isfinite(pv)
    z = torch.zeros_like(v)
    c = [torch.where(ok, v / 70.0, z), torch.where(ok, (o * 5.0).clamp(max=5.0), z), torch.where(ok, q / 500.0, z),
         torch.where(okp, (v - pv) / 20.0, z), torch.where(okp, ((o - po) * 5.0).clamp(-5, 5), z),
         torch.where(okp, (q / (pq + 1.0) - 1.0).clamp(-3, 3), z), ok.float(), okp.float()]
    return torch.nan_to_num(torch.stack(c, 1))


class Net(nn.Module):
    """Temporal convolution over (station, time); no padding in time, receptive field exactly CH = 24 steps."""

    def __init__(self):
        super().__init__()
        self.c1 = nn.Conv2d(8, 48, 3, padding=(1, 0))
        self.c2 = nn.Conv2d(48, 64, 3, padding=(1, 0), dilation=(1, 2))
        self.c3 = nn.Conv2d(64, 96, 3, padding=(1, 0), dilation=(1, 4))
        self.c3b = nn.Conv2d(96, 96, 3, padding=(1, 0), dilation=(1, 3))
        self.c4 = nn.Conv2d(96, 96, (1, 4))                 # 1 + 2 (1 + 2 + 4 + 3) + 3 = 24 steps
        self.head = nn.Sequential(nn.Linear(96 * NST + 5, 128), nn.GELU(), nn.Linear(128, 1))
        self.act = nn.GELU()
        nn.init.constant_(self.head[2].bias, -3.0)

    def body(self, x):
        for c in (self.c1, self.c2, self.c3, self.c3b, self.c4):
            x = self.act(c(x))
        return x                                          # (B, 96, NST, L - (CH - 1))

    def forward(self, x, side):                           # windows: x (B, 8, NST, CH), side (B, 5)
        return self.head(torch.cat([self.body(x).flatten(1), side], 1)).squeeze(1)

    def seq(self, x, side):                               # x (S, 8, NST, L), side (S, L - CH + 1, 5)
        h = self.body(x).permute(0, 3, 1, 2).flatten(2)
        return self.head(torch.cat([h, side], 2)).squeeze(2)


def side_of(tl, g, s_idx):
    tod, dow = clock(tl, g)
    tt = torch.from_numpy(np.stack([np.sin(2 * np.pi * tod / 288), np.cos(2 * np.pi * tod / 288), (dow >= 5).astype(float)], 1).astype(np.float32)).to(DEV)
    return tt


def gather(D, t, s):
    """Windows for steps t (relative to the span start) and sensors s (tensors) -> (B, 6, 9, 18)."""
    tt = t[:, None, None] + torch.arange(CH, device=DEV)[None, None, :]
    ss = COR_T[s][:, :, None]
    return D[:, tt, ss].permute(1, 0, 2, 3)


def seq_scores(net, D, tl, g0, a, b):
    """Scores (b - a, N) float32 on the device for steps a..b-1 of a span starting at g0; D from to_gpu."""
    SB = 600 if DEV == "cuda" else 25
    tod, dow = clock(tl, np.arange(g0 + a, g0 + b))
    st = torch.from_numpy(np.stack([np.sin(2 * np.pi * tod / 288), np.cos(2 * np.pi * tod / 288), (dow >= 5).astype(float)], 1).astype(np.float32)).to(DEV)
    z = torch.empty((b - a, tl.n), dtype=torch.float32, device=DEV)
    with torch.no_grad():
        for s0 in range(0, tl.n, SB):
            s1 = min(s0 + SB, tl.n)
            x = D[:, a:b + CH - 1][:, :, COR_T[s0:s1]].permute(2, 0, 3, 1)              # (S, 6, NST, L)
            side = torch.cat([st[None].expand(s1 - s0, -1, -1), SIDE_S[s0:s1, None, :].expand(-1, b - a, -1)], 2)
            with torch.autocast(device_type=DEV, dtype=torch.float16, enabled=AMP):
                y = net.seq(channels(x), side)
            z[:, s0:s1] = y.float().T
    return z


def score_span(net, tl, c, tag, cache=False):
    """Scores of every measured step of a span, fully convolutional in time (no window copies)."""
    path = os.path.join(WORKD, f"score_cnn_{tag}.npy")
    if cache and is_done(f"score_cnn_{tag}"):
        return np.load(path, mmap_mode="r")
    if os.path.exists(path) and not cache:
        path = os.path.join(WORKD, f"score_cnn_{tag}_{int(time.time() * 1000)}.npy")
    net.eval()
    D = to_gpu(tl, c.g0, c.g1)
    out = np.lib.format.open_memmap(path, "w+", np.float16, (c.T, tl.n))
    t0 = time.time()
    for a in range(0, c.T, 288):
        b = min(a + 288, c.T)
        z = seq_scores(net, D, tl, c.g0, a, b).cpu().numpy()
        z[~c.rep[a:b]] = np.nan
        out[a:b] = z
    log("network scored", tag, f"{c.T // 288} days in {time.time() - t0:.0f} s")
    del D
    if DEV == "cuda":
        torch.cuda.empty_cache()
    out.flush()
    if cache:
        mark(f"score_cnn_{tag}")
    return out


LM = 24


def make_part(tl, c):
    """A train span on the device: values, bags (near sensors, alarm time -15..+30 min), clear steps."""
    order = np.argsort(c.pe, kind="stable")
    pe, ps, lo, hi = c.pe[order], c.ps[order], c.lo[order], c.hi[order]
    bag_ids = np.unique(pe)
    BT, BS = np.zeros((len(bag_ids), LM), np.int64), np.zeros((len(bag_ids), LM), np.int64)
    BM, BP = np.zeros((len(bag_ids), LM), bool), np.zeros((len(bag_ids), LM), bool)
    starts = np.searchsorted(pe, bag_ids)
    ends = np.r_[starts[1:], len(pe)]
    for i, (a, b) in enumerate(zip(starts, ends)):
        rng_ = [np.arange(max(lo[j], 0), min(hi[j], c.T - 1) + 1) for j in range(a, b)]
        tt = np.concatenate(rng_)
        ss = np.concatenate([np.full(len(r), ps[j]) for r, j in zip(rng_, range(a, b))])
        pl = np.concatenate([r >= lo[j] + 2 for r, j in zip(rng_, range(a, b))])    # alarm time >= log - 5 min
        ok = c.rep[tt, ss]
        tt, ss, pl = tt[ok][:LM], ss[ok][:LM], pl[ok][:LM]
        BT[i, :len(tt)], BS[i, :len(tt)], BM[i, :len(tt)], BP[i, :len(tt)] = tt, ss, True, pl
    good = BM.any(1)
    clear = torch.from_numpy(c.rep & ~c.busy).to(DEV)
    p = {"tl": tl, "c": c, "D": to_gpu(tl, c.g0, c.g1), "clear": clear,
         "cl": torch.nonzero(clear.flatten()).squeeze(1), "hard": None}
    p["BT"], p["BS"], p["BM"], p["BP"] = (torch.from_numpy(x[good]).to(DEV) for x in (BT, BS, BM, BP))
    log("train part", tl.name, "bags", int(good.sum()), "clear steps", int(len(p["cl"])))
    return p


def mine(net, p, gen, frac=0.3):
    """Hard negatives: on a random 30% of the days, the top 1% of clear steps by score minus the very top 0.05%."""
    net.eval()
    c, tl = p["c"], p["tl"]
    nd = c.T // 288
    days = torch.randperm(nd, generator=gen)[:max(1, int(round(nd * frac)))].tolist()
    vals, idxs = [], []
    for d in days:
        a, b = d * 288, (d + 1) * 288
        z = torch.nan_to_num(seq_scores(net, p["D"], tl, c.g0, a, b), nan=-1e4)
        m = p["clear"][a:b]
        zz = z[m]
        ii = torch.nonzero(m.flatten()).squeeze(1) + a * c.N
        if len(zz):
            top = torch.topk(zz, max(int(0.02 * len(zz)), 1))
            vals.append(top.values)
            idxs.append(ii[top.indices])
    v, i = torch.cat(vals), torch.cat(idxs)
    o = torch.argsort(v, descending=True)
    p["hard"] = i[o[int(0.025 * len(v)):max(int(0.5 * len(v)), int(0.025 * len(v)) + 1)]]
    return len(p["hard"])


def run_round(net, parts, steps, lr, hard_share, n_bags, n_neg, label):
    net.train()
    opt = torch.optim.AdamW(net.parameters(), lr / 10, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, lr, total_steps=steps)
    scaler = torch.amp.GradScaler("cuda", enabled=AMP)
    probs = torch.tensor([float(len(p["BT"])) for p in parts])
    probs = probs / probs.sum()
    sp = torch.nn.functional.softplus
    t0, tot = time.time(), [0.0, 0.0]
    for it in range(steps):
        p = parts[int(torch.multinomial(probs, 1))]
        c, tl = p["c"], p["tl"]
        bi = torch.randint(0, len(p["BT"]), (n_bags,), device=DEV)
        bt, bs, bm, bp = p["BT"][bi], p["BS"][bi], p["BM"][bi], p["BP"][bi]
        nh = int(n_neg * hard_share) if p["hard"] is not None and len(p["hard"]) else 0
        ni = p["cl"][torch.randint(0, len(p["cl"]), (n_neg - nh,), device=DEV)]
        if nh:
            ni = torch.cat([ni, p["hard"][torch.randint(0, len(p["hard"]), (nh,), device=DEV)]])
        t_all = torch.cat([bt.flatten(), ni // c.N])
        s_all = torch.cat([bs.flatten(), ni % c.N])
        tod, dow = clock(tl, c.g0 + t_all.cpu().numpy())
        side = torch.cat([torch.from_numpy(np.stack([np.sin(2 * np.pi * tod / 288), np.cos(2 * np.pi * tod / 288), (dow >= 5).astype(float)], 1).astype(np.float32)).to(DEV), SIDE_S[s_all]], 1)
        with torch.autocast(device_type=DEV, dtype=torch.float16, enabled=AMP):
            z = net(channels(gather(p["D"], t_all, s_all)), side).float()
        zb, zn = z[:n_bags * LM].view(n_bags, LM), z[n_bags * LM:]
        top = torch.topk(zb.masked_fill(~bm, -1e4), 3, dim=1).values                # top-k multiple-instance
        nv = bm.sum(1).clamp(max=3)
        mt = torch.arange(3, device=DEV)[None, :] < nv[:, None]
        l_bag = sp(-(top * mt).sum(1) / nv.clamp(min=1)).mean() + 0.2 * (sp(-zb) * bp).sum() / bp.sum().clamp(min=1)
        l_neg = (torch.sigmoid(zn).pow(2) * sp(zn)).mean() * 4.0                    # focal, gamma 2
        loss = l_bag + l_neg
        opt.zero_grad(set_to_none=True)
        scaler.scale(loss).backward()
        scaler.unscale_(opt)
        torch.nn.utils.clip_grad_norm_(net.parameters(), 1.0)          # keeps the first steps from overshooting
        scaler.step(opt)
        scaler.update()
        sched.step()
        tot[0] += l_bag.item(); tot[1] += l_neg.item()
        if (it + 1) % max(steps // 4, 1) == 0:
            log(f"{label} step {it + 1}/{steps} bag loss {tot[0] / (it + 1):.4f} negative loss {tot[1] / (it + 1):.4f} {time.time() - t0:.0f} s")


S1, S2 = (40, 20) if SMOKE else (3000, 1500)
NBAG, NNEG = (16, 384) if SMOKE else (64, 1536)


def val_weekly(net, tag):
    Sc = score_span(net, A, CV, tag)
    lv_ = choose_levels(level_curve(Sc, CV)[0])
    return lv_.get("week", {}).get("val_share", -1), lv_, Sc


def train_seed(parts, seed):
    torch.manual_seed(seed)
    gen = torch.Generator().manual_seed(seed)
    net = Net().to(DEV)
    best = None
    for rd in range(3):
        if rd == 0:
            run_round(net, parts, S1, 3e-3, 0.0, NBAG, NNEG, f"seed {seed} round 1")
        else:
            log(f"seed {seed}: mined hard negatives", [mine(net, p, gen) for p in parts])
            run_round(net, parts, S2, 1e-3, 0.25, NBAG, NNEG, f"seed {seed} round {rd + 1}")
        w, lv_, Sc = val_weekly(net, f"val_s{seed}_r{rd}")
        log(f"NOVEMBER, network seed {seed} after round {rd + 1}: found at day/week/month level:",
            {k: round(100 * v["val_share"], 1) for k, v in lv_.items()})
        if best is None or w > best["w"]:
            best = {"w": w, "round": rd + 1, "state": {k: v.detach().cpu().clone() for k, v in net.state_dict().items()},
                    "score": np.asarray(Sc, np.float32)}
        else:
            log(f"seed {seed}: round {rd + 1} did not improve November; stop, round {best['round']} kept")
            break
    return best


def network_stage():
    pb, pv = os.path.join(WORKD, "network3_best.json"), os.path.join(WORKD, "score_cnn3_valbest.npy")
    pws = [os.path.join(OUT, f"corridor_net_seed{sd}.pt") for sd in SEEDS]
    nets = [Net().to(DEV) for _ in SEEDS]
    if os.path.exists(pb) and os.path.exists(pv) and all(os.path.exists(x) for x in pws):
        for n_, x in zip(nets, pws):
            n_.load_state_dict(torch.load(x, map_location=DEV))
        return nets, json.load(open(pb))
    pA = make_part(A, CT)
    torch.manual_seed(SEEDS[0])                              # learning curve: the same first round on 2 months alone
    n2 = Net().to(DEV)
    run_round(n2, [pA], S1, 3e-3, 0.0, NBAG, NNEG, "2 months only, round 1")
    w2, lv2, _ = val_weekly(n2, "val_lc2")
    del n2
    parts = [pA, make_part(E, CE)]
    info = {"learning_curve": {"2_months_round1": {k: v["val_share"] for k, v in lv2.items()}}, "seeds": {}}
    acc = None
    for sd, n_, x in zip(SEEDS, nets, pws):
        b = train_seed(parts, sd)
        n_.load_state_dict(b["state"])
        torch.save(b["state"], x)
        info["seeds"][str(sd)] = {"round_kept": b["round"], "val_weekly": b["w"]}
        acc = b["score"] if acc is None else acc + b["score"]
        del b
    np.save(pv, (acc / len(SEEDS)).astype(np.float16))
    json.dump(info, open(pb, "w"), default=float)
    del parts, pA
    if DEV == "cuda":
        torch.cuda.empty_cache()
    return nets, info


NETS, NETINFO = network_stage()
S_CNN_V = np.load(os.path.join(WORKD, "score_cnn3_valbest.npy"), mmap_mode="r")
LV_CNN = choose_levels(level_curve(S_CNN_V, CV)[0])
print("\nLEARNING CURVE and seeds (November, share found; thresholds per model):")
print("  first round on 2 months only (22 Sep-31 Oct):", {k: round(100 * v, 1) for k, v in NETINFO["learning_curve"]["2_months_round1"].items()})
print("  6 months, per seed (round kept, weekly level):", {k: (v["round_kept"], round(100 * v["val_weekly"], 1)) for k, v in NETINFO["seeds"].items()})
print("  6 months, seeds averaged:", {k: round(100 * v["val_share"], 1) for k, v in LV_CNN.items()})
tab_cnn_val, _ = level_table(S_CNN_V, CV, LV_CNN)
show_levels("NOVEMBER, corridor network (seeds averaged)", {"network": tab_cnn_val})

# %%
def zstats(Sc):
    x = np.asarray(Sc[::max(1, Sc.shape[0] // 600)], np.float32).ravel()
    x = x[np.isfinite(x)]
    return float(x.mean()), float(x.std() + 1e-6)


def stack_score(Sg, Sn, zg, zn, w, tag):
    out = np.lib.format.open_memmap(os.path.join(WORKD, f"score_stack_{tag}_{int(100 * w)}.npy"), "w+", np.float16, Sg.shape)
    for a in range(0, Sg.shape[0], 720):
        out[a:a + 720] = (1 - w) * (np.asarray(Sg[a:a + 720], np.float32) - zg[0]) / zg[1] + \
                         w * (np.asarray(Sn[a:a + 720], np.float32) - zn[0]) / zn[1]
    return out


ZG, ZN = zstats(S_GB_V), zstats(S_CNN_V)
bw = None
for w in (0.15, 0.25, 0.35, 0.5):
    Ss = stack_score(S_GB_V, S_CNN_V, ZG, ZN, w, "val")
    lv_ = choose_levels(level_curve(Ss, CV)[0])
    sh = lv_.get("week", {}).get("val_share", -1)
    log(f"NOVEMBER, stack weight {w}: weekly level {100 * sh:.1f}%")
    if bw is None or sh > bw[0]:
        bw = (sh, w, lv_)
W_STACK, LV_ST = bw[1], bw[2]
S_ST_V = stack_score(S_GB_V, S_CNN_V, ZG, ZN, W_STACK, "val")
tab_st_val, _ = level_table(S_ST_V, CV, LV_ST)
show_levels("NOVEMBER, all three (thresholds chosen here)", {"booster": tab_gb_val, "network": tab_cnn_val, "stack": tab_st_val})
VAL_W = {"booster": LV_GB.get("week", {}).get("val_share", -1), "network": LV_CNN.get("week", {}).get("val_share", -1),
         "stack": LV_ST.get("week", {}).get("val_share", -1)}
HEAD = max(VAL_W, key=VAL_W.get)
log("headline model (highest November share at the weekly level):", HEAD, VAL_W)

TV = Tiers(A, CV, INC_A, S)
TIERS, GRIDS = {}, {}
for name, Sc in (("booster", S_GB_V), ("network", S_CNN_V), ("stack", S_ST_V)):
    GRIDS[name] = tier_grid(Sc, TV)
    TIERS[name] = choose_tiers(GRIDS[name])
rows = []
for name in TIERS:
    for tn, e in TIERS[name].items():
        rows.append({"model": name, "tier": tn, "reached": e["reached"], "threshold": round(e["th"], 3), "k": e["k"],
                     "Nov events": e["val_events"], "Nov precision %": round(100 * e["val_prec"], 1)})
print("\nNOVEMBER, precision tiers frozen (not reached = highest precision kept)")
print(pd.DataFrame(rows).to_string(index=False))

FREEZE = {"frozen_at_utc": time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime()), "smoke": SMOKE, "headline": HEAD,
          "levels": {"booster": LV_GB, "network": LV_CNN, "stack": LV_ST}, "stack": {"w_network": W_STACK, "z_booster": ZG, "z_network": ZN},
          "network": NETINFO, "tiers": TIERS, "val_weekly_share": VAL_W, "prep": prep, "sources": SOURCES,
          "sha256": {f: sha256(os.path.join(OUT, f)) for f in os.listdir(OUT) if f.startswith(("booster", "corridor_net"))}}
json.dump(FREEZE, open(os.path.join(OUT, "freeze.json"), "w"), indent=1, default=float)
json.dump({"levels_val": {"booster": tab_gb_val, "network": tab_cnn_val, "stack": tab_st_val}, "tier_grids": GRIDS},
          open(os.path.join(OUT, "validation.json"), "w"), indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else float(o))
log("FROZEN", FREEZE["frozen_at_utc"], "-> out/freeze.json. No incident of the sealed month has been read so far.")

# %%
assert os.path.exists(os.path.join(OUT, "freeze.json"))
for k in list(A.a):
    A.a[k].flush()
B = TL("C", B_MONTHS, N)
if not is_done("C_loaded"):
    load_months(B, S)
    clean(B)
    profile(B)
    mark("C_loaded")
INC_B = read_incidents(B_MONTHS, B)                         # first time any incident of the sealed month is read
CX = make_ctx(B, "test", INC_B, S)
S_GB_X = gb_score(B, CX, GBM, "may")
_acc = None
for sd, n_ in zip(SEEDS, NETS):
    z_ = np.asarray(score_span(n_, B, CX, f"may3_seed{sd}", cache=True), np.float32)
    _acc = z_ if _acc is None else _acc + z_
S_CNN_X = np.lib.format.open_memmap(os.path.join(WORKD, "score_cnn_may3_mean.npy"), "w+", np.float16, _acc.shape)
S_CNN_X[:] = _acc / len(SEEDS)
del _acc, z_
S_ST_X = stack_score(S_GB_X, S_CNN_X, ZG, ZN, W_STACK, "may3")
SCX = {"booster": S_GB_X, "network": S_CNN_X, "stack": S_ST_X}
RES = {"candidate": "network 3 (top-k bags + plain term)", "sealed_month": SPAN_DATES["test"], "opened_at_utc": time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime()),
       "n": {"collisions_logged": int(len(CX.ev)), "collisions_in_range": int(CX.inr.sum()),
             "sensor_days": float(CX.rep_day.sum()), "clear_sensor_days": float(CX.clear_day.sum())},
       "levels": {}, "tiers": {}, "curves": {}}
KEEP = {}
for name, Sc in SCX.items():
    RES["levels"][name], KEEP[name] = level_table(Sc, CX, FREEZE["levels"][name])
for name in ("network", "stack"):
    for lv in TARGETS:
        if lv in KEEP[name] and lv in KEEP["booster"]:
            b = boot_share(CX, CX.inr, [KEEP[name][lv]["det"], KEEP["booster"][lv]["det"]], "day")
            d = share(KEEP[name][lv]["det"], CX.inr) - share(KEEP["booster"][lv]["det"], CX.inr)
            RES["levels"][name][lv]["minus_booster"] = [d] + ci(b[:, 0] / b[:, 2] - b[:, 1] / b[:, 2])
print(f"\nSEALED {SPAN_DATES['test'][0]} .. {SPAN_DATES['test'][1]}: collisions logged {RES['n']['collisions_logged']}, "
      f"in range {RES['n']['collisions_in_range']}, sensor-days {RES['n']['sensor_days']:.0f}")
show_levels("SEALED MONTH, three levels (thresholds from November)", RES["levels"])
print("\nnetwork / stack minus booster, points (interval by day):",
      {n: {lv: [round(100 * x, 1) for x in RES["levels"][n][lv]["minus_booster"]] for lv in RES["levels"][n] if "minus_booster" in RES["levels"][n][lv]} for n in ("network", "stack")})

TX = Tiers(B, CX, INC_B, S)
ev_rows, rows = [], []
for name, Sc in SCX.items():
    tf = FREEZE["tiers"][name]
    if not tf:
        continue
    key, z = cands(Sc, min(e["th"] for e in tf.values()))
    RES["tiers"][name] = {}
    for tn, e in tf.items():
        d = tn.rsplit("_", 1)[0]
        o, pack = TX.stats(sparse_onsets(key[z >= e["th"]], CX.T, e["k"]), full=True)
        RES["tiers"][name][tn] = {"setting": e, "july": o}
        rows.append({"model": name, "tier": tn, "reached Nov": e["reached"], "Nov prec %": round(100 * e["val_prec"], 1),
                     "events": o["events"], "per day": round(o["events_per_day"], 1), "precision %": round(100 * o[f"prec_{d}"], 1),
                     "interval": f"{100 * o[f'ci_{d}'][0]:.0f}-{100 * o[f'ci_{d}'][1]:.0f}", "chance %": round(100 * o[f"chance_{d}"], 1),
                     "collisions found %": round(100 * o[f"found_col_{d}"], 2), "incidents found %": round(100 * o[f"found_inc_{d}"], 2),
                     "delay median": o.get(f"delay_{d}", [None, None, None])[1]})
        if name == FREEZE["headline"]:
            for i in range(len(pack["s"])):
                ev_rows.append({"tier": tn, "station": int(S.id.values[pack["s"][i]]), "route": int(S.fwy.values[pack["s"][i]]),
                                "direction": S["dir"].values[pack["s"][i]], "alarm_minute_of_timeline": float(pack["a"][i]),
                                **{f"matched_{dd}": bool(pack[dd][i]) for dd in Tiers.DEFS}})
    ths = tail_grid(Sc, 16, 1e-5, 2e-2)                    # whole precision-recall curve, plain threshold
    key, z = cands(Sc, float(ths.min()))
    RES["curves"][name] = [dict(th=float(th), **TX.stats(sparse_onsets(key[z >= th], CX.T, 1), full=True)[0]) for th in ths]
print("\nSEALED MONTH, high-precision tiers (settings from November)")
print(pd.DataFrame(rows).to_string(index=False))
pd.DataFrame(ev_rows).to_csv(os.path.join(OUT, "events_headline.csv"), index=False)

# %%
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

fig, ax = plt.subplots(1, 2, figsize=(15, 5.5), dpi=110)
colr = {"booster": "#e67e22", "network": "#2980b9", "stack": "#c0392b"}
for name, Sc in SCX.items():
    ths = tail_grid(Sc, 24, 5e-6, 0.08)
    key, z = cands(Sc, float(ths.min()))
    pts = []
    for th in ths:
        r = measure(sparse_onsets(key[z >= th], CX.T, 1), CX)
        pts.append((r["fa_rate"], share(r["det"], CX.inr), r["a2h"][CX.inr].sum() / max(r["a2n"][CX.inr].sum(), 1)))
    pts = np.array(sorted(pts))
    RES["curves"][name + "_levels"] = pts.tolist()
    ax[0].plot(pts[:, 0], 100 * pts[:, 1], color=colr[name], label=name)
    if name == FREEZE["headline"]:
        ax[0].plot(pts[:, 0], 100 * pts[:, 2], "--", color="#555", label="no skill: same alarms, other weeks")
    for lv, o in RES["levels"][name].items():
        ax[0].plot(o["rates"]["fa_rate"], 100 * o["col"]["share"], "s", color=colr[name], mec="k")
    cv = RES["curves"][name]
    x = [100 * r["found_col_any"] for r in cv]
    ax[1].plot(x, [100 * r["prec_any"] for r in cv], "-", color=colr[name], label=f"{name}: any incident")
    ax[1].plot(x, [100 * r["prec_collision"] for r in cv], "--", color=colr[name], label=f"{name}: collision")
    ax[1].plot(x, [100 * r["prec_queue10"] for r in cv], ":", color=colr[name], label=f"{name}: queue10")
    if name == FREEZE["headline"]:
        ax[1].plot(x, [100 * r["chance_any"] for r in cv], "-", color="#999", lw=1, label="chance: any incident")
for v in TARGETS.values():
    ax[0].axvline(v, color="#ccc", lw=0.8)
ax[0].set_xscale("log"); ax[0].set_xlabel("false alarms per sensor per day (no incident within 3 km and 90 min)")
ax[0].set_ylabel("in-range collisions found, -15..+30 min (%)"); ax[0].set_title(f"Sealed {SPAN_DATES['test'][0][:7]} (squares = frozen thresholds)")
ax[0].grid(alpha=0.3, which="both"); ax[0].legend(fontsize=8)
ax[1].set_xscale("log"); ax[1].set_ylim(0, 100); ax[1].set_xlabel("share of all logged collisions matched by an alarm event (%)")
ax[1].set_ylabel("precision of alarm events (%)"); ax[1].set_title("Precision against recall, plain threshold")
for y in (50, 70, 80, 90):
    ax[1].axhline(y, color="#ddd", lw=0.8)
ax[1].grid(alpha=0.3, which="both"); ax[1].legend(fontsize=7)
fig.tight_layout()
fig.savefig(os.path.join(OUT, "figure.png"))

RES["minutes"] = (time.time() - T00) / 60
json.dump(RES, open(os.path.join(OUT, "results_sealed.json"), "w"), indent=1,
          default=lambda o: o.tolist() if hasattr(o, "tolist") else float(o))
for name, Sc in SCX.items():                               # scores of the sealed month, compact
    np.savez_compressed(os.path.join(OUT, f"scores_{name}_sealed_top.npz"), **dict(zip(("key", "score"), cands(Sc, float(tail_grid(Sc, 2, 1e-3, 2e-2).min())))))
S.to_csv(os.path.join(OUT, "sensors.csv"), index=False)
zp = os.path.join(ROOT, "out.zip")
with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as zf:
    for f in sorted(os.listdir(OUT)):
        zf.write(os.path.join(OUT, f), f)
log("DONE. Files in", OUT, "and", zp, f"({os.path.getsize(zp) / 1e6:.1f} MB)")
try:
    from google.colab import files
    files.download(zp)
except Exception as e:
    print("not in Colab, no browser download:", type(e).__name__)
