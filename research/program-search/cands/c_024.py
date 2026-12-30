"""Parent c_016. Change: looser gate (slower than 0.95 x usual, or 3 mph under the last half hour, or occupancy
over 1.2 x usual and 0.01 above it), every gated negative step used (no sampling), three boosters averaged.
The time saved by the gate is spent on data and on averaging."""
import numpy as np
import skills as sk


def gate(fr, F):
    return fr.cut((F["r"] < 0.95) | (F["v_minus_mean30"] <= -3.0) | ((F["do"] > 0.01) & (F["o"] > 1.2 * F["uo"])))


def fit(view):
    return sk.gb_fit2(view, sk.feats_v1, neg=1.0, gate=gate, seeds=(0, 1, 2))


def score(view, state):
    return sk.gb_score2(view, state, sk.feats_v1, gate=gate)
