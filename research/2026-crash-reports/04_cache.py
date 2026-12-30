"""Stage 3a. Input caches, one per district, for every district whose train and validation days are complete:
  work/train_dDD.npz   all positive steps and a fixed 4% random sample of the negative steps of 1-21 Nov
  work/valX_dDD.f16    inputs of every scorable step of 22-30 Nov (float16), with work/valrows_dDD.npz
Never reads December.   python 04_cache.py"""
import os
import sys
import time

import numpy as np

from c26 import WORK, DISTRICTS, DAY, SPANS, PRE_MIN, POST_MIN, stations, span_idx, alarm_window, write_json
from ev26 import complete_districts
from f26 import load_block, ext_of, build, labels, HIST

NEG_FRAC = 0.04
S = stations()
N = len(S)
prof = np.load(os.path.join(WORK, "profile_done.npy"))
dists = [d for d in complete_districts("nov") if prof[DISTRICTS.index(d), :30].all()]
print("districts:", dists, flush=True)
import pandas as pd
C = pd.read_csv(os.path.join(WORK, "crashes.csv"), keep_default_na=False)
z = np.load(os.path.join(WORK, "pairs.npz"))

for dist in dists:
    own = np.nonzero(S.district.values == dist)[0]
    ext = ext_of(own, S)
    cols = np.zeros(N, bool)
    cols[own] = True
    # ---------------- train sample
    p = os.path.join(WORK, f"train_d{dist:02d}.npz")
    if not os.path.exists(p):
        t0 = time.time()
        i0, i1 = span_idx("train")
        Y = labels(i0, i1, cols)
        # minutes from the recorded time to the alarm time, smallest over the crashes of the step (positives only)
        rel = np.full(Y.shape, 999, np.int16)
        tc = C.tmin.values[z["ci"]]
        lo, hi = alarm_window(tc, PRE_MIN, POST_MIN)
        for s, a, b, t in zip(z["si"], lo, hi, tc):
            if b < i0 or a >= i1 or not cols[s]:
                continue
            for i in range(max(a, i0), min(b, i1 - 1) + 1):
                rel[i - i0, s] = min(rel[i - i0, s], 5 * (i + 1) - t)
        rng = np.random.default_rng(1000 + dist)
        Xs, ys, ts, ss, rs = [], [], [], [], []
        for w0 in range(i0, i1, 3 * DAY):
            w1 = min(w0 + 3 * DAY, i1)
            B, loc = load_block(w0 - HIST, w1, ext, S)
            sc = B.scorable[HIST:][:, loc[own]]
            y = Y[w0 - i0:w1 - i0][:, own]
            pick = sc & ((y == 1) | ((y == 0) & (rng.random(y.shape) < NEG_FRAC)))
            tt, jj = np.nonzero(pick)
            X, names = build(B, tt + HIST, loc[own][jj])
            Xs.append(X); ys.append(y[tt, jj]); ts.append(tt + w0); ss.append(own[jj])
            rs.append(rel[w0 - i0:w1 - i0][:, own][tt, jj])
            del B
        np.savez(p, X=np.concatenate(Xs), y=np.concatenate(ys), ti=np.concatenate(ts), si=np.concatenate(ss),
                 rel=np.concatenate(rs), names=np.array(names))
        print("train cache district", dist, "rows", sum(len(a) for a in ys), "positive", int(sum(a.sum() for a in ys)),
              "inputs", len(names), round(time.time() - t0), "s", flush=True)
    # ---------------- validation inputs
    p = os.path.join(WORK, f"valX_d{dist:02d}.f16")
    if not os.path.exists(p):
        t0 = time.time()
        i0, i1 = span_idx("val")
        i0 -= 24                                             # lead-in for the run state
        parts, ts, ss = [], [], []
        for a in range(i0, i1, DAY):
            b = min(a + DAY, i1)
            B, loc = load_block(a - HIST, b, ext, S)
            tt, jj = np.nonzero(B.scorable[HIST:][:, loc[own]])
            X, names = build(B, tt + HIST, loc[own][jj])
            parts.append(X.astype(np.float16)); ts.append(tt + a); ss.append(own[jj])
            del B, X
        with open(p + ".tmp", "wb") as f:
            for x in parts:
                x.tofile(f)
        np.savez(os.path.join(WORK, f"valrows_d{dist:02d}.npz"), ti=np.concatenate(ts), si=np.concatenate(ss),
                 n_inputs=len(names))
        os.replace(p + ".tmp", p)
        print("validation cache district", dist, "rows", sum(len(a) for a in ts), round(time.time() - t0), "s", flush=True)
