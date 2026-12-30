"""Parent c_003 x c_005 (recombination). Change: the baseline's 253 inputs and settings, but the labels cleaned
as in c_005 (a positive step is kept only if the station is slower than 0.9 x usual, or 5 mph under its last
half hour, or occupancy well over usual) and 8% of the negative steps."""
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
        y = Y[a:b][:, view.own].copy()
        v, o = B.a["speed"], B.a["occ"]
        vis = (B.a["r"] < 0.9) | (v - sk.past(v, 6, "mean", start=1) <= -5.0) | ((B.a["do"] > 0.02) & (o > 1.3 * B.u["occ"]))
        y[(y == 1) & ~vis[HIST:][:, view.own]] = 2
        tt, jj = np.nonzero(sk.sample_fit_rows(y, ok, 0.08, 1004 + a))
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
