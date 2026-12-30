"""Thresholds that follow the period (plan.md section 11): label-free, causal.
RM-H: each day the threshold is the value at which the detector's own alarms over the H days before would have come
at a fixed rate r per scored station-day. SN: score minus the station's own trailing 99th percentile."""
import numpy as np

import nx
from nx import DAY
from c26 import QUIET
from ev26 import onsets_nb


def flags(S, th, k):
    """k = 1 or 2 consecutive steps at or over the threshold (same result as the base's flags_from for these k)."""
    F = S >= th
    if k == 2:
        F[1:] &= F[:-1].copy()
        F[0] = False
    return F


def make_grid(S, n=48):
    x = S[np.isfinite(S)]
    if len(x) > 3_000_000:
        x = np.random.default_rng(0).choice(x, 3_000_000, replace=False)
    return np.unique(np.quantile(x, 1.0 - np.logspace(-5.3, -1.0, n)))[::-1]          # descending thresholds


class Rates:
    """Alarm counts per day on a grid of thresholds, for k = 1 and 2. S: [ndays * 288, n], row 0 = start of day0."""

    def __init__(self, S, day0, grid=None):
        self.day0 = day0
        self.nd = S.shape[0] // DAY
        self.grid = make_grid(S) if grid is None else np.asarray(grid)
        self.sd = np.isfinite(S).reshape(self.nd, DAY, -1).sum((1, 2)) / DAY           # scored station-days per day
        self.cnt = {}
        for k in (1, 2):
            c = np.empty((len(self.grid), self.nd))
            for g, th in enumerate(self.grid):
                c[g] = onsets_nb(flags(S, th, k), QUIET).reshape(self.nd, DAY, -1).sum((1, 2))
            self.cnt[k] = c

    def thresholds(self, r, k, H, d_from, d_to):
        """Threshold of each day d_from..d_to-1 (global day numbers) from the H days before it."""
        out = np.full(d_to - d_from, np.nan)
        for d in range(d_from, d_to):
            a, b = max(d - H, self.day0) - self.day0, d - self.day0
            if b <= a or self.sd[a:b].sum() <= 0:
                continue
            rate = self.cnt[k][:, a:b].sum(1) / self.sd[a:b].sum()                     # ascending along the grid
            rate = np.maximum.accumulate(rate)
            out[d - d_from] = np.interp(np.log(r), np.log(rate + 1e-9), self.grid)
        if np.isnan(out).any():                                                        # no history: nearest day's value
            ok = np.nonzero(np.isfinite(out))[0]
            out = np.interp(np.arange(len(out)), ok, out[ok])
        return out


def shifted(S, day0, th_day, d_from, g_lo, g_hi):
    """S - (threshold of the row's day) for global steps g_lo..g_hi-1; th_day[i] is the threshold of day d_from + i."""
    rows = np.arange(g_lo, g_hi)
    return S[g_lo - day0 * DAY:g_hi - day0 * DAY] - th_day[rows // DAY - d_from][:, None].astype(np.float32)


def station_norm(S, day0, H, min_ref=500, q=0.99):
    """IN PLACE: score minus the station's q-quantile over the H days before, plus the all-station one. Days are
    done from the last to the first, so the history of a day is still the raw score. The first day keeps the raw score."""
    import warnings
    nd = S.shape[0] // DAY
    for i in range(nd - 1, 0, -1):
        ref = S[max(i - H, 0) * DAY:i * DAY]
        n = np.isfinite(ref).sum(0)
        srt = np.sort(ref, axis=0)                                 # NaN last
        idx = np.clip(np.ceil(q * n).astype(np.int64) - 1, 0, max(ref.shape[0] - 1, 0))
        qs = srt[idx, np.arange(S.shape[1])]
        del srt
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            qg = float(np.nanquantile(ref[:, ::5], q))
        qs = np.where(n >= min_ref, qs, qg)
        S[i * DAY:(i + 1) * DAY] += (qg - qs)[None].astype(np.float32)
    return S


R_GRID = 1.25 ** np.arange(-7, 8)


def _sc(ev, S, day0, th, d_from, lead, pos):
    x = shifted(S, day0, th, d_from, ev.i0 - lead, ev.i1)
    if pos is None:
        return x
    Sc = np.full((lead + ev.nT, len(ev.cidx)), np.nan, np.float32)
    Sc[:, pos] = x
    return Sc


def choose_r(ev, S, rates, day0, H, pos, lead):
    """On the Ev's span: for each level the (r, k) with the most collisions found and false-alarm rate <= target.
    S: [days * 288, columns]; pos: the Ev column of each column of S (None = the same columns as the Ev)."""
    d_from, d_to = (ev.i0 - lead) // DAY, ev.i1 // DAY
    best = {}
    for lv, target in nx.TARGETS.items():
        rows = []
        for k in (1, 2):
            for m in R_GRID:
                th = rates.thresholds(target * m, k, H, d_from, d_to)
                e = ev.evaluate(_sc(ev, S, day0, th, d_from, lead, pos), 0.0, k)
                rows.append((e["share"], -e["fa_rate"], target * m, k))
        ok = [x for x in rows if -x[1] <= target]
        if ok:
            s, f, r, k = max(ok)
            best[lv] = {"r": float(r), "k": int(k), "val_share": float(s), "val_fa_rate": float(-f)}
        else:
            best[lv] = None
    return best


def apply_r(ev, S, rates, day0, H, pos, lead, r, k, detail=False):
    d_from, d_to = (ev.i0 - lead) // DAY, ev.i1 // DAY
    th = rates.thresholds(r, k, H, d_from, d_to)
    return ev.evaluate(_sc(ev, S, day0, th, d_from, lead, pos), 0.0, k, detail=detail), th


def evaluate_val_rm(name, S, day0, H, dists, pos, sn=False, note=""):
    """Like nx.evaluate_val but with period-following thresholds: (r, k) per level chosen on validation.
    S: [days * 288, len(pos)] scores from the start of day0 (must reach back H days before 21 Nov); pos = the
    column of the base's Ev of each column of S."""
    import os
    from ev26 import op_summary
    ev = nx.get_ev("val", dists)
    assert S.shape[1] == len(pos)
    if sn:
        S = station_norm(S.copy(), day0, H)
    RT = Rates(S, day0)
    best = choose_r(ev, S, RT, day0, H, pos, nx.LEAD)
    entry = {"note": note, "districts": list(dists), "collisions_in_range": ev.nC, "levels": {}, "threshold_method":
             ("SN" if sn else "RM") + str(H)}
    dets = {}
    for lv in nx.LEVELS:
        b = best[lv]
        if b is None:
            entry["levels"][lv] = None
            dets[lv] = np.zeros(ev.nC, bool)
            continue
        r, th = apply_r(ev, S, RT, day0, H, pos, nx.LEAD, b["r"], b["k"], detail=True)
        o = op_summary(ev, r)
        entry["levels"][lv] = {"r": b["r"], "k": b["k"], "th": 0.0, "share": o["share"], "ci": o["ci"], "fa_rate": o["fa_rate"],
                               "base_weeks": o["base_weeks"], "base_uniform": o["base_uniform"],
                               "median_delay": o["median_delay"], "alarms": o["alarms"], "th_by_day": th}
        dets[lv] = r["det"]
    np.savez(os.path.join(nx.WORK, f"valdet_{name}.npz"), **dets)
    J = nx.read_json(nx.VJ) if os.path.exists(nx.VJ) else {}
    J[name] = entry
    nx.write_json(nx.VJ, J)
    L = entry["levels"]
    import time
    print(time.strftime("%H:%M:%S"), f"VAL {name:22s}", " ".join(
        f"{lv} {100 * L[lv]['share']:.1f}% (fa {L[lv]['fa_rate']:.3f}, k{L[lv]['k']}, r {L[lv]['r']:.3f})" if L[lv] else f"{lv} n/a"
        for lv in nx.LEVELS), f"n={ev.nC}", flush=True)
    return entry, RT
