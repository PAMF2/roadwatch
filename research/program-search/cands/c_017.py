"""Parent c_005. Change (inputs: the station's own recent days): recurrence of a slowdown at this station at this
time of day: share of the last 7 days on which the station was under 0.85 x usual within 10 minutes of the same
clock time, the lowest speed ratio at that time yesterday and a week ago, and the same share for 0.7. A slowdown
that comes back every day at the same place is a bottleneck, not a collision."""
import numpy as np
import skills as sk

CTX = 30
DAYS = 7
BIG = DAYS * 288 + 2


def recurrence(view, a, b):
    """Arrays [b - a, n_own] from the speed ratio of the 7 days before each step (NaN-aware)."""
    fr = sk.Frame(view, a, b, BIG)
    r = fr.x("speed") / fr.x("u_speed")
    T = b - a
    n85 = np.zeros((T, r.shape[1]), np.float32)
    n70 = np.zeros_like(n85)
    cnt = np.zeros_like(n85)
    keep = {}
    for k in range(1, DAYS + 1):
        m = None
        for d in (-2, -1, 0, 1, 2):
            lo = BIG - k * 288 + d
            x = r[lo:lo + T]
            m = x.copy() if m is None else np.fmin(m, x)
        ok = np.isfinite(m)
        n85 += ok & (m < 0.85)
        n70 += ok & (m < 0.70)
        cnt += ok
        if k in (1, 7):
            keep[k] = m
    den = np.where(cnt > 0, cnt, np.nan)
    own = view.own
    return {"rec85": (n85 / den)[:, own], "rec70": (n70 / den)[:, own], "rec_days": cnt[:, own],
            "r_yesterday": keep[1][:, own], "r_lastweek": keep[7][:, own]}


class Feats:
    """feats_v1 plus the recurrence inputs; keeps the own-column arrays apart (they are already cut)."""

    def __init__(self, view):
        self.view = view

    def __call__(self, fr):
        F = sk.feats_v1(fr)
        R = recurrence(self.view, fr.a, fr.b)
        full = F["v"].shape
        for k, x in R.items():
            A = np.full(full, np.nan, np.float32)
            A[fr.ctx:, fr.own] = x
            F[k] = A
        F["r_vs_yesterday"] = F["r"] - F["r_yesterday"]
        return F


def clean(fr, F, y):
    y[(y == 1) & ~sk.visible_v1(fr, F)] = 2
    return y


def fit(view):
    return sk.gb_fit(view, Feats(view), ctx=CTX, neg=0.08, label_fn=clean)


def score(view, state):
    return sk.gb_score(view, state, Feats(view), ctx=CTX)
