"""Parent c_005. Change (inputs of another kind: the whole network now): share of the district's measuring
stations under 0.85 and under 0.7 of usual speed at this step, the median speed ratio of the district, and their
change over 30 minutes. On a wet or disturbed day slowdowns are everywhere; the booster can then ask for more."""
import numpy as np
import skills as sk


def feats(fr):
    F = sk.feats_v1(fr)
    r = F["r"]
    ok = np.isfinite(r)
    n = np.maximum(ok.sum(1), 1).astype(np.float32)
    s85 = ((r < 0.85) & ok).sum(1) / n
    s70 = ((r < 0.70) & ok).sum(1) / n
    med = np.nanmedian(np.where(ok, r, np.nan), axis=1).astype(np.float32)
    for k, x in (("net_s85", s85), ("net_s70", s70), ("net_med", med)):
        x = x.astype(np.float32)[:, None]
        F[k] = np.broadcast_to(x, r.shape)
        F[k + "_d6"] = np.broadcast_to(x - sk.lag(x, 6), r.shape)
    F["r_minus_net"] = r - med[:, None]
    return F


def clean(fr, F, y):
    y[(y == 1) & ~sk.visible_v1(fr, F)] = 2
    return y


def fit(view):
    return sk.gb_fit(view, feats, neg=0.08, label_fn=clean)


def score(view, state):
    return sk.gb_score(view, state, feats)
