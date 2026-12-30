"""Seed: classic rule R2 = fall of speed over 10 minutes, kept only when the downstream station fell by less
than half as much (base plan, section 5; speeds as in the archive, imputed values included, as the base does)."""
import numpy as np
import skills as sk


def fit(view):
    return {}


def score(view, state):
    fr = sk.Frame(view, view.out0, view.T, 2)
    v = fr.x("speed", raw=True)
    drop = sk.lag(v, 2) - v
    dd = fr.nb(drop, "dn1")
    dd = np.where(np.isnan(dd), 0.0, dd)
    z = np.where(dd < 0.5 * drop, drop, 0.0).astype(np.float32)
    z[np.isnan(drop)] = np.nan
    z[~fr.meas] = np.nan
    return fr.cut(z)
