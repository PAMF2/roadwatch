"""Verifier: fitting, scoring and the standard evaluation of a score on a span (used by 06, 07, 08, 09)."""
import importlib
import os
import time

import numpy as np

from pc import WORK, WEEK, THREADS, write_json
from pe import Ctx, RECALL_PTS, at_recall, compare, curve_rows, grid, stack

F = importlib.import_module("05_features")
NAMES, N_SENSOR = F.NAMES, F.N_SENSOR
PARAMS = dict(objective="binary", learning_rate=0.06, num_leaves=63, min_data_in_leaf=200, lambda_l2=1.0,
              feature_fraction=0.6, max_bin=63, num_threads=THREADS, verbose=-1, seed=1)
ROUNDS = 300


def load(span):
    return Ctx(span), np.load(os.path.join(WORK, f"X_{span}.npy"), mmap_mode="r")


CONTEXT = ("tod", "dow", "weekend", "district", "rural", "lanes", "pv0", "po0", "pq0", "ff", "dist_p")
NC = np.array([j for j, n in enumerate(NAMES[:N_SENSOR]) if not n.startswith(CONTEXT)])    # inputs of the 'nc' variant


def cols_of(ncol):
    """ncol: number of leading columns, or an array of column indices."""
    return np.arange(ncol) if np.isscalar(ncol) else np.asarray(ncol)


def take(X, idx, ncol):
    c = cols_of(ncol)
    out = np.empty((len(idx), len(c)), np.float32)
    for a in range(0, len(idx), 200000):
        out[a:a + 200000] = np.asarray(X[idx[a:a + 200000]])[:, c]
    return out


def fit(X, y, idx=None, ncol=N_SENSOR, weight=None, rounds=None, extra=None):
    """extra: a tuple (X2, y2, w2[, g2]) or a list of them: rows appended (July, synthetic). Filled in chunks
    into one matrix, so the peak memory is the matrix itself."""
    import lightgbm as lgb
    idx = np.arange(len(y)) if idx is None else np.sort(idx)
    c = cols_of(ncol)
    extras = [] if extra is None else (extra if isinstance(extra, list) else [extra])
    n = len(idx) + sum(len(e[1]) for e in extras)
    A = np.empty((n, len(c)), np.float32)
    yy = np.empty(n, np.float32)
    ww = np.ones(n, np.float32)
    for a in range(0, len(idx), 100000):
        b = min(a + 100000, len(idx))
        A[a:b] = np.asarray(X[idx[a:b]])[:, c]
    yy[:len(idx)] = y[idx]
    if weight is not None:
        ww[:len(idx)] = weight[idx]
    p = len(idx)
    for e in extras:
        X2, y2, w2 = e[0], e[1], e[2]
        for a in range(0, len(y2), 100000):
            b = min(a + 100000, len(y2))
            A[p + a:p + b] = np.asarray(X2[a:b])[:, c]
        yy[p:p + len(y2)] = y2
        ww[p:p + len(y2)] = w2
        p += len(y2)
    d = lgb.Dataset(A, label=yy, weight=ww, feature_name=[NAMES[j] for j in c], free_raw_data=True, params=dict(PARAMS))
    d.construct()
    del A
    return lgb.train(PARAMS, d, rounds or ROUNDS)


def predict(bst, X, ncol=N_SENSOR, idx=None):
    n = len(X) if idx is None else len(idx)
    out = np.empty(n, np.float32)
    for a in range(0, n, 200000):
        rows = slice(a, a + 200000) if idx is None else idx[a:a + 200000]
        out[a:a + 200000] = bst.predict(np.asarray(X[rows])[:, cols_of(ncol)], raw_score=True, num_threads=THREADS)
    return out


def oof(X, y, g, idx=None, ncol=N_SENSOR, weight=None, extra=None):
    """Out-of-fold scores of every row: odd / even weeks. idx = rows allowed for training. Extra rows with a
    step array (4th element) follow the same folds; those without (July) are always in."""
    fold = (g // WEEK) % 2
    idx = np.arange(len(y)) if idx is None else idx
    extras = [] if extra is None else (extra if isinstance(extra, list) else [extra])
    out = np.empty(len(y), np.float32)
    for f in (0, 1):
        ex = []
        for e in extras:
            if len(e) > 3 and e[3] is not None:
                m = (e[3] // WEEK) % 2 != f
                ex.append((e[0][m], e[1][m], e[2][m]))
            else:
                ex.append(e[:3])
        bst = fit(X, y, idx[fold[idx] != f], ncol, weight, extra=ex or None)
        rows = np.nonzero(fold == f)[0]
        out[rows] = predict(bst, X, ncol, rows)
    return out


def evaluate(ctx, score, name=None, k=60):
    """Curve of a score on a span: fired = score >= threshold. Saved for the figure and the comparisons."""
    ths = grid(score, 30, None, k)
    cur = ctx.curve(score, ths)
    st = stack(cur)
    den = ctx.den["col_cov"]
    o = {"ths": ths, "st": st, "cur": cur,
         "fixed": {kk: at_recall(st, den, kk).tolist() for kk in ("la", "lb", "lc", "ld")}}
    if name:
        np.savez(os.path.join(WORK, f"curve_{ctx.span}_{name}.npz"), ths=ths, **st)
    return o


def load_curve(span, name):
    z = np.load(os.path.join(WORK, f"curve_{span}_{name}.npz"))
    return {"ths": z["ths"], "st": {k: z[k] for k in z.files if k != "ths"}}


def versus(ctx, base, new):
    """Paired day-bootstrap, new minus base, precision (a) and (b) at the fixed found shares."""
    return {"la": compare(ctx, base["st"], new["st"], "la"), "lb": compare(ctx, base["st"], new["st"], "lb")}


def md_fixed(rows):
    """rows: list of (name, eval dict, versus dict or None)."""
    L = ["| stage | " + " | ".join(f"(a) at {100 * p:.0f}% found" for p in RECALL_PTS) + " | "
         + " | ".join(f"(b) at {100 * p:.0f}%" for p in RECALL_PTS) + " | (a) at 5% minus reference [interval] | (b) at 5% minus reference |",
         "|---|" + "---|" * (2 * len(RECALL_PTS) + 2)]

    def pc(v):
        return "-" if not np.isfinite(v) else f"{100 * v:.1f}%"

    for name, e, vs in rows:
        d = ""
        d2 = ""
        if vs is not None:
            i = RECALL_PTS.index(0.05)
            d = f"{100 * vs['la']['diff'][i]:+.1f} [{100 * vs['la']['lo'][i]:+.1f}, {100 * vs['la']['hi'][i]:+.1f}]"
            d2 = f"{100 * vs['lb']['diff'][i]:+.1f} [{100 * vs['lb']['lo'][i]:+.1f}, {100 * vs['lb']['hi'][i]:+.1f}]"
        L.append(f"| {name} | " + " | ".join(pc(v) for v in e["fixed"]["la"]) + " | "
                 + " | ".join(pc(v) for v in e["fixed"]["lb"]) + f" | {d} | {d2} |")
    return "\n".join(L)


def fire_rows(ctx, score, th, rule="plain"):
    """Fired candidate rows of a firing rule: 'plain' = score >= th; 'k2' / 'k3' = for k steps in a row,
    one fire per episode (08_policy.py)."""
    if rule == "plain":
        return np.nonzero(score >= th)[0]
    pol = importlib.import_module("08_policy")
    o, ep, pos, since = pol.episodes(ctx.c["s"], ctx.c["g"])
    return np.sort(o[pol.kin_row(score[o], ep, pos, ctx.c["g"][o], th, int(rule[1:]))])


def rule_curve(ctx, score, rule="plain", k=120, name=None):
    ths = grid(score, 30, None, k)
    cur = [ctx.measure(ctx.events(fire_rows(ctx, score, th, rule))) for th in ths]
    st = stack(cur)
    if name:
        np.savez(os.path.join(WORK, f"curve_{ctx.span}_{name}.npz"), ths=ths, **st)
    return {"ths": ths, "cur": cur, "st": st}


def july(head="a"):
    """The July 2024 candidate steps as extra training rows (plan addition 2), or None if not adopted."""
    if not os.path.exists(os.path.join(WORK, "july.json")):
        return None
    z = np.load(os.path.join(WORK, "cand_jul.npz"))
    y = {"a": z["la"], "b": z["lb"], "ad": z["la"] | z["ld"]}[head]
    return (np.load(os.path.join(WORK, "X_jul.npy"), mmap_mode="r"), y, np.ones(len(y), np.float32))


def variant(name=None):
    """File suffix and input columns of a verifier variant ('ctx' = all sensor inputs, 'nc' = no context).
    Default: the main one chosen by 06e_choose.py. '_j' = fitted with the July rows too."""
    import json
    if name is None:
        name = json.load(open(os.path.join(WORK, "main.json")))["main"]
    j = "_j" if os.path.exists(os.path.join(WORK, "july.json")) else ""
    return {"name": name, "suffix": ("" if name == "ctx" else "_nc") + j, "cols": np.arange(N_SENSOR) if name == "ctx" else NC}
