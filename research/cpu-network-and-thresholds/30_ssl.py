"""T3: self-supervised forecasting on the unlabelled train series, then forecast errors (plan.md T3).
  python 30_ssl.py
Writes work/net_ssl_<tag>.pt, work/fcerr_<tag>.dat (train and validation days) and the validation numbers of the
forecast error used alone as an anomaly score (fc_anom)."""
import os
import time

import numpy as np
import torch
import torch.nn.functional as F

import nx
from nx import Data, Net, WORK, LEAD, DAY, HISTW, span_idx, fc_errors, fc_store, to_sc, evaluate_val

NB, SEG, LOUT = 1500, 64, 48
dists = nx.DISTS
D = Data(dists)
D.fill(0, 30)
i0, i1 = span_idx("train")
v0, v1 = span_idx("val")
sp = os.path.join(WORK, f"net_ssl_{D.tag}.pt")
net = Net()
if not os.path.exists(sp):
    Ztr = np.asarray(D.Z[:i1])
    scor = np.asarray(D.SC[:i1][:, D.own_loc])
    torch.manual_seed(0)
    rng = np.random.default_rng(0)
    opt = torch.optim.AdamW(net.parameters(), lr=3e-3, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=3e-3, total_steps=NB, pct_start=0.1)
    net.train()
    t0 = time.time()
    off = np.arange(-(HISTW - 1), LOUT)
    for b in range(NB):
        # segments whose middle step is scorable (rejection sampling), train span only
        so = np.empty(0, np.int64); ts = np.empty(0, np.int64)
        while len(so) < SEG:
            s_ = rng.integers(0, len(D.own), 4 * SEG)
            t_ = rng.integers(HISTW, i1 - LOUT - 3, 4 * SEG)
            ok = scor[t_ + LOUT // 2, s_]
            so, ts = np.r_[so, s_[ok]], np.r_[ts, t_[ok]]
        so, ts = so[:SEG], ts[:SEG]
        x = Ztr[(ts[:, None] + off[None])[:, :, None], D.nb[so][:, None, :]]          # [B, 66, 7, C]
        x = torch.from_numpy(np.ascontiguousarray(x, dtype=np.float32)).permute(0, 3, 2, 1).contiguous()
        pred = net.forecast(x)                                                        # [B, 9, LOUT]
        loss = 0.0
        for h in (1, 2, 3):
            tg = Ztr[ts[:, None] + np.arange(LOUT)[None] + h, D.own_loc[so][:, None]]  # [B, LOUT, C]
            tg = torch.from_numpy(np.ascontiguousarray(tg, dtype=np.float32))
            m = tg[..., 6] > 0
            l = F.smooth_l1_loss(pred[:, 3 * (h - 1):3 * h].permute(0, 2, 1), tg[..., :3], beta=0.1, reduction="none")
            loss = loss + (l.sum(-1) * m).sum() / m.sum().clamp(min=1)
        opt.zero_grad()
        loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(), 5.0)
        opt.step()
        sched.step()
        if b % 100 == 0 or b == NB - 1:
            print("ssl batch", b, "loss", round(float(loss), 4), "s", round(time.time() - t0), flush=True)
    torch.save(net.state_dict(), sp)
    del Ztr
net.load_state_dict(torch.load(sp))
t0 = time.time()
E = fc_errors(D, net, 0, 30)
print("forecast errors for 30 days, s", round(time.time() - t0), flush=True)
# anomaly score alone: how much slower than forecast over the last 2 steps (1-step errors of speed deviation)
e = np.asarray(E[v0 - LEAD - 1:v1, :, 0], dtype=np.float32)
anom = -(e[1:] + np.nan_to_num(e[:-1], nan=0.0))
evaluate_val("fc_anom" + nx.SUF, to_sc(D, anom, v0 - LEAD, v1), note="forecast error alone (speed, last 2 steps)", dists=dists)
e3 = np.asarray(E[v0 - LEAD:v1, :, 3], dtype=np.float32)
evaluate_val("fc_anom3" + nx.SUF, to_sc(D, -e3, v0 - LEAD, v1), note="forecast error alone (speed, forecast made 3 steps earlier)",
             dists=dists)
