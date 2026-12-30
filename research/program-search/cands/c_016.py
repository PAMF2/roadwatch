"""Parent c_005. Change (gate): the booster is fitted and scored only on steps where something is visible
(skills.visible_v1); other steps cannot alarm. Negatives: 30% of the visible negative steps (about the same
number of rows as the parent, but all of them hard). Scoring is several times cheaper."""
import skills as sk


def fit(view):
    return sk.gb_fit2(view, sk.feats_v1, neg=0.30, gate=sk.visible_v1)


def score(view, state):
    return sk.gb_score2(view, state, sk.feats_v1, gate=sk.visible_v1)
