"""Seed, idea A (no labels): neighbour signature of a new blockage. A slowdown against the usual speed that is
NEW (was not there 15-40 minutes ago), while the downstream station still runs near its usual speed (so it is
not the tail of a queue from further down), with a small bonus when the upstream station also slows."""
import numpy as np
import skills as sk


def fit(view):
    return {}


def score(view, state):
    fr = sk.Frame(view, view.out0, view.T, 9)
    r = fr.x("speed") / fr.x("u_speed")
    slow = np.clip(1.0 - r, 0.0, 1.0)
    before = sk.past(slow, 6, "min", start=3)            # smallest slowdown 15-40 minutes ago
    new = slow - np.where(np.isfinite(before), before, slow * 0.5)
    r_dn = fr.nb(r, "dn1")
    free_dn = np.clip(np.where(np.isfinite(r_dn), r_dn, 0.85), 0.0, 1.0)
    r_up = fr.nb(r, "up1")
    up_slow = np.clip(1.0 - np.where(np.isfinite(r_up), r_up, 1.0), 0.0, 1.0)
    z = new * free_dn + 0.25 * np.minimum(up_slow, new)
    z[~fr.meas] = np.nan
    return fr.cut(z.astype(np.float32))
