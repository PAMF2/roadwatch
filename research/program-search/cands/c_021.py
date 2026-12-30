"""Parent c_005. Change (alarm logic: neighbour confirmation): a quarter of the higher of the two first
neighbours' scores (this or the previous step) is added to the station's own score, counted above a quiet
level of -4; a neighbour with no score adds nothing."""
import numpy as np
import skills as sk

FLOOR = -4.0


def clean(fr, F, y):
    y[(y == 1) & ~sk.visible_v1(fr, F)] = 2
    return y


def fit(view):
    return sk.gb_fit(view, sk.feats_v1, neg=0.08, label_fn=clean)


def score(view, state):
    s = sk.gb_score(view, state, sk.feats_v1, a0=view.out0 - 1)
    full = np.full((s.shape[0], view.n), np.nan, np.float32)
    full[:, view.own] = s
    nb = np.fmax(sk.nbr(full, view.S.up1.values), sk.nbr(full, view.S.dn1.values))
    nb = np.fmax(nb, sk.lag(nb, 1))[:, view.own]
    bonus = np.maximum(np.where(np.isfinite(nb), nb, FLOOR) - FLOOR, 0.0)
    return (s + 0.25 * bonus)[1:]
