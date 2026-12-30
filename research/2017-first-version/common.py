"""Shared definitions for the collision detector study. See plan.md for every definition used here."""
import os

os.environ.setdefault("OMP_NUM_THREADS", "3")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "3")
os.environ.setdefault("MKL_NUM_THREADS", "3")

import json
import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, "data")
WORK = os.path.join(ROOT, "work")
os.makedirs(WORK, exist_ok=True)

T0 = pd.Timestamp("2017-01-01 00:00")
NT = 181 * 288            # 5-minute stamps, 1 Jan .. 30 Jun 2017, local wall clock
DAY = 288
WEEK = 7 * DAY
SPANS = {"train": ("2017-01-01", "2017-05-01"), "val": ("2017-05-01", "2017-06-01"),
         "test": ("2017-06-01", "2017-07-01")}
ROUTES = (17, 85, 87, 101, 237, 280, 680, 880)
D_MAIN, D_SENS = 800, (400, 800, 1600)
BUF_M, BUF_MIN = 3000.0, 90          # "no collision within 3 km and 90 minutes"
PRE_MIN, POST_MIN = 5, 30            # detection window around the recorded time
QUIET = 6                            # steps without a flag that end a run (30 min)
SLOW = 0.8                           # "visibly slows": speed <= 0.8 x usual
LEAD = 24                            # steps of lead-in kept before a span (run state, lags)
TARGETS = {"day": 1.0, "week": 1.0 / 7.0, "month": 1.0 / 30.4}
SHIFT_DAYS = (-21, -14, -7, 7, 14, 21)


def write_text(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def write_json(path, obj):
    write_text(path, json.dumps(obj, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else float(o)))


def span_idx(name):
    a, b = SPANS[name]
    f = lambda s: int((pd.Timestamp(s) - T0) / pd.Timedelta(minutes=5))
    return f(a), f(b)


def haversine(la1, lo1, la2, lo2):
    la1, lo1, la2, lo2 = map(np.radians, (la1, lo1, la2, lo2))
    a = np.sin((la2 - la1) / 2) ** 2 + np.cos(la1) * np.cos(la2) * np.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371000.0 * np.arcsin(np.sqrt(a))


class Store:
    """Everything prepared by 01_prepare.py."""

    def __init__(self):
        self.V = np.load(os.path.join(WORK, "speed.npy"))          # [NT, N] mph, NaN = missing
        self.usual = np.load(os.path.join(WORK, "usual.npy"))      # [WEEK, N], slot = step % WEEK (1 Jan = slot 0)
        self.spread = np.load(os.path.join(WORK, "spread.npy"))
        self.sensors = pd.read_csv(os.path.join(WORK, "sensors.csv"))
        self.coll = pd.read_csv(os.path.join(WORK, "collisions.csv"))
        self.N = self.V.shape[1]
        slot = np.arange(NT) % WEEK
        self.U = self.usual[slot]                                   # [NT, N]
        self.R = self.V / self.U
        self._dist = None

    @property
    def dist(self):
        """[n_collisions, N] great-circle distance in metres."""
        if self._dist is None:
            c, s = self.coll, self.sensors
            self._dist = haversine(c.lat.values[:, None], c.lon.values[:, None],
                                   s.Latitude.values[None], s.Longitude.values[None]).astype(np.float32)
        return self._dist

    def near_pairs(self, D):
        """(collision row, sensor index, distance) for same route, same direction (if known), within D."""
        c, s = self.coll, self.sensors
        ok = self.dist <= D
        ok &= c.route.values[:, None] == s.Fwy.values[None]
        cd = c["dir"].fillna("").to_numpy(dtype=object)
        ok &= (cd[:, None] == "") | (cd[:, None] == s.Dir.to_numpy(dtype=object)[None])
        ci, si = np.nonzero(ok)
        return ci, si, self.dist[ci, si]

    def buffer_mask(self):
        """[NT, N] True where some collision (any road) lies within 3 km and 90 minutes of the alarm time."""
        p = os.path.join(WORK, "buffer.npy")
        if os.path.exists(p):
            return np.load(p)
        B = np.zeros((NT, self.N), bool)
        tc = self.coll.tmin.values
        for ci in range(len(self.coll)):
            ss = np.nonzero(self.dist[ci] <= BUF_M)[0]
            if len(ss) == 0:
                continue
            lo, hi = alarm_window(tc[ci], BUF_MIN, BUF_MIN)
            B[max(lo, 0):min(hi, NT - 1) + 1, ss] = True
        np.save(p, B)
        return B

    def labels(self):
        """[NT, N] uint8: 0 negative, 1 positive, 2 unclear (plan.md section 3), D = 800 m."""
        p = os.path.join(WORK, "labels.npy")
        if os.path.exists(p):
            return np.load(p)
        Y = np.where(self.buffer_mask(), 2, 0).astype(np.uint8)
        ci, si, _ = self.near_pairs(D_MAIN)
        tc = self.coll.tmin.values
        for c, s in zip(ci, si):
            lo, hi = alarm_window(tc[c], PRE_MIN, POST_MIN)
            Y[max(lo, 0):min(hi, NT - 1) + 1, s] = 1
        Y[np.isnan(self.V) & (Y == 0)] = 2
        np.save(p, Y)
        return Y


def alarm_window(tc_min, pre, post):
    """First and last step index i whose alarm time a = 5*(i+1) min satisfies tc-pre <= a <= tc+post."""
    lo = int(np.ceil((tc_min - pre) / 5.0)) - 1
    hi = int(np.floor((tc_min + post) / 5.0)) - 1
    return lo, hi


# ---------------------------------------------------------------- features

def _g(A, ti, si, lag=0):
    t = ti - lag
    bad = (si < 0) | (t < 0)
    out = A[np.where(bad, 0, t), np.where(bad, 0, si)].astype(np.float32)
    out[bad] = np.nan
    return out


def feature_names(neigh=True):
    n = [f"v{l}" for l in range(12)] + [f"r{l}" for l in range(12)]
    n += ["d1", "d2", "d3", "d6", "dr2", "dr6", "min30", "mean30", "max30", "std30", "mean_prev30", "min_prev30",
          "r0_minus_prev30", "usual", "z0", "tod_sin", "tod_cos", "weekend", "lanes"]
    if neigh:
        for nb in ("dn1", "up1"):
            n += [f"{nb}_r{l}" for l in (0, 1, 2, 3, 6)] + [f"{nb}_v0", f"{nb}_d2", f"{nb}_dist"]
        n += ["dn2_r0", "dn2_d2", "up2_r0", "up2_d2", "r0_own_dn1", "r0_own_up1", "d2_own_dn1", "d2_up1_dn1",
              "r0_up1_dn1"]
    return n


def features(st, ti, si, neigh=True):
    """Feature matrix for rows (step ti, sensor si). Uses only stamps <= ti."""
    import warnings
    warnings.simplefilter("ignore", RuntimeWarning)
    V, R, S = st.V, st.R, st.sensors
    v = np.stack([_g(V, ti, si, l) for l in range(12)], 1)
    r = np.stack([_g(R, ti, si, l) for l in range(12)], 1)
    u0 = _g(st.U, ti, si)
    sp = st.spread[ti % WEEK, si]
    tod = (ti % DAY) * (2 * np.pi / DAY)
    dow = ((ti // DAY) + 6) % 7                       # 1 Jan 2017 was a Sunday (Monday = 0)
    cols = [v, r,
            np.stack([v[:, 0] - v[:, 1], v[:, 0] - v[:, 2], v[:, 0] - v[:, 3], v[:, 0] - v[:, 6],
                      r[:, 0] - r[:, 2], r[:, 0] - r[:, 6],
                      np.nanmin(v[:, :6], 1), np.nanmean(v[:, :6], 1), np.nanmax(v[:, :6], 1), np.nanstd(v[:, :6], 1),
                      np.nanmean(v[:, 6:], 1), np.nanmin(v[:, 6:], 1),
                      r[:, 0] - np.nanmean(r[:, 6:], 1), u0, (v[:, 0] - u0) / sp,
                      np.sin(tod), np.cos(tod), (dow >= 5).astype(np.float32),
                      S.Lanes.values[si].astype(np.float32)], 1)]
    if neigh:
        nb = {}
        for name in ("dn1", "up1", "dn2", "up2"):
            j = S[name].values[si]
            nb[name] = j
        blocks = []
        keep = {}
        for name in ("dn1", "up1"):
            j = nb[name]
            rr = [_g(R, ti, j, l) for l in (0, 1, 2, 3, 6)]
            v0 = _g(V, ti, j, 0)
            d2 = v0 - _g(V, ti, j, 2)
            dist = np.where(j >= 0, np.abs(S.Abs_PM.values[np.maximum(j, 0)] - S.Abs_PM.values[si]), np.nan)
            blocks += rr + [v0, d2, dist.astype(np.float32)]
            keep[name] = (rr[0], d2)
        for name in ("dn2", "up2"):
            j = nb[name]
            blocks += [_g(R, ti, j, 0), _g(V, ti, j, 0) - _g(V, ti, j, 2)]
        d2own = v[:, 0] - v[:, 2]
        blocks += [r[:, 0] - keep["dn1"][0], r[:, 0] - keep["up1"][0], d2own - keep["dn1"][1],
                   keep["up1"][1] - keep["dn1"][1], keep["up1"][0] - keep["dn1"][0]]
        cols.append(np.stack(blocks, 1))
    return np.concatenate(cols, 1).astype(np.float32)


# ---------------------------------------------------------------- training-free scores

def rule_scores(st, name, i0, i1):
    """Score matrix [i1-i0, N] for the classic rules; NaN where the speed is missing."""
    V, R = st.V, st.R
    if name == "R1":
        return (1.0 - R[i0:i1]).astype(np.float32)
    if name == "R2":
        drop = V[i0 - 2:i1 - 2] - V[i0:i1]                       # fall over 10 minutes, mph
        dn = st.sensors.dn1.values
        dd = np.where(dn[None, :] >= 0, drop[:, np.maximum(dn, 0)], 0.0)
        dd = np.where(np.isnan(dd), 0.0, dd)
        s = np.where(dd < 0.5 * drop, drop, 0.0)
        s[np.isnan(drop)] = np.nan
        return s.astype(np.float32)
    raise KeyError(name)


# ---------------------------------------------------------------- evaluation

def flags_from(S, th, k):
    """k = 1 or 2: k consecutive steps over the threshold. k = (k, n): at least k of the last n steps."""
    F = S >= th                      # NaN -> False
    k, n = (k, k) if np.isscalar(k) else k
    if n == 1:
        return F
    c = np.cumsum(F, axis=0, dtype=np.int32)
    w = c.copy()
    w[n:] -= c[:-n]
    return w >= k


def onsets_from(F):
    """First flagged step of each run; a run ends after QUIET steps without a flag."""
    c = np.cumsum(F, axis=0, dtype=np.int32)
    c = np.vstack([np.zeros((1, F.shape[1]), np.int32), c])     # c[i] = flags before step i
    prev = c[:-1].copy()
    prev[QUIET:] -= c[:-1 - QUIET]
    return F & (prev == 0)


class Evaluator:
    """Scores one span. Score matrices passed in must cover steps [i0-LEAD, i1)."""

    def __init__(self, st, span, D=D_MAIN, cols=None):
        """cols: optional boolean mask of the sensors that take part (others never count)."""
        self.st, self.span, self.D = st, span, D
        self.i0, self.i1 = span_idx(span)
        i0, i1 = self.i0, self.i1
        self.nT = i1 - i0
        self.days = self.nT / DAY
        self.clear = ~st.buffer_mask()[i0:i1]
        if cols is not None:
            self.clear[:, ~cols] = False
        self.clear_days = self.clear.sum() / DAY
        ci, si, dd = st.near_pairs(D)
        tc = st.coll.tmin.values
        in_span = (tc[ci] >= i0 * 5) & (tc[ci] < i1 * 5)
        if cols is not None:
            in_span &= cols[si]
        ci, si, dd = ci[in_span], si[in_span], dd[in_span]
        self.cids = np.unique(ci)                                 # collision rows in range, in this span
        self.nC = len(self.cids)
        self.pc = np.searchsorted(self.cids, ci)                  # pair -> position in cids
        self.ps = si
        self.tc = tc[self.cids].astype(np.float64)
        order = np.lexsort((dd, self.pc))
        first = np.r_[True, self.pc[order][1:] != self.pc[order][:-1]]
        self.nearest = np.empty(self.nC, int)
        self.nearest[self.pc[order][first]] = si[order][first]
        t = T0 + pd.to_timedelta(self.tc, unit="m")
        hour = t.hour + t.minute / 60.0
        self.rush = np.asarray((t.dayofweek < 5) & (((hour >= 6) & (hour < 10)) | ((hour >= 15) & (hour < 19))))
        self.daylight = sun_up(t)
        # per-collision valid shifts for the "other weeks" baseline
        self.shifts = [d * 1440 for d in SHIFT_DAYS]

    def _win(self, tc):
        """[len(tc), 8] step indices relative to the span (may be out of range) and validity."""
        lo = np.ceil((tc - PRE_MIN) / 5.0).astype(int) - 1
        hi = np.floor((tc + POST_MIN) / 5.0).astype(int) - 1
        W = lo[:, None] + np.arange(8)[None]
        ok = W <= hi[:, None]
        W = W - self.i0
        ok &= (W >= 0) & (W < self.nT)
        return W, ok

    def _hit(self, M, shift=0):
        """Per pair: is M true on the pair's sensor inside the window; and the first step index."""
        tc = self.tc[self.pc] + shift
        W, ok = self._win(tc)
        X = M[np.clip(W, 0, self.nT - 1), self.ps[:, None]] & ok
        hit = X.any(1)
        first = np.where(hit, (W + self.i0)[np.arange(len(tc)), X.argmax(1)], -1)
        return hit, first, (W, X)

    def _per_collision(self, hit):
        out = np.zeros(self.nC, bool)
        np.logical_or.at(out, self.pc, hit)
        return out

    def shift_valid(self, shift):
        tc = self.tc + shift
        return (tc - PRE_MIN - 5 >= self.i0 * 5) & (tc + POST_MIN <= self.i1 * 5)

    def other_weeks(self, M):
        """Per collision: mean over its valid +-7/14/21-day shifts of 'M true in the window on a near sensor'."""
        num = np.zeros(self.nC)
        den = np.zeros(self.nC)
        for sh in self.shifts:
            ok = self.shift_valid(sh)
            hit, _, _ = self._hit(M, sh)
            num += self._per_collision(hit) & ok
            den += ok
        return num / np.maximum(den, 1), den

    def evaluate(self, S, th, k, detail=False):
        """S: [LEAD + nT, N] score matrix. Returns the measures of plan.md sections 3 and 6."""
        F = flags_from(S, th, k)
        on = onsets_from(F)[LEAD:]
        F = F[LEAD:]
        hit, first, (W, X) = self._hit(on)
        det = self._per_collision(hit)
        n_on = int(on.sum())
        n_false = int((on & self.clear).sum())
        res = {"th": float(th), "k": k if np.isscalar(k) else f"{k[0]} of {k[1]}", "n_coll": self.nC,
               "detected": int(det.sum()),
               "share": float(det.mean()) if self.nC else np.nan,
               "alarms": n_on, "false": n_false, "fa_rate": n_false / self.clear_days,
               "flag_frac": float(F.mean())}
        if not detail:
            return res
        # delay to the earliest alarm among near sensors
        delay = np.full(self.nC, np.nan)
        d_pair = np.where(hit, (first + 1) * 5.0 - self.tc[self.pc], np.inf)
        mn = np.full(self.nC, np.inf)
        np.minimum.at(mn, self.pc, d_pair)
        delay[det] = mn[det]
        # alarms that detect a collision
        detecting = np.zeros_like(on)
        ww, pp = np.nonzero(X)
        detecting[W[ww, pp], self.ps[ww]] = True
        n_det_on = int(detecting.sum())
        per_day_false = (on & self.clear).reshape(-1, DAY, on.shape[1]).sum((1, 2))
        per_day_clear = self.clear.reshape(-1, DAY, on.shape[1]).sum((1, 2)) / DAY
        base2, _ = self.other_weeks(on)
        # uniform no-skill: same number of alarms per sensor at random times (exact expectation)
        n_s = on.sum(0)
        wlen = (np.floor((self.tc + POST_MIN) / 5.0) - np.ceil((self.tc - PRE_MIN) / 5.0) + 1)
        logq = n_s[self.ps] * np.log1p(-wlen[self.pc] / self.nT)
        lq = np.zeros(self.nC)
        np.add.at(lq, self.pc, logq)
        base1 = 1.0 - np.exp(lq)
        lenient = self._per_collision(self._hit(F)[0])
        res.update({"det": det, "delay": delay, "base_weeks": base2, "base_uniform": base1,
                    "lenient": lenient, "lenient_weeks": self.other_weeks(F)[0],
                    "unclear_alarms": n_on - n_false - n_det_on, "detecting_alarms": n_det_on,
                    "strict_fa_rate": (n_on - n_det_on) / (max(int(self.clear.any(0).sum()), 1) * self.days),
                    "per_day_false": per_day_false, "per_day_clear": per_day_clear,
                    "median_delay": float(np.nanmedian(delay)) if det.any() else np.nan})
        return res

    def ceiling(self):
        """Per collision: speed <= 0.8 x usual at the nearest sensor inside the window; and 'started in window'."""
        R = self.st.R
        out = {}
        for sh in [0] + self.shifts:
            tc = self.tc + sh
            lo = np.ceil((tc - PRE_MIN) / 5.0).astype(int) - 1
            hi = np.floor((tc + POST_MIN) / 5.0).astype(int) - 1
            W = lo[:, None] + np.arange(8)[None]
            ok = (W <= hi[:, None]) & (W >= 0) & (W < NT)
            slow = (R[np.clip(W, 0, NT - 1), self.nearest[:, None]] <= SLOW) & ok
            before = R[np.clip(lo - 1, 0, NT - 1), self.nearest]
            out[sh] = (slow.any(1), slow.any(1) & (before > SLOW))
        vis, new = out[0]
        num = np.zeros((2, self.nC))
        den = np.zeros(self.nC)
        for sh in self.shifts:
            ok = self.shift_valid(sh)
            num[0] += out[sh][0] & ok
            num[1] += out[sh][1] & ok
            den += ok
        return {"visible": vis, "new": new, "visible_weeks": num[0] / np.maximum(den, 1),
                "new_weeks": num[1] / np.maximum(den, 1)}


def sun_up(t):
    """True where the sun is above the horizon at San Jose (37.34 N, 121.89 W). t: local wall-clock times, 2017."""
    t = pd.DatetimeIndex(t)
    dst = (t >= pd.Timestamp("2017-03-12 02:00")) & (t < pd.Timestamp("2017-11-05 02:00"))
    utc_h = t.hour + t.minute / 60.0 + np.where(dst, 7.0, 8.0)
    n = t.dayofyear + utc_h / 24.0
    decl = np.radians(-23.44) * np.cos(2 * np.pi / 365.0 * (n + 10))
    B = 2 * np.pi * (n - 81) / 364.0
    eot = 9.87 * np.sin(2 * B) - 7.53 * np.cos(B) - 1.5 * np.sin(B)
    solar = utc_h - 121.89 / 15.0 + eot / 60.0
    H = np.radians(15.0 * (solar - 12.0))
    lat = np.radians(37.34)
    elev = np.arcsin(np.sin(lat) * np.sin(decl) + np.cos(lat) * np.cos(decl) * np.cos(H))
    return np.asarray(np.degrees(elev) > -0.833)


def threshold_grid(S):
    x = S[np.isfinite(S)]
    q = 1.0 - np.logspace(-5.3, -0.12, 220)
    return np.unique(np.quantile(x, q)).astype(np.float64)[::-1]
