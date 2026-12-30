"""Library of reusable parts for candidates. APPEND ONLY: a function is never changed once a scored candidate
uses it (new versions get a new name). Everything here reads only rows at or before the row it writes."""
import warnings

import numpy as np

warnings.simplefilter("ignore", RuntimeWarning)
OBS_MIN = 50
DAY = 288


# ------------------------------------------------------------------ basic causal tools (round 0)
def lag(A, l):
    """Row t of the result = row t - l of A (l >= 0). First l rows NaN."""
    assert l >= 0
    if l == 0:
        return A
    out = np.full(A.shape, np.nan, np.float32)
    out[l:] = A[:len(A) - l]
    return out


def past(A, w, how, start=0):
    """Statistic over the rows t-start-w+1 .. t-start (w steps, NaN ignored). how: mean, min, max."""
    acc, cnt = None, None
    for l in range(start, start + w):
        x = lag(A, l)
        if how == "mean":
            v = np.isfinite(x)
            acc = np.where(v, x, 0.0) if acc is None else acc + np.where(v, x, 0.0)
            cnt = v.astype(np.float32) if cnt is None else cnt + v
        elif how == "min":
            acc = x.copy() if acc is None else np.fmin(acc, x)
        else:
            acc = x.copy() if acc is None else np.fmax(acc, x)
    if how == "mean":
        return (acc / np.where(cnt > 0, cnt, np.nan)).astype(np.float32)
    return acc


def nbr(A, idx):
    """Columns of the neighbour stations (idx = local column or -1): NaN where there is none."""
    out = A[:, np.maximum(idx, 0)].copy()
    out[:, idx < 0] = np.nan
    return out


def scorable(meas):
    """The base's rule: measuring now and on at least 9 of the 12 steps before."""
    c = np.cumsum(meas, axis=0, dtype=np.int32)
    prev12 = np.zeros_like(c)
    prev12[1:] = c[:-1]
    prev12[13:] -= c[:-13]
    s = meas & (prev12 >= 9)
    s[:12] = False
    return s


class Frame:
    """Rows a..b-1 of a view with ctx rows of context before them (NaN where the view has no earlier rows).
    f.x(name): float32 [ctx + b - a, n], NaN where the station is not measuring (raw=True keeps imputed values).
    Every array a candidate derives is cut back with f.cut(A) -> [b - a, n_own]."""

    def __init__(self, view, a, b, ctx):
        self.view, self.a, self.b, self.ctx = view, a, b, ctx
        self.lo = a - ctx
        self.S = view.S
        self.own = view.own
        self._c = {}
        self.meas = self._load("obs") >= OBS_MIN
        self.step = np.arange(view.g0 + self.lo, view.g0 + b)

    def _load(self, name):
        x = self.view.get(name, max(self.lo, 0), self.b)
        if self.lo < 0:
            pad = np.zeros((-self.lo, x.shape[1]), x.dtype) if name == "obs" else np.full((-self.lo, x.shape[1]), np.nan, np.float32)
            x = np.concatenate([pad, x])
        return x

    def x(self, name, raw=False):
        key = (name, raw)
        if key not in self._c:
            v = self._load(name)
            if not raw and not name.startswith("u_"):
                v[~self.meas] = np.nan
            self._c[key] = v
        return self._c[key]

    def nb(self, A, which):
        return nbr(A, self.S[which].values)

    def cut(self, A):
        return A[self.ctx:][:, self.own]

    def tod(self):
        return ((self.step[self.ctx:] % DAY) * (2 * np.pi / DAY)).astype(np.float32)

    def dow(self):
        return (((self.step[self.ctx:] // DAY) + 6) % 7).astype(np.float32)


def chunks(a, b, size):
    return [(i, min(i + size, b)) for i in range(a, b, size)]


def sample_fit_rows(Y, ok, neg_frac, seed):
    """Rows for fitting: every positive step and a random share of the negative steps, among ok. Unclear left out."""
    rng = np.random.default_rng(seed)
    pick = ok & ((Y == 1) | ((Y == 0) & (rng.random(Y.shape) < neg_frac)))
    return pick


# ------------------------------------------------------------------ the baseline's inputs (round 0)
def base_block(view, a, b, hist=44):
    """f26.Block of the base for rows a-hist .. b-1 (its own code, so the inputs are exactly the baseline's)."""
    import f26
    fr = Frame(view, a, b, hist)
    arrs = {k: fr.x(k, raw=True) for k in f26.RAW}
    usual = {k: fr.x("u_" + k) for k in ("speed", "occ", "flow", "spread")}
    return f26.Block(arrs, fr.x("obs", raw=True), usual, view.S, view.g0 + a - hist)


# ------------------------------------------------------------------ compact inputs and booster driver (round 0, idea B)
def feats_v1(fr):
    """About 70 inputs as whole arrays [ctx + rows, n] (dict name -> array): own level and change, departure from
    the usual profile, lane spread, first and second neighbours, California quantities, age of the slowdown.
    Needs ctx >= 30."""
    F = {}
    v, o, f = fr.x("speed"), fr.x("occ"), fr.x("flow")
    uv, uo, uf, us = fr.x("u_speed"), fr.x("u_occ"), fr.x("u_flow"), fr.x("u_spread")
    r, do, rf = v / uv, o - uo, f / np.maximum(uf, 1.0)
    F["v"], F["o"], F["f"], F["r"], F["do"], F["rf"] = v, o, f, r, do, rf
    F["z"] = (v - uv) / us
    F["uv"], F["uo"] = uv, uo
    for l in (1, 2, 3, 6):
        F[f"dv{l}"] = v - lag(v, l)
    for l in (1, 2, 3):
        F[f"do{l}"] = o - lag(o, l)
    for l in (1, 2):
        F[f"df{l}"] = f - lag(f, l)
    vmax = past(v, 12, "max", start=1)
    vmean = past(v, 6, "mean", start=1)
    F["v_over_max60"] = v / vmax
    F["v_minus_mean30"] = v - vmean
    F["o_over_mean30"] = o / np.maximum(past(o, 6, "mean", start=1), 1e-3)
    F["f_over_mean30"] = f / np.maximum(past(f, 6, "mean", start=1), 1.0)
    F["r2"], F["r6"] = lag(r, 2), lag(r, 6)
    F["dr2"], F["dr6"] = r - F["r2"], r - F["r6"]
    F["rmin_prev30"] = past(r, 6, "min", start=1)
    slow = (r < 0.85).astype(np.float32)
    age, alive = np.zeros(v.shape, np.float32), np.ones(v.shape, bool)
    for l in range(24):
        alive &= lag(slow, l) > 0.5
        age += alive
    F["slow_age"] = age
    lvmin, lvmax, lomin, lomax, lfrel = (fr.x(k) for k in ("lvmin", "lvmax", "lomin", "lomax", "lfrel"))
    F["lvmin"], F["lvspread"], F["lomax"], F["lospread"], F["lfrel"] = lvmin, lvmax - lvmin, lomax, lomax - lomin, lfrel
    F["lvmin_d2"] = lvmin - lag(lvmin, 2)
    F["lvspread_d2"] = F["lvspread"] - lag(F["lvspread"], 2)
    F["lomax_d2"] = lomax - lag(lomax, 2)
    F["lfrel_d2"] = lfrel - lag(lfrel, 2)
    pm = fr.S.abs_pm.values
    for nb in ("dn1", "up1"):
        j = fr.S[nb].values
        nv, no, nf, nr = fr.nb(v, nb), fr.nb(o, nb), fr.nb(f, nb), fr.nb(r, nb)
        F[nb + "_v"], F[nb + "_o"], F[nb + "_r"] = nv, no, nr
        F[nb + "_dv2"], F[nb + "_do2"] = nv - lag(nv, 2), no - lag(no, 2)
        F[nb + "_f_over2"] = nf / np.maximum(lag(nf, 2), 1.0)
        F[nb + "_v_diff"] = v - nv
        F[nb + "_r_diff"] = r - nr
        F[nb + "_dv2_diff"] = F["dv2"] - F[nb + "_dv2"]
        F[nb + "_dist"] = np.broadcast_to(np.where(j >= 0, np.abs(pm[np.maximum(j, 0)] - pm), np.nan).astype(np.float32), v.shape)
    odn, oup = F["dn1_o"], F["up1_o"]
    F["occdf_dn"] = o - odn
    F["occrdf_dn"] = (o - odn) / np.maximum(o, 1e-3)
    F["docctd_dn"] = (lag(odn, 2) - odn) / np.maximum(lag(odn, 2), 1e-3)
    F["occdf_dn_d2"] = F["occdf_dn"] - lag(F["occdf_dn"], 2)
    F["occdf_up"] = oup - o
    F["occdf_up_d2"] = F["occdf_up"] - lag(F["occdf_up"], 2)
    F["flow_in_minus_out"] = fr.nb(f, "up1") - f
    for nb in ("dn2", "up2"):
        nr = fr.nb(r, nb)
        F[nb + "_r"], F[nb + "_dr2"] = nr, nr - lag(nr, 2)
    tod = (fr.step % DAY) * (2 * np.pi / DAY)
    dow = ((fr.step // DAY) + 6) % 7
    F["tod_sin"] = np.broadcast_to(np.sin(tod).astype(np.float32)[:, None], v.shape)
    F["tod_cos"] = np.broadcast_to(np.cos(tod).astype(np.float32)[:, None], v.shape)
    F["weekend"] = np.broadcast_to((dow >= 5).astype(np.float32)[:, None], v.shape)
    F["lanes"] = np.broadcast_to(fr.S.lanes.values.astype(np.float32), v.shape)
    return F


def matrix(fr, F, mask):
    """Rows of the inputs where mask [rows, n_own] is True: float32 [picked, inputs]."""
    X = np.stack([fr.cut(A)[mask] for A in F.values()], 1).astype(np.float32)
    X[~np.isfinite(X)] = np.nan
    return X


def visible_v1(fr, F):
    """Something is visible at the station now: slower than 0.9 x usual, or 5 mph under its last half hour, or
    occupancy over 1.3 x usual and 0.02 above it. Bool [rows, n_own]."""
    return fr.cut((F["r"] < 0.9) | (F["v_minus_mean30"] <= -5.0) | ((F["do"] > 0.02) & (F["o"] > 1.3 * F["uo"])))


GB_V1 = dict(learning_rate=0.08, max_iter=300, max_leaf_nodes=31, min_samples_leaf=100, l2_regularization=1.0)


def gb_fit(view, feats, ctx=30, neg=0.08, params=GB_V1, seeds=(0,), label_fn=None, weight_fn=None, post=30,
           seed0=2005, chunk=576, extra=None):
    """Boosters (one per seed) on every positive step and a share `neg` of the negative steps of the fit view.
    label_fn(fr, F, y) -> y may relabel (2 = left out); weight_fn(fr, F, y, pick) -> weights of the picked rows;
    extra(fr, F, pick) -> rows added by a later stage (see users)."""
    from sklearn.ensemble import HistGradientBoostingClassifier
    Y = view.labels(post)
    Xs, ys, ws = [], [], []
    for a, b in chunks(0, view.T, chunk):
        fr = Frame(view, a, b, ctx)
        F = feats(fr)
        ok = fr.cut(scorable(fr.meas))
        y = Y[a:b][:, view.own].copy()
        if label_fn is not None:
            y = label_fn(fr, F, y)
        pick = sample_fit_rows(y, ok, neg, seed0 + a)
        if extra is not None:
            pick |= extra(fr, F, y, ok, a)
        Xs.append(matrix(fr, F, pick))
        ys.append(y[pick])
        if weight_fn is not None:
            ws.append(weight_fn(fr, F, y, pick))
        names = list(F.keys())
    X, y = np.concatenate(Xs), np.concatenate(ys)
    w = np.concatenate(ws) if ws else None
    del Xs
    gbs = []
    for s in seeds:
        gb = HistGradientBoostingClassifier(early_stopping=False, random_state=s, **params)
        gb.fit(X, y, sample_weight=w)
        gbs.append(gb)
    return {"gbs": gbs, "names": names, "rows": int(len(y)), "positives": int((y == 1).sum())}


def gb_score(view, state, feats, ctx=30, a0=None, chunk=288):
    """Mean decision value of the state's boosters for the rows a0.. (default view.out0): [T - a0, n_own]."""
    a0 = view.out0 if a0 is None else a0
    out = np.full((view.T - a0, view.n_own), np.nan, np.float32)
    for a, b in chunks(a0, view.T, chunk):
        fr = Frame(view, a, b, ctx)
        ok = fr.cut(scorable(fr.meas))
        if ok.any():
            X = matrix(fr, feats(fr), ok)
            z = np.zeros(len(X), np.float64)
            for gb in state["gbs"]:
                z += gb.decision_function(X)
            out[a - a0:b - a0][ok] = z / len(state["gbs"])
    return out


# ------------------------------------------------------------------ per-station calibration (round 0, idea C)
def rank_days(s, step, days=14, pooled=False, min_n=500):
    """-log10 of the tail share of each score among the scores of the `days` whole days before (same station, or
    all stations pooled), plus the distance above the past maximum in units of the past (max - median).
    s: [T, n] for consecutive steps `step` (global numbers). Causal: a day is ranked against earlier days only.
    NaN where the station has fewer than min_n past scores (use the pooled version there)."""
    day = step // DAY
    out = np.full(s.shape, np.nan, np.float32)
    for d in np.unique(day):
        rows = np.nonzero(day == d)[0]
        h = np.nonzero((day >= d - days) & (day < d))[0]
        if len(h) < DAY:
            continue
        if pooled:
            H = s[h]
            H = np.sort(H[np.isfinite(H)])
            if len(H) > 2_000_000:
                H = H[:: len(H) // 2_000_000]
            x = s[rows]
            pos = np.searchsorted(H, x, side="left")
            c = -np.log10((len(H) - pos + 1.0) / (len(H) + 1.0))
            c += np.maximum(x - H[-1], 0.0) / max(H[-1] - H[len(H) // 2], 1e-3)
            out[rows] = np.where(np.isfinite(x), c, np.nan)
            continue
        H = np.sort(s[h], axis=0)                       # NaN go last
        cnt = np.isfinite(H).sum(0)
        for j in np.nonzero(cnt >= min_n)[0]:
            hj = H[:cnt[j], j]
            x = s[rows, j]
            pos = np.searchsorted(hj, x, side="left")
            c = -np.log10((cnt[j] - pos + 1.0) / (cnt[j] + 1.0))
            c += np.maximum(x - hj[-1], 0.0) / max(hj[-1] - hj[cnt[j] // 2], 1e-3)
            out[rows, j] = np.where(np.isfinite(x), c, np.nan)
    return out


# ------------------------------------------------------------------ gated booster driver (round 1)
def gb_fit2(view, feats, ctx=30, neg=0.08, params=GB_V1, seeds=(0,), label_fn=None, weight_fn=None, post=30,
            seed0=2005, chunk=576, gate=None):
    """As gb_fit, with a gate: gate(fr, F) -> bool [rows, n_own]; only gated steps are used for fitting (positive
    or negative). The same gate must be used in gb_score2."""
    from sklearn.ensemble import HistGradientBoostingClassifier
    Y = view.labels(post)
    Xs, ys, ws = [], [], []
    for a, b in chunks(0, view.T, chunk):
        fr = Frame(view, a, b, ctx)
        F = feats(fr)
        ok = fr.cut(scorable(fr.meas))
        if gate is not None:
            ok &= gate(fr, F)
        y = Y[a:b][:, view.own].copy()
        if label_fn is not None:
            y = label_fn(fr, F, y)
        pick = sample_fit_rows(y, ok, neg, seed0 + a)
        Xs.append(matrix(fr, F, pick))
        ys.append(y[pick])
        if weight_fn is not None:
            ws.append(weight_fn(fr, F, y, pick))
        names = list(F.keys())
    X, y = np.concatenate(Xs), np.concatenate(ys)
    w = np.concatenate(ws) if ws else None
    del Xs
    gbs = []
    for s in seeds:
        gb = HistGradientBoostingClassifier(early_stopping=False, random_state=s, **params)
        gb.fit(X, y, sample_weight=w)
        gbs.append(gb)
    return {"gbs": gbs, "names": names, "rows": int(len(y)), "positives": int((y == 1).sum())}


def gb_score2(view, state, feats, ctx=30, a0=None, chunk=288, gate=None):
    """As gb_score; steps outside the gate get NaN (cannot alarm)."""
    a0 = view.out0 if a0 is None else a0
    out = np.full((view.T - a0, view.n_own), np.nan, np.float32)
    for a, b in chunks(a0, view.T, chunk):
        fr = Frame(view, a, b, ctx)
        F = feats(fr)
        ok = fr.cut(scorable(fr.meas))
        if gate is not None:
            ok &= gate(fr, F)
        if ok.any():
            X = matrix(fr, F, ok)
            z = np.zeros(len(X), np.float64)
            for gb in state["gbs"]:
                z += gb.decision_function(X)
            out[a - a0:b - a0][ok] = z / len(state["gbs"])
    return out


# ------------------------------------------------------------------ the station's own recent days (round 2, from c_017)
def recurrence_v1(view, a, b, days=7):
    """Arrays [b - a, n_own] from the speed ratio of the `days` days before each step, within 10 minutes of the
    same clock time: share of those days under 0.85 and under 0.7 of usual, number of days with data, the lowest
    ratio at that time yesterday and a week ago."""
    big = days * DAY + 2
    fr = Frame(view, a, b, big)
    r = fr.x("speed") / fr.x("u_speed")
    T = b - a
    n85 = np.zeros((T, r.shape[1]), np.float32)
    n70 = np.zeros_like(n85)
    cnt = np.zeros_like(n85)
    keep = {}
    for k in range(1, days + 1):
        m = None
        for d in (-2, -1, 0, 1, 2):
            lo = big - k * DAY + d
            x = r[lo:lo + T]
            m = x.copy() if m is None else np.fmin(m, x)
        ok = np.isfinite(m)
        n85 += ok & (m < 0.85)
        n70 += ok & (m < 0.70)
        cnt += ok
        if k in (1, 7):
            keep[k] = m
    den = np.where(cnt > 0, cnt, np.nan)
    own = view.own
    return {"rec85": (n85 / den)[:, own], "rec70": (n70 / den)[:, own], "rec_days": cnt[:, own],
            "r_yesterday": keep[1][:, own], "r_lastweek": keep[7][:, own]}


def put_own(fr, F, R):
    """Add own-column arrays R (name -> [rows, n_own]) to the input dict F as full arrays."""
    full = F["v"].shape
    for k, x in R.items():
        A = np.full(full, np.nan, np.float32)
        A[fr.ctx:, fr.own] = x
        F[k] = A
    return F


def clean_v1(fr, F, y):
    """Label cleaning of c_005: positive steps with nothing visible are left out."""
    y[(y == 1) & ~visible_v1(fr, F)] = 2
    return y
