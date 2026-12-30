"""Fast decision_function for a fitted scikit-learn HistGradientBoostingClassifier (binary, numeric inputs only).
Same trees, same rule (missing value goes to the side the tree learned; value <= threshold goes left); checked
against scikit-learn by check(). Written because scikit-learn's own predict ran at 20,000 rows per second on the
shared machine."""
import numpy as np
from numba import njit, prange


def flatten(gb):
    feats, thr, left, right, val, mleft, leaf, off = [], [], [], [], [], [], [], [0]
    for it in gb._predictors:
        assert len(it) == 1
        nd = it[0].nodes
        assert not nd["is_categorical"].any()
        o = off[-1]
        feats.append(nd["feature_idx"].astype(np.int32)); thr.append(nd["num_threshold"].astype(np.float64))
        left.append(nd["left"].astype(np.int32) + o); right.append(nd["right"].astype(np.int32) + o)
        val.append(nd["value"].astype(np.float64)); mleft.append(nd["missing_go_to_left"].astype(np.bool_))
        leaf.append(nd["is_leaf"].astype(np.bool_))
        off.append(o + len(nd))
    c = np.concatenate
    return (c(feats), c(thr), c(left), c(right), c(val), c(mleft), c(leaf), np.array(off[:-1], np.int32),
            float(np.ravel(gb._baseline_prediction)[0]))


@njit(parallel=True, cache=False)
def _run(X, feats, thr, left, right, val, mleft, leaf, roots, base):
    n = X.shape[0]
    out = np.empty(n, np.float64)
    for i in prange(n):
        s = base
        for r in roots:
            k = r
            while not leaf[k]:
                x = X[i, feats[k]]
                if np.isnan(x):
                    k = left[k] if mleft[k] else right[k]
                elif x <= thr[k]:
                    k = left[k]
                else:
                    k = right[k]
            s += val[k]
        out[i] = s
    return out


class Fast:
    def __init__(self, gb):
        self.t = flatten(gb)

    def decision_function(self, X):
        X = np.ascontiguousarray(X, dtype=np.float32)
        return _run(X, *self.t)


def check(gb, X):
    a = gb.decision_function(X[:20000])
    b = Fast(gb).decision_function(X[:20000])
    return float(np.max(np.abs(a - b)))
