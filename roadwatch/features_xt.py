"""Inputs of the research booster trained on the XTraffic 2024 dataset (manifest `"inputs": "xt127"`).

This is the opt-in research model (`python run.py --model xt203`, see the README); the default model uses
`features.py`. The booster reads 127 numbers per (station, 5-minute step): 60 minutes of the station's speed,
occupancy and flow, 30 minutes of the first station up- and downstream, one value of the second ones, the clock,
and the differences from a usual value. No station identity and no coordinates.

`build`, `chain` and `usual_from_weeks` are line-by-line copies of the research code (`common.features`,
`common.chain` and `01_prepare.profile` of the XTraffic study); `tests/test_xt.py` checks on saved rows of the
2026 feed that `build` returns what `common.features(..., profile=True)` returns. Do not "tidy" the arithmetic
without re-running that test. What differs from the 2024 training data is stated in the README (which values
count as measured, the weeks available for the usual value).
"""
import datetime as dt
import os
import warnings

import numpy as np
import pandas as pd

from .common import DAY, DISTRICTS, OBS_MIN, date_of, log, path

HIST = 12                 # steps of history the inputs read (60 minutes), the scored step included
MAX_GAP_MI = 3.0          # a neighbour further than this (twice this for the second) is treated as absent
PROF_WEEKS, PROF_MIN = 6, 3
LAGS_V = list(range(12))
NB_LAGS = list(range(6))
PV_LAGS = (0, 1, 2, 3, 5, 8, 11)
PO_LAGS = (0, 1, 2, 5)
NEIGHBOURS = ("up1", "dn1", "up2", "dn2")
USUAL_KEYS = ("xt_speed", "xt_occ", "xt_flow")
CHUNK_STEPS = 48          # steps built at once: keeps the memory small on a long backfill


def names():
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
    n += [f"v_dev{k}" for k in PV_LAGS] + [f"o_dev{k}" for k in PO_LAGS] + ["q_rel0", "q_rel2"]
    n += ["uv", "uo", "uq", "vu_dev0", "vd_dev0", "ou_dev0", "od_dev0", "vu_dev2", "vd_dev2", "ou_dev2", "od_dev2"]
    return n


def chain(fwy, direction, pm, valid):
    """Row number of the first and second station up- and downstream on the same route and direction among the
    `valid` stations (-1 = none, or further than 3 miles for the first, 6 for the second). Postmile grows in
    the N and E directions of travel."""
    n = len(fwy)
    valid = np.asarray(valid, bool)
    out = {k: np.full(n, -1, np.int64) for k in ("up1", "dn1", "up2", "dn2")}
    df = pd.DataFrame({"f": fwy, "d": direction, "pm": pm, "i": np.arange(n)})
    for (f, d), grp in df.groupby(["f", "d"]):
        grp = grp.sort_values("pm")
        idx = grp.i.values
        pmv = grp.pm.values.astype(float)
        if d in ("S", "W"):
            idx, pmv = idx[::-1], -pmv[::-1]           # ordered in the direction of travel, position growing
        vi = np.nonzero(valid[idx])[0]                 # positions of the valid stations in this order
        if not len(vi):
            continue
        pos = np.arange(len(idx))
        nxt = np.searchsorted(vi, pos, "right")        # first valid station strictly after each position
        prv = np.searchsorted(vi, pos, "left") - 1     # last valid station strictly before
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


def build(V, O, Q, P, nb, dist_up, dist_dn, tod, dow, rows):
    """Inputs for rows (ti, si) of the LAST nt steps of the given arrays.
    V, O, Q: float32 [HIST - 1 + nt, N] speed mph, occupancy 0-1, flow vehicles per 5 minutes; NaN = missing.
    P: (usual speed, usual occupancy, usual flow), same shape. nb: dict up1 dn1 up2 dn2 -> column or -1.
    dist_up, dist_dn: [N] miles to the first neighbours. tod, dow: [nt] step of the day (0-287) and weekday
    (Monday = 0) of each scored step. Returns float32 [len(ti), 127] in the order of `names()`."""
    L, N = V.shape
    nt = L - (HIST - 1)

    def lag(A, k):                      # (nt, N): value k steps before each scored step
        return A[HIST - 1 - k:L - k]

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
    with np.errstate(invalid="ignore", divide="ignore"), warnings.catch_warnings():
        warnings.simplefilter("ignore")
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
    ti, si = rows
    X = np.empty((len(ti), len(cols)), np.float32)
    for j, c in enumerate(cols):
        X[:, j] = c[ti, si]
    return X


def usual_from_weeks(weeks):
    """Usual value [288, n] of one day from the same weekday of earlier weeks: `weeks` is a list of float32
    arrays [290, n] (the last step of the day before, the day, the first step of the day after; NaN = not
    measured). Median over the weeks where at least 3 have a value, then a 3-step running mean; kept as a
    16-bit float, as in the research files."""
    st = np.sort(np.stack(weeks), 0)                              # (k, 290, n), missing last
    cnt = np.isfinite(st).sum(0)
    lo = np.take_along_axis(st, np.maximum(cnt - 1, 0)[None] // 2, 0)[0]
    hi = np.take_along_axis(st, (cnt // 2)[None].clip(max=st.shape[0] - 1), 0)[0]
    med = 0.5 * (lo + hi)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        med[cnt < PROF_MIN] = np.nan
        sm = np.nanmean(np.stack([med[:-2], med[1:-1], med[2:]]), 0)
    sm[np.isnan(med[1:-1])] = np.nan
    return sm.astype(np.float16).astype(np.float32)


def measured(speed, occ, flow, obs):
    """Float32 copies with NaN where the station is not measuring (% observed under 50, or no speed)."""
    with np.errstate(invalid="ignore"):
        bad = ~((obs >= OBS_MIN) & (speed > 0))
    out = []
    for x in (speed, occ, flow):
        x = np.asarray(x, dtype=np.float32).copy()
        x[bad] = np.nan
        out.append(x)
    return out


def scorable(obs):
    """The default model's rule: measuring now and on at least 9 of the 12 steps before."""
    meas = obs >= OBS_MIN
    c = np.cumsum(meas, axis=0, dtype=np.int32)
    prev12 = np.zeros_like(c)
    prev12[1:] = c[:-1]
    prev12[13:] -= c[:-13]
    ok = meas & (prev12 >= 9)
    ok[:12] = False
    return ok


def neighbours(S):
    """(nb, dist_up, dist_dn) for the station table: the columns x_up1 .. x_dn2 of the bundle."""
    nb = {k: S["x_" + k].values.astype(np.int64) for k in NEIGHBOURS}
    pm = S.abs_pm.values
    dist = [np.where(nb[k] >= 0, np.abs(pm[np.maximum(nb[k], 0)] - pm), np.nan) for k in ("up1", "dn1")]
    return nb, dist[0], dist[1]


def score_block(M, own, rows, usual, g0, hist):
    """Scores for the stations `own`; same contract as `detect.score_block` (arrays start at step g0, the
    first `hist` steps are history only). Returns float32 [steps - hist, len(own)], NaN where not scored."""
    S = M.stations
    nb_all, du_all, dd_all = M.xt_neighbours
    e = set(own.tolist())
    for k in NEIGHBOURS:
        j = nb_all[k][own]
        e |= set(j[j >= 0].tolist())
    ext = np.array(sorted(e))
    loc = np.full(len(S), -1, np.int64)
    loc[ext] = np.arange(len(ext))
    nb = {k: np.where(nb_all[k][ext] >= 0, loc[np.maximum(nb_all[k][ext], 0)], -1) for k in NEIGHBOURS}
    obs = rows("obs")[:, ext]
    V, O, Q = measured(rows("speed")[:, ext], rows("occ")[:, ext], rows("flow")[:, ext], obs)
    P = [np.asarray(usual(k)[:, ext], dtype=np.float32) for k in USUAL_KEYS]
    ok = scorable(obs)[hist:][:, loc[own]]
    T = obs.shape[0] - hist
    z = np.full((T, len(own)), np.nan, np.float32)
    for a in range(0, T, CHUNK_STEPS):
        b = min(a + CHUNK_STEPS, T)
        tt, jj = np.nonzero(ok[a:b])
        if not len(tt):
            continue
        lo, hi = hist + a - (HIST - 1), hist + b
        g = np.arange(g0 + hist + a, g0 + hist + b)
        X = build(V[lo:hi], O[lo:hi], Q[lo:hi], [p[lo:hi] for p in P], nb, du_all[ext], dd_all[ext],
                  g % DAY, ((g // DAY) + 6) % 7, (tt, loc[own][jj]))      # Monday = 0 (step 0 is a Sunday)
        z[a + tt, jj] = M.predict(X)
    return z


def ensure_usual(day, S, archive, download=True):
    """`build_usual` for a day, kept in `data/profile/usual6_YYYYMMDD.npz` once all 6 weeks went into it (a
    file made from fewer weeks is built again next start, when more may be on disk or on the server)."""
    p = path("profile", f"usual6_{date_of(day):%Y%m%d}.npz")
    if os.path.exists(p):
        with np.load(p) as z:
            return {k: z[k] for k in USUAL_KEYS}
    out, used = build_usual(day, S, archive, download)
    if all(len(v) == PROF_WEEKS for v in used.values()):
        np.savez(p + ".tmp.npz", **out)
        os.replace(p + ".tmp.npz", p)
    return out


def build_usual(day, S, archive, download=True):
    """Usual speed, occupancy and flow of the research booster for day number `day`: {xt_speed, xt_occ,
    xt_flow -> float32 [288, stations]} and the archive dates used per district. The same weekday of the 6 weeks
    before, a value where at least 3 of them measured. With `download` off only days already on disk are used."""
    date = date_of(day)
    out = {k: np.full((DAY, len(S)), np.nan, np.float32) for k in USUAL_KEYS}
    used = {}
    one = dt.timedelta(days=1)
    for dist in DISTRICTS:
        cols = np.nonzero(S.district.values == dist)[0]
        refs = [date - dt.timedelta(days=7 * w) for w in range(1, PROF_WEEKS + 1)]
        refs = [r for r in refs if archive.available(dist, r, download)]
        used[str(dist)] = [f"{r:%Y-%m-%d}" for r in refs]
        if len(refs) < PROF_MIN or len(cols) == 0:
            continue
        log(f"usual values (6 weeks) {date}: district {dist} from {', '.join(used[str(dist)])}")
        col_of = pd.Index(S.id.values[cols])

        def part(r, lo, hi, need):
            """speed, occ, flow of rows lo..hi-1 of archive day r as [3, hi-lo, len(cols)], NaN where absent."""
            x = np.full((3, hi - lo, len(cols)), np.nan, np.float32)
            z = archive.get(dist, r, download and need) if (need or archive.local(dist, r)) else None
            if z is None:
                return x
            j = col_of.get_indexer(z["ids"])
            m = j >= 0
            vals = measured(*(z[k][lo:hi][:, m] for k in ("speed", "occ", "flow", "obs")))
            for i, a in enumerate(vals):
                x[i][:, j[m]] = a
            return x

        weeks = [np.concatenate([part(r - one, DAY - 1, DAY, False), part(r, 0, DAY, True),
                                 part(r + one, 0, 1, False)], 1) for r in refs]
        for i, k in enumerate(USUAL_KEYS):
            out[k][:, cols] = usual_from_weeks([w[i] for w in weeks])
    return out, used
