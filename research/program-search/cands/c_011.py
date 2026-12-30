"""Parent c_005 x c_006 (recombination). Change: per-station calibration of the booster's score. The score of all
21 days of the view is computed; each value is ranked against the same station's scores of the 14 days before
(skills.rank_days) and half of that rank is added to the score (in units of the score's pooled spread)."""
import numpy as np
import skills as sk


def clean(fr, F, y):
    y[(y == 1) & ~sk.visible_v1(fr, F)] = 2
    return y


def fit(view):
    return sk.gb_fit(view, sk.feats_v1, neg=0.08, label_fn=clean)


def score(view, state):
    s = sk.gb_score(view, state, sk.feats_v1, a0=0, chunk=576)
    own = sk.rank_days(s, view.step, 14)
    pool = sk.rank_days(s, view.step, 14, pooled=True)
    return (pool + 0.5 * np.where(np.isfinite(own), own, pool))[view.out0:]
