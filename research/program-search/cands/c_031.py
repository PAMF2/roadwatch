"""Parent c_017. Change (averaging): two boosters with the recurrence inputs, each fitted on its own 8% sample
of the negative steps (different sample, different seed); the score is the mean of their log-odds. Candidates
of equal objective disagree on 25-30 collisions per level, so averaging should steady the ranking."""
import skills as sk


class Feats:
    def __init__(self, view):
        self.view = view

    def __call__(self, fr):
        F = sk.feats_v1(fr)
        sk.put_own(fr, F, sk.recurrence_v1(self.view, fr.a, fr.b))
        F["r_vs_yesterday"] = F["r"] - F["r_yesterday"]
        return F


def fit(view):
    f = Feats(view)
    a = sk.gb_fit(view, f, neg=0.08, label_fn=sk.clean_v1, seeds=(0,), seed0=2005)
    b = sk.gb_fit(view, f, neg=0.08, label_fn=sk.clean_v1, seeds=(1,), seed0=3005)
    a["gbs"] += b["gbs"]
    return a


def score(view, state):
    return sk.gb_score(view, state, Feats(view))
