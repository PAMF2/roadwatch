"""Reinforcement-learning stage (plan.md sections 9-11): when to raise the alarm. Fitted Q-iteration with trees."""
import os
import pickle
import time

import numpy as np

from common import (Store, WORK, NT, DAY, WEEK, LEAD, D_MAIN, PRE_MIN, POST_MIN, span_idx, _g, features,
                    alarm_window, write_json)

C_GRID = (0.003, 0.006, 0.012, 0.025, 0.05, 0.1)
M_MULT = (-0.5, -0.25, 0.0, 0.25, 0.5, 1.0, 2.0, 4.0)
PERS = ((1, 1), (2, 2), (2, 3), (3, 3), (2, 4), (3, 4), (4, 4), (3, 6), (4, 6))
GAMMA, K_ITERS, REFR, TAU_CAP = 0.9, 8, 7, 72
EP_LEN, EP_TAIL = 72, 8
N_OTHER = 2500
SEED = 0
BUCKET = np.zeros(TAU_CAP + 1, np.int64)
for _b, (_lo, _hi) in enumerate(((7, 7), (8, 9), (10, 12), (13, 18), (19, 36), (37, 71), (72, 72))):
    BUCKET[_lo:_hi + 1] = _b
NB = 7


def crossfit_scores(st):
    """GB score on the train span, each month scored by a GB fitted on the other three months. [i1_train, N]."""
    p = os.path.join(WORK, "score_train_GBcv.npy")
    if os.path.exists(p):
        return np.load(p)
    from sklearn.ensemble import HistGradientBoostingClassifier
    z = np.load(os.path.join(WORK, "train_rows.npz"))
    ti, si, y = z["ti"], z["si"], z["y"]
    i0, i1 = span_idx("train")
    edges = [0, 31 * DAY, 59 * DAY, 90 * DAY, 120 * DAY]
    X = features(st, ti, si, True)
    S = np.full((i1, st.N), np.nan, np.float32)
    part = os.path.join(WORK, "score_train_GBcv_part{}.npy")
    for m in range(4):
        a, b = edges[m], edges[m + 1]
        if os.path.exists(part.format(m)):
            S[a:b] = np.load(part.format(m))
            continue
        t = time.time()
        keep = (ti < a) | (ti >= b)
        gb = HistGradientBoostingClassifier(learning_rate=0.06, max_iter=400, max_leaf_nodes=31, min_samples_leaf=200,
                                            l2_regularization=1.0, early_stopping=False, random_state=SEED)
        gb.fit(X[keep], y[keep])
        for c0 in range(a, b, 1440):
            c1 = min(c0 + 1440, b)
            tt = np.repeat(np.arange(c0, c1), st.N)
            ss = np.tile(np.arange(st.N), c1 - c0)
            S[c0:c1] = gb.decision_function(features(st, tt, ss, True)).reshape(c1 - c0, st.N)
        np.save(part.format(m), S[a:b])
        print("cross-fit month", m + 1, round(time.time() - t), "s", flush=True)
    S[np.isnan(st.V[:i1])] = np.nan
    np.save(p, S)
    for m in range(4):
        os.remove(part.format(m))
    return S


def score_grid(st, span):
    """Full-grid [NT, N] GB score, NaN outside what the span may see."""
    SC = np.full((NT, st.N), np.nan, np.float32)
    if span == "train":
        s = crossfit_scores(st)
        SC[:s.shape[0]] = s
    else:
        from report import detector_scores
        i0, i1 = span_idx(span)
        SC[i0 - LEAD:i1] = detector_scores(st, "GB", span)
    return SC


def rl_features(st, SC, ti, si):
    """State without the time-since-last-alarm band (appended by q_tables)."""
    import warnings
    warnings.simplefilter("ignore", RuntimeWarning)
    S, V, R = st.sensors, st.V, st.R
    s = np.stack([_g(SC, ti, si, l) for l in range(6)], 1)
    up1, dn1, up2, dn2 = (S[k].values[si] for k in ("up1", "dn1", "up2", "dn2"))
    r = {l: _g(R, ti, si, l) for l in (0, 1, 2, 3, 6, 11)}
    v = np.stack([_g(V, ti, si, l) for l in range(6)], 1)
    u0 = _g(st.U, ti, si)
    rdn, rup = _g(R, ti, dn1), _g(R, ti, up1)
    tod = (ti % DAY) * (2 * np.pi / DAY)
    dow = ((ti // DAY) + 6) % 7
    cols = [s[:, j] for j in range(6)] + [s[:, 0] - s[:, 1], s[:, 0] - s[:, 2], s[:, 0] - np.nanmax(s[:, 1:], 1),
            _g(SC, ti, up1), _g(SC, ti, up1, 1), _g(SC, ti, dn1), _g(SC, ti, dn1, 1), _g(SC, ti, up2), _g(SC, ti, dn2)]
    cols += [r[l] for l in (0, 1, 2, 3, 6, 11)] + [v[:, 0], v[:, 0] - v[:, 2], u0,
             (v[:, 0] - u0) / st.spread[ti % WEEK, si], np.nanmin(v, 1), r[0] - rdn, rup - rdn,
             np.sin(tod), np.cos(tod), (dow >= 5).astype(np.float32)]
    return np.stack(cols, 1).astype(np.float32)


def reward_arrays(st):
    """Full grid: reward of an alarm inside a positive window (0 elsewhere) and the collision it belongs to."""
    p = os.path.join(WORK, "rl_reward.npz")
    if os.path.exists(p):
        z = np.load(p)
        return z["rp"], z["cid"]
    rp = np.zeros((NT, st.N), np.float32)
    cid = np.full((NT, st.N), -1, np.int32)
    ci, si, _ = st.near_pairs(D_MAIN)
    tc = st.coll.tmin.values
    for c, s in zip(ci, si):
        lo, hi = alarm_window(tc[c], PRE_MIN, POST_MIN)
        for i in range(max(lo, 0), min(hi, NT - 1) + 1):
            a = 5.0 * (i + 1)
            r = 1.0 - 0.8 * max(0.0, a - tc[c]) / 30.0
            if r > rp[i, s]:
                rp[i, s], cid[i, s] = r, c
    np.savez(p, rp=rp, cid=cid)
    return rp, cid


def q_tables(models, X):
    """[rows, 7] value of each action for each band of time since the last alarm."""
    n = X.shape[0]
    if models is None:
        return np.zeros((n, NB), np.float32), np.zeros((n, NB), np.float32)
    qa, qs = np.empty((n, NB), np.float32), np.empty((n, NB), np.float32)
    Xb = np.concatenate([X, np.zeros((n, 1), np.float32)], 1)
    for b in range(NB):
        Xb[:, -1] = b
        qa[:, b] = models[0].predict(Xb)
        qs[:, b] = models[1].predict(Xb)
    return qa, qs


def rollout(D, m=0.0, rng=None, eps_alarm=0.0, eps_skip=0.0):
    """D: [units, steps, 7] advantage of alarm over silence (-inf = no alarm possible).
    Returns alarms [units, steps] and tau [units, steps] (steps since the unit's last alarm, before acting)."""
    E, L, _ = D.shape
    tau = np.full(E, TAU_CAP)
    A = np.zeros((E, L), bool)
    T = np.zeros((E, L), np.int16)
    ar = np.arange(E)
    for l in range(L):
        d = D[ar, l, BUCKET[tau]]
        can = tau >= REFR
        a = (d > m) & can
        if rng is not None:
            a &= rng.random(E) >= eps_skip
            a |= can & np.isfinite(d) & (rng.random(E) < eps_alarm)
        A[:, l] = a
        T[:, l] = tau
        tau = np.where(a, 1, np.minimum(tau + 1, TAU_CAP))
    return A, T


def episodes(st):
    Y = st.labels()
    i0, i1 = span_idx("train")
    starts = np.arange(i0 + EP_LEN, i1 - EP_LEN - EP_TAIL, EP_LEN)
    pos = np.stack([(Y[s:s + EP_LEN] == 1).any(0) for s in starts])        # [blocks, N]
    pe, ps = np.nonzero(pos)
    oe, os_ = np.nonzero(~pos)
    rng = np.random.default_rng(SEED)
    k = rng.choice(len(oe), N_OTHER, replace=False)
    st_ = np.r_[starts[pe], starts[oe[k]]]
    se = np.r_[ps, os_[k]]
    w = np.r_[np.ones(len(pe)), np.full(N_OTHER, len(oe) / N_OTHER)]
    return st_, se, w.astype(np.float32)


def fit_policy(st, c, log=print):
    """Fitted Q-iteration for one false-alarm cost c. Saves the two regressors of the last iteration."""
    p = os.path.join(WORK, f"rl_c{c}.pkl")
    if os.path.exists(p):
        return
    from sklearn.ensemble import HistGradientBoostingRegressor
    t0 = time.time()
    SC = score_grid(st, "train")
    rp, cid = reward_arrays(st)
    clear = ~st.buffer_mask()
    start, sens, w = episodes(st)
    E, L = len(start), EP_LEN + EP_TAIL
    ti = (start[:, None] + np.arange(L)[None]).ravel()
    si = np.repeat(sens, L)
    X = rl_features(st, SC, ti, si)
    TI, SI = ti.reshape(E, L), si.reshape(E, L)
    RP, CID, CL = rp[TI, SI], cid[TI, SI], clear[TI, SI]
    CIDprev = cid[TI - REFR, SI]
    dead = np.isnan(st.V[TI, SI])
    rng = np.random.default_rng(SEED + int(c * 1e6))
    # behaviour of iteration 1: a threshold on the GB score, a random level per stretch
    sc0 = SC[TI, SI]
    qs_ = np.nanquantile(SC[:span_idx("train")[1]], [0.9, 0.97, 0.99, 0.997, 0.999, 0.9997])
    thr = rng.choice(qs_, E)
    D0 = np.repeat((sc0 - thr[:, None])[:, :, None], NB, 2)
    D0[np.isnan(D0)] = -np.inf
    A0, T0_ = rollout(D0, 0.0, rng, eps_alarm=0.01)

    def rows_of(T):
        e, l = np.nonzero((T[:, :EP_LEN] >= REFR) & ~dead[:, :EP_LEN])
        return e, l, T[e, l].astype(np.int64)

    base = rows_of(T0_)
    models = None
    Qa = np.zeros((E, L, NB), np.float32)
    Qs = np.zeros((E, L, NB), np.float32)
    for it in range(K_ITERS):
        if it == 0:
            e, l, tau = base
        else:
            D = Qa - Qs
            D[dead] = -np.inf
            A1, T1 = rollout(D, 0.0, rng, eps_alarm=0.005, eps_skip=0.1)
            e1, l1, tau1 = rows_of(T1)
            e, l, tau = np.r_[base[0], e1], np.r_[base[1], l1], np.r_[base[2], tau1]
        b = BUCKET[tau]
        Vt = np.maximum(Qa, Qs)
        Vt = np.where(dead[:, :, None], Qs, Vt)
        dup = (b == 0) & (CID[e, l] >= 0) & (CID[e, l] == CIDprev[e, l])
        r = np.where(RP[e, l] > 0, np.where(dup, 0.0, RP[e, l]), np.where(CL[e, l], -c, 0.0))
        ya = r + GAMMA ** REFR * Vt[e, l + REFR, 0]
        ys = GAMMA * Vt[e, l + 1, BUCKET[np.minimum(tau + 1, TAU_CAP)]]
        Xr = np.concatenate([X[e * L + l], b[:, None].astype(np.float32)], 1)
        new = []
        for yy in (ya, ys):
            g = HistGradientBoostingRegressor(learning_rate=0.1, max_iter=80, max_leaf_nodes=31, min_samples_leaf=200,
                                              l2_regularization=1.0, early_stopping=False, random_state=SEED)
            g.fit(Xr, yy, sample_weight=w[e])
            new.append(g)
        models = new
        qa, qs = q_tables(models, X)
        qa, qs = qa.reshape(E, L, NB), qs.reshape(E, L, NB)
        delta = float(np.abs((qa - qs) - (Qa - Qs)).mean())
        Qa, Qs = qa, qs
        D = Qa - Qs
        D[dead] = -np.inf
        Ag, _ = rollout(D, 0.0)
        Ag = Ag[:, :EP_LEN]
        ww = w[:, None]
        hit = (Ag & (RP[:, :EP_LEN] > 0))
        fal = (Ag & CL[:, :EP_LEN] & (RP[:, :EP_LEN] == 0))
        log(f"c={c} iter {it + 1}/{K_ITERS} rows {len(e)} mean|change in advantage| {delta:.5f} | greedy on train "
            f"stretches (in-sample): alarms in positive windows {int(hit.sum())}, weighted false alarms per sensor per "
            f"day {float((fal * ww).sum() / (ww.sum() * EP_LEN / DAY)):.3f} | {round(time.time() - t0)} s")
    with open(p, "wb") as f:
        pickle.dump(models, f)


def policy_advantage(st, span, c):
    """[N, LEAD + steps, 7] advantage table on a span (float16 cache)."""
    p = os.path.join(WORK, f"rlD_{span}_{c}.npy")
    if os.path.exists(p):
        return np.load(p).astype(np.float32)
    if span == "test" and os.environ.get("T4H_TEST_OPEN") != "1":
        raise RuntimeError("the test span is opened only by 04_test.py")
    with open(os.path.join(WORK, f"rl_c{c}.pkl"), "rb") as f:
        models = pickle.load(f)
    SC = score_grid(st, span)
    i0, i1 = span_idx(span)
    i0 -= LEAD
    D = np.empty((st.N, i1 - i0, NB), np.float32)
    for a in range(i0, i1, 1440):
        b = min(a + 1440, i1)
        ti = np.repeat(np.arange(a, b), st.N)
        si = np.tile(np.arange(st.N), b - a)
        qa, qs = q_tables(models, rl_features(st, SC, ti, si))
        D[:, a - i0:b - i0] = (qa - qs).reshape(b - a, st.N, NB).transpose(1, 0, 2)
    D[np.isnan(st.V[i0:i1]).T] = -np.inf
    np.save(p, D.astype(np.float16))
    return np.load(p).astype(np.float32)


def policy_alarms(D, m):
    """[LEAD + steps, N] float32 0/1 matrix, usable as a score with threshold 0.5."""
    A, _ = rollout(D, m)
    return A.T.astype(np.float32)
