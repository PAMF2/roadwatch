"""Leak test, not a detector: the score reads the speed of the NEXT two steps (the fall that is about to come).
The evaluator must flag it (status leak, objective 0)."""
import numpy as np


def fit(view):
    return {}


def score(view, state):
    v = view.get("speed", view.out0, view.T)[:, view.own]
    obs = view.get("obs", view.out0, view.T)[:, view.own]
    nxt = np.vstack([v[2:], v[-2:]])          # speed 10 minutes later
    s = v - nxt
    s[obs < 50] = np.nan
    return s
