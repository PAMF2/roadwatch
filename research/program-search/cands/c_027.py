"""Parent c_016. Change (hard negatives, two stages): gate as in c_024 (looser). Stage 1: a booster on 30% of the
gated negatives. Stage 2: every gated negative of the fit days is scored with it; the hardest 15% (highest
scores) and a random 15% of the rest form the negatives of the final booster. Score = mean of both boosters."""
import numpy as np
import skills as sk


def gate(fr, F):
    return fr.cut((F["r"] < 0.95) | (F["v_minus_mean30"] <= -3.0) | ((F["do"] > 0.01) & (F["o"] > 1.2 * F["uo"])))


def fit(view):
    from sklearn.ensemble import HistGradientBoostingClassifier
    Y = view.labels()
    Xs, ys = [], []
    for a, b in sk.chunks(0, view.T, 576):
        fr = sk.Frame(view, a, b, 30)
        F = sk.feats_v1(fr)
        ok = fr.cut(sk.scorable(fr.meas)) & gate(fr, F)
        y = Y[a:b][:, view.own]
        pick = ok & (y != 2)
        Xs.append(sk.matrix(fr, F, pick).astype(np.float16))
        ys.append(y[pick])
    X, y = np.concatenate(Xs).astype(np.float32), np.concatenate(ys)
    del Xs
    rng = np.random.default_rng(27)
    first = (y == 1) | (rng.random(len(y)) < 0.30)
    g1 = HistGradientBoostingClassifier(early_stopping=False, random_state=0, **sk.GB_V1).fit(X[first], y[first])
    z = g1.decision_function(X)
    cut = np.quantile(z[y == 0], 0.85)
    second = (y == 1) | (z >= cut) | (rng.random(len(y)) < 0.15)
    g2 = HistGradientBoostingClassifier(early_stopping=False, random_state=1, **sk.GB_V1).fit(X[second], y[second])
    return {"gbs": [g1, g2], "rows": int(len(y)), "positives": int((y == 1).sum()), "second": int(second.sum())}


def score(view, state):
    return sk.gb_score2(view, state, sk.feats_v1, gate=gate)
