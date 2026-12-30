"""Parent c_005. Change (labels): onset only. For each crash and near station, only the first 3 visible steps of
the window stay positive (the alarm must START in the window; later steps of a long slowdown teach the model to
fire late and everywhere in a queue). The other visible steps of the window are left out."""
import numpy as np
import skills as sk


def onset(fr, F, y):
    vis = sk.visible_v1(fr, F)
    pos = (y == 1) & vis
    # number of positive visible steps among the 7 steps before (a window has at most 8 steps)
    c = np.cumsum(pos, axis=0, dtype=np.int32)
    before = np.zeros_like(c)
    before[1:] = c[:-1]
    before[8:] -= c[:-8]
    y[(y == 1) & ~(pos & (before < 3))] = 2
    return y


def fit(view):
    return sk.gb_fit(view, sk.feats_v1, neg=0.08, label_fn=onset)


def score(view, state):
    return sk.gb_score(view, state, sk.feats_v1)
