"""Applying a fitted stage A bundle (model/stageA_<which>.pt) to cached features, and the pair helpers."""
import numpy as np, pandas as pd, torch
from common import *
from lib import *


def pairs(T, rows, G, lo=1800, hi=3600):
    """For each still of T (columns k, t, logit, speed, occp, vmin) the mean of the same camera's stills lo..hi
    seconds earlier. Returns index now, reference mean global feature, reference means [logit, speed, occ, sensor speed]."""
    out = []
    for k, idx in T.groupby("k").indices.items():
        t = T.t.values[idx]; o = np.argsort(t); idx = idx[o]; t = t[o]
        for j in range(len(idx)):
            m = (t >= t[j] - hi) & (t <= t[j] - lo)
            if m.any(): out.append((idx[j], idx[m]))
    if not out: return np.zeros(0, int), np.zeros((0, G.shape[1]), np.float32), np.zeros((0, 4), np.float32)
    i = np.array([a for a, _ in out])
    gr = np.stack([G[rows[b]].astype(np.float32).mean(0) for _, b in out])
    import warnings; warnings.simplefilter("ignore", RuntimeWarning)
    aux = np.array([[T.logit.values[b].mean(), T.speed.values[b].mean(), T.occp.values[b].mean(), np.nanmean(T.vmin.values[b])] for _, b in out], np.float32)
    return i, gr, aux


def pair_label(v_now, v_ref):
    """Worse: lowest speed fell by 15 mph or more to under 45. Not worse: fell by less than 5. Else unclear (NaN)."""
    drop = v_ref - v_now; lab = np.full(len(drop), np.nan, np.float32)
    lab[(drop >= 15) & (v_now < 45)] = 1; lab[drop < 5] = 0
    return lab


def pair_inputs(logit, speed, occp, g_now, aux, g_ref):
    a = np.stack([logit, aux[:, 0], logit - aux[:, 0], speed, aux[:, 1], speed - aux[:, 1], occp, aux[:, 2], occp - aux[:, 2]], 1)
    return a.astype(np.float32), (g_now.astype(np.float32) - g_ref)


def fit_pair(a, d, yl, C=0.1, npc=16):
    mu = d.mean(0); u, s, vt = np.linalg.svd(d - mu, full_matrices=False); pc = vt[:npc]
    return {"mu": mu, "pc": pc, "lr": fit_lr(np.concatenate([a, (d - mu) @ pc.T], 1), yl, C)}


def apply_pair(m, a, d):
    return apply_lr(m["lr"], np.concatenate([a, (d - m["mu"]) @ m["pc"].T], 1))


class ModelA:
    def __init__(self, which):
        self.B = torch.load(HERE + "/model/stageA_%s.pt" % which, weights_only=False); self.tag = self.B["tag"]

    def single(self, g, grid, ks=None, tag=None, shuffled=False, hidden=False):
        """Outputs for stills with features g, grid of backbone `tag`: congested logit, lowest speed (mph),
        occupancy score. With camera numbers `ks`, stills of a training camera get the fold copy that never saw
        that camera (cross-fitting); every other camera gets the full model."""
        tag = tag or self.tag; S = self.B["single"][tag]; n = len(g)
        out = np.zeros((n, 3), np.float32); hid = np.zeros((n, 2 * S["att"]["h"]), np.float32)
        fold = np.full(n, -1) if ks is None else np.array([self.B["camfold"].get(int(k), -1) for k in ks])
        for f in sorted(set(fold.tolist())):
            m = fold == f
            att = S["att"] if f < 0 else S["att_folds"][f]
            lg, sp, oc, hid[m] = apply_head(att, g[m], grid[m], hidden=True); out[m, 1], out[m, 2] = sp, oc
            if shuffled:
                out[m, 0] = apply_lr(S["shuffled"], g[m]) if S["type"].startswith("lr") else apply_head(S["shuffled"], g[m], grid[m])[0]
            elif S["type"].startswith("lr"):
                out[m, 0] = apply_lr(S["lr"] if f < 0 else S["lr_folds"][f], g[m])
            else: out[m, 0] = lg
        if hidden: return out[:, 0], out[:, 1], out[:, 2], hid
        return out[:, 0], out[:, 1], out[:, 2]

    def usable(self, g, stats):
        u = self.B["usable"]
        return ((np.concatenate([np.asarray(g, np.float32), stats], 1) - u["m"]) / u["s"]) @ u["w"] + u["b"]

    def pair(self, a, d):
        return apply_pair(self.B["pair"], a, d) if self.B.get("pair") else a[:, 2]

    def frame(self, F, T, tag=None, crossfit=True):
        """Adds logit, speed, occp, usable to a table of stills T (columns path/key row index `r` into F, k)."""
        tag = tag or self.tag; r = T.r.values
        lg, sp, oc = self.single(F.g[r].astype(np.float32), F.grid[r].astype(np.float32), T.k.values if crossfit else None, tag)
        T = T.copy(); T["logit"], T["speed"], T["occp"] = lg, sp, oc
        return T
