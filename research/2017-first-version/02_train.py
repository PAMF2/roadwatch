"""Fit the models on the train span (1 Jan - 30 Apr). Never touches May or June labels or scores."""
import os
import pickle
import sys
import time

import numpy as np

from common import Store, WORK, span_idx, features, feature_names, write_json

N_NEG = 1_200_000
SEED = 0


def sample(st):
    p = os.path.join(WORK, "train_rows.npz")
    if os.path.exists(p):
        z = np.load(p)
        return z["ti"], z["si"], z["y"]
    Y = st.labels()
    i0, i1 = span_idx("train")
    y = Y[i0:i1].copy()
    y[:12] = 2                                   # no full hour of history
    y[np.isnan(st.V[i0:i1])] = 2
    pt, ps = np.nonzero(y == 1)
    nt, ns = np.nonzero(y == 0)
    rng = np.random.default_rng(SEED)
    k = rng.choice(len(nt), N_NEG, replace=False)
    ti = np.r_[pt, nt[k]] + i0
    si = np.r_[ps, ns[k]]
    yy = np.r_[np.ones(len(pt), np.int8), np.zeros(N_NEG, np.int8)]
    np.savez(p, ti=ti, si=si, y=yy)
    return ti, si, yy


def fit_gb(st, name, neigh):
    p = os.path.join(WORK, f"model_{name}.pkl")
    if os.path.exists(p):
        return
    from sklearn.ensemble import HistGradientBoostingClassifier
    ti, si, y = sample(st)
    t = time.time()
    X = features(st, ti, si, neigh)
    gb = HistGradientBoostingClassifier(learning_rate=0.06, max_iter=400, max_leaf_nodes=31, min_samples_leaf=200,
                                        l2_regularization=1.0, early_stopping=False, random_state=SEED)
    gb.fit(X, y)
    with open(p, "wb") as f:
        pickle.dump(gb, f)
    write_json(os.path.join(WORK, f"model_{name}.json"),
               {"rows": int(len(y)), "positives": int(y.sum()), "features": feature_names(neigh),
                "fit_seconds": time.time() - t})
    print(name, "fitted on", len(y), "rows,", int(y.sum()), "positive,", round(time.time() - t), "s", flush=True)


def cnn_inputs(st, ti, si):
    """[rows, 5, 12] oldest step first: own ratio, upstream ratio, downstream ratio, own speed/70, neighbour mask."""
    from common import _g
    S = st.sensors
    lags = range(11, -1, -1)
    own = np.stack([_g(st.R, ti, si, l) for l in lags], 1)
    up = np.stack([_g(st.R, ti, S.up1.values[si], l) for l in lags], 1)
    dn = np.stack([_g(st.R, ti, S.dn1.values[si], l) for l in lags], 1)
    spd = np.stack([_g(st.V, ti, si, l) for l in lags], 1) / 70.0
    miss = np.isnan(up).astype(np.float32) + np.isnan(dn).astype(np.float32)
    x = np.stack([own, up, dn, spd, miss], 1)
    x[:, :3] -= 1.0
    return np.nan_to_num(x, nan=0.0).astype(np.float32)


def make_cnn():
    import torch.nn as nn

    class Net(nn.Module):
        def __init__(self):
            super().__init__()
            self.c = nn.Sequential(nn.Conv1d(5, 32, 3, padding=1), nn.ReLU(), nn.Conv1d(32, 32, 3, padding=1), nn.ReLU(),
                                   nn.Conv1d(32, 32, 3, padding=1), nn.ReLU())
            self.h = nn.Sequential(nn.Linear(64, 32), nn.ReLU(), nn.Linear(32, 1))

        def forward(self, x):
            z = self.c(x)
            import torch
            return self.h(torch.cat([z[:, :, -1], z.max(2).values], 1)).squeeze(1)

    return Net()


def fit_cnn(st):
    p = os.path.join(WORK, "model_CNN.pt")
    if os.path.exists(p):
        return
    import torch
    torch.set_num_threads(3)
    torch.manual_seed(SEED)
    ti, si, y = sample(st)
    t = time.time()
    X = torch.from_numpy(cnn_inputs(st, ti, si))
    Yt = torch.from_numpy(y.astype(np.float32))
    net = make_cnn()
    opt = torch.optim.Adam(net.parameters(), 1e-3, weight_decay=1e-5)
    lossf = torch.nn.BCEWithLogitsLoss()
    n, bs, epochs = len(y), 2048, 5
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, 3e-3, total_steps=epochs * ((n + bs - 1) // bs))
    for ep in range(epochs):
        perm = torch.randperm(n)
        tot = 0.0
        for b in range(0, n, bs):
            j = perm[b:b + bs]
            opt.zero_grad()
            loss = lossf(net(X[j]), Yt[j])
            loss.backward()
            opt.step()
            sched.step()
            tot += loss.item() * len(j)
        print("CNN epoch", ep, "train loss", round(tot / n, 5), round(time.time() - t), "s", flush=True)
    torch.save(net.state_dict(), p)


if __name__ == "__main__":
    st = Store()
    fit_gb(st, "GB", True)
    fit_gb(st, "GBown", False)
    if "--no-cnn" not in sys.argv:
        fit_cnn(st)
