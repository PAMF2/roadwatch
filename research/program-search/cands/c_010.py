"""Parent c_005. Change (label window): positive only from -5 to +15 minutes of the recorded time (steps from
+15 to +30 left out), cleaned as in the parent."""
import skills as sk


def clean(fr, F, y):
    y[(y == 1) & ~sk.visible_v1(fr, F)] = 2
    return y


def fit(view):
    return sk.gb_fit(view, sk.feats_v1, neg=0.08, label_fn=clean, post=15)


def score(view, state):
    return sk.gb_score(view, state, sk.feats_v1)
