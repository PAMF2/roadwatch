"""Parent c_005 x c_003 (recombination: two views averaged). Change: mean of two boosters' log-odds, one on the
compact inputs (feats_v1, cleaned labels, 8% negatives) and one on the baseline's 253 inputs (f26.build, base
settings, 4% negatives)."""
import numpy as np
import skills as sk

HIST = 44


def clean(fr, F, y):
    y[(y == 1) & ~sk.visible_v1(fr, F)] = 2
    return y


def fit(view):
    import f26
    from sklearn.ensemble import HistGradientBoostingClassifier
    st = sk.gb_fit(view, sk.feats_v1, neg=0.08, label_fn=clean)
    Y = view.labels()
    Xs, ys = [], []
    for a, b in sk.chunks(0, view.T, 1008):
        B = sk.base_block(view, a, b, HIST)
        ok = B.scorable[HIST:][:, view.own]
        y = Y[a:b][:, view.own]
        tt, jj = np.nonzero(sk.sample_fit_rows(y, ok, 0.04, 1004 + a))
        X, _ = f26.build(B, tt + HIST, view.own[jj])
        Xs.append(X)
        ys.append(y[tt, jj])
        del B
    X, y = np.concatenate(Xs), np.concatenate(ys)
    del Xs
    gb = HistGradientBoostingClassifier(learning_rate=0.1, max_iter=200, max_leaf_nodes=31, min_samples_leaf=200,
                                        l2_regularization=1.0, early_stopping=False, random_state=0)
    st["base"] = gb.fit(X, y)
    return st


def score(view, state):
    import f26
    s1 = sk.gb_score(view, state, sk.feats_v1)
    s2 = np.full((view.n_out, view.n_own), np.nan, np.float32)
    for a, b in sk.chunks(view.out0, view.T, 96):
        B = sk.base_block(view, a, b, HIST)
        tt, jj = np.nonzero(B.scorable[HIST:][:, view.own])
        if len(tt):
            X, _ = f26.build(B, tt + HIST, view.own[jj])
            s2[tt + a - view.out0, jj] = state["base"].decision_function(X)
        del B
    return 0.5 * (s1 + s2)
