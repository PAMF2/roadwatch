"""Seed: classic rule R1 = 1 - speed / usual speed (base plan, section 5)."""
import skills as sk


def fit(view):
    return {}


def score(view, state):
    fr = sk.Frame(view, view.out0, view.T, 0)
    return fr.cut(1.0 - fr.x("speed") / fr.x("u_speed"))
