"""Corridor network variants (plan.md T1, T2, T3a, T5b): fit on train, score validation, thresholds by the base's rule.
  python 20_train.py bal focal ...        names in VARIANTS; results appended to work/val.json"""
import os
import sys
import time

import numpy as np
import torch
import torch.nn.functional as F

import nx
from nx import Data, Net, PatchNet, WORK, LEAD, span_idx, train_data, score_span, to_sc, evaluate_val

NB = 700            # batches per fit (the same for every variant)
BAGS = 20           # bags per batch (all their instances)
NEG = 640           # negatives per batch
VARIANTS = {
    "bal": dict(loss="bal", label="plain"),
    "focal": dict(loss="focal", label="plain", neg=1280),
    "milw": dict(loss="bal", label="milw"),
    "mil60": dict(loss="bal", label="mil60"),
    "onsetA": dict(loss="bal", label="onsetA"),
    "onsetB": dict(loss="bal", label="onsetB"),
    "bal_hard": dict(loss="bal", label="plain", hard=True),
    "bal_hardpu": dict(loss="bal", label="plain", hard=True, pu=True),
    "focal_hard": dict(loss="focal", label="plain", neg=1280, hard=True),
    "milw_hard": dict(loss="bal", label="milw", hard=True),
    "bal_ft": dict(loss="bal", label="plain", init="ssl"),
    "bal_hard_ft": dict(loss="bal", label="plain", hard=True, init="ssl"),
    "milw_ft": dict(loss="bal", label="milw", init="ssl"),
    "patch": dict(loss="bal", label="plain", arch="patch"),
    "bal_s1": dict(loss="bal", label="plain", seed=1),          # second seed of the control: noise between two fits
}


def focal(z, y, alpha=0.25, gamma=2.0):
    p = torch.sigmoid(z)
    ce = F.binary_cross_entropy_with_logits(z, y, reduction="none")
    pt = p * y + (1 - p) * (1 - y)
    return ((alpha * y + (1 - alpha) * (1 - y)) * (1 - pt) ** gamma * ce).sum()


def fit(name, D, td, Ztr, dists=(4,), nb=NB, log=print):
    spec = VARIANTS[name]
    seed = spec.get("seed", 0)
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    net = PatchNet() if spec.get("arch") == "patch" else Net()
    if spec.get("init") == "ssl":
        sd = torch.load(os.path.join(WORK, f"net_ssl_{D.tag}.pt"))
        net.load_state_dict({k: v for k, v in sd.items() if not k.startswith(("h1", "h2"))}, strict=False)
    opt = torch.optim.AdamW(net.parameters(), lr=3e-3, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=3e-3, total_steps=nb, pct_start=0.1)
    bag, so, tt, inwin, onpos = td["bag"], td["so"], td["t"], td["inwin"], td["onpos"]
    nbag = int(bag.max()) + 1
    st = np.r_[0, np.cumsum(np.bincount(bag, minlength=nbag))]
    has = td["bag_has_drop"]
    label = spec["label"]
    if label in ("plain", "milw"):
        use = inwin
    elif label == "mil60":
        use = np.ones(len(bag), bool)
    elif label == "onsetA":
        use = np.where(has[bag], onpos, inwin)
    elif label == "onsetB":
        use = has[bag] & onpos
    mil = label.startswith("mil")
    nneg = spec.get("neg", NEG)
    neg_t, neg_s = td["neg_t"], td["neg_s"]
    hard = None
    n1 = int(nb * 0.64) if spec.get("hard") else nb + 1
    t0 = time.time()
    net.train()
    perm = rng.permutation(nbag)
    pp = 0
    for b in range(nb):
        if b == n1:
            # hard negatives: the top 3% of a random 300,000 clear train steps by the current score
            net.eval()
            pick = rng.choice(len(neg_t), 300_000, replace=False)
            zz = []
            with torch.no_grad():
                for a in range(0, len(pick), 4096):
                    x, s = D.windows(Ztr, neg_t[pick[a:a + 4096]].astype(np.int64), neg_s[pick[a:a + 4096]])
                    zz.append(net(x, s)[:, 0].numpy())
            zz = np.concatenate(zz)
            o = np.argsort(-zz)
            skip = 150 if spec.get("pu") else 0                 # positive-unlabelled: leave out the top 0.05%
            hard = pick[o[skip:9000 + skip]]
            net.train()
            log(name, "hard pool", len(hard), "score range", float(zz[o[skip]]), float(zz[o[9000 + skip]]))
        if pp + BAGS > nbag:
            perm = rng.permutation(nbag)
            pp = 0
        bs = perm[pp:pp + BAGS]
        pp += BAGS
        ii = np.concatenate([np.arange(st[k], st[k + 1]) for k in bs])
        ii = ii[use[ii]]
        if hard is None:
            ni = rng.integers(0, len(neg_t), nneg)
        else:
            ni = np.r_[rng.integers(0, len(neg_t), nneg // 2), hard[rng.integers(0, len(hard), nneg - nneg // 2)]]
        T = np.r_[tt[ii], neg_t[ni]].astype(np.int64)
        So = np.r_[so[ii], neg_s[ni]]
        x, s = D.windows(Ztr, T, So)
        z = net(x, s)[:, 0]
        zp, zn = z[:len(ii)], z[len(ii):]
        if spec["loss"] == "focal":
            y = torch.zeros_like(z)
            y[:len(ii)] = 1
            loss = focal(z, y) / max(len(ii), 1)
        else:
            ln = F.softplus(zn).mean()
            if mil:
                ub, inv = np.unique(bag[ii], return_inverse=True)
                sneg = torch.zeros(len(ub)).index_add_(0, torch.from_numpy(inv), -F.softplus(zp))   # sum log(1 - p)
                lp = -torch.log(-torch.expm1(sneg.clamp(max=-1e-6))).mean()
            else:
                lp = F.softplus(-zp).mean() if len(ii) else 0.0
            loss = lp + ln
        opt.zero_grad()
        loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(), 5.0)
        opt.step()
        sched.step()
        if b % 100 == 0 or b == nb - 1:
            log(name, "batch", b, "loss", round(float(loss), 4), "s", round(time.time() - t0))
    torch.save(net.state_dict(), os.path.join(WORK, f"net_{name}_{D.tag}.pt"))
    return net, round(time.time() - t0)


if __name__ == "__main__":
    dists = nx.DISTS
    D = Data(dists)
    D.fill(0, 30)
    td = train_data(D)
    i0, i1 = span_idx("train")
    Ztr = np.asarray(D.Z[:i1])
    v0, v1 = span_idx("val")
    for name in sys.argv[1:]:
        net, secs = fit(name, D, td, Ztr, dists)
        t1 = time.time()
        vals = score_span(net, D, v0 - LEAD, v1)
        n_sc = int(np.asarray(D.SC[v0 - LEAD:v1][:, D.own_loc]).sum())
        ts = time.time() - t1
        print(name, "fit s", secs, "validation scoring s", round(ts), "station-steps per s (active stations, every step computed)",
              round(float(np.isfinite(vals).sum()) / ts), flush=True)
        evaluate_val("net_" + name + nx.SUF, to_sc(D, vals, v0 - LEAD, v1), note=f"corridor network {VARIANTS[name]}, fit {secs}s",
                     dists=dists)
