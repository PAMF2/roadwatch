"""Corridor window network (plan.md, addition 2): 7 stations (3 upstream, the sensor, 3 downstream) by the last
90 minutes, 7 channels, a small convolutional network. Used as a second stage: it re-scores the steps that the
frozen boosting model GB puts in its top 10% (the cut is fixed on November); other steps never alarm.

  python 09_cnn.py windows [label]   training windows for the rows of work/meta_next.npz (label: pl or mil)
  python 09_cnn.py train [label]     fit, 4 threads
  python 09_cnn.py score val|test [label]
"""
import json
import os
import sys
import time

import numpy as np

from common import ROOT, WORK, SPANS, COR_HIST, block, clock, mm, sensors, write_json
from evalx import load_score

H = COR_HIST
NCH = 7
TOP = 0.10
NEG_PER_POS = 2.0


def corridor_index(s):
    up1, dn1, up2, dn2 = (s[k].values for k in ("up1", "dn1", "up2", "dn2"))
    up3 = np.where(up2 >= 0, up1[np.maximum(up2, 0)], -1)
    dn3 = np.where(dn2 >= 0, dn1[np.maximum(dn2, 0)], -1)
    return np.stack([up3, up2, up1, np.arange(len(s)), dn1, dn2, dn3], 1)        # (N, 7)


def windows(arr, ti, si, cor):
    """arr: list of 6 float32 arrays (H - 1 + nt, N): V O Q PV PO PQ. Returns float16 (n, NCH, 7, H)."""
    V, O, Q, PV, PO, PQ = arr
    cc = cor[si]                                           # (n, 7)
    miss = cc < 0
    cc = np.maximum(cc, 0)[:, :, None]
    tt = (ti[:, None, None] + np.arange(H)[None, None, :])  # rows of the block arrays, oldest first
    g = lambda A: A[tt, cc]                                # (n, 7, H)
    v, o, q, pv, po, pq = g(V), g(O), g(Q), g(PV), g(PO), g(PQ)
    ok = np.isfinite(v) & ~miss[:, :, None]
    okp = ok & np.isfinite(pv)
    out = np.zeros((len(ti), NCH, 7, H), np.float16)
    with np.errstate(invalid="ignore", divide="ignore"):
        out[:, 0] = np.where(ok, v / 70.0, 0)
        out[:, 1] = np.where(ok, np.minimum(o * 5.0, 5.0), 0)
        out[:, 2] = np.where(ok, q / 500.0, 0)
        out[:, 3] = np.where(okp, (v - pv) / 20.0, 0)
        out[:, 4] = np.where(okp, np.clip((o - po) * 5.0, -5, 5), 0)
        out[:, 5] = np.where(okp, np.clip(q / (pq + 1.0) - 1.0, -3, 3), 0)
        out[:, 6] = ok
    return out


def side(tod, dow, si, s):
    return np.stack([np.sin(2 * np.pi * tod / 288), np.cos(2 * np.pi * tod / 288), (dow >= 5).astype(float),
                     np.nan_to_num(s.dist_up.values[si], nan=3.0) / 3.0,
                     np.nan_to_num(s.dist_dn.values[si], nan=3.0) / 3.0], 1).astype(np.float32)


def build_train(label):
    g0, g1 = SPANS["train"]
    meta = dict(np.load(os.path.join(WORK, "meta_next.npz")))
    y = np.load(os.path.join(WORK, f"cnn_y_{label}.npy")) if label != "pl" else meta["pos"]
    use = np.load(os.path.join(WORK, f"cnn_use_{label}.npy")) if label != "pl" else (meta["pos"] | ~meta["bag"])
    rng = np.random.default_rng(9)
    neg = np.nonzero(use & ~y)[0]
    pos = np.nonzero(use & y)[0]
    neg = rng.permutation(neg)[:int(NEG_PER_POS * len(pos))]
    rows = np.sort(np.r_[pos, neg])
    t, si = meta["t"][rows], meta["s"][rows]
    s = sensors()
    cor = corridor_index(s)
    arrs = [mm(k) for k in ("V", "O", "Q", "PV", "PO", "PQ")]
    W = np.lib.format.open_memmap(os.path.join(WORK, f"cnn_W_{label}.npy"), "w+", np.float16, (len(rows), NCH, 7, H))
    S = np.empty((len(rows), 5), np.float32)
    B = 144
    for a in range(0, g1 - g0, B):
        m = np.nonzero((t >= a) & (t < a + B))[0]
        if not len(m):
            continue
        arr = block(g0 + a, g0 + min(a + B, g1 - g0), arrs, H)
        W[m] = windows(arr, t[m] - a, si[m], cor)
        tod, dow = clock(g0 + t[m])
        S[m] = side(tod, dow, si[m], s)
    W.flush()
    np.save(os.path.join(WORK, f"cnn_S_{label}.npy"), S)
    np.save(os.path.join(WORK, f"cnn_Y_{label}.npy"), y[rows].astype(np.float32))
    print("windows", len(rows), "positive", int(y[rows].sum()))


def net():
    import torch
    import torch.nn as nn

    class Net(nn.Module):
        def __init__(self):
            super().__init__()
            self.c1 = nn.Conv2d(NCH, 24, 3, padding=1)
            self.c2 = nn.Conv2d(24, 32, 3, padding=(1, 2), dilation=(1, 2))
            self.c3 = nn.Conv2d(32, 32, 3, padding=1)
            self.head = nn.Sequential(nn.Linear(32 * 7 + 32 + 5, 64), nn.ReLU(), nn.Linear(64, 1))

        def forward(self, w, sd):
            x = torch.relu(self.c1(w))
            x = torch.relu(self.c2(x))
            x = torch.relu(self.c3(x))
            last = x[:, :, :, -3:].mean(3).flatten(1)        # every station, last 15 minutes
            glob = x.mean((2, 3))
            return self.head(torch.cat([last, glob, sd], 1)).squeeze(1)

    return Net()


def train(label, epochs=3):
    import torch
    torch.set_num_threads(4)
    torch.manual_seed(1)
    W = np.load(os.path.join(WORK, f"cnn_W_{label}.npy"), mmap_mode="r")
    S = np.load(os.path.join(WORK, f"cnn_S_{label}.npy"))
    Y = np.load(os.path.join(WORK, f"cnn_Y_{label}.npy"))
    m = net()
    opt = torch.optim.AdamW(m.parameters(), 2e-3, weight_decay=1e-4)
    n = len(Y)
    bs = 512
    steps = epochs * (n // bs)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, 3e-3, total_steps=steps)
    rng = np.random.default_rng(2)
    lossf = torch.nn.BCEWithLogitsLoss()
    t0 = time.time()
    k = 0
    for ep in range(epochs):
        perm = rng.permutation(n)
        tot = 0.0
        for i in range(0, n - bs + 1, bs):
            j = np.sort(perm[i:i + bs])
            w = torch.from_numpy(np.asarray(W[j], np.float32))
            out = m(w, torch.from_numpy(S[j]))
            loss = lossf(out, torch.from_numpy(Y[j]))
            opt.zero_grad()
            loss.backward()
            opt.step()
            sched.step()
            tot += float(loss)
            k += 1
        print("epoch", ep, "loss", round(tot / (n // bs), 4), round(time.time() - t0), "s", flush=True)
    torch.save(m.state_dict(), os.path.join(WORK, f"cnn_{label}.pt"))
    write_json(os.path.join(WORK, f"cnn_info_{label}.json"),
               {"windows": int(n), "positive": int(Y.sum()), "epochs": epochs, "seconds": round(time.time() - t0),
                "weights": int(sum(p.numel() for p in m.parameters()))})


def score(span, label):
    import torch
    torch.set_num_threads(4)
    if span == "test" and not os.path.exists(os.path.join(ROOT, "december_second_use.json")):
        raise SystemExit("December is scored again only after december_second_use.json is written")
    g0, g1 = SPANS[span]
    s = sensors()
    N = len(s)
    cor = corridor_index(s)
    GB = load_score("GB", span)
    cut = json.load(open(os.path.join(WORK, "cnn_cut.json")))["gb_cut"]      # fixed on November by 08_next.py cut
    m = net()
    m.load_state_dict(torch.load(os.path.join(WORK, f"cnn_{label}.pt")))
    m.eval()
    out = load_score(f"CNN{label}", span, "w+")
    arrs = [mm(k) for k in ("V", "O", "Q", "PV", "PO", "PQ")]
    B = 144
    t0 = time.time()
    ncand = 0
    for a in range(0, g1 - g0, B):
        b = min(a + B, g1 - g0)
        with np.errstate(invalid="ignore"):
            ti, si = np.nonzero(np.asarray(GB[a:b], np.float32) >= cut)
        z = np.full((b - a, N), np.nan, np.float32)
        if len(ti):
            arr = block(g0 + a, g0 + b, arrs, H)
            tod, dow = clock(g0 + a + ti)
            sd = side(tod, dow, si, s)
            res = []
            with torch.no_grad():
                for i in range(0, len(ti), 4096):
                    w = windows(arr, ti[i:i + 4096], si[i:i + 4096], cor)
                    res.append(m(torch.from_numpy(w.astype(np.float32)), torch.from_numpy(sd[i:i + 4096])).numpy())
            z[ti, si] = np.concatenate(res)
            ncand += len(ti)
        out[a:b] = z
    out.flush()
    print("scored", span, "candidates", ncand, round(time.time() - t0), "s")


if __name__ == "__main__":
    lab = sys.argv[3] if sys.argv[1] == "score" and len(sys.argv) > 3 else (sys.argv[2] if sys.argv[1] != "score" and len(sys.argv) > 2 else "pl")
    if sys.argv[1] == "windows":
        build_train(lab)
    elif sys.argv[1] == "train":
        train(lab)
    else:
        score(sys.argv[2], lab)
