"""T5c: per-station calibration, label-free and causal (plan.md). A score is replaced by -log of its conformal
p-value among the same station's scores of the 14 days before, blended with the same transform on all stations.
  python 45_calib.py <network name>"""
import os
import sys

import numpy as np
import torch

import nx
from nx import Data, Net, WORK, LEAD, DAY, span_idx, score_own, to_sc, evaluate_val

HIST_DAYS, MIN_REF = 14, 1000


def calibrate(S, g0, day0, day1, weights=(0.5, 1.0), seed=0):
    """S: [T, n] scores from global step g0 (NaN = not scored). Returns {w: [days*288, n]} for days day0..day1-1."""
    rng = np.random.default_rng(seed)
    out = {w: np.full(((day1 - day0) * DAY, S.shape[1]), np.nan, np.float32) for w in weights}
    for d in range(day0, day1):
        ref = S[(d - HIST_DAYS) * DAY - g0:d * DAY - g0]
        x = S[d * DAY - g0:(d + 1) * DAY - g0]
        srt = np.sort(ref, axis=0)                               # NaN last
        n = np.isfinite(ref).sum(0)
        pool = ref[np.isfinite(ref)]
        pool = np.sort(rng.choice(pool, min(len(pool), 1_000_000), replace=False))
        cg = len(pool) - np.searchsorted(pool, x, side="left")
        cal_g = -np.log((1.0 + cg) / (len(pool) + 1.0))
        cal_s = np.full(x.shape, np.nan, np.float32)
        for j in np.nonzero(n >= MIN_REF)[0]:
            c = n[j] - np.searchsorted(srt[:n[j], j], x[:, j], side="left")
            cal_s[:, j] = -np.log((1.0 + c) / (n[j] + 1.0))
        for w in weights:
            o = np.where(np.isfinite(cal_s), w * cal_s + (1 - w) * cal_g, cal_g)
            o[~np.isfinite(x)] = np.nan
            out[w][(d - day0) * DAY:(d - day0 + 1) * DAY] = o
    return out


def all_scores(D, name, g0, g1):
    """Scores of a fitted network for steps g0..g1-1 (cached)."""
    p = os.path.join(WORK, f"scall_{name}_{g0}_{g1}.npy")
    if os.path.exists(p):
        return np.load(p)
    net = Net()
    net.load_state_dict(torch.load(os.path.join(WORK, f"net_{name}_{D.tag}.pt")))
    v = score_own(net, D, g0, g1)
    v = np.where(np.asarray(D.SC[g0:g1][:, D.own_loc]), v, np.nan).astype(np.float32)
    np.save(p, v)
    return v


if __name__ == "__main__":
    name = sys.argv[1]
    dists = nx.DISTS
    D = Data(dists)
    v0, v1 = span_idx("val")
    g0 = 6 * DAY
    S = all_scores(D, name, g0, v1)
    cal = calibrate(S, g0, 20, 30)                               # day 20 gives the lead-in steps
    for w, C in cal.items():
        Sc = np.full((LEAD + v1 - v0, D.N), np.nan, np.float32)
        Sc[:, D.own] = C[DAY - LEAD:]
        evaluate_val(f"cal{int(100 * w)}_{name}{nx.SUF}", Sc, note=f"per-station conformal rank, weight {w}, on net_{name}",
                     dists=dists, save_scores=False)
