"""Shared definitions for the XTraffic incident detector (see plan.md). Nothing here reads a score."""
import json
import os

os.environ.setdefault("OMP_NUM_THREADS", "4")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "4")
os.environ.setdefault("MKL_NUM_THREADS", "4")

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, "data")
WORK = os.path.join(ROOT, "work")
os.makedirs(WORK, exist_ok=True)

EPOCH = pd.Timestamp("2024-09-01 00:00")          # local (Pacific) wall clock; step g = 5-minute intervals since
MONTHS = [(9, 30), (10, 31), (11, 30), (12, 31)]  # 2024 files used
T_ALL = sum(d for _, d in MONTHS) * 288
DAY, WEEK = 288, 2016


def g_of(ts):
    return int((pd.Timestamp(ts) - EPOCH) / pd.Timedelta(minutes=5))


SPANS = {                                          # [g0, g1) by stamp = start of the interval
    "train": (g_of("2024-09-22"), g_of("2024-11-01")),
    "val": (g_of("2024-11-01"), g_of("2024-12-01")),
    "test": (g_of("2024-12-01"), g_of("2025-01-01")),
}
HIST = 12                 # steps of history in the features (60 minutes)
QUIET = 6                 # a run ends after 30 minutes without a flag
D_NEAR = 800.0            # metres, collision to sensor (same route and direction)
D_ANY = 3000.0            # metres, any incident, any road, for the false-alarm definition
PRE, POST = 15.0, 30.0    # alarm window around the logged minute: [-15, +30]; narrow window [0, +30]
ANY_MIN = 90.0            # minutes for the false-alarm definition
STRICT_MIN = 30.0
MAX_GAP_MI = 3.0          # a neighbour further than this is treated as absent
PROF_WEEKS, PROF_MIN = 6, 3
TARGETS = {"day": 1.0, "week": 1 / 7.0, "month": 1 / 30.4}
R_EARTH = 6371008.8

COLLISION_WORDS = ("collision", "hit and run")
# second label: incident kinds that usually block or slow traffic (assumed list; the log has no lane field).
# A plain "traffic hazard" (half of the log) counts only when its log stayed open 30 minutes or more.
L2_WORDS = COLLISION_WORDS + ("sig alert", "traffic break", "closure", "car fire", "spinout", "fatality",
                              "jumper", "traffic control")
L2_HAZARD_MIN = 30.0


def is_collision(desc):
    d = desc.str.lower()
    m = np.zeros(len(d), bool)
    for w in COLLISION_WORDS:
        m |= d.str.contains(w, regex=False).fillna(False).values
    return m


def is_l2(desc, duration=None):
    d = desc.str.lower()
    m = np.zeros(len(d), bool)
    for w in L2_WORDS:
        m |= d.str.contains(w, regex=False).fillna(False).values
    if duration is not None:
        m |= d.str.contains("traffic hazard", regex=False).fillna(False).values & (np.asarray(duration, float) >= L2_HAZARD_MIN)
    return m


def write_text(path, s):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(s)


def write_json(path, o):
    write_text(path, json.dumps(o, indent=1, default=float))


def sensors():
    return pd.read_csv(os.path.join(WORK, "sensors.csv"))


def incidents():
    return pd.read_csv(os.path.join(WORK, "incidents.csv"))


def mm(name, mode="r", n=None):
    """Time-major float16 array (T_ALL, N). name in V O Q (speed, occupancy, flow) and PV PO PQ (usual)."""
    if n is None:
        n = len(sensors())
    return np.memmap(os.path.join(WORK, name + ".f16"), dtype=np.float16, mode=mode, shape=(T_ALL, n))


# ---------------------------------------------------------------- geometry
def xyz(lat, lon):
    la, lo = np.radians(np.asarray(lat, float)), np.radians(np.asarray(lon, float))
    return np.c_[np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)] * R_EARTH


def chain(fwy, direction, pm, valid=None):
    """Index of the first/second up- and downstream sensor on the same route and direction (-1 = none).
    Neighbours are taken among the valid sensors only (those that really measure); every sensor gets them.
    Checked in 02_check.py: postmile grows in the N and E directions of travel."""
    n = len(fwy)
    valid = np.ones(n, bool) if valid is None else np.asarray(valid, bool)
    out = {k: np.full(n, -1, np.int64) for k in ("up1", "dn1", "up2", "dn2")}
    df = pd.DataFrame({"f": fwy, "d": direction, "pm": pm, "i": np.arange(n)})
    for (f, d), grp in df.groupby(["f", "d"]):
        grp = grp.sort_values("pm")
        idx = grp.i.values
        pmv = grp.pm.values.astype(float)
        if d in ("S", "W"):
            idx, pmv = idx[::-1], -pmv[::-1]           # ordered in the direction of travel, position growing
        vi = np.nonzero(valid[idx])[0]                 # positions of the valid sensors in this order
        if not len(vi):
            continue
        pos = np.arange(len(idx))
        nxt = np.searchsorted(vi, pos, "right")        # first valid sensor strictly after each position
        prv = np.searchsorted(vi, pos, "left") - 1     # last valid sensor strictly before
        for k in (1, 2):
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
    out["dn2"][out["dn1"] < 0] = -1
    out["up2"][out["up1"] < 0] = -1
    return out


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


# ---------------------------------------------------------------- features
LAGS_V = list(range(12))
NB_LAGS = list(range(6))
PV_LAGS = (0, 1, 2, 3, 5, 8, 11)
PO_LAGS = (0, 1, 2, 5)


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


COR_HIST = 18             # steps of history for the corridor variant (90 minutes)
COR_LAGS = (0, 1, 2, 3, 5)


def corridor_names():
    n = [f"v{k}" for k in range(12, 18)] + [f"o{k}" for k in range(12, 18)]
    for w in ("u2", "u3", "d2", "d3"):
        n += [f"v{w}_{k}" for k in COR_LAGS] + [f"o{w}_{k}" for k in COR_LAGS] + [f"v{w}_dev", f"o{w}_dev"]
    n += ["v_u3_u2", "v_u2_u1", "v_d1_d2", "v_d2_d3", "o_u3_u2", "o_u2_u1", "o_d1_d2", "o_d2_d3"]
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


def block(g0, g1, arrs, hist=HIST):
    """float32 copies of the memmaps for scored steps g0..g1-1 with hist-1 steps of history before."""
    a = g0 - (hist - 1)
    out = []
    for A in arrs:
        if a >= 0:
            out.append(np.asarray(A[a:g1], np.float32))
        else:
            pad = np.full((-a, A.shape[1]), np.nan, np.float32)
            out.append(np.vstack([pad, np.asarray(A[0:g1], np.float32)]))
    return out


def clock(g):
    g = np.asarray(g)
    tod = g % DAY
    dow = (EPOCH.dayofweek + g // DAY) % 7
    return tod, dow


# ---------------------------------------------------------------- alarms
def onsets(f):
    """f: bool (T, N) flagged steps. Alarm = flagged step with no flag in the 30 minutes before."""
    recent = np.zeros_like(f)
    for k in range(1, QUIET + 1):
        recent[k:] |= f[:-k]
    return f & ~recent


def alarm_keys(f):
    """Sorted keys s * T + t of the alarms."""
    T = f.shape[0]
    a = onsets(f)
    s, t = np.nonzero(a.T)
    return s.astype(np.int64) * T + t


def sun_up(lat, lon, ts):
    """True when the sun is above the horizon (approximate formula; Pacific wall clock in, 2024 offsets)."""
    ts = pd.DatetimeIndex(ts)
    doy = ts.dayofyear.values
    hour = ts.hour.values + ts.minute.values / 60.0
    dst = ((ts >= pd.Timestamp("2024-03-10 02:00")) & (ts < pd.Timestamp("2024-11-03 02:00")))
    utc = hour + np.where(np.asarray(dst), 7, 8)
    gam = 2 * np.pi / 365.0 * (doy - 1 + (utc - 12) / 24.0)
    decl = (0.006918 - 0.399912 * np.cos(gam) + 0.070257 * np.sin(gam) - 0.006758 * np.cos(2 * gam)
            + 0.000907 * np.sin(2 * gam) - 0.002697 * np.cos(3 * gam) + 0.00148 * np.sin(3 * gam))
    eqt = 229.18 * (0.000075 + 0.001868 * np.cos(gam) - 0.032077 * np.sin(gam) - 0.014615 * np.cos(2 * gam)
                    - 0.040849 * np.sin(2 * gam))
    tst = utc * 60 + eqt + 4 * np.asarray(lon, float)
    ha = np.radians(tst / 4.0 - 180.0)
    la = np.radians(np.asarray(lat, float))
    cosz = np.sin(la) * np.sin(decl) + np.cos(la) * np.cos(decl) * np.cos(ha)
    return cosz > 0
