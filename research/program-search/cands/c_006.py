"""Seed, idea C (no labels): per-station calibration. The rule 1 - speed / usual is replaced, station by
station, by how rare the value is among that station's own values of the 14 days before (conformal tail
share, recomputed each day from earlier days only), added to the same rarity among all stations pooled."""
import numpy as np
import skills as sk

DAY = 288


def rank_days(s, step, days=14, pooled=False):
    """-log10 of the tail share of each score among the scores of the `days` whole days before (same station, or
    all stations pooled), plus the distance above the past maximum in units of the past (max - median)."""
    day = step // DAY
    out = np.full(s.shape, np.nan, np.float32)
    rng = np.random.default_rng(0)
    for d in np.unique(day):
        rows = np.nonzero(day == d)[0]
        h = np.nonzero((day >= d - days) & (day < d))[0]
        if len(h) < DAY:
            continue
        if pooled:
            H = s[h]
            H = np.sort(H[np.isfinite(H)])
            if len(H) > 2_000_000:
                H = H[:: len(H) // 2_000_000]
            x = s[rows]
            pos = np.searchsorted(H, x, side="left")
            c = -np.log10((len(H) - pos + 1.0) / (len(H) + 1.0))
            c += np.maximum(x - H[-1], 0.0) / max(H[-1] - H[len(H) // 2], 1e-3)
            out[rows] = np.where(np.isfinite(x), c, np.nan)
            continue
        H = np.sort(s[h], axis=0)                       # NaN go last
        cnt = np.isfinite(H).sum(0)
        for j in np.nonzero(cnt >= 500)[0]:
            hj = H[:cnt[j], j]
            x = s[rows, j]
            pos = np.searchsorted(hj, x, side="left")
            c = -np.log10((cnt[j] - pos + 1.0) / (cnt[j] + 1.0))
            c += np.maximum(x - hj[-1], 0.0) / max(hj[-1] - hj[cnt[j] // 2], 1e-3)
            out[rows, j] = np.where(np.isfinite(x), c, np.nan)
    return out


def fit(view):
    return {}


def score(view, state):
    fr = sk.Frame(view, 0, view.T, 0)
    s = fr.cut(1.0 - fr.x("speed") / fr.x("u_speed"))
    own = rank_days(s, view.step, 14, pooled=False)
    pool = rank_days(s, view.step, 14, pooled=True)
    return np.where(np.isfinite(own), own, pool) + pool
