"""Parent c_017. Change (model settings, larger trees and more data): 63 leaves, at least 50 steps per leaf,
300 rounds at learning rate 0.06, 16% of the negative steps."""
import skills as sk

P = dict(learning_rate=0.06, max_iter=300, max_leaf_nodes=63, min_samples_leaf=50, l2_regularization=1.0)


class Feats:
    def __init__(self, view):
        self.view = view

    def __call__(self, fr):
        F = sk.feats_v1(fr)
        sk.put_own(fr, F, sk.recurrence_v1(self.view, fr.a, fr.b))
        F["r_vs_yesterday"] = F["r"] - F["r_yesterday"]
        return F


def fit(view):
    return sk.gb_fit(view, Feats(view), neg=0.16, label_fn=sk.clean_v1, params=P)


def score(view, state):
    return sk.gb_score(view, state, Feats(view))
