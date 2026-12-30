"""Parent c_005. Change: no label cleaning (every step of the base's window is positive, visible or not)."""
import skills as sk


def fit(view):
    return sk.gb_fit(view, sk.feats_v1, neg=0.08)


def score(view, state):
    return sk.gb_score(view, state, sk.feats_v1)
