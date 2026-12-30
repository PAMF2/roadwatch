"""Parent c_017 x c_030 x c_028 (recombination of the three inputs "of another kind"). Change: one booster on
feats_v1 plus the station's recurrence at this clock time (c_017), the station's character over the 14 days
before (c_030: share of time slow, flow per lane, high occupancy, free speed) and the state of the whole
district now (c_028: share of stations slow, median ratio, change over 30 minutes). 12% negatives."""
import numpy as np
import skills as sk


def character(view, a, b):
    fr = sk.Frame(view, a, b, 0)
    v, o, f = fr.x("speed"), fr.x("occ"), fr.x("flow")
    r = v / fr.x("u_speed")
    ok = np.isfinite(r)
    n = np.maximum(ok.sum(0), 1).astype(np.float32)
    lanes = np.maximum(fr.S.lanes.values.astype(np.float32), 1.0)
    C = {"st_s85": ((r < 0.85) & ok).sum(0) / n, "st_s60": ((r < 0.60) & ok).sum(0) / n,
         "st_flow_lane": np.nanmean(f, 0) / lanes, "st_occ95": np.nanpercentile(o, 95, 0),
         "st_v85": np.nanpercentile(v, 85, 0), "st_meas": fr.meas.mean(0)}
    return {k: x.astype(np.float32) for k, x in C.items()}


class Feats:
    def __init__(self, view):
        self.view = view
        self.C = character(view, 0, view.first if view.first > 0 else view.T)

    def __call__(self, fr):
        F = sk.feats_v1(fr)
        sk.put_own(fr, F, sk.recurrence_v1(self.view, fr.a, fr.b))
        F["r_vs_yesterday"] = F["r"] - F["r_yesterday"]
        for k, x in self.C.items():
            F[k] = np.broadcast_to(x, F["v"].shape)
        F["o_over_st95"] = F["o"] / np.maximum(self.C["st_occ95"], 1e-3)
        F["v_over_st85"] = F["v"] / np.maximum(self.C["st_v85"], 1.0)
        r = F["r"]
        ok = np.isfinite(r)
        n = np.maximum(ok.sum(1), 1).astype(np.float32)
        s85 = (((r < 0.85) & ok).sum(1) / n).astype(np.float32)[:, None]
        med = np.nanmedian(np.where(ok, r, np.nan), axis=1).astype(np.float32)[:, None]
        F["net_s85"] = np.broadcast_to(s85, r.shape)
        F["net_s85_d6"] = np.broadcast_to(s85 - sk.lag(s85, 6), r.shape)
        F["net_med"] = np.broadcast_to(med, r.shape)
        F["r_minus_net"] = r - med
        return F


def fit(view):
    return sk.gb_fit(view, Feats(view), neg=0.12, label_fn=sk.clean_v1)


def score(view, state):
    return sk.gb_score(view, state, Feats(view))
