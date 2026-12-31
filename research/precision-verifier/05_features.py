"""Candidate steps of a span (first-stage score >= 1.0) with the verifier inputs and the truth labels.

  python 05_features.py val | train | aug | syn
Writes work/cand_<span>.npz (step, sensor, minute, score, head, labels) and work/X_<span>.npy (float32).
`features_block` is the single definition of the inputs; verify.py documents them for the live product.
Every input uses only values known at the step (stamp + 5 minutes) and earlier days."""
import os
import sys
import time
import warnings

import numpy as np

from pc import (WORK, DAY, WEEK, N, CUT, KC, SPANS, Truth, corridor, score_mm, sensors, world_of, write_json)

H = 24                      # steps of history kept in a block (2 hours)
NPOS = 2 * KC + 1
REC_DAYS = 14
LOG_NAMES = ["log_since_any3", "log_since_col3", "log_since_dn10", "log_n_any120"]


def names():
    n = [f"gb{k}" for k in range(6)] + ["gb_max12", "gb_mean12", "run_len", "cand_n24"]
    n += [f"gb_p{k - KC:+d}" for k in range(KC - 3, KC + 4) if k != KC] + ["gbmax3_up1", "gbmax3_dn1"]
    n += ["ncand_cor0", "ncand_cor6", "ncand_cor24", "ncand_dn6", "ncand_up6", "ncand_dn24", "ncand_up24"]
    n += [f"v{k}" for k in (0, 1, 2, 3, 6, 11)] + [f"o{k}" for k in (0, 1, 2, 3, 6, 11)] + [f"q{k}" for k in (0, 1, 2, 3, 6)]
    n += ["pv0", "po0", "pq0", "dv0", "do0", "qr0", "ff", "v_ff", "pv_ff"]
    for nm in ("dv", "dv3", "do", "do3", "qr", "v"):
        n += [f"{nm}_p{k - KC:+d}" for k in range(NPOS)]
    n += [f"dist_p{k:+d}" for k in (-6, -3, -2, -1, 1, 2, 3, 6)]
    n += ["own_slow", "n_dn_slow", "n_up_slow", "head_mi", "tail_mi", "qlen_mi", "n_dn_slow3", "n_up_slow3",
          "qlen3_mi", "grow_up_mph", "grow_dn_mph", "n_slow", "n_slow3", "n_slow6", "qr_past_head", "do_step_head",
          "dv_step_head", "dv_past_head", "slow_since", "slow_since_up1", "slow_since_dn1", "fall5_max",
          "fall5_max_up1", "fall5_max_dn1", "rise_o_max"]
    n += ["rec_valid", "rec_asslow", "rec_slow75", "rec_fall", "rec_min_minus_v"]
    n += ["meas_day", "meas_hr", "meas_hr_up1", "meas_hr_dn1", "rep_v", "rep_q", "rep_o", "q_zero", "leff_ratio",
          "nb_dis", "lone", "n_cor_meas"]
    n += ["tod", "dow", "weekend", "district", "rural", "lanes"]
    return n + LOG_NAMES


NAMES = names()
N_SENSOR = len(NAMES) - len(LOG_NAMES)          # inputs of the main verifier (no log input)


def slow_of(v, pv):
    with np.errstate(invalid="ignore"):
        return (v < 0.75 * pv) | (v < 40.0)


def queue(slow, Dk):
    """slow (n, 13) bool, Dk (n, 13) signed miles -> own, n_dn, n_up, head_mi, tail_mi."""
    own = slow[:, KC]
    n_dn = np.cumprod(slow[:, KC + 1:], 1).sum(1) * own
    n_up = np.cumprod(slow[:, KC - 1::-1], 1).sum(1) * own
    r = np.arange(len(own))
    head = np.nan_to_num(Dk[r, KC + n_dn])
    tail = -np.nan_to_num(Dk[r, KC - n_up])
    return own, n_dn, n_up, head, tail


def features_block(cur, Sc, hist_days, week_V, ti, si, st, C, D, tod, dow):
    """cur: dict V O Q PV PO PQ float32 (H + T, N); Sc: scores, same shape; hist_days: list of V blocks of the 14
    earlier days, each (T + 6, N) starting 4 steps before the same clock; week_V: V of the 7 days before the
    block (2016, N); ti, si: candidate rows (step in block, sensor); st: static per-sensor table.
    Returns X (n, len(NAMES) - 4) and the head sensor of each row."""
    V, O, Q, PV, PO, PQ = (cur[k] for k in ("V", "O", "Q", "PV", "PO", "PQ"))
    T = V.shape[0] - H
    n = len(ti)
    r = H + ti
    Ck = C[si]
    Dk = D[si]
    Cm = np.maximum(Ck, 0)
    none = Ck < 0
    up1, dn1 = Ck[:, KC - 1], Ck[:, KC + 1]
    cols = []
    add = cols.append
    warnings.simplefilter("ignore")
    err = np.seterr(all="ignore")

    def g1(A, lag, c=None):
        if c is None:
            return A[r - lag, si]
        x = A[r - lag, np.maximum(c, 0)].astype(np.float32)
        x[c < 0] = np.nan
        return x

    def gc(A, lag):
        x = A[(r - lag)[:, None], Cm]
        x[none] = np.nan
        return x

    def lags(A, c=None, L=12):
        return np.stack([g1(A, k, c) for k in range(L)], 1)

    # ---- first-stage scores
    cand = Sc >= CUT
    gb = lags(Sc)
    for k in range(6):
        add(gb[:, k])
    add(np.nanmax(gb, 1)); add(np.nanmean(gb, 1))
    cl = np.stack([cand[r - k, si] for k in range(H)], 1)
    add(np.cumprod(cl, 1).sum(1)); add(cl.sum(1))
    gbc = gc(Sc, 0)
    for k in range(KC - 3, KC + 4):
        if k != KC:
            add(gbc[:, k])
    for c in (up1, dn1):
        add(np.nanmax(np.stack([g1(Sc, k, c) for k in range(3)], 1), 1))
    cc = np.stack([cand[(r - k)[:, None], Cm] & ~none for k in range(H)], 2)      # (n, 13, 24)
    add(cc[:, :, 0].sum(1)); add(cc[:, :, :6].sum((1, 2))); add(cc[:, :, 6:].sum((1, 2)))
    add(cc[:, KC + 1:, :6].sum((1, 2))); add(cc[:, :KC, :6].sum((1, 2)))
    add(cc[:, KC + 1:, 6:].sum((1, 2))); add(cc[:, :KC, 6:].sum((1, 2)))
    del cc
    # ---- own station
    vl, ol, ql = lags(V), lags(O), lags(Q)
    for k in (0, 1, 2, 3, 6, 11):
        add(vl[:, k])
    for k in (0, 1, 2, 3, 6, 11):
        add(ol[:, k])
    for k in (0, 1, 2, 3, 6):
        add(ql[:, k])
    pv0, po0, pq0 = g1(PV, 0), g1(PO, 0), g1(PQ, 0)
    ff = st["ff"][si]
    add(pv0); add(po0); add(pq0); add(vl[:, 0] - pv0); add(ol[:, 0] - po0); add(ql[:, 0] / (pq0 + 1.0))
    add(ff); add(vl[:, 0] / ff); add(pv0 / ff)
    # ---- corridor
    vc, pvc, oc, poc, qc, pqc = gc(V, 0), gc(PV, 0), gc(O, 0), gc(PO, 0), gc(Q, 0), gc(PQ, 0)
    vc3, pvc3, oc3, poc3 = gc(V, 3), gc(PV, 3), gc(O, 3), gc(PO, 3)
    dvc, qrc = vc - pvc, qc / (pqc + 1.0)
    for A in (dvc, vc3 - pvc3, oc - poc, oc3 - poc3, qrc, vc):
        for k in range(NPOS):
            add(A[:, k])
    for k in (-6, -3, -2, -1, 1, 2, 3, 6):
        add(Dk[:, KC + k])
    # ---- queue summary
    s0, s3, s6 = slow_of(vc, pvc), slow_of(vc3, pvc3), slow_of(gc(V, 6), gc(PV, 6))
    own, n_dn, n_up, head, tail = queue(s0, Dk)
    _, n_dn3, n_up3, head3, tail3 = queue(s3, Dk)
    add(own); add(n_dn); add(n_up); add(head); add(tail); add(head + tail)
    add(n_dn3); add(n_up3); add(head3 + tail3); add((tail - tail3) * 4.0); add((head - head3) * 4.0)
    add(s0.sum(1)); add(s3.sum(1)); add(s6.sum(1))
    rr = np.arange(n)
    hk = KC + n_dn                                               # corridor position of the head
    past = np.minimum(hk + 1, NPOS - 1)
    ok = hk + 1 < NPOS
    add(np.where(ok, qrc[rr, past], np.nan)); add(np.where(ok, oc[rr, hk] - oc[rr, past], np.nan))
    add(np.where(ok, vc[rr, past] - vc[rr, hk], np.nan)); add(np.where(ok, dvc[rr, past], np.nan))
    head_s = Ck[rr, hk]
    pvl = lags(PV)
    add(np.cumprod(slow_of(vl, pvl), 1).sum(1))
    fall = [np.nanmax(vl[:, 1:7] - vl[:, 0:6], 1)]
    for c in (up1, dn1):
        vn = lags(V, c)
        add(np.cumprod(slow_of(vn, lags(PV, c)), 1).sum(1))
        fall.append(np.nanmax(vn[:, 1:7] - vn[:, 0:6], 1))
    for f in fall:
        add(f)
    add(np.nanmax(ol[:, 0:6] - ol[:, 1:7], 1))
    # ---- recurrence at this clock on the 14 earlier days
    v0 = vl[:, 0]
    valid = np.zeros(n, np.float32)
    asslow, slow75, fallc = valid.copy(), valid.copy(), valid.copy()
    mn = np.full(n, np.nan, np.float32)
    for Vd in hist_days:
        j = ti + 4
        x = np.fmin(np.fmin(Vd[j - 1, si], Vd[j, si]), Vd[j + 1, si])
        f = np.full(n, np.nan, np.float32)
        for e in range(5):                                       # 10-minute fall ending at clock -2 .. +2 steps
            f = np.fmax(f, Vd[ti + e, si] - Vd[ti + e + 2, si])
        valid += np.isfinite(x)
        asslow += x <= v0 + 5.0
        slow75 += x < 0.75 * ff
        fallc += f >= 8.0
        mn = np.fmin(mn, x)
    den = np.maximum(valid, 1.0)
    add(valid); add(asslow / den); add(slow75 / den); add(fallc / den); add(mn - v0)
    # ---- sensor health
    fin = np.isfinite(np.vstack([week_V[-DAY:], V[H:]]))
    cs = np.vstack([np.zeros((1, N), np.int32), np.cumsum(fin, 0, dtype=np.int32)])
    add((cs[ti + DAY + 1, si] - cs[ti + 1, si]) / float(DAY))
    del cs, fin
    add(np.isfinite(vl).mean(1))
    for c in (up1, dn1):
        add(np.where(c >= 0, np.isfinite(lags(V, c)).mean(1), np.nan))
    add((vl[:, 1:] == vl[:, :-1]).sum(1)); add((ql[:, 1:] == ql[:, :-1]).sum(1)); add((ol[:, 1:] == ol[:, :-1]).sum(1))
    add((ql == 0).sum(1))
    add(np.log((v0 * ol[:, 0] / (ql[:, 0] + 0.5) + 1e-4) / (pv0 * po0 / (pq0 + 0.5) + 1e-4)))
    nbm = np.nanmean(dvc[:, (KC - 1, KC + 1)], 1)
    add(dvc[:, KC] - nbm)
    add((np.abs(dvc[:, KC - 1]) < 5) & (np.abs(dvc[:, KC + 1]) < 5) & (dvc[:, KC] < -15))
    add(np.isfinite(vc).sum(1))
    # ---- context
    add(tod[ti]); add(dow[ti]); add(dow[ti] >= 5); add(st["district"][si]); add(st["rural"][si]); add(st["lanes"][si])
    np.seterr(**err)
    X = np.empty((n, len(cols)), np.float32)
    for j, c in enumerate(cols):
        X[:, j] = c
    return X, head_s


def free_speed(week_V):
    """85th percentile of the measured speed in the 7 days before the block (NaN under one day of values)."""
    x = np.sort(week_V, 0)                                        # NaN last
    cnt = np.isfinite(x).sum(0)
    ff = x[np.floor(0.85 * np.maximum(cnt - 1, 0)).astype(int), np.arange(x.shape[1])]
    ff[cnt < DAY] = np.nan
    return ff


def labels(truth, s, head, ta):
    o = {"la": truth.has("any3", s, ta, -30, 60), "lb": truth.has("col3", s, ta, -30, 60),
         "lc": truth.has("c", s, ta, -30, 5), "ld": truth.has("d", head, ta, -120, 60),
         "la_pre": truth.has("any3", s, ta, -30, 0)}
    cha, chb, chad = np.zeros(len(s), np.uint8), np.zeros(len(s), np.uint8), np.zeros(len(s), np.uint8)
    for k in (-3, -2, -1, 1, 2, 3):
        a_k = truth.has("any3", s, ta + k * 10080, -30, 60)
        cha += a_k
        chb += truth.has("col3", s, ta + k * 10080, -30, 60)
        chad += a_k | truth.has("d", head, ta + k * 10080, -120, 60)
    o["cha"], o["chb"], o["chad"] = cha, chb, chad
    o["dta"] = truth.nearest("any3", s, ta, -30, 60).astype(np.float32)   # logged minute minus event time
    o["dtb"] = truth.nearest("col3", s, ta, -30, 60).astype(np.float32)
    return o


def log_inputs(truth, s, ta):
    K = truth.z["K_any3"]
    base = s.astype(np.int64) * 1_000_000 + ta
    n120 = np.searchsorted(K, base, "right") - np.searchsorted(K, base - 120, "left")
    return np.c_[truth.since("any3", s, ta), truth.since("col3", s, ta), truth.since("d", s, ta), n120].astype(np.float32)


def main(span):
    wn, g0, g1 = SPANS[span]
    w = world_of(span)
    wh = w.hist
    s = sensors()
    C, D = corridor(s)
    truth = Truth()
    S = score_mm(span)
    mask = np.load(os.path.join(WORK, "syn_mask.npy"), mmap_mode="r") if span == "syn" else None
    st = {"district": s.district.values.astype(np.float32), "rural": s.rural.values.astype(np.float32),
          "lanes": s.lanes.values.astype(np.float32)}
    Xs, meta = [], {k: [] for k in ("g", "s", "score", "head")}
    dow0 = w.epoch.dayofweek
    t0 = time.time()
    for a in range(g0, g1, DAY):
        b = a + DAY
        Sc = np.full((H + DAY, N), np.nan, np.float32)
        lo = max(a - H, g0)
        Sc[lo - (a - H):] = S[lo - g0:b - g0]
        c0 = Sc[H:] >= CUT
        if mask is not None:
            c0 &= np.asarray(mask[a - g0:b - g0])
        ti, si = np.nonzero(c0)
        if not len(ti):
            continue
        cur = {k: w.blk(k, a - H, b) for k in ("V", "O", "Q", "PV", "PO", "PQ")}
        week_V = wh.blk("V", a - WEEK, a)
        st["ff"] = free_speed(week_V)
        hist_days = [wh.blk("V", a - DAY * d - 4, b - DAY * d + 2) for d in range(1, REC_DAYS + 1)]
        g = np.arange(a, b)
        X, head = features_block(cur, Sc, hist_days, week_V, ti, si, st, C, D, (g % DAY).astype(np.float32),
                                 ((dow0 + g // DAY) % 7).astype(np.float32))
        Xs.append(X)
        meta["g"].append(a + ti); meta["s"].append(si); meta["score"].append(Sc[H + ti, si]); meta["head"].append(head)
        if ((a - g0) // DAY) % 5 == 0:
            print(span, "day", (a - g0) // DAY, "rows", sum(len(x) for x in Xs), round(time.time() - t0), "s", flush=True)
    m = {k: np.concatenate(v) for k, v in meta.items()}
    X = np.vstack(Xs)
    del Xs
    m["ta"] = w.tabs(m["g"])
    X = np.hstack([X, log_inputs(truth, m["s"], m["ta"])])
    assert X.shape[1] == len(NAMES), (X.shape, len(NAMES))
    m.update(labels(truth, m["s"], m["head"], m["ta"]))
    np.save(os.path.join(WORK, f"X_{span}.npy"), X)
    np.savez(os.path.join(WORK, f"cand_{span}.npz"), **m)
    write_json(os.path.join(WORK, "feature_names.json"), NAMES)
    if span != "aug":                                             # nothing is read from the sealed month here
        print(span, "candidate steps", len(X), "inputs", X.shape[1], "share (a)", round(float(m["la"].mean()), 4),
              "(b)", round(float(m["lb"].mean()), 4), "(c)", round(float(m["lc"].mean()), 4), "(d)",
              round(float(m["ld"].mean()), 4), "seconds", round(time.time() - t0))
    else:
        print("aug candidate steps written", len(X))


def relabel(span):
    """Recompute the truth labels of an existing candidate table (inputs untouched)."""
    p = os.path.join(WORK, f"cand_{span}.npz")
    z = np.load(p)
    m = {k: z[k] for k in ("g", "s", "score", "head", "ta")}
    m.update(labels(Truth(), m["s"], m["head"], m["ta"]))
    np.savez(p, **m)


if __name__ == "__main__":
    if sys.argv[1] == "relabel":
        relabel(sys.argv[2])
    else:
        main(sys.argv[1])
