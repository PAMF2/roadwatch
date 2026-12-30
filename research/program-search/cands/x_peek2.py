"""Leak test 2, not a detector: a causal rule (1 - speed / usual) but standardised per station with the mean and
spread of the WHOLE view (future included). The evaluator must flag it."""
import numpy as np
import skills as sk


def fit(view):
    return {}


def score(view, state):
    fr = sk.Frame(view, view.out0, view.T, 0)
    s = fr.cut(1.0 - fr.x("speed") / fr.x("u_speed"))
    return (s - np.nanmean(s, 0)) / (np.nanstd(s, 0) + 1e-3)
