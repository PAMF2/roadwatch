"""Evaluation (plan.md sections 4, 5, 8, 9). One Ev object per span; every detector is scored by the same code."""
import os

import numpy as np
import pandas as pd
from numba import njit, prange

from c26 import (WORK, DISTRICTS, SPANS, T0, NT, DAY, OBS_MIN, PRE_MIN, POST_MIN, QUIET, LEAD, SLOW, TARGETS,
                 SHIFT_DAYS, stations, span_idx, sun_up, flags_from, threshold_grid, rd)

NBOOT = 2000


@njit(parallel=True, cache=False)
def onsets_nb(F, quiet):
    """First flagged step of each run; a run ends after `quiet` steps without a flag. F: bool [T, N]."""
    T, N = F.shape
    out = np.zeros((T, N), np.bool_)
    nchunk = 32
    for c in prange(nchunk):
        a = c * N // nchunk
        b = (c + 1) * N // nchunk
        since = np.full(b - a, quiet, np.int32)
        for t in range(T):
            for j in range(a, b):
                if F[t, j]:
                    if since[j - a] >= quiet:
                        out[t, j] = True
                    since[j - a] = 0
                else:
                    since[j - a] += 1
    return out


def complete_districts(span):
    have = np.load(os.path.join(WORK, "have.npy"))
    a, b = SPANS[span]
    return [d for i, d in enumerate(DISTRICTS) if have[i, a:b].all()]


class Ev:
    def __init__(self, span, dists=None, skip_days=()):
        """skip_days: days (counted from 1 Nov) left out of the false-alarm count and of the collisions."""
        self.span = span
        self.S = S = stations()
        self.N = N = len(S)
        self.dists = list(dists) if dists is not None else complete_districts(span)
        self.cols = cols = S.district.isin(self.dists).values
        self.i0, self.i1 = i0, i1 = span_idx(span)
        self.nT = nT = i1 - i0
        self.days = nT // DAY
        obs = rd("obs", i0, i1, np.uint8, N)
        # matrices below hold only the stations of these districts that measure at least once in the span
        # (a station that never measures cannot alarm and has no clear time, so nothing changes)
        self.cidx = cidx = np.nonzero(cols & (obs >= OBS_MIN).any(0))[0]
        self.sdist = S.district.values[cidx]
        loc = np.full(N, -1, np.int64)
        loc[cidx] = np.arange(len(cidx))
        self.meas = obs[:, cidx] >= OBS_MIN
        del obs
        self.clear = self.meas & ~rd("buffer", i0, i1, bool, N)[:, cidx]
        for d in skip_days:
            self.clear[d * DAY - i0:(d + 1) * DAY - i0] = False
        self.clear_days = self.clear.sum() / DAY
        self.meas_steps = self.meas.sum(0)                       # per station
        C = pd.read_csv(os.path.join(WORK, "crashes.csv"), keep_default_na=False)
        z = np.load(os.path.join(WORK, "pairs.npz"))
        ci, si, dd = z["ci"], z["si"], z["dist"]
        tc = C.tmin.values[ci].astype(np.float64)
        keep = (tc >= i0 * 5) & (tc < i1 * 5) & cols[si] & ~np.isin(tc // 1440, list(skip_days))
        ci, si, dd, tc = ci[keep], si[keep], dd[keep], tc[keep]
        self.n_near = len(np.unique(ci))                         # near a station of these districts, measuring or not
        W, ok = self._win(tc)
        nm = (self.meas[np.clip(W, 0, nT - 1), np.maximum(loc[si], 0)[:, None]] & ok & (loc[si] >= 0)[:, None]).sum(1)
        keep = nm >= 4
        ci, si, dd, tc, nm = ci[keep], si[keep], dd[keep], tc[keep], nm[keep]
        sg = si                                                  # global station index of each pair
        si = loc[si]                                             # local (column of the matrices)
        self.cids = np.unique(ci)
        self.nC = len(self.cids)
        self.pc = np.searchsorted(self.cids, ci)
        self.ps, self.pd, self.pw = si, dd, nm
        self.tc = C.tmin.values[self.cids].astype(np.float64)
        self.lat, self.lon = C.lat.values[self.cids], C.lon.values[self.cids]
        order = np.lexsort((dd, self.pc))
        first = np.r_[True, self.pc[order][1:] != self.pc[order][:-1]]
        self.nearest = np.empty(self.nC, np.int64)               # global station index
        self.nearest[self.pc[order][first]] = sg[order][first]
        t = T0 + pd.to_timedelta(self.tc, unit="m")
        hour = t.hour + t.minute / 60.0
        self.rush = np.asarray((t.dayofweek < 5) & (((hour >= 6) & (hour < 10)) | ((hour >= 15) & (hour < 19))))
        self.daylight = sun_up(t, self.lat, self.lon)
        self.district = S.district.values[self.nearest]
        self.g_day = (self.tc // 1440).astype(np.int64)
        self.g_sta = self.nearest
        self.shifts = [d * 1440 for d in SHIFT_DAYS]
        # pair-level validity of each shift: stays in the span and the pair's station measures in the moved window
        self.sv = {}
        for sh in self.shifts:
            t2 = tc + sh
            inside = (t2 - PRE_MIN - 5 >= i0 * 5) & (t2 + POST_MIN <= i1 * 5)
            W, ok = self._win(t2)
            nm2 = (self.meas[np.clip(W, 0, nT - 1), si[:, None]] & ok).sum(1)
            self.sv[sh] = inside & (nm2 >= 4)
        self._boot = {}

    # ------------------------------------------------------------ windows and hits
    def _win(self, tc):
        lo = np.ceil((tc - PRE_MIN) / 5.0).astype(np.int64) - 1
        hi = np.floor((tc + POST_MIN) / 5.0).astype(np.int64) - 1
        W = lo[:, None] + np.arange(8)[None]
        ok = W <= hi[:, None]
        W = W - self.i0
        ok &= (W >= 0) & (W < self.nT)
        return W, ok

    def _hit(self, M, shift=0, valid=None):
        tc = self.tc[self.pc] + shift
        W, ok = self._win(tc)
        if valid is not None:
            ok = ok & valid[:, None]
        X = M[np.clip(W, 0, self.nT - 1), self.ps[:, None]] & ok
        hit = X.any(1)
        first = np.where(hit, (W + self.i0)[np.arange(len(tc)), X.argmax(1)], -1)
        return hit, first, (W, X)

    def _per_collision(self, hit):
        out = np.zeros(self.nC, bool)
        np.logical_or.at(out, self.pc, hit)
        return out

    def other_weeks(self, M):
        """Per collision: mean over its valid moves of 'M true in the moved window on a near station'; NaN if none."""
        num = np.zeros(self.nC)
        den = np.zeros(self.nC)
        for sh in self.shifts:
            v = self.sv[sh]
            if not v.any():
                continue
            okc = self._per_collision(v)
            hit, _, _ = self._hit(M, sh, v)
            num += self._per_collision(hit)
            den += okc
        return np.where(den > 0, num / np.maximum(den, 1), np.nan)

    # ------------------------------------------------------------ one operating point
    def onsets(self, Sc, th, k):
        if Sc.shape[1] == self.N:
            Sc = Sc[:, self.cidx]
        F = flags_from(Sc, th, k)
        return onsets_nb(F, QUIET)[LEAD:], F[LEAD:]

    def evaluate(self, Sc, th, k, detail=False):
        """Sc: [LEAD + nT, N] scores (NaN = not scored)."""
        on, F = self.onsets(Sc, th, k)
        hit, first, (W, X) = self._hit(on)
        det = self._per_collision(hit)
        n_on = int(on.sum())
        n_false = int((on & self.clear).sum())
        res = {"th": float(th), "k": k if np.isscalar(k) else f"{k[0]} of {k[1]}", "n_coll": self.nC,
               "detected": int(det.sum()), "share": float(det.mean()) if self.nC else np.nan,
               "alarms": n_on, "false": n_false, "fa_rate": n_false / self.clear_days}
        if not detail:
            return res
        delay = np.full(self.nC, np.nan)
        d_pair = np.where(hit, (first + 1) * 5.0 - self.tc[self.pc], np.inf)
        mn = np.full(self.nC, np.inf)
        np.minimum.at(mn, self.pc, d_pair)
        delay[det] = mn[det]
        detecting = np.zeros_like(on)
        ww, pp = np.nonzero(X)
        detecting[W[ww, pp], self.ps[ww]] = True
        n_det_on = int(detecting.sum())
        per_day_false = (on & self.clear).reshape(self.days, -1).sum(1)
        per_day_clear = self.clear.reshape(self.days, -1).sum(1) / DAY
        # uniform no-skill: the station's alarms at random measuring steps
        n_s = on.sum(0)
        frac = np.minimum(self.pw / np.maximum(self.meas_steps[self.ps], 1), 1.0)
        lq = np.zeros(self.nC)
        np.add.at(lq, self.pc, n_s[self.ps] * np.log1p(-np.minimum(frac, 0.999999)))
        res.update({"det": det, "delay": delay, "base_weeks": self.other_weeks(on), "base_uniform": 1.0 - np.exp(lq),
                    "unclear_alarms": n_on - n_false - n_det_on, "detecting_alarms": n_det_on,
                    "strict_fa_rate": (n_on - n_det_on) / max(self.meas.sum() / DAY, 1e-9),
                    "per_day_false": per_day_false, "per_day_clear": per_day_clear,
                    "false_by_station": (on & self.clear).sum(0), "alarms_by_station": n_s,
                    "flag_frac": float(F[self.meas].mean()) if self.meas.any() else np.nan,
                    "median_delay": float(np.nanmedian(delay)) if det.any() else np.nan})
        return res

    # ------------------------------------------------------------ curve and choice of thresholds
    def curve(self, Sc, grid=None, ks=(1, 2), n=140):
        if Sc.shape[1] == self.N:
            Sc = np.ascontiguousarray(Sc[:, self.cidx])
        if grid is None:
            grid = threshold_grid(Sc[LEAD:][self.meas], n=n)
        rows = []
        for k in ks:
            for th in grid:
                r = self.evaluate(Sc, th, k)
                rows.append(r)
                if r["fa_rate"] > 6.0:
                    break
        return pd.DataFrame(rows)

    @staticmethod
    def choose(cv):
        out = {}
        for t, target in TARGETS.items():
            ok = cv[cv.fa_rate <= target]
            if len(ok) == 0:
                out[t] = None
                continue
            b = ok.sort_values(["share", "fa_rate"], ascending=[False, True]).iloc[0]
            out[t] = {"th": float(b.th), "k": b.k if isinstance(b.k, str) else int(b.k),
                      "val_share": float(b.share), "val_fa_rate": float(b.fa_rate)}
        return out

    # ------------------------------------------------------------ bootstrap by day and by station
    def _weights(self, which):
        if which not in self._boot:
            g = self.g_day if which == "day" else self.g_sta
            u, inv = np.unique(g, return_inverse=True)
            rng = np.random.default_rng(12345 if which == "day" else 54321)
            w = rng.multinomial(len(u), np.full(len(u), 1.0 / len(u)), NBOOT).astype(np.float32)   # [NBOOT, groups]
            self._boot[which] = (inv, len(u), w)
        return self._boot[which]

    def boot(self, x, sel=None):
        """Mean of x over collisions (NaN left out), with intervals from resampling days and stations.
        Returns mean, (lo, hi) by day, (lo, hi) by station, (lo, hi) wider."""
        x = np.asarray(x, float)
        v = np.isfinite(x)
        if sel is not None:
            v &= sel
        if v.sum() == 0:
            return np.nan, (np.nan, np.nan), (np.nan, np.nan), (np.nan, np.nan)
        mean = float(x[v].mean())
        cis = []
        for which in ("day", "sta"):
            inv, ng, w = self._weights(which)
            sx = np.bincount(inv[v], x[v], ng).astype(np.float32)
            sn = np.bincount(inv[v], None, ng).astype(np.float32)
            num, den = w @ sx, w @ sn
            r = num[den > 0] / den[den > 0]
            cis.append(tuple(np.percentile(r, [2.5, 97.5])))
        wide = (min(cis[0][0], cis[1][0]), max(cis[0][1], cis[1][1]))
        return mean, cis[0], cis[1], wide

    def boot_fa(self, r):
        rng = np.random.default_rng(777)
        idx = rng.integers(0, self.days, (NBOOT, self.days))
        v = r["per_day_false"][idx].sum(1) / np.maximum(r["per_day_clear"][idx].sum(1), 1e-9)
        return tuple(np.percentile(v, [2.5, 97.5]))

    # ------------------------------------------------------------ ceiling
    def ceiling(self):
        """Visible change inside the window at the nearest measuring station (and at it or its first neighbours).
        Returns dict name -> (now [nC] bool, other weeks [nC] float, started-in-window now, other weeks)."""
        g0 = max(self.i0 - 2, 0)
        A = {k: rd(k, g0, self.i1) for k in ("speed", "occ", "flow")}
        U = {k: rd("u_" + k, g0, self.i1) for k in ("speed", "occ", "flow")}
        Ob = rd("obs", g0, self.i1, np.uint8)
        S = self.S
        sets = {"nearest": [self.nearest],
                "nearest_or_neighbours": [self.nearest, S.up1.values[self.nearest], S.dn1.values[self.nearest]]}

        def signs(tc, st):
            lo = np.ceil((tc - PRE_MIN) / 5.0).astype(np.int64) - 1
            hi = np.floor((tc + POST_MIN) / 5.0).astype(np.int64) - 1
            W = np.concatenate([lo[:, None] - 1, lo[:, None] + np.arange(8)[None]], 1)      # col 0 = step before
            ok = (W <= hi[:, None]) & (W >= self.i0) & (W < self.i1) & (st[:, None] >= 0)
            Wc, sc = np.clip(W, g0, self.i1 - 1) - g0, np.maximum(st, 0)[:, None]
            g = lambda M: np.asarray(M[Wc, sc], dtype=np.float32)
            ok &= np.asarray(Ob[Wc, sc]) >= OBS_MIN
            v, o, f = g(A["speed"]), g(A["occ"]), g(A["flow"])
            uv, uo, uf = g(U["speed"]), g(U["occ"]), g(U["flow"])
            with np.errstate(invalid="ignore"):
                sv = (v <= SLOW * uv) & ok
                so = (o >= 1.5 * uo) & (o - uo >= 0.03) & ok
                sf = (f <= 0.7 * uf) & (uf >= 30) & ok
            return {"speed": sv, "occupancy": so, "flow": sf, "any": sv | so | sf}, ok

        out = {}
        for sname, sts in sets.items():
            acc = {}
            for sh in [0] + self.shifts:
                tc = self.tc + sh
                inside = (tc - PRE_MIN - 5 >= self.i0 * 5) & (tc + POST_MIN <= self.i1 * 5) if sh else np.ones(self.nC, bool)
                tot, valid = None, np.zeros(self.nC, bool)
                for st in sts:
                    sg, ok = signs(tc, st)
                    valid |= ok[:, 1:].sum(1) >= 4
                    cur = {k: (m[:, 1:].any(1), m[:, 1:].any(1) & ~m[:, 0]) for k, m in sg.items()}
                    tot = cur if tot is None else {k: (tot[k][0] | cur[k][0], tot[k][1] | cur[k][1]) for k in cur}
                acc[sh] = (tot, valid & inside)
            for k in ("speed", "occupancy", "flow", "any"):
                num = np.zeros((2, self.nC))
                den = np.zeros(self.nC)
                for sh in self.shifts:
                    tot, valid = acc[sh]
                    num[0] += tot[k][0] & valid
                    num[1] += tot[k][1] & valid
                    den += valid
                ow = np.where(den > 0, num / np.maximum(den, 1), np.nan)
                out[sname, k] = (acc[0][0][k][0], ow[0], acc[0][0][k][1], ow[1])
        return out


def pct(x, d=1):
    return "n/a" if x is None or not np.isfinite(x) else f"{100 * x:.{d}f}%"


def op_summary(ev, r, sel=None):
    """Numbers of one operating point (r = ev.evaluate(..., detail=True)), optionally on a subset of collisions."""
    det = r["det"].astype(float)
    m, cd, cs, cw = ev.boot(det, sel)
    bw = r["base_weeks"]
    v = np.isfinite(bw) if sel is None else (np.isfinite(bw) & sel)
    dm, _, _, dw = ev.boot(np.where(np.isfinite(bw), det - bw, np.nan), sel)
    n = int(ev.nC if sel is None else sel.sum())
    dl = r["delay"] if sel is None else np.where(sel, r["delay"], np.nan)
    out = {"n": n, "detected": int(det.sum() if sel is None else det[sel].sum()), "share": m, "ci_day": cd,
           "ci_station": cs, "ci": cw, "base_weeks": float(bw[v].mean()) if v.any() else np.nan,
           "n_with_other_week": int(v.sum()), "share_on_those": float(det[v].mean()) if v.any() else np.nan,
           "diff_weeks": dm, "diff_weeks_ci": dw,
           "base_uniform": float(r["base_uniform"].mean() if sel is None else r["base_uniform"][sel].mean()) if n else np.nan,
           "median_delay": float(np.nanmedian(dl)) if np.isfinite(dl).any() else np.nan}
    if sel is None:
        out.update({"fa_rate": r["fa_rate"], "fa_ci": ev.boot_fa(r), "alarms": r["alarms"],
                    "detecting_alarms": r["detecting_alarms"], "false": r["false"],
                    "unclear_alarms": r["unclear_alarms"], "strict_fa_rate": r["strict_fa_rate"],
                    "th": r["th"], "k": r["k"]})
    return out


def ci_txt(ci, d=1):
    return f"{pct(ci[0], d)} to {pct(ci[1], d)}"
