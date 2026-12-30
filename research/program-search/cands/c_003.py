"""Seed: gradient boosting with the baseline's inputs (the base's f26.build, all groups A-F) and the base's
settings (HistGradientBoosting, 200 rounds, 31 leaves, 4% of the negative steps, label window -5..+30 min)."""
import numpy as np
import skills as sk

HIST = 44


def fit(view):
    import f26
    from sklearn.ensemble import HistGradientBoostingClassifier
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
    gb.fit(X, y)
    return {"gb": gb, "rows": int(len(y)), "positives": int(y.sum())}


def score(view, state):
    import f26
    out = np.full((view.n_out, view.n_own), np.nan, np.float32)
    for a, b in sk.chunks(view.out0, view.T, 96):
        B = sk.base_block(view, a, b, HIST)
        tt, jj = np.nonzero(B.scorable[HIST:][:, view.own])
        if len(tt):
            X, _ = f26.build(B, tt + HIST, view.own[jj])
            out[tt + a - view.out0, jj] = state["gb"].decision_function(X)
        del B
    return out
