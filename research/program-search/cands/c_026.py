"""Parent c_005 x c_004 (recombination). Change: the label-free neighbour signature of c_004 (new slowdown times
downstream free) is added to the booster's score with weight 4 (the signature runs from 0 to about 1, the
booster's log-odds over about 8 units)."""
import numpy as np
import skills as sk


def clean(fr, F, y):
    y[(y == 1) & ~sk.visible_v1(fr, F)] = 2
    return y


def signature(fr):
    r = fr.x("speed") / fr.x("u_speed")
    slow = np.clip(1.0 - r, 0.0, 1.0)
    before = sk.past(slow, 6, "min", start=3)
    new = slow - np.where(np.isfinite(before), before, slow * 0.5)
    r_dn = fr.nb(r, "dn1")
    free_dn = np.clip(np.where(np.isfinite(r_dn), r_dn, 0.85), 0.0, 1.0)
    r_up = fr.nb(r, "up1")
    up_slow = np.clip(1.0 - np.where(np.isfinite(r_up), r_up, 1.0), 0.0, 1.0)
    return (new * free_dn + 0.25 * np.minimum(up_slow, new)).astype(np.float32)


def fit(view):
    return sk.gb_fit(view, sk.feats_v1, neg=0.08, label_fn=clean)


def score(view, state):
    s = sk.gb_score(view, state, sk.feats_v1)
    fr = sk.Frame(view, view.out0, view.T, 9)
    g = fr.cut(signature(fr))
    return s + 4.0 * np.where(np.isfinite(g), g, 0.0)
