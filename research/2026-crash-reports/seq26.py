"""Small sequence model (round two candidate): 1-D convolution over the last 12 steps (60 min) of speed, occupancy
and flow of the station, plus a small dense layer on the first neighbours' recent values and the clock.
It reads the same input columns as the booster (the cached lags), so no new data pass is needed.
Difference from the plan's sketch: 12 steps instead of 18, and the neighbours enter through their values at lags
0, 5, 10, 15 and 30 min instead of a full sequence (only those are cached)."""
import numpy as np

LAGS = list(range(11, -1, -1))                      # oldest first
NBL = (0, 1, 2, 3, 6)


def columns(names):
    ix = {n: i for i, n in enumerate(names)}
    g = lambda pat: [ix[p] for p in pat]
    c = {"v": g([f"A_v{l}" for l in LAGS]), "o": g([f"B_o{l}" for l in LAGS]), "f": g([f"B_f{l}" for l in LAGS]),
         "uv": ix["C_uv"], "uo": ix["C_uo"], "uf": ix["C_uf"], "lanes": ix["A_lanes"],
         "flat": g(["A_tod_sin", "A_tod_cos", "A_weekend"]), "nb": {}}
    for nb in ("dn1", "up1"):
        c["nb"][nb] = (g([f"E_{nb}_v{l}" for l in NBL]), g([f"E_{nb}_o{l}" for l in NBL]),
                       g([f"E_{nb}_f{l}" for l in NBL]), ix[f"E_{nb}_dist"], ix[f"E_{nb}_r0"])
    return c


def tensors(X, c):
    """X: [n, F] float (NaN = missing). Returns seq [n, 7, 12] and flat [n, 41] float32."""
    X = np.asarray(X, dtype=np.float32)
    lanes = np.maximum(X[:, c["lanes"]], 1.0)[:, None]
    v, o, f = X[:, c["v"]] / 70.0, X[:, c["o"]] * 8.0, X[:, c["f"]] / (lanes * 120.0)
    uv, uo, uf = X[:, [c["uv"]]] / 70.0, X[:, [c["uo"]]] * 8.0, X[:, [c["uf"]]] / (lanes * 120.0)
    mask = np.isnan(v).astype(np.float32)
    seq = np.stack([v, o, f, v - uv, o - uo, f - uf, mask], 1)
    flat = [X[:, c["flat"]], np.log(lanes)]
    for nb in ("dn1", "up1"):
        cv, co, cf, cd, cr = c["nb"][nb]
        flat += [X[:, cv] / 70.0, X[:, co] * 8.0, X[:, cf] / (lanes * 120.0), np.minimum(X[:, [cd]], 5.0) / 5.0,
                 X[:, [cr]], np.isnan(X[:, [cv[0]]]).astype(np.float32)]
    flat = np.concatenate(flat, 1)
    return np.nan_to_num(seq, nan=0.0, posinf=0.0, neginf=0.0).astype(np.float32), \
        np.nan_to_num(flat, nan=0.0, posinf=0.0, neginf=0.0).astype(np.float32)


def make_net(n_flat):
    import torch
    import torch.nn as nn

    class Net(nn.Module):
        def __init__(self):
            super().__init__()
            self.c = nn.Sequential(nn.Conv1d(7, 32, 3, padding=1), nn.ReLU(), nn.Conv1d(32, 32, 3, padding=1), nn.ReLU(),
                                   nn.Conv1d(32, 32, 3, padding=1), nn.ReLU())
            self.f = nn.Sequential(nn.Linear(n_flat, 32), nn.ReLU())
            self.h = nn.Sequential(nn.Linear(96, 48), nn.ReLU(), nn.Linear(48, 1))

        def forward(self, s, x):
            z = self.c(s)
            return self.h(torch.cat([z[:, :, -1], z.max(2).values, self.f(x)], 1)).squeeze(1)

    return Net()


def fit(X, y, names, epochs=4, seed=0, threads=2):
    import torch
    torch.set_num_threads(threads)
    torch.manual_seed(seed)
    c = columns(names)
    s, x = tensors(X, c)
    s, x, yt = torch.from_numpy(s), torch.from_numpy(x), torch.from_numpy(y.astype(np.float32))
    net = make_net(x.shape[1])
    opt = torch.optim.Adam(net.parameters(), 1e-3, weight_decay=1e-5)
    n, bs = len(y), 2048
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, 3e-3, total_steps=epochs * ((n + bs - 1) // bs))
    lossf = torch.nn.BCEWithLogitsLoss()
    for ep in range(epochs):
        perm = torch.randperm(n)
        tot = 0.0
        for b in range(0, n, bs):
            j = perm[b:b + bs]
            opt.zero_grad()
            loss = lossf(net(s[j], x[j]), yt[j])
            loss.backward()
            opt.step()
            sched.step()
            tot += loss.item() * len(j)
        print("sequence model epoch", ep, "train loss", round(tot / n, 5), flush=True)
    return net, c


def predict(net, c, X):
    import torch
    s, x = tensors(X, c)
    with torch.no_grad():
        return net(torch.from_numpy(s), torch.from_numpy(x)).numpy()
