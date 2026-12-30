"""Parent c_017. Change (model settings, simpler trees): 15 leaves instead of 31, at least 400 steps per leaf
instead of 100, 400 rounds, stronger shrinkage of leaf values (l2 = 5). Labels are noisy (many positives are
coincidences); a smoother model may rank the strong events more steadily."""
import skills as sk

P = dict(learning_rate=0.08, max_iter=400, max_leaf_nodes=15, min_samples_leaf=400, l2_regularization=5.0)


class Feats:
    def __init__(self, view):
        self.view = view

    def __call__(self, fr):
        F = sk.feats_v1(fr)
        sk.put_own(fr, F, sk.recurrence_v1(self.view, fr.a, fr.b))
        F["r_vs_yesterday"] = F["r"] - F["r_yesterday"]
        return F


def fit(view):
    return sk.gb_fit(view, Feats(view), neg=0.08, label_fn=sk.clean_v1, params=P)


def score(view, state):
    return sk.gb_score(view, state, Feats(view))
