"""Parent c_005. Change (inputs of another kind: the station's character, from its own traffic only): over the
14 days before the scored span (in the fit: over the fit days) the share of measuring steps under 0.85 and
under 0.6 of usual speed, mean flow per lane, 95th percentile of occupancy, 85th percentile of speed, share of
steps measuring. No identity, no coordinates, no crash counts: how busy and how often congested the place is."""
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
        self.C = character(view, 0, view.first if view.first > 0 else view.T)

    def __call__(self, fr):
        F = sk.feats_v1(fr)
        for k, x in self.C.items():
            F[k] = np.broadcast_to(x, F["v"].shape)
        F["o_over_st95"] = F["o"] / np.maximum(self.C["st_occ95"], 1e-3)
        F["v_over_st85"] = F["v"] / np.maximum(self.C["st_v85"], 1.0)
        return F


def clean(fr, F, y):
    y[(y == 1) & ~sk.visible_v1(fr, F)] = 2
    return y


def fit(view):
    return sk.gb_fit(view, Feats(view), neg=0.08, label_fn=clean)


def score(view, state):
    return sk.gb_score(view, state, Feats(view))
