"""T4: Chronos-Bolt tiny as a second stage on the candidates of the corridor network (plan.md).
  python 50_chronos.py <network name>
Model: amazon/chronos-bolt-tiny from huggingface.co (model.safetensors 34,622,352 bytes, 8.65 million weights),
package chronos-forecasting 3.0.0 and einops 0.8.2 installed in ./pkgs. CPU only."""
import importlib
import os
import sys
import time

import numpy as np

import nx
from nx import Data, WORK, BWORK, LEAD, DAY, NT, OBS_MIN, span_idx, train_data, evaluate_val, mm

sys.path.insert(0, os.path.join(nx.ROOT, "pkgs"))
os.environ["HF_HOME"] = os.path.join(nx.ROOT, "hf")
import torch

CTX, H, TOP, NTRAIN = 288, 6, 0.02, 25_000
_pipe = None


def pipe():
    global _pipe
    if _pipe is None:
        from chronos import BaseChronosPipeline
        _pipe = BaseChronosPipeline.from_pretrained("amazon/chronos-bolt-tiny", device_map="cpu")
    return _pipe


def surprise(V, O, t, s, log=print):
    """V, O: [T, n] speed (mph) and occupancy (%) with NaN where not measuring, row 0 = global step 0 of the block.
    t (row), s (column) of the candidates. Returns [rows, 7] inputs and the series per second."""
    out = np.full((len(t), 7), np.nan, np.float32)
    off_c = np.arange(-H - CTX + 1, -H + 1)
    off_a = np.arange(-H + 1, 1)
    t0 = time.time()
    for a in range(0, len(t), 256):
        tt, ss = t[a:a + 256], s[a:a + 256]
        for q, (A, floor) in enumerate(((V, 2.0), (O, 1.0))):
            ctx = torch.from_numpy(A[np.maximum(tt[:, None] + off_c[None], 0), ss[:, None]])
            act = A[tt[:, None] + off_a[None], ss[:, None]]
            qs, _ = pipe().predict_quantiles(ctx, prediction_length=H, quantile_levels=[0.1, 0.5, 0.9])
            qs = qs.numpy()
            z = (act - qs[..., 1]) / np.maximum(qs[..., 2] - qs[..., 0], floor)
            with np.errstate(all="ignore"):
                import warnings
                warnings.simplefilter("ignore", RuntimeWarning)
                ext = np.nanmin(z, 1) if q == 0 else np.nanmax(z, 1)
                out[a:a + 256, 3 * q:3 * q + 3] = np.stack([z[:, -1], ext, np.nanmean(z, 1)], 1)
            if q == 0:
                out[a:a + 256, 6] = np.isfinite(ctx.numpy()).mean(1)
        if a % (256 * 40) == 0:
            log("chronos rows", a, "of", len(t), "s", round(time.time() - t0), flush=True)
    return out, 2 * len(t) / max(time.time() - t0, 1e-9)


def raw_block(D, g0, g1):
    """Speed (mph) and occupancy (%) of the own stations, NaN where not measuring, steps g0..g1-1."""
    c0, c1 = int(D.own[0]), int(D.own[-1]) + 1
    rel = D.own - c0
    obs = np.asarray(mm("obs", dtype=np.uint8, n=D.N)[g0:g1, c0:c1])[:, rel]
    V = np.asarray(mm("speed", n=D.N)[g0:g1, c0:c1])[:, rel].astype(np.float32)
    O = np.asarray(mm("occ", n=D.N)[g0:g1, c0:c1])[:, rel].astype(np.float32) * 100
    V[obs < OBS_MIN] = np.nan
    O[obs < OBS_MIN] = np.nan
    return V, O


if __name__ == "__main__":
    from sklearn.ensemble import HistGradientBoostingClassifier
    calib = importlib.import_module("45_calib")
    name = sys.argv[1]
    dists = nx.DISTS
    D = Data(dists)
    i0, i1 = span_idx("train")
    v0, v1 = span_idx("val")
    g0 = 6 * DAY
    S = calib.all_scores(D, name, g0, v1)                        # [T, n_own], NaN = not scored
    V, O = raw_block(D, 0, v1)
    rng = np.random.default_rng(0)
    # ---- train candidates: top 2% of the scored steps of days 7-20, a random 25,000 of them
    St = S[DAY:i1 - g0]
    thr_t = np.nanquantile(St, 1 - TOP)
    tt, ss = np.nonzero(St >= thr_t)
    tt = tt + g0 + DAY
    td = train_data(D)
    pos = np.zeros((i1, len(D.own)), bool)
    pos[td["t"][td["inwin"]], td["so"][td["inwin"]]] = True
    Bf = np.memmap(os.path.join(BWORK, "buffer.dat"), dtype=bool, mode="r", shape=(NT, D.N))
    buf = np.asarray(Bf[:i1][:, D.own])
    y = pos[tt, ss]
    keep = y | ~buf[tt, ss]
    tt, ss, y = tt[keep], ss[keep], y[keep]
    pick = np.sort(rng.choice(len(tt), min(NTRAIN, len(tt)), replace=False))
    tt, ss, y = tt[pick], ss[pick], y[pick]
    print("train candidates", len(tt), "positive", int(y.sum()), flush=True)
    Ft, rate_t = surprise(V, O, tt, ss)
    Xt = np.concatenate([S[tt - g0, ss][:, None], Ft], 1)
    gb = HistGradientBoostingClassifier(learning_rate=0.05, max_iter=150, max_leaf_nodes=15, min_samples_leaf=50,
                                        l2_regularization=1.0, early_stopping=False, random_state=0).fit(Xt, y)
    import pickle
    pickle.dump(gb, open(os.path.join(WORK, f"chr_stage2_{name}.pkl"), "wb"))
    # ---- validation candidates: top 2% of the scored steps
    Sv = S[v0 - LEAD - g0:]
    thr_v = np.nanquantile(Sv, 1 - TOP)
    tv, sv = np.nonzero(Sv >= thr_v)
    Fv, rate_v = surprise(V, O, tv + v0 - LEAD, sv)
    print("validation candidates", len(tv), "chronos series per s", round(rate_v), "(train", round(rate_t), ")", flush=True)
    np.savez(os.path.join(WORK, f"chr_val_{name}.npz"), t=tv, s=sv, F=Fv, rate=rate_v, thr=thr_v)
    d2 = gb.decision_function(np.concatenate([Sv[tv, sv][:, None], Fv], 1))
    out = Sv.copy()
    out[tv, sv] = thr_v + 1.0 + (d2 - d2.min())
    Sc = np.full((LEAD + v1 - v0, D.N), np.nan, np.float32)
    Sc[:, D.own] = out
    evaluate_val(f"chr2_{name}{nx.SUF}", Sc, note=f"Chronos-Bolt tiny second stage on the top 2% of net_{name}; "
                 f"{round(rate_v)} series per s", dists=dists, save_scores=False)
    # surprise alone inside the candidates (no fitted second stage): lowest speed surprise
    z = np.nan_to_num(-Fv[:, 1], nan=0.0)
    out[tv, sv] = thr_v + 1.0 + (z - z.min())
    Sc[:, D.own] = out
    evaluate_val(f"chr1_{name}{nx.SUF}", Sc, note="candidates of the network ranked by the Chronos speed surprise alone",
                 dists=dists, save_scores=False)
