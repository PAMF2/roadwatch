"""Events, precision, found shares and day-bootstrap intervals from the candidate table of a span (plan.md 2)."""
import os

import numpy as np
import pandas as pd

from pc import WORK, DAY, M, N, SPANS, World, alarm_rows, event_rows, incidents, sensors

RECALL_PTS = (0.01, 0.02, 0.05, 0.10)
NBOOT = 1000


class Ctx:
    def __init__(self, span, load_x=False):
        self.span = span
        wn, g0, g1 = SPANS[span]
        self.g0, self.g1 = g0, g1
        w = World("xt" if wn == "syn" else wn)
        self.nd = (g1 - g0) // DAY
        z = np.load(os.path.join(WORK, f"cand_{span}.npz"))
        self.c = {k: z[k] for k in z.files}
        self.n = len(self.c["g"])
        s = self.sen = sensors()
        self.grp = pd.factorize(s.fwy.astype(str) + s["dir"].astype(str))[0]
        self.pm = s.abs_pm.values
        self.day = (self.c["g"] - g0) // DAY
        if span == "syn":
            return
        # incident side: logged in the span; pairs with the sensors of the same route within 3 km
        inc = incidents()
        t_lo, t_hi = w.e_min + 5 * g0, w.e_min + 5 * g1
        tz = np.load(os.path.join(WORK, "truth.npz"))
        pi, ps = tz["p3_i"], tz["p3_s"]
        alive = np.load(os.path.join(WORK, f"alive_{span}.npy"))
        t = inc.t.values
        m = (t[pi] >= t_lo) & (t[pi] < t_hi) & alive[ps]
        self.pi, self.ps, self.pt = pi[m], ps[m], t[pi[m]]
        ins = (t >= t_lo) & (t < t_hi)
        iday = np.clip((t - t_lo) // 1440, 0, self.nd - 1)
        cover = np.zeros(len(inc), bool)
        cover[self.pi] = True
        self.kinds = {"col": inc["col"].values == 1, "l2": inc.l2.values == 1, "any": np.ones(len(inc), bool)}
        self.iday = iday
        self.den = {}
        for k, mk in self.kinds.items():
            self.den[k + "_cov"] = np.bincount(iday[ins & mk & cover], minlength=self.nd).astype(float)
            self.den[k + "_all"] = np.bincount(iday[ins & mk], minlength=self.nd).astype(float)
        self.n_inc = len(inc)

    def events(self, fired):
        """fired: indices of fired candidate rows -> indices of the first alarm of each event."""
        c = self.c
        if not len(fired):
            return fired
        e = event_rows(c["s"][fired], c["g"][fired], self.grp, self.pm)
        return fired[e]

    def measure(self, ev):
        """Per-day counts for a set of events (indices of their first alarm rows)."""
        c, nd = self.c, self.nd
        d = self.day[ev]
        r = {"n": np.bincount(d, minlength=nd).astype(float)}
        for k in ("la", "lb", "lc", "ld", "la_pre"):
            r[k] = np.bincount(d, c[k][ev].astype(float), minlength=nd)
        r["lad"] = np.bincount(d, (c["la"][ev] | c["ld"][ev]).astype(float), minlength=nd)
        r["chad"] = np.bincount(d, c["chad"][ev] / 6.0, minlength=nd)
        r["cha"] = np.bincount(d, c["cha"][ev] / 6.0, minlength=nd)
        r["chb"] = np.bincount(d, c["chb"][ev] / 6.0, minlength=nd)
        E = np.sort(c["s"][ev].astype(np.int64) * M + c["ta"][ev])
        base = self.ps.astype(np.int64) * M + self.pt
        hit = np.searchsorted(E, base - 60, "left") < np.searchsorted(E, base + 30, "right")
        found = np.zeros(self.n_inc, bool)
        found[self.pi[hit]] = True
        for k, mk in self.kinds.items():
            r["found_" + k] = np.bincount(self.iday[found & mk], minlength=nd).astype(float)
        r["dtb"] = -c["dtb"][ev][c["lb"][ev]]                    # event time minus logged minute, matched (b)
        return r

    def summary(self, r, boot=True, seed=0):
        o = {"events": float(r["n"].sum()), "events_per_day": float(r["n"].sum() / self.nd)}
        ratios = {"prec_a": ("la", "n"), "prec_b": ("lb", "n"), "prec_c": ("lc", "n"), "prec_d": ("ld", "n"),
                  "prec_a_or_d": ("lad", "n"), "chance_ad": ("chad", "n"), "chance_a": ("cha", "n"), "chance_b": ("chb", "n"),
                  "logged_before_fire": ("la_pre", "la")}
        pairs = {k: (r[a], r[b]) for k, (a, b) in ratios.items()}
        for k in self.kinds:
            pairs[f"found_{k}_cov"] = (r["found_" + k], self.den[k + "_cov"])
            pairs[f"found_{k}_all"] = (r["found_" + k], self.den[k + "_all"])
        for k, (a, b) in pairs.items():
            o[k] = float(a.sum() / b.sum()) if b.sum() else float("nan")
        if boot:
            idx = np.random.default_rng(seed).integers(0, self.nd, (NBOOT, self.nd))
            for k, (a, b) in pairs.items():
                den = b[idx].sum(1)
                with np.errstate(invalid="ignore", divide="ignore"):
                    x = a[idx].sum(1) / den
                o[k + "_ci"] = [float(v) for v in np.nanpercentile(x, [2.5, 97.5])] if np.isfinite(x).any() else [float("nan")] * 2
            x = r["n"][idx].sum(1) / self.nd
            o["events_per_day_ci"] = [float(v) for v in np.percentile(x, [2.5, 97.5])]
        d = r["dtb"]
        o["delay_q"] = [float(v) for v in np.percentile(d, [25, 50, 75])] if len(d) else [float("nan")] * 3
        o["before_log_b"] = float((d < 0).mean()) if len(d) else float("nan")
        return o

    def curve(self, score, thresholds, fire=None):
        """Per threshold: per-day counts. fire(th) -> fired rows; default: rows with score >= th."""
        out = []
        for th in thresholds:
            fired = np.nonzero(score >= th)[0] if fire is None else fire(th)
            out.append(self.measure(self.events(fired)))
        return out


def grid(score, lo_n=40, hi_n=None, k=45):
    """Thresholds from the k-th highest score to the lowest, log-spaced in the number of rows above."""
    x = np.sort(score[np.isfinite(score)])[::-1]
    hi_n = hi_n or len(x)
    ns = np.unique(np.geomspace(lo_n, hi_n, k).astype(int))
    return x[np.minimum(ns, len(x)) - 1]


def stack(curve, keys=("n", "la", "lb", "lc", "ld", "lad", "found_col", "found_l2", "found_any")):
    return {k: np.stack([r[k] for r in curve]) for k in keys}            # (thresholds, days)


def at_recall(st, den, num="la", pts=RECALL_PTS, idx=None):
    """Precision at fixed found shares of coverable collisions, interpolated along the curve.
    st: stacked per-day counts (thresholds ordered from strict to loose); idx: day resample or None."""
    def tot(a):
        return a.sum(1) if idx is None else a[:, idx].sum(1)
    d = den.sum() if idx is None else den[idx].sum()
    rec = tot(st["found_col"]) / d
    with np.errstate(invalid="ignore", divide="ignore"):
        pr = tot(st[num]) / tot(st["n"])
    o = np.argsort(rec, kind="stable")
    rec, pr = rec[o], pr[o]
    ok = np.isfinite(pr)
    if ok.sum() < 2:
        return np.full(len(pts), np.nan)
    out = np.interp(pts, rec[ok], pr[ok], left=np.nan, right=np.nan)
    return out


def compare(ctx, st_a, st_b, num="la", seed=1):
    """Paired day-bootstrap of precision(num) at the fixed found shares: curve b minus curve a."""
    den = ctx.den["col_cov"]
    pa, pb = at_recall(st_a, den, num), at_recall(st_b, den, num)
    rng = np.random.default_rng(seed)
    diff = np.empty((NBOOT, len(RECALL_PTS)))
    for i in range(NBOOT):
        idx = rng.integers(0, ctx.nd, ctx.nd)
        diff[i] = at_recall(st_b, den, num, idx=idx) - at_recall(st_a, den, num, idx=idx)
    lo, hi = np.nanpercentile(diff, [2.5, 97.5], axis=0)
    return {"a": pa.tolist(), "b": pb.tolist(), "diff": (pb - pa).tolist(), "lo": lo.tolist(), "hi": hi.tolist()}


def fmt_pct(x, ci=None, d=1):
    if x is None or not np.isfinite(x):
        return "-"
    s = f"{100 * x:.{d}f}%"
    if ci is not None and np.all(np.isfinite(ci)):
        s += f" [{100 * ci[0]:.{d}f}-{100 * ci[1]:.{d}f}]"
    return s


TARGETS = (0.9, 0.8, 0.7, 0.5)
MIN_EVENTS = 60


def choose(ctx, curve, ths, kind, min_events=MIN_EVENTS):
    """For each target: the lowest threshold with precision(kind) >= target and >= min_events events.
    If none: the highest-precision setting with >= min_events, marked not reached."""
    n = np.array([r["n"].sum() for r in curve])
    with np.errstate(invalid="ignore", divide="ignore"):
        p = np.array([r[kind].sum() for r in curve]) / n
    ok = n >= min_events
    out = {}
    for t in TARGETS:
        m = ok & (p >= t)
        if m.any():
            i = int(np.nonzero(m)[0][np.argmin(np.asarray(ths)[m])])
            out[t] = {"reached": True, "i": i, "th": float(ths[i])}
        elif ok.any():
            i = int(np.nonzero(ok)[0][np.argmax(p[ok])])
            out[t] = {"reached": False, "i": i, "th": float(ths[i])}
        else:
            out[t] = {"reached": False, "i": None, "th": None}
    return out


def curve_rows(ctx, curve, ths):
    rows = []
    for th, r in zip(ths, curve):
        o = ctx.summary(r, boot=False)
        o["th"] = float(th)
        rows.append(o)
    return rows


def md_curve(rows, every=1):
    L = ["| threshold | events / day | (a) any incident | chance (a) | (b) collision | chance (b) | (c) strict | (d) queue | collisions found (coverable) | traffic-affecting found | all incidents found |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    for o in rows[::every]:
        L.append(f"| {o['th']:.3f} | {o['events_per_day']:.1f} | {fmt_pct(o['prec_a'])} | {fmt_pct(o['chance_a'])} | "
                 f"{fmt_pct(o['prec_b'])} | {fmt_pct(o['chance_b'])} | {fmt_pct(o['prec_c'])} | {fmt_pct(o['prec_d'])} | "
                 f"{fmt_pct(o['found_col_cov'], d=2)} | {fmt_pct(o['found_l2_cov'], d=2)} | {fmt_pct(o['found_any_cov'], d=2)} |")
    return "\n".join(L)


def md_targets(ctx, curve, ths, kinds=("la", "lb"), label=""):
    """Table of the chosen settings (one line per target and kind) with day-bootstrap intervals."""
    L = ["| target | reached on this span | threshold | events / day | (a) any incident | chance (a) | (b) collision | (c) strict | (d) queue | (a) or (d) | chance (a) or (d) | collisions found: coverable / all logged | traffic-affecting found (coverable) | all incidents found (coverable) | delay min: quartiles | fired before the log |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    res = {}
    for kind in kinds:
        ch = choose(ctx, curve, ths, kind)
        for t, c in ch.items():
            name = f"{int(100 * t)}% under ({'a or d' if kind == 'lad' else kind[1]})"
            if c["i"] is None:
                L.append(f"| {name} | no setting with {MIN_EVENTS} events | | | | | | | | | | | | | | |")
                continue
            o = ctx.summary(curve[c["i"]])
            o.update(th=c["th"], reached=c["reached"], target=t, kind=kind)
            res[f"{kind}_{int(100 * t)}"] = o
            L.append(f"| {name} | {'yes' if c['reached'] else '**no**: highest kept'} | {c['th']:.3f} | {o['events_per_day']:.1f} | "
                     f"{fmt_pct(o['prec_a'], o['prec_a_ci'])} | {fmt_pct(o['chance_a'])} | {fmt_pct(o['prec_b'], o['prec_b_ci'])} | "
                     f"{fmt_pct(o['prec_c'], o['prec_c_ci'])} | {fmt_pct(o['prec_d'], o['prec_d_ci'])} | {fmt_pct(o['prec_a_or_d'], o['prec_a_or_d_ci'])} | {fmt_pct(o['chance_ad'])} | "
                     f"{fmt_pct(o['found_col_cov'], o['found_col_cov_ci'], 2)} / {fmt_pct(o['found_col_all'], d=2)} | "
                     f"{fmt_pct(o['found_l2_cov'], d=2)} | {fmt_pct(o['found_any_cov'], d=2)} | "
                     f"{o['delay_q'][0]:.0f} / {o['delay_q'][1]:.0f} / {o['delay_q'][2]:.0f} | {fmt_pct(o['before_log_b'])} |")
    return "\n".join(L), res
