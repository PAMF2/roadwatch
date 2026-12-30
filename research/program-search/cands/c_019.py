"""Parent c_005. Change (weights): each positive step counts 3 times."""
import numpy as np
import skills as sk


def clean(fr, F, y):
    y[(y == 1) & ~sk.visible_v1(fr, F)] = 2
    return y


def weight(fr, F, y, pick):
    return np.where(y[pick] == 1, 3.0, 1.0)


def fit(view):
    return sk.gb_fit(view, sk.feats_v1, neg=0.08, label_fn=clean, weight_fn=weight)


def score(view, state):
    return sk.gb_score(view, state, sk.feats_v1)
