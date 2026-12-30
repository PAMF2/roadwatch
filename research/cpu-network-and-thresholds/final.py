"""Score series of the frozen model and of its comparators (used by 65_stageB.py and 80_freeze.py on November,
90_test.py on the sealed days, 70_throughput.py). One code path for both spans. Memory is short on this machine:
everything goes by blocks of a few days and only stations that are scored at least once are kept."""
import os
import pickle
import time

import numpy as np
import torch

import nx
from nx import BWORK, WORK, DAY, OBS_MIN, Data, Net, score_span, mm

DAY0 = 13                      # first day of the series kept for the rolling thresholds (7 days before the lead-in)


def gb_scores(D, model_file, g0, g1):
    """The base's booster (its saved model, its inputs code f26.build, its station table) on the own stations."""
    import c26
    import f26
    S = c26.stations()                                           # the base's current table
    M = pickle.load(open(os.path.join(BWORK, model_file), "rb"))
    gb, used = M["model"], set(M["inputs"])
    keep_c = np.array([n in used for n in M["all_inputs"]])
    out = np.full((g1 - g0, len(D.own)), np.nan, np.float32)
    for dist in D.dists:                                         # one district and one day at a time (memory)
        sel = np.nonzero(S.district.values[D.own] == dist)[0]
        own = D.own[sel]
        ext = f26.ext_of(own, S)
        for a in range(g0, g1, DAY):
            b = min(a + DAY, g1)
            B, loc = f26.load_block(a - f26.HIST, b, ext, S)
            tt, jj = np.nonzero(B.scorable[f26.HIST:][:, loc[own]])
            for h in range(0, len(tt), 60_000):
                t_, j_ = tt[h:h + 60_000], jj[h:h + 60_000]
                X, names = f26.build(B, t_ + f26.HIST, loc[own][j_])
                assert list(names) == list(M["all_inputs"]), "the base's inputs changed since its model was saved"
                out[t_ + a - g0, sel[j_]] = gb.decision_function(X[:, keep_c])
                del X
            del B
    return out


def r1_scores(D, g0, g1):
    """The base's rule R1: 1 - speed / usual speed where the station is measuring (its formula in m17.py)."""
    c0, c1 = int(D.own[0]), int(D.own[-1]) + 1
    rel = D.own - c0
    parts = []
    for a in range(g0, g1, 3 * DAY):
        b = min(a + 3 * DAY, g1)
        get = lambda n, dt=np.float16: mm(n, dtype=dt, n=D.N)[a:b, c0:c1][:, rel]
        v, u, o = get("speed").astype(np.float32), get("u_speed").astype(np.float32), get("obs", np.uint8)
        with np.errstate(invalid="ignore", divide="ignore"):
            parts.append(np.where((o >= OBS_MIN) & np.isfinite(v), 1.0 - v / u, np.nan).astype(np.float32))
    return np.concatenate(parts, 0)


def cached(path, fn):
    if os.path.exists(path):
        return np.load(path)
    v = fn()
    np.save(path, v)
    return v


def base_gb(D, g0, g1, name="NEW"):
    """Scores of the base's frozen booster that the base saved itself (work/sc_NEW.dat), own stations."""
    F_ = nx.RowFile(os.path.join(BWORK, f"sc_{name}.dat"), np.float32, (D.N,), nx.NT)
    return np.concatenate([F_[a:min(a + 3 * DAY, g1), D.own] for a in range(g0, g1, 3 * DAY)], 0)


def series(D, net_name, net_tag, gb_file, day_b, log=print):
    """Score series for days DAY0..day_b-1 (day_b = 30: November only; 44: with the sealed days).
    Returns {"pos": own-station indices kept (scored at least once by something), "net", "gb", "r1":
    [days * 288, len(pos)] float32}. Booster: days before 21 Nov re-scored here with the base's model and input code
    (the base saved no train-day scores; used only as history for the rolling thresholds); from 21 Nov on, the
    base's own saved scores."""
    t = time.time()
    net = Net()
    net.load_state_dict(torch.load(os.path.join(WORK, f"net_{net_name}_{net_tag}.pt")))
    blocks = [(DAY0, 21), (21, 30), (30, 44)]
    blocks = [(a, b) for a, b in blocks if a < day_b]

    def net_block(a, b):
        sc = D.SC[a * DAY:b * DAY][:, D.own_loc]
        return np.where(sc, score_span(net, D, a * DAY, b * DAY), np.nan).astype(np.float32)

    def gb_block(a, b):
        if a < 21:
            return cached(os.path.join(WORK, f"ser_gb_{D.tag}_{a}_{b}.npy"), lambda: gb_scores(D, gb_file, a * DAY, b * DAY))
        return base_gb(D, a * DAY, b * DAY)

    makers = {"net": lambda a, b: cached(os.path.join(WORK, f"ser_net_{net_name}_{net_tag}_on{D.tag}_{a}_{b}.npy"),
                                         lambda: net_block(a, b)),
              "gb": gb_block, "r1": lambda a, b: r1_scores(D, a * DAY, b * DAY)}
    # pass 1: which stations are ever scored (so that only those columns are kept in memory)
    act = np.zeros(len(D.own), bool)
    for k, mk in makers.items():
        for a, b in blocks:
            act |= np.isfinite(mk(a, b)).any(0)
        log(k, "series ready", round(time.time() - t), "s", flush=True)
    pos = np.nonzero(act)[0]
    out = {"pos": pos}
    for k, mk in makers.items():
        out[k] = np.concatenate([mk(a, b)[:, pos] for a, b in blocks], 0)
    return out


def stack(net, gb, w, norm):
    """w x standardised network + (1 - w) x standardised booster; w = 0 or 1 gives one of them alone."""
    (mn, sn), (mg, sg) = norm["net"], norm["gb"]
    if w == 0:
        return ((gb - mg) / sg).astype(np.float32)
    if w == 1:
        return ((net - mn) / sn).astype(np.float32)
    return (w * (net - mn) / sn + (1 - w) * (gb - mg) / sg).astype(np.float32)


def full(ev, x, pos):
    """[rows, len(pos)] -> [rows, columns of the base's Ev] (NaN elsewhere)."""
    Sc = np.full((x.shape[0], len(ev.cidx)), np.nan, np.float32)
    Sc[:, pos] = x
    return Sc
