"""Parent c_005. Change (alarm logic): novelty. The booster's score minus half of its own highest value 30 to 90
minutes ago, so that a jump inside a long congestion can start a new alarm and a steady high score cannot."""
import numpy as np
import skills as sk


def clean(fr, F, y):
    y[(y == 1) & ~sk.visible_v1(fr, F)] = 2
    return y


def fit(view):
    return sk.gb_fit(view, sk.feats_v1, neg=0.08, label_fn=clean)


def score(view, state):
    a0 = view.out0 - 18
    s = sk.gb_score(view, state, sk.feats_v1, a0=a0)
    before = sk.past(s, 12, "max", start=6)
    floor = -4.0                                   # a usual quiet score (log-odds); fixed, not read from the view
    out = s - 0.5 * np.maximum(np.where(np.isfinite(before), before, floor) - floor, 0.0)
    return out[18:]
