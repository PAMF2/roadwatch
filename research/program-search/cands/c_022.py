"""Parent c_005. Change (model kind): logistic regression instead of boosting, on the same inputs and cleaned
labels. Inputs clipped to the 1st-99th percentile of the fit sample, missing values set to the median with a
missing flag, standardised."""
import numpy as np
import skills as sk


def clean(fr, F, y):
    y[(y == 1) & ~sk.visible_v1(fr, F)] = 2
    return y


def prep(X, st):
    miss = ~np.isfinite(X)
    Z = np.clip(np.where(miss, st["med"], X), st["lo"], st["hi"])
    Z = (Z - st["mu"]) / st["sd"]
    return np.hstack([Z, miss[:, st["mcols"]].astype(np.float32)])


def fit(view):
    from sklearn.linear_model import LogisticRegression
    Xs, ys = [], []
    Y = view.labels()
    for a, b in sk.chunks(0, view.T, 576):
        fr = sk.Frame(view, a, b, 30)
        F = sk.feats_v1(fr)
        y = clean(fr, F, Y[a:b][:, view.own].copy())
        pick = sk.sample_fit_rows(y, fr.cut(sk.scorable(fr.meas)), 0.08, 2005 + a)
        Xs.append(sk.matrix(fr, F, pick))
        ys.append(y[pick])
    X, y = np.concatenate(Xs), np.concatenate(ys)
    st = {"med": np.nanmedian(X, 0), "lo": np.nanpercentile(X, 1, 0), "hi": np.nanpercentile(X, 99, 0)}
    Z = np.clip(np.where(np.isfinite(X), X, st["med"]), st["lo"], st["hi"])
    st["mu"], st["sd"] = Z.mean(0), Z.std(0) + 1e-6
    st["mcols"] = np.nonzero((~np.isfinite(X)).mean(0) > 0.01)[0]
    lr = LogisticRegression(C=1.0, max_iter=300)
    lr.fit(prep(X, st), y)
    st["lr"] = lr
    return st


def score(view, state):
    out = np.full((view.n_out, view.n_own), np.nan, np.float32)
    for a, b in sk.chunks(view.out0, view.T, 288):
        fr = sk.Frame(view, a, b, 30)
        ok = fr.cut(sk.scorable(fr.meas))
        if ok.any():
            out[a - view.out0:b - view.out0][ok] = state["lr"].decision_function(prep(sk.matrix(fr, sk.feats_v1(fr), ok), state))
    return out
