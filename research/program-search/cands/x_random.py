"""Pipeline test, not a detector: random scores (no skill). Used to check the evaluator before the first score."""
import numpy as np


def fit(view):
    return {"seed": 7}


def score(view, state):
    # one random number per (global step, station): the same for any view length, so the leak check must pass
    out = np.empty((view.n_out, view.n_own), np.float32)
    steps = view.step[view.out0:]
    for i, g in enumerate(steps):
        out[i] = np.random.default_rng(state["seed"] * 1000003 + int(g)).random(view.n_own)
    return out
