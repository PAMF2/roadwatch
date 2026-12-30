"""Scores of the frozen 2017 models (first version's code and files, copied unchanged into v1/) and of the
classic rules on the 2026 arrays. Results go to float32 memmaps work/sc_<name>.dat [NT, N] (NaN = not scored)."""
import os
import pickle
import sys
import warnings

import numpy as np
import pandas as pd

from c26 import WORK, ROOT, DISTRICTS, NT, DAY, WEEK, NDAYS, OBS_MIN, stations, rd, wr, create

sys.path.insert(0, os.path.join(ROOT, "v1"))
import common as v1c          # noqa: E402  first version, unchanged
import pf as v1pf             # noqa: E402
from fastpred import Fast     # noqa: E402  same trees, faster (checked equal to scikit-learn)

warnings.simplefilter("ignore", RuntimeWarning)
RULES = ("R1", "R2", "CA")
MODELS17 = ("GB17", "PF17")


def score_store(name):
    new = create(f"sc_{name}", np.float32, np.nan)
    dp = os.path.join(WORK, f"sc_{name}_done.npy")
    done = np.load(dp) if (os.path.exists(dp) and not new) else np.zeros((len(DISTRICTS), NDAYS), bool)
    return f"sc_{name}", done, dp


def put_day(name, d, own, z):
    """Write the scores z [288, len(own)] of day d into work/sc_<name>.dat."""
    blk = rd(f"sc_{name}", d * DAY, (d + 1) * DAY, np.float32)
    blk[:, own] = z
    wr(f"sc_{name}", d * DAY, blk, np.float32)


class _Spread:
    def __init__(self, arr):
        self.arr, self.base = arr, 0

    def __getitem__(self, key):
        return self.arr[self.base + key[0], key[1]]


class _St:
    pass


def score_days(names, day0, day1, dists):
    """Score days [day0, day1) of the given districts for the detectors in names, where not done yet."""
    S = stations()
    have = np.load(os.path.join(WORK, "have.npy"))
    prof = np.load(os.path.join(WORK, "profile_done.npy"))
    stores = {n: score_store(n) for n in names}
    mdl = {}
    if "GB17" in names:
        mdl["GB17"] = Fast(pickle.load(open(os.path.join(ROOT, "v1", "work", "model_GB.pkl"), "rb")))
    if "PF17" in names:
        mdl["PF17"] = Fast(pickle.load(open(os.path.join(ROOT, "v1", "work", "model_PFff.pkl"), "rb")))
    g0 = max(((day0 * DAY - 60) // WEEK) * WEEK, 0)             # multiple of a week: clock formulas of v1 hold
    g1 = day1 * DAY
    for dist in dists:
        di = DISTRICTS.index(dist)
        days = [d for d in range(day0, day1) if have[di, d] and prof[di, d]
                and not all(stores[n][1][di, d] for n in names)]
        if not days:
            continue
        own = np.nonzero(S.district.values == dist)[0]
        ext = set(own.tolist())
        for k in ("v1_dn1", "v1_up1", "v1_dn2", "v1_up2", "dn1"):
            ext |= set(S[k].values[own][S[k].values[own] >= 0].tolist())
        ext = np.array(sorted(ext))
        loc = np.full(len(S), -1, np.int64)
        loc[ext] = np.arange(len(ext))
        remap = lambda j: np.where(j >= 0, loc[np.maximum(j, 0)], -1)
        V = rd("speed", g0, g1)[:, ext].astype(np.float32)        # raw speed, imputed values included (as live.py)
        Ob = rd("obs", g0, g1, np.uint8)[:, ext]
        U = rd("u_speed", g0, g1)[:, ext].astype(np.float32)
        st = _St()
        st.V, st.U = V, U
        st.R = V / U
        st.spread = _Spread(rd("u_spread", g0, g1)[:, ext].astype(np.float32))
        st.sensors = pd.DataFrame({"Lanes": S.lanes.values[ext], "Abs_PM": S.abs_pm.values[ext],
                                   **{k: remap(S["v1_" + k].values[ext]) for k in ("dn1", "up1", "dn2", "up2")}})
        nb = {k: st.sensors[k].values for k in ("dn1", "up1", "dn2", "up2")}
        lown = loc[own]
        present = np.isfinite(V)
        run = np.zeros(V.shape, np.int16)
        acc = np.zeros(V.shape[1], np.int16)
        for i in range(V.shape[0]):
            acc = np.where(present[i], np.minimum(acc + 1, 1000), 0)
            run[i] = acc
        if "CA" in names:
            Oc = rd("occ", g0, g1)[:, ext].astype(np.float32)
            Oc[Ob < OBS_MIN] = np.nan
        for d in days:
            a, b = d * DAY - g0, (d + 1) * DAY - g0
            m = (Ob[a:b][:, lown] >= OBS_MIN) & present[a:b][:, lown]
            tt, ss = np.nonzero(m)
            ti, si = tt + a, lown[ss]
            if "GB17" in names and not stores["GB17"][1][di, d]:
                st.spread.base = (a // WEEK) * WEEK
                z = np.full(m.shape, np.nan, np.float32)
                if len(ti):
                    z[tt, ss] = mdl["GB17"].decision_function(v1c.features(st, ti, si, True))
                put_day("GB17", d, own, z)
            if "PF17" in names and not stores["PF17"][1][di, d]:
                H = run[ti, si]
                keep = H >= v1pf.HIST
                z = np.full(m.shape, np.nan, np.float32)
                if keep.any():
                    t2, s2 = ti[keep], si[keep]
                    X = v1pf.pf_features(V, t2, s2, nb, st.sensors.Abs_PM.values, st.sensors.Lanes.values,
                                         (t2 + g0) % DAY, (((t2 + g0) // DAY) + 6) % 7,
                                         np.minimum(H[keep], v1pf.FF_MAX), True)
                    z[tt[keep], ss[keep]] = mdl["PF17"].decision_function(X)
                put_day("PF17", d, own, z)
            if "R1" in names and not stores["R1"][1][di, d]:
                z = np.where(m, 1.0 - st.R[a:b][:, lown], np.nan)
                put_day("R1", d, own, z)
            if "R2" in names and not stores["R2"][1][di, d] and a >= 2:
                drop = V[a - 2:b - 2] - V[a:b]
                dn = nb["dn1"]
                dd = np.where(dn[None, :] >= 0, drop[:, np.maximum(dn, 0)], 0.0)
                dd = np.where(np.isnan(dd), 0.0, dd)
                z = np.where(dd < 0.5 * drop, drop, 0.0)
                z[np.isnan(drop)] = np.nan
                put_day("R2", d, own, np.where(m, z[:, lown], np.nan))
            if "CA" in names and not stores["CA"][1][di, d] and a >= 2:
                dn = remap(S.dn1.values[ext])                    # next good station downstream
                o_up = Oc[a:b]
                o_dn = np.where(dn[None, :] >= 0, Oc[a:b][:, np.maximum(dn, 0)], np.nan)
                o_dn2 = np.where(dn[None, :] >= 0, Oc[a - 2:b - 2][:, np.maximum(dn, 0)], np.nan)
                occdf = o_up - o_dn
                occrdf = occdf / np.maximum(o_up, 1e-4)
                docctd = (o_dn2 - o_dn) / np.maximum(o_dn2, 1e-4)
                z = np.minimum(np.minimum(occdf / 0.08, occrdf / 0.5), docctd / 0.16)
                z = np.where(np.isfinite(z), z, -9.0)            # no downstream station: never fires
                put_day("CA", d, own, np.where(m, z[:, lown], np.nan))
            for n in names:
                if n in ("R2", "CA") and a < 2:
                    continue
                stores[n][1][di, d] = True
            for n, (a_, done, dp) in stores.items():       # progress is kept day by day
                np.save(dp, done)
            print("scored district", dist, "day", d, flush=True)
        print("scored district", dist, "days", len(days), names, flush=True)
    for n, (a_, done, dp) in stores.items():
        np.save(dp, done)


def load_scores(name, span_i0, span_i1, lead, cidx=None):
    """Scores for steps span_i0-lead .. span_i1-1; only the columns cidx if given (read day by day: low memory)."""
    lo = span_i0 - lead
    n = len(stations()) if cidx is None else len(cidx)
    out = np.full((span_i1 - lo, n), np.nan, np.float32)
    for a in range(max(lo, 0), span_i1, DAY):
        b = min(a + DAY, span_i1)
        x = rd(f"sc_{name}", a, b, np.float32)
        out[a - lo:b - lo] = x if cidx is None else x[:, cidx]
    return out
