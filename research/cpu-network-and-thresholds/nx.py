"""Shared code of candidate NEXT (plan.md). Reads the base folder, writes only in this folder."""
import json
import os
import sys
import time

NTHREADS = os.environ.get("NX_THREADS", "4")      # all my processes together use at most 4
for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMBA_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_k] = NTHREADS
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
sys.dont_write_bytecode = True
BASE = "../2026-crash-reports"
ROOT = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(ROOT, "work")
os.makedirs(WORK, exist_ok=True)
# The base's code is still being edited while I work, so I import a copy taken at 2026-12-30 19:40 UTC
# (base_code/, SHA-256 in base_code/SHA256.txt) and point it at the base's data folder. Definitions unchanged.
sys.path.insert(0, os.path.join(ROOT, "base_code"))

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
import torch.nn.functional as F

torch.set_num_threads(int(NTHREADS))

import c26                                                      # noqa: E402  base definitions, unchanged
c26.ROOT, c26.WORK, c26.DAYDIR = BASE, BASE + "/work", BASE + "/work/day"
from c26 import DAY, NT, OBS_MIN, LEAD, TARGETS, SPANS, span_idx, alarm_window   # noqa: E402

BWORK = c26.WORK
# districts of this run: NX_DISTS=4,7,12 (default 4). Names of results get the suffix "@040712" when not district 04.
DISTS = tuple(int(x) for x in os.environ.get("NX_DISTS", "4").split(","))
SUF = "" if DISTS == (4,) else "@" + "".join(f"{d:02d}" for d in DISTS)
TMAX = 44 * DAY                 # 1 Nov .. 14 Dec
NCH = 7
HISTW = 19                      # steps seen by the network (95 min)
NSTAT = 10
NBK = ("up3", "up2", "up1", None, "dn1", "dn2", "dn3")
LEVELS = ("day", "week", "month")


class RowFile:
    """A raw array file [rows, ...] read and written by rows with plain file reads (memory-mapped access is very
    slow on this machine when memory is short). f[a:b] -> array of rows a..b-1; f[a:b, cols] -> the same, columns cut."""

    def __init__(self, path, dtype, row_shape, nrows):
        self.path, self.dtype, self.row_shape, self.nrows = path, np.dtype(dtype), tuple(row_shape), nrows
        self.row_bytes = int(np.prod(self.row_shape)) * self.dtype.itemsize

    def create(self):
        with open(self.path, "wb") as f:
            f.truncate(self.nrows * self.row_bytes)              # zeros

    def __getitem__(self, key):
        rest = ()
        if isinstance(key, tuple):
            key, rest = key[0], key[1:]
        a, b, step = key.indices(self.nrows)
        assert step == 1
        with open(self.path, "rb") as f:
            f.seek(a * self.row_bytes)
            x = np.fromfile(f, dtype=self.dtype, count=(b - a) * int(np.prod(self.row_shape)))
        x = x.reshape((b - a,) + self.row_shape)
        return x[(slice(None),) + rest] if rest else x

    def write_rows(self, a, arr):
        arr = np.ascontiguousarray(arr, dtype=self.dtype)
        assert arr.shape[1:] == self.row_shape
        with open(self.path, "r+b") as f:
            f.seek(a * self.row_bytes)
            arr.tofile(f)


def mm(name, dtype=np.float16, n=10081):
    """Read-only access by rows to a base array [NT, n] (work/<name>.dat)."""
    return RowFile(os.path.join(BWORK, name + ".dat"), dtype, (n,), NT)


def write_text(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def write_json(path, obj):
    write_text(path, json.dumps(obj, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else float(o)))


def read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def stations(tag="04"):
    """Snapshot of the base's station table, one per district set, taken at first use (the neighbours must not
    move under a fitted model or under filled channel files)."""
    p = os.path.join(WORK, f"stations_snapshot_{tag}.csv")
    if not os.path.exists(p):
        write_text(p, open(os.path.join(BWORK, "stations.csv"), encoding="utf-8").read())
    return pd.read_csv(p)


def make_channels(v, o, f, obs, uv, uo, uf):
    """Channels [T, n, NCH] and the scorable flag [T, n] from raw arrays [T, n] (speed mph, occupancy 0-1, flow per
    5 min, % observed, usual speed / occupancy / flow). The archive and the live files go through this code."""
    meas = obs >= OBS_MIN
    c = np.cumsum(meas, axis=0, dtype=np.int32)
    prev12 = np.zeros_like(c)
    prev12[1:] = c[:-1]
    prev12[13:] -= c[:-13]
    scor = meas & (prev12 >= 9)                                  # the base's rule: now and 9 of the 12 steps before
    scor[:12] = False
    ok5 = meas & np.isfinite(v) & np.isfinite(o) & np.isfinite(f)
    ok6 = ok5 & np.isfinite(uv) & (uv > 0) & np.isfinite(uo) & np.isfinite(uf)
    with np.errstate(invalid="ignore", divide="ignore"):
        ch = np.stack([np.clip(v / uv - 1, -1, 1), np.clip((o - uo) * 5, -1.5, 4),
                       np.clip(f / np.maximum(uf, 5) - 1, -1, 2), np.clip(v / 70, 0, 1.3),
                       np.clip(o * 5, 0, 4), ok5.astype(np.float32), ok6.astype(np.float32)], -1)
    ch[..., :3][~ok6] = 0
    ch[..., 3:5][~ok5] = 0
    return ch, scor


class Data:
    """Corridor channels [step, station, channel] for the stations of `dists` and their neighbours."""

    def __init__(self, dists=(4,)):
        self.dists = tuple(dists)
        self.tag = "".join(f"{d:02d}" for d in dists)
        S = self.S = stations(self.tag)
        self.N = N = len(S)
        own = self.own = np.nonzero(S.district.isin(dists).values)[0]
        e = set(own.tolist())
        for k in NBK:
            if k:
                j = S[k].values[own]
                e |= set(j[j >= 0].tolist())
        ext = self.ext = np.array(sorted(e))
        n = self.n = len(ext)
        loc = np.full(N, -1, np.int64)
        loc[ext] = np.arange(n)
        self.loc = loc
        self.own_loc = loc[own]
        nb = np.full((len(own), 7), n, np.int64)                 # n = blank column
        dist = np.ones((len(own), 6), np.float32)
        pm = S.abs_pm.values
        q = 0
        for c, k in enumerate(NBK):
            if k is None:
                nb[:, c] = loc[own]
                continue
            j = S[k].values[own]
            ok = j >= 0
            nb[ok, c] = loc[j[ok]]
            dist[ok, q] = np.minimum(np.abs(pm[j[ok]] - pm[own[ok]]) / 5.0, 1.0)
            q += 1
        self.nb = nb
        self.stat_s = np.concatenate([np.minimum(S.lanes.values[own, None] / 5.0, 2.0).astype(np.float32), dist], 1)
        zp = os.path.join(WORK, f"ch_{self.tag}.dat")
        sp = os.path.join(WORK, f"scorable_{self.tag}.dat")
        dp = self.dp = os.path.join(WORK, f"ch_{self.tag}_days.npy")
        new = not os.path.exists(zp)
        self.Z = RowFile(zp, np.float16, (n + 1, NCH), TMAX)
        self.SC = RowFile(sp, bool, (n + 1,), TMAX)
        if new:
            self.Z.create(); self.SC.create()
        self.done = np.load(dp) if (os.path.exists(dp) and not new) else np.zeros(44, bool)

    def fill(self, day0, day1):
        """Channels for days [day0, day1) not filled yet. Reads only those days (and 13 steps before)."""
        ext, n = self.ext, self.n
        c0, c1 = int(ext[0]), int(ext[-1]) + 1
        rel = ext - c0
        for d in range(day0, day1):
            if self.done[d]:
                continue
            g0, g1 = d * DAY, (d + 1) * DAY
            lo = max(g0 - 13, 0)
            get = lambda name, dt=np.float16: np.asarray(mm(name, dtype=dt, n=self.N)[lo:g1, c0:c1])[:, rel]
            obs = get("obs", np.uint8)
            v, o, f = (get(k).astype(np.float32) for k in ("speed", "occ", "flow"))
            assert np.isfinite(v[g0 - lo:]).any(), f"day {d}: no data in the base arrays"
            uv, uo, uf = (get("u_" + k).astype(np.float32) for k in ("speed", "occ", "flow"))
            ch, scor = make_channels(v, o, f, obs, uv, uo, uf)
            k = g0 - lo
            zrow = np.zeros((DAY, n + 1, NCH), np.float16)
            zrow[:, :n] = ch[k:]
            srow = np.zeros((DAY, n + 1), bool)
            srow[:, :n] = scor[k:]
            self.Z.write_rows(g0, zrow)
            self.SC.write_rows(g0, srow)
            self.done[d] = True
            np.save(self.dp, self.done)

    def static_t(self, g):
        """[len(g), 3]: time of day sin, cos, weekend flag."""
        g = np.asarray(g)
        tod = (g % DAY) * (2 * np.pi / DAY)
        return np.stack([np.sin(tod), np.cos(tod), (((g // DAY) + 6) % 7 >= 5)], -1).astype(np.float32)

    def windows(self, Z, tt, so, z0=0):
        """Windows ending at global steps tt for own-station indices so. Z covers global steps z0.. .
        Returns x [B, C, 7, 19] and static [B, NSTAT, 1] (torch)."""
        off = np.arange(-HISTW + 1, 1)
        x = Z[(tt[:, None] + off[None] - z0)[:, :, None], self.nb[so][:, None, :]]          # [B, 19, 7, C]
        x = torch.from_numpy(np.ascontiguousarray(x, dtype=np.float32)).permute(0, 3, 2, 1).contiguous()
        st = np.concatenate([self.static_t(tt), self.stat_s[so]], 1)
        return x, torch.from_numpy(st)[:, :, None]

    def block(self, g0, g1, so, Zr=None, z0=None):
        """Full sequences for own stations so and global steps g0-18..g1-1: x [S, C, 7, T+18], static [S, NSTAT, T].
        Zr: rows already read (global steps z0..), else they are read from the file."""
        a = g0 - (HISTW - 1)
        pad = max(-a, 0)
        if Zr is None:
            Zr, z0 = self.Z[max(a, 0):g1], max(a, 0)
        x = Zr[max(a, 0) - z0:g1 - z0][:, self.nb[so]].astype(np.float32)                    # [T', S, 7, C]
        if pad:
            x = np.concatenate([np.zeros((pad,) + x.shape[1:], np.float32), x], 0)
        x = torch.from_numpy(x).permute(1, 3, 2, 0).contiguous()
        T = g1 - g0
        st = np.empty((len(so), NSTAT, T), np.float32)
        st[:, :3] = self.static_t(np.arange(g0, g1)).T[None]
        st[:, 3:] = self.stat_s[so][:, :, None]
        return x, torch.from_numpy(st)


class Net(nn.Module):
    """Causal space-time convolutions; one output per step from the 7 stations x 19 last steps."""

    def __init__(self, w=(16, 24, 32, 48)):
        super().__init__()
        self.a = nn.Conv2d(NCH, w[0], (3, 3), padding=(1, 0))
        self.b = nn.Conv2d(w[0], w[1], (3, 3), dilation=(1, 2), padding=(1, 0))
        self.c = nn.Conv2d(w[1], w[2], (3, 3), dilation=(1, 4), padding=(1, 0))
        self.d = nn.Conv2d(w[2], w[3], (7, 3), dilation=(1, 2))
        self.na, self.nb_, self.nc, self.nd = (nn.BatchNorm2d(k) for k in w)
        self.h1 = nn.Conv1d(w[3] + NSTAT, 64, 1)
        self.h2 = nn.Conv1d(64, 1, 1)
        self.fc = nn.Conv1d(w[3], 9, 1)          # forecast of 3 channels at steps +1, +2, +3 (self-supervised task)

    def trunk(self, x):
        x = F.relu(self.na(self.a(x)))
        x = F.relu(self.nb_(self.b(x)))
        x = F.relu(self.nc(self.c(x)))
        return F.relu(self.nd(self.d(x))).squeeze(2)             # [B, w3, T]

    def forward(self, x, st):
        h = self.trunk(x)
        return self.h2(F.relu(self.h1(torch.cat([h, st], 1)))).squeeze(1)       # [B, T]

    def forecast(self, x):
        return self.fc(self.trunk(x))                            # [B, 9, T]


class PatchNet(nn.Module):
    """Patch transformer on the same window: tokens = station x 6-step patch (7 x 3 = 21 tokens; the oldest step
    is dropped). Scores one window at a time (no shared computation between steps)."""

    def __init__(self, d=48, heads=4, layers=2):
        super().__init__()
        self.emb = nn.Linear(NCH * 6, d)
        self.pos = nn.Parameter(torch.zeros(1, 21, d))
        nn.init.normal_(self.pos, std=0.02)
        layer = nn.TransformerEncoderLayer(d, heads, 96, dropout=0.0, batch_first=True, norm_first=True)
        self.enc = nn.TransformerEncoder(layer, layers)
        self.h1 = nn.Linear(2 * d + NSTAT, 64)
        self.h2 = nn.Linear(64, 1)

    def forward(self, x, st):
        B = x.shape[0]
        x = x[:, :, :, 1:].reshape(B, NCH, 7, 3, 6).permute(0, 2, 3, 1, 4).reshape(B, 21, NCH * 6)
        h = self.enc(self.emb(x) + self.pos)
        h = torch.cat([h.mean(1), h[:, 11], st[:, :, 0]], 1)     # token 11 = middle station, newest patch
        return self.h2(F.relu(self.h1(h)))                       # [B, 1]


def score_own(net, D, g0, g1, mode="cls", chunk=96, cols=None, seg=3 * DAY):
    """Network outputs for global steps g0..g1-1 and every own station (or the own-indices in cols).
    mode cls: [T, n_own] float32; mode fc: [T, n_own, 9] forecasts made AT each step for the steps after it.
    Time is cut in segments of 3 days: the rows of a segment are read once, then the stations go in chunks."""
    net.eval()
    so_all = np.arange(len(D.own)) if cols is None else np.asarray(cols)
    T = g1 - g0
    out = np.empty((T, len(so_all)) if mode == "cls" else (T, len(so_all), 9), np.float32)
    with torch.no_grad():
        for s0 in range(g0, g1, seg):
            s1 = min(s0 + seg, g1)
            z0 = max(s0 - (HISTW - 1), 0)
            Zr = D.Z[z0:s1]
            o = slice(s0 - g0, s1 - g0)
            for a in range(0, len(so_all), chunk):
                so = so_all[a:a + chunk]
                x, st = D.block(s0, s1, so, Zr, z0)
                if isinstance(net, PatchNet):
                    xw = x.unfold(3, HISTW, 1).permute(0, 3, 1, 2, 4)            # [S, T, C, 7, 19]
                    r = []
                    for s in range(len(so)):
                        r.append(net(xw[s], st[s].T[:, :, None])[:, 0])
                    out[o, a:a + chunk] = torch.stack(r, 1).numpy()
                elif mode == "cls":
                    out[o, a:a + chunk] = net(x, st).numpy().T
                else:
                    out[o, a:a + chunk] = net.forecast(x).permute(2, 0, 1).numpy()
    return out


def score_span(net, D, g0, g1):
    """score_own for the stations with at least one scorable step in g0..g1-1; NaN for the others."""
    act = np.nonzero(np.asarray(D.SC[g0:g1][:, D.own_loc]).any(0))[0]
    out = np.full((g1 - g0, len(D.own)), np.nan, np.float32)
    out[:, act] = score_own(net, D, g0, g1, cols=act)
    return out


def to_sc(D, vals, g0, g1):
    """[T, n_own] values for steps g0..g1-1 -> [T, N] float32 with NaN where the step is not scorable."""
    Sc = np.full((g1 - g0, D.N), np.nan, np.float32)
    scor = np.asarray(D.SC[g0:g1][:, D.own_loc])
    Sc[:, D.own] = np.where(scor, vals, np.nan)
    return Sc


# ---------------------------------------------------------------- evaluation on validation (base's Ev, unchanged)
_EV = {}


def get_ev(span="val", dists=(4,)):
    """The base's Ev, unchanged (it keeps only the columns of `dists` itself)."""
    from ev26 import Ev
    key = (span, tuple(dists))
    if key not in _EV:
        _EV[key] = Ev(span, list(dists))
    return _EV[key]


VJ = os.path.join(WORK, "val.json")


def evaluate_val(name, Sc, note="", dists=(4,), save_scores=True, ks=(1, 2)):
    """Thresholds on validation by the base's rule; numbers appended to work/val.json; detections per collision
    saved for paired differences."""
    from ev26 import Ev, op_summary
    ev = get_ev("val", dists)
    if save_scores:
        np.save(os.path.join(WORK, f"scv_{name}.npy"), Sc.astype(np.float32))
    cv = ev.curve(Sc, ks=ks)
    cv.to_csv(os.path.join(WORK, f"valcurve_{name}.csv"), index=False, lineterminator="\n")
    ch = Ev.choose(cv)
    entry = {"note": note, "districts": list(dists), "collisions_in_range": ev.nC, "levels": {}}
    dets = {}
    for lv in LEVELS:
        if ch[lv] is None:
            entry["levels"][lv] = None
            dets[lv] = np.zeros(ev.nC, bool)
            continue
        k = ch[lv]["k"]
        r = ev.evaluate(Sc, ch[lv]["th"], k, detail=True)
        o = op_summary(ev, r)
        entry["levels"][lv] = {"th": ch[lv]["th"], "k": k, "share": o["share"], "ci": o["ci"], "fa_rate": o["fa_rate"],
                               "base_weeks": o["base_weeks"], "base_uniform": o["base_uniform"],
                               "median_delay": o["median_delay"], "alarms": o["alarms"]}
        dets[lv] = r["det"]
    np.savez(os.path.join(WORK, f"valdet_{name}.npz"), **dets)
    J = read_json(VJ) if os.path.exists(VJ) else {}
    J[name] = entry
    write_json(VJ, J)
    L = entry["levels"]
    print(time.strftime("%H:%M:%S"), f"VAL {name:14s}", " ".join(
        f"{lv} {100 * L[lv]['share']:.1f}% (fa {L[lv]['fa_rate']:.3f}, k{L[lv]['k']})" if L[lv] else f"{lv} n/a"
        for lv in LEVELS), f"n={ev.nC}", flush=True)
    return entry


def paired(a, b, lv="week", dists=(4,)):
    """Paired difference a - b of validation detections at a level, with the base's bootstrap (wider interval)."""
    ev = get_ev("val", dists)
    da = np.load(os.path.join(WORK, f"valdet_{a}.npz"))[lv].astype(float)
    db = np.load(os.path.join(WORK, f"valdet_{b}.npz"))[lv].astype(float)
    m, _, _, w = ev.boot(da - db)
    return m, w


# ---------------------------------------------------------------- training data (train span only)
def train_data(D):
    """Bags and clear negatives of the train span. Cached in work/traindata_<tag>.npz.
    Instance arrays (sorted by bag): bag, so (own-station index), t (global step), inwin (alarm time in -5..+30),
    onpos (at or after the first strong drop of that station inside -30..+30), bag_has_drop per bag."""
    p = os.path.join(WORK, f"traindata_{D.tag}.npz")
    if os.path.exists(p):
        return dict(np.load(p))
    i0, i1 = span_idx("train")
    # clear = no crash of any road within 3 km and 90 min (the base's buffer; every positive step lies inside it)
    Bf = np.memmap(os.path.join(BWORK, "buffer.dat"), dtype=bool, mode="r", shape=(NT, D.N))
    scor = np.asarray(D.SC[i0:i1][:, D.own_loc])
    clear = ~np.asarray(Bf[i0:i1][:, D.own]) & scor
    clear[:HISTW] = False
    neg_t, neg_s = np.nonzero(clear)
    C = pd.read_csv(os.path.join(BWORK, "crashes.csv"), keep_default_na=False)
    z = np.load(os.path.join(BWORK, "pairs.npz"))
    ci, si = z["ci"], z["si"]
    tc = C.tmin.values[ci].astype(np.float64)
    own_of = np.full(D.N, -1, np.int64)
    own_of[D.own] = np.arange(len(D.own))
    keep = (tc >= i0 * 5) & (tc < i1 * 5) & (own_of[si] >= 0)
    ci, si, tc = ci[keep], si[keep], tc[keep]
    lo30, hi = alarm_window(tc, 30, 30)
    lo5, _ = alarm_window(tc, 5, 30)
    W = lo30[:, None] + np.arange(14)[None]                      # up to 13 steps; one spare
    ok = (W <= hi[:, None]) & (W >= max(i0, HISTW)) & (W < i1)
    so = own_of[si]
    Wc = np.clip(W, 0, i1 - 1)
    ok &= np.asarray(D.SC[:i1])[Wc, D.own_loc[so][:, None]]
    # first strong drop of the pair's station inside the bag
    Zs = np.asarray(D.Z[:i1][:, :, [0, 3, 5, 6]], dtype=np.float32)
    g = lambda lag, c: Zs[np.clip(Wc - lag, 0, i1 - 1), D.own_loc[so][:, None], c]
    v0, v1, v2 = g(0, 1) * 70, g(1, 1) * 70, g(2, 1) * 70
    m0, m1, m2 = g(0, 2) > 0, g(1, 2) > 0, g(2, 2) > 0
    r0, r1 = g(0, 0) + 1, g(1, 0) + 1
    p0, p1 = g(0, 3) > 0, g(1, 3) > 0
    drop = (m0 & m1 & (v1 - v0 >= 8)) | (m0 & m2 & (v2 - v0 >= 8)) | (p0 & p1 & (r0 < 0.8) & (r1 >= 0.8))
    drop &= (W <= hi[:, None]) & (W >= i0)
    has = drop.any(1)
    first = np.where(has, drop.argmax(1), 99)
    onpos = np.arange(14)[None] >= first[:, None]
    inwin = W >= lo5[:, None]
    pi, wi = np.nonzero(ok)
    order = np.lexsort((W[pi, wi], so[pi], ci[pi]))
    pi, wi = pi[order], wi[order]
    cid = ci[pi]
    ub, bag = np.unique(cid, return_inverse=True)
    inw = inwin[pi, wi]
    good = np.bincount(bag, inw, len(ub)) > 0                    # bags with at least one scorable step in the window
    sel = good[bag]
    remap = np.cumsum(good) - 1
    bag_has = np.bincount(bag, has[pi], len(ub)) > 0
    out = {"bag": remap[bag[sel]], "so": so[pi][sel], "t": W[pi, wi][sel], "inwin": inw[sel],
           "onpos": onpos[pi, wi][sel], "bag_has_drop": bag_has[good], "neg_t": (neg_t + i0).astype(np.int32),
           "neg_s": neg_s.astype(np.int32), "bag_crash": ub[good]}
    np.savez(p, **out)
    print("train data: bags", int(good.sum()), "instances", int(sel.sum()), "in window", int(inw[sel].sum()),
          "bags with a strong drop", int(bag_has[good].sum()), "clear negatives", len(neg_t), flush=True)
    return out


# ---------------------------------------------------------------- forecast errors of the self-supervised network
def fc_store(D):
    """float16 [TMAX, n_own, 6]: actual - forecast for (speed dev, occupancy dev, flow dev), made 1 step and
    3 steps earlier. NaN where the actual value is hidden or not computed yet."""
    p = os.path.join(WORK, f"fcerr_{D.tag}.dat")
    new = not os.path.exists(p)
    E = np.memmap(p, dtype=np.float16, mode="w+" if new else "r+", shape=(TMAX, len(D.own), 6))
    if new:
        E[:] = np.nan
    return E


def fc_errors(D, net, day0, day1, E=None):
    E = fc_store(D) if E is None else E
    for d in range(day0, day1):
        g0, g1 = d * DAY, (d + 1) * DAY
        a = max(g0 - 3, 0)
        fc = score_own(net, D, a, g1, mode="fc")                               # [T+3, n_own, 9]
        act = np.asarray(D.Z[g0:g1][:, D.own_loc], dtype=np.float32)           # [T, n_own, C]
        ok = act[..., 6] > 0
        out = np.full((g1 - g0, len(D.own), 6), np.nan, np.float32)
        for q, h in enumerate((1, 3)):
            k = g0 - h - a
            if k < 0:
                continue
            out[..., 3 * q:3 * q + 3] = act[..., :3] - fc[k:k + (g1 - g0), :, 3 * (h - 1):3 * h]
        out[~ok] = np.nan
        E[g0:g1] = out.astype(np.float16)
    E.flush()
    return E
