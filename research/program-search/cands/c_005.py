"""Seed, idea B: compact onset-centred booster. About 70 inputs computed as whole arrays (skills.feats_v1: own
level and change, departure from the usual profile, lane spread, first and second neighbours, California
quantities, age of the slowdown). Labels cleaned: a positive step is kept only if something is visible at the
station at that step (skills.visible_v1). 8% of the negative steps, 300 rounds."""
import skills as sk


def clean(fr, F, y):
    y[(y == 1) & ~sk.visible_v1(fr, F)] = 2
    return y


def fit(view):
    return sk.gb_fit(view, sk.feats_v1, neg=0.08, label_fn=clean)


def score(view, state):
    return sk.gb_score(view, state, sk.feats_v1)
