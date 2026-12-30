"""Parent c_004 x c_006 (recombination, no labels). Change: the neighbour-signature rule of c_004, then ranked
station by station against the station's own 14 days before (skills.rank_days), added to the pooled rank."""
import numpy as np
import skills as sk


def fit(view):
    return {}


def signature(fr):
    r = fr.x("speed") / fr.x("u_speed")
    slow = np.clip(1.0 - r, 0.0, 1.0)
    before = sk.past(slow, 6, "min", start=3)
    new = slow - np.where(np.isfinite(before), before, slow * 0.5)
    r_dn = fr.nb(r, "dn1")
    free_dn = np.clip(np.where(np.isfinite(r_dn), r_dn, 0.85), 0.0, 1.0)
    r_up = fr.nb(r, "up1")
    up_slow = np.clip(1.0 - np.where(np.isfinite(r_up), r_up, 1.0), 0.0, 1.0)
    z = new * free_dn + 0.25 * np.minimum(up_slow, new)
    z[~fr.meas] = np.nan
    return z.astype(np.float32)


def score(view, state):
    parts = []
    for a, b in sk.chunks(0, view.T, 2016):
        fr = sk.Frame(view, a, b, 9)
        parts.append(fr.cut(signature(fr)))
    s = np.concatenate(parts)
    own = sk.rank_days(s, view.step, 14)
    pool = sk.rank_days(s, view.step, 14, pooled=True)
    return (pool + np.where(np.isfinite(own), own, pool))[view.out0:]
