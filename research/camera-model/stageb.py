"""Stage B helpers: sequence inputs from cached features and the early copy of stage A; applying the fitted confirmer."""
import pickle
import numpy as np, pandas as pd
from common import *
from lib import *
from stagea import *

NAMES = ["cong_after_mean", "cong_after_max", "cong_before", "cong_diff", "speed_after", "speed_before", "speed_diff",
         "occ_after", "occ_before", "occ_diff", "worse", "usable", "emb_step_ratio", "thumb_change", "thumb_change_low", "sun", "is_B1"]


def seq_values(lg, sp, oc, us, G, TH, pa, pb, sun, is_b1):
    """One sequence. lg, sp, oc, us: stage A outputs per still; G features, TH thumbnails (same order); pa, pb:
    positions of the after and before stills. -> the 17 inputs (place 10, 'worse', filled later), the 9 pair
    inputs, the feature difference."""
    ga = G[pa].astype(np.float32); gb = G[pb].astype(np.float32); d = ga.mean(0) - gb.mean(0)
    spread = np.linalg.norm(gb - gb.mean(0), axis=1).mean() if len(pb) > 1 else np.nan
    ta, tb = TH[pa].astype(np.float32).mean(0), TH[pb].astype(np.float32).mean(0)
    x = [lg[pa].mean(), lg[pa].max(), lg[pb].mean(), lg[pa].mean() - lg[pb].mean(), sp[pa].mean(), sp[pb].mean(), sp[pa].mean() - sp[pb].mean(),
         oc[pa].mean(), oc[pb].mean(), oc[pa].mean() - oc[pb].mean(), 0.0, us[np.concatenate([pa, pb])].mean(),
         np.linalg.norm(d) / spread if spread and spread > 0 else np.nan, np.abs(ta - tb).mean(), np.abs(ta[13:] - tb[13:]).mean(), sun, float(is_b1)]
    an = [lg[pa].mean(), lg[pb].mean(), lg[pa].mean() - lg[pb].mean(), sp[pa].mean(), sp[pb].mean(), sp[pa].mean() - sp[pb].mean(),
          oc[pa].mean(), oc[pb].mean(), oc[pa].mean() - oc[pb].mean()]
    return np.array(x, np.float32), np.array(an, np.float32), d


class Seqs:
    """Per-sequence inputs. F = Feats of the chosen backbone (and dino stats/thumbs in FD), MA = ModelA('B')."""
    def __init__(self, F, FD, MA):
        self.F, self.FD, self.MA = F, FD, MA
        ok = gate(FD.stats); self.okd = dict(zip(FD.keys.tolist(), ok.tolist()))

    def build(self, S, crossfit_before=None):
        """S: table with k, t0, after, before (lists of keys), sun, cons. Returns (kept row positions, X [n, 17],
        E [n, d] = mean backbone feature after minus before, H [n, 2h] = the same difference of the stage A head's
        hidden vector, from the full early copy for every camera because fold copies do not share a hidden space).
        Stills without features or failing the image rule are dropped; a sequence needs one of each side."""
        F, FD, MA = self.F, self.FD, self.MA
        keep, ia, ib = [], [], []
        for j, r in enumerate(S.itertuples()):
            a = [F.row[k] for k in r.after if k in F.row and self.okd.get(k, False)]
            b = [F.row[k] for k in r.before if k in F.row and self.okd.get(k, False)]
            if a and b: keep.append(j); ia.append(a); ib.append(b)
        if not keep: return np.zeros(0, int), np.zeros((0, len(NAMES)), np.float32), np.zeros((0, F.g.shape[1]), np.float32), np.zeros((0, 1), np.float32)
        allr = np.unique(np.concatenate([np.concatenate(ia), np.concatenate(ib)]))
        pos = {int(r): i for i, r in enumerate(allr)}
        keys = F.keys[allr]
        # camera of each still, for cross-fitting the early copy on its own training cameras
        kk = np.full(len(allr), -1)
        if crossfit_before is not None:
            for j, a, b in zip(keep, ia, ib):
                if S.t0.values[j] < crossfit_before:
                    for r in a + b: kk[pos[int(r)]] = int(S.k.values[j])
        lg, sp, oc = MA.single(F.g[allr].astype(np.float32), F.grid[allr].astype(np.float32), kk)
        hid = MA.single(F.g[allr].astype(np.float32), F.grid[allr].astype(np.float32), None, hidden=True)[3]
        dr = FD.rows(keys); G = F.g[allr]; us = MA.usable(G, FD.stats[dr]); th = FD.thumb[dr]
        X = np.zeros((len(keep), len(NAMES)), np.float32); E = np.zeros((len(keep), F.g.shape[1]), np.float32)
        an = []; H = np.zeros((len(keep), hid.shape[1]), np.float32)
        for n, (j, a, b) in enumerate(zip(keep, ia, ib)):
            pa = np.array([pos[int(r)] for r in a]); pb = np.array([pos[int(r)] for r in b])
            X[n], v, E[n] = seq_values(lg, sp, oc, us, G, th, pa, pb, S.sun.values[j], S.cons.values[j] == "B1"); an.append(v)
            H[n] = hid[pa].mean(0) - hid[pb].mean(0)
        X[:, 10] = MA.pair(np.stack(an), E)
        return np.array(keep), X, E, H


def fit_B(X, E, y, w, kind, C=0.1, npc=16, seed=0):
    """kind 'lr' or 'gb'. Inputs = the 17 named values and the difference vector E (backbone feature or stage A
    hidden vector, the caller chooses) on npc principal directions."""
    med = np.nanmedian(X, 0); mu = E.mean(0); u, s, vt = np.linalg.svd(E - mu, full_matrices=False); pc = vt[:npc]
    Z = np.concatenate([np.where(np.isfinite(X), X, med), (E - mu) @ pc.T], 1)
    m = {"med": med, "mu": mu, "pc": pc, "kind": kind}
    if kind == "lr":
        from sklearn.linear_model import LogisticRegression
        zm, zs = Z.mean(0), Z.std(0) + 1e-6
        lr = LogisticRegression(C=C, max_iter=500).fit((Z - zm) / zs, y, sample_weight=w)
        m.update(zm=zm, zs=zs, w=lr.coef_[0].astype(np.float32), b=float(lr.intercept_[0]))
    else:
        from sklearn.ensemble import HistGradientBoostingClassifier
        m["gb"] = HistGradientBoostingClassifier(max_depth=3, max_iter=150, learning_rate=0.05, l2_regularization=1.0, random_state=seed).fit(Z, y, sample_weight=w)
    return m


def apply_B(m, X, E):
    Z = np.concatenate([np.where(np.isfinite(X), X, m["med"]), (E - m["mu"]) @ m["pc"].T], 1)
    if m["kind"] == "lr": return ((Z - m["zm"]) / m["zs"]) @ m["w"] + m["b"]
    return m["gb"].decision_function(Z)


def balance(cons, y):
    """Weights: each (construction, class) cell has the same total weight."""
    w = np.zeros(len(y)); cells = [(c, v) for c in np.unique(cons) for v in (0, 1)]
    for c, v in cells:
        m = (cons == c) & (y == v)
        if m.any(): w[m] = 1.0 / m.sum()
    return w * len(y) / w.sum()
