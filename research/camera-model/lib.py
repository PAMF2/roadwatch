"""Feature cache access and the heads of stage A (plan.md). CPU, small."""
import glob, os
import numpy as np, pandas as pd, torch
from common import *

torch.set_num_threads(int(os.environ.get("CAM_THREADS", "3")))


class Feats:
    """All cached parts of one backbone: key -> row; arrays g [n, dg], grid [n, T, d] (float16), and for dino
    stats [n, 10], thumb [n, 26, 32]."""
    def __init__(self, tag, grid=True, keys=None):
        """keys: load only these stills (memory)."""
        ks, g, gr, st, th = [], [], [], [], []; want = None if keys is None else np.array(sorted(keys))
        for p in sorted(glob.glob(CACHE + "/feat_%s_*.npz" % tag)):
            if p.endswith(".tmp.npz"): continue
            z = np.load(p); kk = z["keys"]; m = slice(None) if want is None else np.isin(kk, want)
            if want is not None and not m.any(): continue
            ks.append(kk[m]); g.append(z["g"][m])
            if grid: gr.append(z["grid"][m])
            if tag == "dino": st.append(z["stats"][m]); th.append(z["thumb"][m])
        self.keys = np.concatenate(ks); self.g = np.concatenate(g)
        self.grid = np.concatenate(gr) if grid else None
        self.stats = np.concatenate(st) if st else None; self.thumb = np.concatenate(th) if th else None
        self.row = {k: i for i, k in enumerate(self.keys.tolist())}

    def rows(self, keys):
        return np.array([self.row.get(k, -1) for k in keys], np.int64)


def gate(stats):
    """Image rules, fixed from pixel statistics only: True = the still is a picture of something.
    Card or blank: more than 55% near-white pixels, or grey spread under 6. (Darkness alone is not a fault at night.)"""
    return (stats[:, 2] < 0.55) & (stats[:, 1] >= 6.0)


def occ_scale(o):
    """Occupancy 0-1 -> about 0 (empty) to 1 (jammed), log scale."""
    return (np.log10(np.clip(o, 0, 1) + 0.01) + 2.0) / 2.0


class Head(torch.nn.Module):
    """Attention pooling over the grid tokens plus the global feature -> congested logit, lowest speed / 70,
    highest occupancy on a log scale."""
    def __init__(self, d_tok, d_g, h=96, p=0.3):
        super().__init__()
        self.tok = torch.nn.Sequential(torch.nn.Linear(d_tok, h), torch.nn.GELU())
        self.att = torch.nn.Linear(h, 1)
        self.glob = torch.nn.Sequential(torch.nn.Linear(d_g, h), torch.nn.GELU())
        self.drop = torch.nn.Dropout(p); self.out = torch.nn.Linear(2 * h, 3)

    def hidden(self, g, grid):
        z = self.tok(self.drop(grid)); w = torch.softmax(self.att(z), 1)
        return torch.cat([(w * z).sum(1), self.glob(self.drop(g))], 1)

    def forward(self, g, grid):
        return self.out(self.drop(self.hidden(g, grid)))


def fit_head(g, grid, y, v, o, epochs=20, seed=0, h=96, wd=0.05, lr=1e-3):
    """g [n, dg], grid [n, T, d] float arrays; y in {0, 1, nan}; v = lowest speed, o = highest occupancy 0-1 (nan allowed).
    Returns a dict with the state and the input scaling (plain tensors, loadable anywhere)."""
    torch.manual_seed(seed); rng = np.random.default_rng(seed)
    g = np.asarray(g, np.float32); grid = np.asarray(grid, np.float32)
    mg, sg = g.mean(0), g.std(0) + 1e-6; mt, st = grid.reshape(-1, grid.shape[-1]).mean(0), grid.reshape(-1, grid.shape[-1]).std(0) + 1e-6
    G = torch.from_numpy((g - mg) / sg); T = torch.from_numpy((grid - mt) / st)
    Y = torch.from_numpy(np.nan_to_num(y, nan=0).astype(np.float32)); MY = torch.from_numpy(np.isfinite(y))
    V = torch.from_numpy(np.clip(np.nan_to_num(v, nan=0) / 70.0, 0, 1.3).astype(np.float32)); MV = torch.from_numpy(np.isfinite(v))
    O = torch.from_numpy(occ_scale(np.nan_to_num(o, nan=0)).astype(np.float32)); MO = torch.from_numpy(np.isfinite(o))
    net = Head(grid.shape[-1], g.shape[1], h); opt = torch.optim.AdamW(net.parameters(), lr=lr, weight_decay=wd)
    pos = float(np.nansum(y == 1)); neg = float(np.nansum(y == 0)); pw = torch.tensor(min(neg / max(pos, 1), 30.0))
    n = len(g); steps = epochs * (n // 128 + 1); sched = torch.optim.lr_scheduler.OneCycleLR(opt, lr, total_steps=steps); net.train()
    for _ in range(epochs):
        o = rng.permutation(n)
        for a in range(0, n, 128):
            b = torch.from_numpy(o[a:a + 128]); out = net(G[b], T[b])
            l1 = torch.nn.functional.binary_cross_entropy_with_logits(out[:, 0], Y[b], pos_weight=pw, reduction="none")
            l2 = torch.nn.functional.smooth_l1_loss(out[:, 1], V[b], reduction="none", beta=0.1)
            l3 = torch.nn.functional.smooth_l1_loss(out[:, 2], O[b], reduction="none", beta=0.1)
            loss = ((l1 * MY[b]).sum() / MY[b].sum().clamp(min=1) + 2.0 * (l2 * MV[b]).sum() / MV[b].sum().clamp(min=1)
                    + 2.0 * (l3 * MO[b]).sum() / MO[b].sum().clamp(min=1))
            opt.zero_grad(); loss.backward(); opt.step(); sched.step()
    return {"state": {k: v.clone() for k, v in net.state_dict().items()}, "mg": mg, "sg": sg, "mt": mt, "st": st, "h": h}


def apply_head(m, g, grid, hidden=False):
    """-> congested logit [n], lowest speed in mph [n], occupancy on the log scale of occ_scale [n];
    with hidden=True also the head's hidden vector [n, 2h] (what stage A learned to read from the picture)."""
    net = Head(len(m["mt"]), len(m["mg"]), m["h"]); net.load_state_dict(m["state"]); net.eval(); out = []; hid = []
    with torch.inference_mode():
        for a in range(0, len(g), 2048):
            G = torch.from_numpy((np.asarray(g[a:a + 2048], np.float32) - m["mg"]) / m["sg"])
            T = torch.from_numpy((np.asarray(grid[a:a + 2048], np.float32) - m["mt"]) / m["st"])
            h = net.hidden(G, T); out.append(net.out(h).numpy()); hid.append(h.numpy())
    out = np.concatenate(out) if out else np.zeros((0, 3), np.float32)
    if hidden: return out[:, 0], out[:, 1] * 70.0, out[:, 2], (np.concatenate(hid) if hid else np.zeros((0, 2 * m["h"]), np.float32))
    return out[:, 0], out[:, 1] * 70.0, out[:, 2]


def fit_lr(X, y, C=0.1):
    """Standardised logistic regression with balanced classes -> dict (mean, std, w, b)."""
    from sklearn.linear_model import LogisticRegression
    X = np.asarray(X, np.float32); m, s = X.mean(0), X.std(0) + 1e-6
    lr = LogisticRegression(C=C, class_weight="balanced", max_iter=300).fit((X - m) / s, y)
    return {"m": m, "s": s, "w": lr.coef_[0].astype(np.float32), "b": float(lr.intercept_[0])}


def apply_lr(m, X):
    return ((np.asarray(X, np.float32) - m["m"]) / m["s"]) @ m["w"] + m["b"]


def group_folds(groups, k=5, seed=0):
    """Fold number per row, whole groups together."""
    ug = np.unique(groups); rng = np.random.default_rng(seed); f = dict(zip(ug.tolist(), rng.permutation(len(ug)) % k))
    return np.array([f[x] for x in np.asarray(groups).tolist()])


def wilson(k, n, z=1.96):
    if n == 0: return float("nan"), float("nan")
    p = k / n; d = 1 + z * z / n; c = p + z * z / (2 * n); h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - h) / d, (c + h) / d
