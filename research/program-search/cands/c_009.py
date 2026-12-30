"""Parent c_005. Change: 20% of the negative steps instead of 8% and two boosters (seeds 0, 1) averaged."""
import skills as sk


def clean(fr, F, y):
    y[(y == 1) & ~sk.visible_v1(fr, F)] = 2
    return y


def fit(view):
    return sk.gb_fit(view, sk.feats_v1, neg=0.20, label_fn=clean, seeds=(0, 1))


def score(view, state):
    return sk.gb_score(view, state, sk.feats_v1)
